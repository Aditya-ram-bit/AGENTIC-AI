"""
LAB 6 - CrewAI Role-Based Agents with Task Coordination
Scenario: Placement Preparation Crew. Riya is a final-year student who wants a Data Analyst
job. The crew reads a Data Analyst job description and prepares a 2-week placement plan.

Student: Aditya Ram | Reg. no. 24215202 | 6BDA | BDA403-6N Agentic AI

Where each lab task is in this file
    Task 1  create_agents()                 3 role-based agents (role, goal, backstory, llm)
    Task 2  create_tasks()                  one task per agent, chained with `context`,
                                            final plan saved with output_file
    Task 3  run_crew("sequential")          Process.sequential + kickoff(inputs={...})
    Task 4  create_manager() +              Placement Officer as manager_agent,
            run_crew("hierarchical")        Process.hierarchical
    Task 5  step_callback(), task_callback(), output_log_file, crew.usage_metrics,
            run summary JSON + comparison table

How to run
    python lab6_crew.py                 both processes, one after the other (recommended)
    python lab6_crew.py sequential      only the sequential crew
    python lab6_crew.py hierarchical    only the hierarchical crew
    python lab6_crew.py --design        print the agent/task design table (no LLM call)
    python lab6_crew.py --list-models   show the Groq models your key can use
"""

# ---------------------------------------------------------------------------
# 0. Settings that must be set BEFORE CrewAI is imported
# ---------------------------------------------------------------------------
import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")    # send no usage data to CrewAI
os.environ.setdefault("OTEL_SDK_DISABLED", "true")           # same, for OpenTelemetry
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")     # no cloud tracing, no "view traces?" prompt
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # LiteLLM reads its model list offline

import argparse
import getpass
import json
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

from typing import Callable

from crewai import LLM, Agent, Crew, Process, Task

from llm_setup import SetupError, _key, groq_models, make_llm

HERE = Path(__file__).resolve().parent
os.chdir(HERE)  # CrewAI writes output files relative to the working folder, so work in Lab6/

# Paths are relative on purpose: CrewAI refuses to write output files outside the working folder.
OUTPUT_DIR = Path("outputs")
LOG_FILE = "outputs/crew_log.txt"
PLAN_FILE = {
    "sequential": "outputs/riya_plan.md",                 # the plan the lab asks for
    "hierarchical": "outputs/riya_plan_hierarchical.md",  # same plan from the manager-led run
}
# Free Groq keys allow about 30 requests per minute; stay safely below that.
MAX_RPM = int(os.getenv("LAB6_MAX_RPM", "20"))


# ---------------------------------------------------------------------------
# 1. TASK 1 - Role-based agents
# ---------------------------------------------------------------------------
def create_agents(new_llm: Callable[[], LLM]) -> dict[str, Agent]:
    """The three specialists. Each has a role (job title), a goal (what it must achieve)
    and a backstory (experience that shapes how it thinks and writes).
    new_llm() gives each agent its own LLM object (see llm_setup.py for why)."""
    job_market_analyst = Agent(
        role="Job Market Analyst",
        goal="Find the 5 skills that matter most for getting hired, from the job description",
        backstory=(
            "You have screened thousands of applications for entry-level Data Analyst jobs in "
            "Indian retail and tech companies. You read a job post like a recruiter: you separate "
            "the must-have skills that are tested in interviews from the nice-to-haves."
        ),
        llm=new_llm(),
        allow_delegation=False,  # does its own work, cannot pass it to another agent
        verbose=True,            # prints its thinking in the terminal
    )
    skill_gap_advisor = Agent(
        role="Skill Gap Advisor",
        goal="Compare the required skills with the student's profile and rank her gaps by priority",
        backstory=(
            "You are a career counsellor in a college placement cell. You are honest but "
            "encouraging, and you judge a skill by what the student can actually do, "
            "not by the name of a course she attended."
        ),
        llm=new_llm(),
        allow_delegation=False,
        verbose=True,
    )
    study_plan_coach = Agent(
        role="Study Plan Coach",
        goal="Turn the skill gaps into a realistic day-by-day 2-week study plan",
        backstory=(
            "You are a data analytics trainer who has prepared hundreds of freshers for campus "
            "placement drives. Your plans use free resources, mix learning with hands-on "
            "practice every day, and end with a mock interview."
        ),
        llm=new_llm(),
        allow_delegation=False,
        verbose=True,
    )
    return {"analyst": job_market_analyst, "advisor": skill_gap_advisor, "coach": study_plan_coach}


def create_manager(new_llm: Callable[[], LLM]) -> Agent:
    """TASK 4 - the fourth role. In the hierarchical process this agent does not do the
    specialist work: it hands each task to a coworker (delegation) and reviews the result."""
    return Agent(
        role="Placement Officer",
        goal=(
            "Manage the placement preparation crew: give each task to the right specialist, "
            "check what comes back, and make sure Riya gets a complete, realistic 2-week plan"
        ),
        backstory=(
            "You head the college placement cell. You never do the specialists' work yourself. "
            "You delegate each job to the best team member with all the information they need, "
            "and you send work back when something is missing."
        ),
        llm=new_llm(),
        allow_delegation=True,  # the manager MUST be able to delegate
        verbose=True,
        step_callback=step_callback,  # CrewAI gives the crew's callback only to the coworkers
        max_iter=8,             # limit its think-act rounds so a confused model cannot loop forever
    )


# ---------------------------------------------------------------------------
# 2. TASK 2 - Tasks with coordination (context chaining)
# ---------------------------------------------------------------------------
def create_tasks(agents: dict[str, Agent], plan_file: str, assign_agents: bool = True) -> list[Task]:
    """One task per agent. {job_post} and {profile} are placeholders: CrewAI fills them with
    the values given in crew.kickoff(inputs={...}).

    context=[...] is the coordination: the output of the listed task is added to this task's
    prompt, so each agent builds on the previous agent's work.

    assign_agents=False is used for the hierarchical run: the tasks are the same, but no agent
    is fixed, so the Placement Officer has to decide who does each one."""

    def owner(name: str) -> Agent | None:
        return agents[name] if assign_agents else None

    skills_task = Task(
        name="extract_top_skills",
        description=(
            "Read this Data Analyst job description carefully:\n\n{job_post}\n\n"
            "Find the 5 most important skills a fresher needs to get this job, "
            "ranked from most to least important."
        ),
        expected_output=(
            "A numbered list of exactly 5 skills. For each skill: the skill name, one line on why "
            "it matters for this job, and the words from the job description that show it."
        ),
        agent=owner("analyst"),
    )

    gap_task = Task(
        name="find_skill_gaps",
        description=(
            "This is the candidate's profile:\n\n{profile}\n\n"
            "Compare the 5 skills found by the Job Market Analyst with this profile. For each "
            "skill, decide what she can already do, what is missing and how urgent it is."
        ),
        expected_output=(
            "A markdown table with the columns Priority | Skill | What Riya can do now | "
            "Gap to close, sorted from High to Low priority, followed by a 2-line summary."
        ),
        agent=owner("advisor"),
        context=[skills_task],  # receives the Job Market Analyst's output
    )

    plan_task = Task(
        name="make_two_week_plan",
        description=(
            "Using the prioritised skill gaps from the Skill Gap Advisor, prepare a day-wise "
            "2-week (14-day) study plan for the candidate below. Close the High-priority gaps "
            "first, use only free resources, add a small portfolio project, and keep the last "
            "day for a mock interview and revision. Respect her available time.\n\n"
            "Candidate profile:\n{profile}"
        ),
        expected_output=(
            "A markdown document titled '2-Week Placement Plan for Riya (Data Analyst)' with: "
            "a table with the columns Day | Focus skill | What to learn | Practice task | "
            "Free resource | Hours, with one row for every day from Day 1 to Day 14; "
            "then a short 'Mini project' section and a 'Final checklist' of 5 items."
        ),
        agent=owner("coach"),
        context=[gap_task],      # receives the Skill Gap Advisor's output
        output_file=plan_file,   # the final plan is saved here (outputs/riya_plan.md)
    )
    return [skills_task, gap_task, plan_task]


# ---------------------------------------------------------------------------
# 5. TASK 5 - Observability: callbacks that report what the agents are doing
# ---------------------------------------------------------------------------
# One small record of the current run, filled by the two callbacks below.
RUN: dict = {"events": [], "tasks": [], "delegations": [], "last_time": 0.0}


def _clock() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _short(text, limit: int = 90) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _as_dict(tool_input) -> dict:
    """Tool inputs arrive as a dict or as a JSON string."""
    if isinstance(tool_input, dict):
        return tool_input
    try:
        value = json.loads(tool_input)
        return value if isinstance(value, dict) else {}
    except (TypeError, ValueError):
        return {}


def _record(line: str) -> None:
    print(line, flush=True)
    RUN["events"].append(line)


def step_callback(step) -> None:
    """Called by CrewAI after an agent step that used a tool. In the hierarchical run the
    manager's tools are 'delegate work to coworker' and 'ask question to coworker', so this
    is exactly where delegation becomes visible."""
    if hasattr(step, "output"):  # AgentFinish: an agent gave its final answer
        _record(f"[{_clock()}] STEP  an agent gave its final answer "
                f"({len(str(step.output or ''))} characters)")
        return
    tool = getattr(step, "tool", None)
    if not tool:  # the raw tool result; the same result is reported with the action below
        return
    args = _as_dict(getattr(step, "tool_input", {}))
    answer = len(str(getattr(step, "result", "") or ""))
    if "delegate" in tool.lower() or "ask_question" in tool.lower():
        kind = "delegated work" if "delegate" in tool.lower() else "asked a question"
        coworker = args.get("coworker", "?")
        request = args.get("task") or args.get("question") or ""
        RUN["delegations"].append({"time": _clock(), "kind": kind, "coworker": coworker,
                                   "request": _short(request, 200), "answer_characters": answer})
        _record(f"[{_clock()}] STEP  manager {kind} -> {coworker}: {_short(request)} "
                f"(answer: {answer} characters)")
    else:
        _record(f"[{_clock()}] STEP  tool used: {tool}")


def task_callback(output) -> None:
    """Called by CrewAI when a task is finished. Prints which agent finished which task."""
    seconds = time.time() - RUN["last_time"]
    RUN["last_time"] = time.time()
    RUN["tasks"].append({"task": output.name, "agent": output.agent,
                         "seconds": round(seconds, 1), "characters": len(output.raw or "")})
    _record(f"[{_clock()}] TASK  '{output.name}' finished by {output.agent} "
            f"in {seconds:.0f} s ({len(output.raw or '')} characters)")


# ---------------------------------------------------------------------------
# 3 + 4. Run the crew (sequential or hierarchical)
# ---------------------------------------------------------------------------
def read_inputs(job_file: str, profile_file: str) -> dict[str, str]:
    """The values for the {job_post} and {profile} placeholders."""
    return {
        "job_post": Path(job_file).read_text(encoding="utf-8").strip(),
        "profile": Path(profile_file).read_text(encoding="utf-8").strip(),
    }


def banner(process: str, info: dict) -> str:
    """A header with user name, computer and time, so screenshots show where and when it ran."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = "=" * 74
    text = (f"{line}\n LAB 6 | CrewAI Placement Preparation Crew | {process.upper()} process\n"
            f" Run by: {getpass.getuser()} on {socket.gethostname()} | {stamp}\n"
            f" Model : {info['provider']} / {info['model']}\n{line}")
    print(text, flush=True)
    return stamp


def finish_plan_file(path: str, process: str, info: dict, stamp: str) -> None:
    """Remove ``` fences some models add and put a one-line note on top of the saved plan."""
    file = Path(path)
    if not file.exists():
        return
    text = file.read_text(encoding="utf-8").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0].strip()
    note = (f"> Generated by the CrewAI **{process}** crew | model {info['provider']}/{info['model']} "
            f"| run by {getpass.getuser()} on {socket.gethostname()} | {stamp}\n\n")
    file.write_text(note + text + "\n", encoding="utf-8")


def friendly_error(error: Exception) -> str:
    """Turn a provider error into one clear sentence."""
    text = f"{type(error).__name__}: {error}"
    low = text.lower()
    if "ratelimit" in low or "rate limit" in low or "429" in low:
        return ("The free-tier limit was reached (HTTP 429). Wait a minute and run again; if it "
                "says tokens per DAY, try tomorrow or set another GROQ_MODEL in .env.")
    if "authentication" in low or "401" in low or "invalid api key" in low:
        return "The API key was refused (401). Copy it again from https://console.groq.com/keys into .env."
    if "connection" in low or "connect" in low:
        return "Could not connect to the LLM service. Check the internet (or that Ollama is running)."
    return _short(text, 300)


def run_crew(process: str, new_llm: Callable[[], LLM], info: dict, inputs: dict[str, str]) -> dict:
    """Build a fresh crew for one process, run it, and return a summary of the run."""
    agents = create_agents(new_llm)
    tasks = create_tasks(agents, PLAN_FILE[process], assign_agents=(process == "sequential"))

    settings = dict(
        agents=list(agents.values()),
        tasks=tasks,
        verbose=True,                    # print every agent's work
        output_log_file=LOG_FILE,        # TASK 5: every task start/finish is written here
        step_callback=step_callback,     # TASK 5: called after each tool step (delegation)
        task_callback=task_callback,     # TASK 5: called when each task finishes
        max_rpm=MAX_RPM,                 # stay under the free tier's requests per minute
        memory=False,                    # no long-term memory needed (it would need embeddings)
        tracing=False,                   # no cloud tracing
    )
    if process == "sequential":
        # TASK 3: tasks run in the listed order; each agent does its own task.
        crew = Crew(process=Process.sequential, **settings)
    else:
        # TASK 4: the manager receives every task and delegates it to a coworker.
        crew = Crew(process=Process.hierarchical, manager_agent=create_manager(new_llm), **settings)

    stamp = banner(process, info)
    with open(LOG_FILE, "a", encoding="utf-8") as log:  # a header so both runs are easy to find
        log.write(f"\n===== {process.upper()} RUN | {info['provider']}/{info['model']} | "
                  f"{getpass.getuser()}@{socket.gethostname()} | {stamp} =====\n")

    RUN.update(events=[], tasks=[], delegations=[], last_time=time.time())
    started = time.time()
    summary = {"process": process, "provider": info["provider"], "model": info["model"],
               "user": getpass.getuser(), "computer": socket.gethostname(), "started": stamp,
               "plan_file": PLAN_FILE[process]}
    try:
        result = crew.kickoff(inputs=inputs)
        summary["status"] = "completed"
        summary["final_output_characters"] = len(result.raw or "")
        finish_plan_file(PLAN_FILE[process], process, info, stamp)
    except Exception as error:  # the summary is still saved, with the reason
        summary["status"] = "failed"
        summary["error"] = friendly_error(error)
        print(f"\nERROR in the {process} run: {summary['error']}", flush=True)

    summary["duration_seconds"] = round(time.time() - started, 1)
    usage = crew.usage_metrics  # TASK 5: tokens and requests used by the whole crew
    summary["usage"] = usage.model_dump() if usage else {}
    # Our own count per agent (each agent has its own LLM object). CrewAI's usage_metrics
    # adds the manager twice, so this per-agent sum is the exact number of LLM calls.
    members = list(agents.values()) + ([crew.manager_agent] if crew.manager_agent else [])
    by_agent = {a.role: a.llm.get_token_usage_summary().model_dump() for a in members}
    summary["usage_by_agent"] = by_agent
    summary["usage_total"] = {k: sum(u.get(k, 0) for u in by_agent.values())
                              for k in ("successful_requests", "prompt_tokens",
                                        "completion_tokens", "total_tokens")}
    summary.update(tasks=RUN["tasks"], delegations=RUN["delegations"], events=RUN["events"])

    print(f"\n--- {process} run: {summary['status']} in {summary['duration_seconds']} s ---")
    print(f"crew.usage_metrics = {usage}")
    for role, u in by_agent.items():
        print(f"   {role:<20} {u['successful_requests']:>3} LLM calls {u['total_tokens']:>7} tokens")
    Path(f"outputs/run_{process}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Run summary saved to outputs/run_{process}.json", flush=True)
    return summary


def print_comparison(summaries: list[dict]) -> None:
    """A small table to start the written comparison (Task 5)."""
    print("\n" + "=" * 74 + "\n COMPARISON\n" + "=" * 74)
    print(f"{'Process':<14}{'Status':<11}{'Time (s)':>9}{'LLM calls':>10}{'Tokens':>9}{'Delegations':>13}")
    for s in summaries:
        usage = s.get("usage_total", {})
        print(f"{s['process']:<14}{s['status']:<11}{s['duration_seconds']:>9}"
              f"{usage.get('successful_requests', 0):>10}{usage.get('total_tokens', 0):>9}"
              f"{len(s['delegations']):>13}")
    print("Plans: " + ", ".join(PLAN_FILE[s["process"]] for s in summaries) + f" | log: {LOG_FILE}")


# ---------------------------------------------------------------------------
# Extra commands
# ---------------------------------------------------------------------------
def design_table() -> str:
    """The Agent | Role | Goal | Task | Context received table for the report (no LLM call)."""
    def placeholder() -> LLM:  # only to build the objects; nothing is sent
        return LLM(model="ollama/llama3.2")
    agents = create_agents(placeholder)
    tasks = create_tasks(agents, PLAN_FILE["sequential"])
    rows = ["| Agent | Role | Goal | Task | Context received |", "|---|---|---|---|---|"]
    for key, task in zip(agents, tasks):
        agent = agents[key]
        earlier = task.context if isinstance(task.context, list) else []  # CrewAI default is not a list
        context = ", ".join(f"output of '{t.name}' ({t.agent.role})" for t in earlier)
        expected = task.expected_output.replace(" | ", ", ")  # a | inside a cell would split the table
        rows.append(f"| {key} | {agent.role} | {agent.goal} | {task.name}: {expected} "
                    f"| {context or 'none (reads {job_post})'} |")
    manager = create_manager(placeholder)
    rows.append(f"| manager (hierarchical only) | {manager.role} | {manager.goal} | receives every task "
                f"and delegates it | the context of each task + the coworkers' answers |")
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lab 6 - CrewAI Placement Preparation Crew")
    parser.add_argument("process", nargs="?", default="both",
                        choices=["both", "sequential", "hierarchical"])
    parser.add_argument("--job", default="data/job_post.txt", help="job description file")
    parser.add_argument("--profile", default="data/riya_profile.txt", help="candidate profile file")
    parser.add_argument("--design", action="store_true", help="print the design table and exit")
    parser.add_argument("--list-models", action="store_true", help="list your Groq models and exit")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)  # CrewAI's log file needs the folder to exist

    if args.design:
        table = design_table()
        Path("outputs/design_table.md").write_text(table + "\n", encoding="utf-8")
        print(table + "\n\nSaved to outputs/design_table.md")
        return 0

    try:
        if args.list_models:
            from dotenv import load_dotenv
            load_dotenv(HERE / ".env")
            print("\n".join(groq_models(_key("GROQ_API_KEY"))))
            return 0
        new_llm, info = make_llm()
        inputs = read_inputs(args.job, args.profile)
    except (SetupError, OSError) as error:
        print(f"SETUP PROBLEM: {error}")
        return 2

    processes = ["sequential", "hierarchical"] if args.process == "both" else [args.process]
    if args.process == "both":
        Path(LOG_FILE).write_text("", encoding="utf-8")  # a fresh log for a full run

    summaries = []
    for process in processes:
        summary = run_crew(process, new_llm, info, inputs)
        summaries.append(summary)
        if summary["status"] == "failed" and "401" in summary.get("error", ""):
            break  # a wrong key will fail the next run too
        if process != processes[-1]:
            print("\nShort pause before the next run (free-tier rate limit)...", flush=True)
            time.sleep(int(os.getenv("LAB6_PAUSE_SECONDS", "30")))

    print_comparison(summaries)
    return 0 if all(s["status"] == "completed" for s in summaries) else 1


if __name__ == "__main__":
    sys.exit(main())
