"""Save the OpenAPI specification that FastAPI generates to openapi.json.

Run:  python export_openapi.py
(The same document is served live at http://127.0.0.1:8000/openapi.json while the API runs.)
"""
import json
from pathlib import Path

from main import app

path = Path(__file__).resolve().parent / "openapi.json"
spec = app.openapi()
path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Saved {path.name}: OpenAPI {spec['openapi']}, {len(spec['paths'])} paths, "
      f"{len(spec['components']['schemas'])} schemas")
