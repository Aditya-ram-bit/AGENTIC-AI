"""Optional extension: the Lab 4 EDA service wrapper as REST endpoints, ADDED TO THE LAB 3 FastAPI APP.

    uvicorn api:app --port 8000        (or: python main.py api)   ->  http://127.0.0.1:8000/docs

The Lab 3 app (movie recommendations) is imported from ../LAB_3-FASTAPI-DATASCIENCE without changing its
files, and a new "/eda" section is added to it. If Lab 3 is not next to Lab 4, a standalone EDA API starts.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import uuid
from enum import Enum
from pathlib import Path

from fastapi import APIRouter, FastAPI, File, Form, Path as PathParam, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from chains import CHAINS
from plugins import BUILTIN_DATASETS, EDAInputError
from plugins.common import OUTPUT_DIR, relativize, to_jsonable
from service_wrapper import EDAExecutionError, EDAServiceWrapper

LAB_DIR = Path(__file__).resolve().parent
LAB3_DIR = LAB_DIR.parent / "LAB_3-FASTAPI-DATASCIENCE"
RUNS_DIR = OUTPUT_DIR / "api_runs"
MAX_UPLOAD_MB = 20

wrappers: dict[bool, EDAServiceWrapper] = {}


def get_wrapper(ai: bool = False) -> EDAServiceWrapper:
    """One service wrapper (one kernel) for the whole API, created on first use."""
    if ai not in wrappers:
        wrappers[ai] = EDAServiceWrapper(output_root=RUNS_DIR, enable_ai=ai)
    return wrappers[ai]


# ---------------------------------------------------------------------------- schemas
DatasetName = Enum("DatasetName", {k: k for k in BUILTIN_DATASETS}, type=str)
ChainName = Enum("ChainName", {k: k for k in CHAINS}, type=str)


class MissingStrategy(str, Enum):
    auto = "auto"
    median = "median"
    mean = "mean"
    mode = "mode"
    drop = "drop"


class OutlierAction(str, Enum):
    flag = "flag"
    cap = "cap"
    remove = "remove"


class RunRequest(BaseModel):
    dataset: DatasetName = Field(DatasetName.penguins, description="built-in dataset; lab3_movies = the Lab 3 catalogue")
    chain: ChainName = Field(ChainName.full_eda, description="which function chain to run")
    missing_strategy: MissingStrategy = MissingStrategy.auto
    outlier_action: OutlierAction = OutlierAction.flag
    ai: bool = Field(False, description="add a summary written by a local Ollama model (optional step)")


class StepOut(BaseModel):
    number: int
    function: str
    inputs: dict[str, str]
    output: str
    status: str
    seconds: float
    result: str
    error: str | None
    saved_as: list[str]


class RunResponse(BaseModel):
    run_id: str
    chain: str
    dataset: str
    status: str
    seconds: float
    headline: str | None
    insights: list[str]
    recommendations: list[str]
    ai_summary: str | None
    steps: list[StepOut]
    report_url: str | None
    outputs_folder: str


def response_for(run_id: str, dataset: str, result) -> dict:
    data = result.to_dict()
    return {
        "run_id": run_id, "chain": result.chain, "dataset": dataset, "status": result.status,
        "seconds": data["seconds"], "headline": data["headline"], "insights": data["insights"],
        "recommendations": data["recommendations"], "ai_summary": data["ai_summary"],
        "steps": data["steps"],
        "report_url": f"/eda/runs/{run_id}/report" if result.report else None,
        "outputs_folder": data["output_dir"],
    }


def failed(result) -> JSONResponse:
    """A chain that stopped at a step becomes a 400 response that still shows every step."""
    details = [{"field": f"step {s.number}: {s.function}", "problem": s.error or s.status} for s in result.steps]
    return JSONResponse(status_code=400, content={"error": "chain_failed", "message": result.error,
                                                  "suggestions": [], "details": details})


# ---------------------------------------------------------------------------- endpoints
router = APIRouter(prefix="/eda", tags=["Automated EDA (Lab 4)"])


@router.get("", summary="What the EDA service does")
def eda_home(request: Request):
    """Overview of the Lab 4 service: chains, datasets and links."""
    return {
        "service": "Automated EDA with a Semantic Kernel service wrapper and function chains (Lab 4)",
        "connected_to_lab3": request.app.state.lab3_connected,
        "chains": {k: c.description for k, c in CHAINS.items()},
        "datasets": {k: v["description"] for k, v in BUILTIN_DATASETS.items()},
        "try": ["POST /eda/run", "POST /eda/upload", "GET /eda/profile/{dataset}", "GET /eda/functions"],
    }


@router.get("/functions", summary="Plugins and functions registered in the kernel")
def eda_functions():
    return to_jsonable(get_wrapper().list_functions())


@router.get("/chains", summary="The function chains and their steps")
def eda_chains():
    return get_wrapper().list_chains()


@router.get("/profile/{dataset}", summary="Run two functions individually: load_dataset, then profile_dataset")
async def eda_profile(dataset: DatasetName):
    """Executes **individual functions** (not a chain): the output of `load_dataset` is passed by hand to
    `profile_dataset`. Returns the profile: column types, missing values, problems and the quality score."""
    w = get_wrapper()
    raw = await w.run_function("DataLoader", "load_dataset", source=dataset.value)
    profile = await w.run_function("DataProfiler", "profile_dataset", data=raw)
    return to_jsonable(profile)


@router.post("/run", summary="Run a function chain on a built-in dataset", response_model=RunResponse,
             responses={400: {"description": "the chain stopped at a step (every step is listed)"}})
async def eda_run(request: RunRequest):
    """Runs a whole chain through the service wrapper. `lab3_movies` analyses the Lab 3 movie catalogue.
    Open `report_url` in the browser to see the final report with charts."""
    run_id = uuid.uuid4().hex[:8]
    result = await get_wrapper(request.ai).run_chain(
        request.chain.value, request.dataset.value, output_dir=RUNS_DIR / run_id,
        missing_strategy=request.missing_strategy.value, outlier_action=request.outlier_action.value)
    return failed(result) if result.status == "failed" else response_for(run_id, request.dataset.value, result)


@router.post("/upload", summary="Run a function chain on your own CSV file", response_model=RunResponse,
             responses={400: {"description": "unsupported, empty or unreadable file, or a failed step"}})
async def eda_upload(file: UploadFile = File(..., description="a .csv, .tsv or .json file (max 20 MB)"),
                     chain: ChainName = Form(ChainName.full_eda),
                     missing_strategy: MissingStrategy = Form(MissingStrategy.auto),
                     outlier_action: OutlierAction = Form(OutlierAction.flag)):
    name = Path(file.filename or "upload.csv").name
    if Path(name).suffix.lower() not in (".csv", ".tsv", ".json"):
        raise EDAInputError(f"'{name}' is not a supported file type. Upload a .csv, .tsv or .json file.")
    content = await file.read(MAX_UPLOAD_MB * 1_048_576 + 1)
    if len(content) > MAX_UPLOAD_MB * 1_048_576:
        raise EDAInputError(f"'{name}' is larger than {MAX_UPLOAD_MB} MB.")
    run_id = uuid.uuid4().hex[:8]
    folder = RUNS_DIR / run_id
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / re.sub(r"[^\w.-]+", "_", name)
    saved.write_bytes(content)
    result = await get_wrapper().run_chain(chain.value, str(saved), output_dir=folder,
                                           missing_strategy=missing_strategy.value, outlier_action=outlier_action.value)
    return failed(result) if result.status == "failed" else response_for(run_id, name, result)


@router.get("/runs/{run_id}", summary="Trace of an earlier run (every step, its inputs, output and time)")
def eda_trace(run_id: str = PathParam(..., pattern=r"^[0-9a-f]{8}$")):
    path = RUNS_DIR / run_id / "trace.json"
    if not path.exists():
        raise EDAInputError(f"No run with id '{run_id}'.", 404)
    return relativize(json.loads(path.read_text(encoding="utf-8")))


@router.get("/runs/{run_id}/report", summary="The final HTML report of a run (open it in the browser)",
            response_class=HTMLResponse)
def eda_report(run_id: str = PathParam(..., pattern=r"^[0-9a-f]{8}$")):
    path = RUNS_DIR / run_id / "report.html"
    if not path.exists():
        raise EDAInputError(f"Run '{run_id}' has no report (unknown id, or a chain without a report step).", 404)
    return HTMLResponse(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------- app assembly
async def eda_input_error(request: Request, exc: EDAInputError):
    status = exc.args[1] if len(exc.args) > 1 and isinstance(exc.args[1], int) else 400
    return JSONResponse(status_code=status, content={"error": "not_found" if status == 404 else "invalid_input",
                                                     "message": str(exc.args[0]), "suggestions": [], "details": []})


async def eda_execution_error(request: Request, exc: EDAExecutionError):
    return JSONResponse(status_code=500, content={"error": "eda_step_failed", "message": str(exc),
                                                  "suggestions": [], "details": []})


def load_lab3_app():
    """Import the Lab 3 FastAPI app from its folder without changing it."""
    main_py = LAB3_DIR / "main.py"
    if not main_py.exists():
        return None, "Lab 3 folder not found next to Lab 4"
    if str(LAB3_DIR) not in sys.path:
        sys.path.append(str(LAB3_DIR))   # Lab 3's main.py imports its own recommender.py
    spec = importlib.util.spec_from_file_location("lab3_main", main_py)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as err:  # e.g. a Lab 3 library is not installed
        return None, f"Lab 3 could not be loaded: {type(err).__name__}: {err}"
    return module.app, None


EDA_TAG = {"name": "Automated EDA (Lab 4)",
           "description": "Lab 4: a Semantic Kernel service wrapper runs function chains "
                          "(load -> profile -> clean -> statistics -> insights -> report)."}
LAB4_INTRO = ("**Lab 3 + Lab 4.** The movie recommendation API of Lab 3, extended with the **Automated EDA** "
              "service of Lab 4 (section *Automated EDA (Lab 4)*). `POST /eda/run` with dataset `lab3_movies` "
              "analyses the Lab 3 movie catalogue.\n\n---\n")


def create_app() -> FastAPI:
    lab3_app, problem = load_lab3_app()
    if lab3_app is not None:
        app = lab3_app
        app.title = "Movie Recommendation + Automated EDA API (Lab 3 + Lab 4)"
        app.version = "2.0.0"
        app.description = LAB4_INTRO + (app.description or "")
        app.openapi_tags = list(app.openapi_tags or []) + [EDA_TAG]
    else:
        app = FastAPI(title="Automated EDA API (Lab 4)", version="1.0.0", openapi_tags=[EDA_TAG],
                      description=f"Standalone Lab 4 API ({problem}).")
    app.state.lab3_connected = lab3_app is not None
    app.state.lab3_problem = problem
    app.include_router(router)
    app.add_exception_handler(EDAInputError, eda_input_error)
    app.add_exception_handler(EDAExecutionError, eda_execution_error)
    return app


app = create_app()
