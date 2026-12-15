# AGENTIC-AI

**Course:** BDA403-6N – Agentic AI | **Programme:** B.Sc. Data Science
**Institution:** School of Sciences, CHRIST (Deemed to be University), Delhi NCR Campus

All my Agentic AI work in one repository: one folder per lab and per learner-centric activity (LCA).
Every folder has its own README with
objectives, implementation steps, how to run it, testing results, screenshots and learning outcomes.

## Labs

| # | Lab | Folder | Key topics |
|---|-----|--------|------------|
| 1 | Building a Custom GPT Assistant with a Persona and Instructions | [`LAB_1-CUSTOM-GPT-ASSISTANT`](LAB_1-CUSTOM-GPT-ASSISTANT/README.md) | persona, instructions v1 → v2, guardrails, knowledge file, automated evaluation (170 → 175/175) |
| 2 | OpenAI API Integration with Python for Chat Completions | [`LAB_2-OPENAI-API-CHAT`](LAB_2-OPENAI-API-CHAT/README.md) | Chat Completions API, Colab Secrets, single/multi-turn, memory, exception handling (live tests 10/10) |
| 3 | Creating a FastAPI Service with Custom Actions and an OpenAPI Specification | [`LAB_3-FASTAPI-DATASCIENCE`](LAB_3-FASTAPI-DATASCIENCE/README.md) | Movie recommendation API: FastAPI, Swagger UI/ReDoc, OpenAPI 3.1, pandas, **ML** (TF-IDF + collaborative filtering), 36 tests, evaluation (hit rate @ 10) |
| 4 | Building a Semantic Kernel Service Wrapper with Function Chains | [`LAB_4-SEMANTIC-KERNEL-FUNCTION-CHAINS`](LAB_4-SEMANTIC-KERNEL-FUNCTION-CHAINS/README.md) | Automated EDA: 6 Semantic Kernel plugins, service wrapper, 4 function chains (load → profile → clean → statistics → insights → report), SK filter, 64 tests, **connected to Lab 3** (EDA endpoints in the Lab 3 API), optional local LLM |
| 5 | Building an AutoGen Multi-Agent System with Group Chat Collaboration | [`LAB_5-AUTOGEN-DEEPFAKE-INVESTIGATION-SQUAD`](LAB_5-AUTOGEN-DEEPFAKE-INVESTIGATION-SQUAD/README.md) | Media Forensics & Deepfake Investigation Squad: 5 AutoGen agents in a SelectorGroupChat, real forensic tools (EXIF, ELA, perceptual hash), reviewer feedback loop, termination conditions, free Groq/Gemini/Ollama |
| 6 | Implementing CrewAI Role-Based Agents with Task Coordination | [`Lab6`](Lab6/README.md) | Placement Preparation Crew: 3 role-based CrewAI agents + a Placement Officer manager, context chaining, sequential vs hierarchical process, step/task callbacks, log file, usage metrics, report PDF builder, free Groq API |
| 7 | Implementing Behavior Trees with Python for Autonomous Agents | [`Lab7`](Lab7/README.md) | Campus delivery robot with py_trees: Selector root with recharge priority, delivery Sequence, Inverter/Retry/Timeout decorators, blackboard + sensor pre-tick handler, tick loop with unicode_tree, 6 scenarios, Graphviz diagrams, BT vs FSM |
| 8 | Developing a GPT Assistant with Actions and Control Barriers | [`Lab8`](Lab8/README.md) | CampusBot: 7 tools with JSON schemas (Gemini function calling), control barrier layer with 6 barriers written as h(x) ≥ 0 (step, time, quota, privacy, date, ownership), "Confirm? (yes/no)", `actions_log.csv`, 8 test prompts with vs without barriers, 23 offline tests |
| 9 | Building a RAG System with LangChain and Vector Databases | [`Lab9`](Lab9/README.md) | CampusBot document assistant: 3 public UGC/NEP documents (62 pages), PyPDFLoader, RecursiveCharacterTextSplitter, MiniLM embeddings, persisted Chroma with file/page metadata, grounded chain with citations, 10-question evaluation, chunk size / k / MMR experiments |
| 10 | Systematic Prompt Engineering with Evaluation Rubrics | [`Lab10`](Lab10/README.md) | CampusBot quiz generator: 5-criterion rubric, prompt versions v1 → v5 (role, JSON format, few-shot, self-check), 75 runs, automatic JSON/answer checks, human vs LLM-as-judge scoring, results table and chart |

## Learner-centric activities (LCA)

| # | Activity | Folder | Key topics |
|---|----------|--------|------------|
| 2 | Build Your Own Intelligent AI Agent Using a Free API | [`LCA_ACTIVITY_2-AI-AGENT-FUNCTION-CALLING`](LCA_ACTIVITY_2-AI-AGENT-FUNCTION-CALLING/README.md) | Groq (free), function calling with JSON schemas, native functions, Semantic Kernel, agent testing |
| 4 | Design a Safe Robot Brain (Unit 4, no code) | [`LCA_ACTIVITY_4-SAFE-ROBOT-BRAIN`](LCA_ACTIVITY_4-SAFE-ROBOT-BRAIN/README.md) | Canteen Order Robot: back-chaining, behaviour tree (3 selectors, 3 sequences, 7 conditions, 10 actions), execution traces, guardrails, control barrier h(x), assistant tools · PDF submission |
| 5 | Plan a Campus Assistant with Memory and RAG (Unit 5, no code) | [`LCA_ACTIVITY_5-HOSTEL-HELPDESK-RAG-PLAN`](LCA_ACTIVITY_5-HOSTEL-HELPDESK-RAG-PLAN/README.md) | HostelMate: persona card, 4 memory types + compression, fixed vs heading chunking, semantic search, conversational RAG pipeline, prompt v1 → v2 with rubric, deployment plan · PDF submission |

Labs 1–2 and LCA Activity 2 share one theme, helping college students with their studies (🎓 StudyBuddy →
Student Performance Agent). Lab 3 is a movie recommendation system, chosen from the lab's list of applications;
Lab 4 (automated EDA) builds on it: it analyses the Lab 3 movie data and adds its endpoints to the Lab 3 API.

## Repository structure

```
AGENTIC-AI/
├── README.md                           ← this file
├── .gitignore                          ← keeps .env / keys / virtual environments out of GitHub
├── LAB_1-CUSTOM-GPT-ASSISTANT/         ← Lab 1 (copied with its full commit history)
├── LAB_2-OPENAI-API-CHAT/              ← Lab 2 (copied with its full commit history)
├── LAB_3-FASTAPI-DATASCIENCE/          ← Lab 3 (FastAPI movie recommendation API)
├── LAB_4-SEMANTIC-KERNEL-FUNCTION-CHAINS/  ← Lab 4 (Semantic Kernel automated EDA, connected to Lab 3)
├── LAB_5-AUTOGEN-DEEPFAKE-INVESTIGATION-SQUAD/  ← Lab 5 (AutoGen multi-agent group chat)
├── Lab6/                               ← Lab 6 (CrewAI placement preparation crew)
├── Lab7/                               ← Lab 7 (py_trees behavior tree: campus delivery robot)
├── Lab8/                               ← Lab 8 (CampusBot: function calling + control barriers)
├── Lab9/                               ← Lab 9 (RAG with LangChain + Chroma)
├── Lab10/                              ← Lab 10 (prompt engineering with evaluation rubrics)
├── LCA_ACTIVITY_2-AI-AGENT-FUNCTION-CALLING/   ← LCA Activity 2
├── LCA_ACTIVITY_4-SAFE-ROBOT-BRAIN/            ← LCA Activity 4 (behaviour tree design, PDF)
└── LCA_ACTIVITY_5-HOSTEL-HELPDESK-RAG-PLAN/    ← LCA Activity 5 (memory + RAG plan, PDF)
```

Labs 1 and 2 were first submitted in their own repositories, which are still available:
[LAB_1-AGENTIC-AI](https://github.com/Aditya-ram-bit/LAB_1-AGENTIC-AI) ·
[LAB_2-AGENTIC-AI](https://github.com/Aditya-ram-bit/LAB_2-AGENTIC-AI).
Future Agentic AI work will be added here as new `LAB_<n>-...` or `LCA_ACTIVITY_<n>-...` folders.

## Running any lab

Each folder has a **double-click launcher** (`run_*.bat` on Windows, `run_*.sh` on macOS/Linux)
that creates a private virtual environment, installs the packages and shows a menu. Labs 1–2 and LCA 2 also
have a **Google Colab notebook**. API keys are read from Colab Secrets, environment variables or a hidden prompt.

| Work | Free API used | Key name |
|-----|---------------|----------|
| Lab 1, Lab 2 | Google Gemini free tier (OpenAI key also works) | `GEMINI_API_KEY` |
| LCA Activity 2 | Groq free tier (Gemini/OpenAI also work) | `GROQ_API_KEY` |
| Lab 3 | none: runs locally with free open-source libraries | – |
| Lab 4 | none (optional AI step: a free local model with Ollama) | – |
| Lab 5 | Groq free tier (or Gemini free tier, or local Ollama) | `GROQ_API_KEY` |
| Lab 6 | Groq free tier instead of local Ollama (Ollama and Gemini still work) | `GROQ_API_KEY` |
| Lab 7 | none (py_trees runs locally) | – |
| Lab 8, Lab 10 | Google Gemini free tier (OpenAI-compatible endpoint) | `GEMINI_API_KEY` |
| Lab 9 | Gemini free tier for answers; embeddings run locally (MiniLM) | `GEMINI_API_KEY` |

## Security

* No API keys, passwords or personal data are stored in this repository.
* `.env` files and virtual environments are excluded by `.gitignore`; only `.env.example` placeholders are committed.
* Screenshots show keys only in masked form.

## Faculty feedback log

| Date | Lab / LCA | Feedback received | Change made | Commit |
|------|-----|-------------------|-------------|--------|
| | | | | |
