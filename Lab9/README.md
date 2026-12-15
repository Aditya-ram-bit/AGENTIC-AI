# Lab 9: Building a RAG System with LangChain and Vector Databases: CampusBot Document Assistant

| | |
|---|---|
| **Student** | **Aditya Ram** · Reg. no. **24215202** · 6BDA |
| **Course** | BDA403-6N Agentic AI · CHRIST (Deemed to be University), Delhi NCR |
| **Scenario** | CampusBot answers student questions only from official documents (ragging rules, student grievance rules, NEP 2020). If the answer is not in them, it says *"I could not find this in the documents"*. |
| **Stack** | LangChain · PyPDFLoader · RecursiveCharacterTextSplitter · `all-MiniLM-L6-v2` (free, local) · **Chroma** (local, persisted) · Gemini Flash (free key) |
| **Code** | [`lab9_rag.py`](lab9_rag.py) (whole pipeline) · [`get_docs.py`](get_docs.py) (downloads the documents) · [`eval_questions.json`](eval_questions.json) (10 test questions with answers and pages) |

## 1. Objective

Build a Retrieval-Augmented Generation system over my own document set, and measure how chunk size,
the number of retrieved chunks (k) and the search type change the quality of the answers.

## 2. Pipeline

```mermaid
flowchart LR
    A[docs/*.pdf<br/>3 public documents, 62 pages] --> B[PyPDFLoader<br/>file + page metadata]
    B --> C[RecursiveCharacterTextSplitter<br/>chunk 800, overlap 100]
    C --> D[HuggingFaceEmbeddings<br/>all-MiniLM-L6-v2, local]
    D --> E[(Chroma<br/>./chroma_db, persisted)]
    Q[Student question] --> R[Retriever<br/>k = 4, similarity]
    E --> R
    R --> P[Prompt: answer ONLY from context,<br/>cite file + page, else 'I could not find...']
    P --> L[Gemini Flash<br/>temperature 0]
    L --> O[StrOutputParser] --> ANS[Answer with sources]
```

## 3. Task 1: Load and split the documents

| File | Document | Pages |
|---|---|---|
| `ugc_anti_ragging_regulations_2009.pdf` | UGC Regulations on Curbing the Menace of Ragging in Higher Educational Institutions, 2009 | 24 |
| `ugc_student_grievance_regulations_2023.pdf` | UGC (Redressal of Grievances of Students) Regulations, 2023 | 6 |
| `nep_2020_booklet.pdf` | National Education Policy 2020 booklet (Ministry of Education / PIB) | 32 |

All three are public and contain no personal data. Links: [`docs/README.md`](docs/README.md);
`python get_docs.py` downloads them into `docs/` (the PDFs themselves are not committed).

`load_documents()` uses `PyPDFLoader` (one LangChain document per page) and keeps clean metadata:
`source` = file name, `page` = human page number (PyPDFLoader counts from 0, so +1).
`split_documents()` uses `RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)`: it tries to cut at
paragraphs, then lines, then sentences, so a rule is not cut in the middle when it can be avoided; the
overlap of 100 characters keeps a sentence that crosses a border in both chunks.

`python lab9_rag.py build` prints the number of chunks and one sample chunk.
✏️ *Number of chunks from your run: ___ (screenshot `01_build.png`).*

## 4. Task 2: Embeddings and the vector database

* Embeddings: `HuggingFaceEmbeddings("sentence-transformers/all-MiniLM-L6-v2")`, 384 numbers per chunk,
  runs on the laptop, no key (downloaded once, about 90 MB).
* `Chroma.from_documents(..., persist_directory="./chroma_db")` stores every chunk with its vector and metadata
  (`source`, `page`, `chunk_id`).
* **Reload without re-embedding:** `load_store()` opens `./chroma_db` with `Chroma(persist_directory=...)`; the
  `build` command prints the count after reloading. The tests check this with an embedding object that fails if
  it is asked to embed documents again.
* **Similarity search:** the `build` command prints the top 3 chunks with their scores for
  *"What punishments can be given to a student found guilty of ragging?"*. Chroma's score is a **distance**, so
  lower = closer.
* `chroma_db*/` and `.env` are in `.gitignore`.

## 5. Task 3: The RAG chain

```python
chain = ({"context": retriever | format_docs, "question": RunnablePassthrough()}
         | prompt | llm | StrOutputParser())
```

* Retriever: `store.as_retriever(search_type="similarity", search_kwargs={"k": 4})`
* `format_docs()` puts `[file, page N]` in front of every chunk, so the model can cite it.
* The prompt ([`RAG_PROMPT`](lab9_rag.py)) tells the model to use **only** the context, to cite **(file name,
  page N)** for every fact, and to reply exactly **"I could not find this in the documents."** when the context
  does not contain the answer. Temperature 0 for repeatable answers.

## 6. Task 4: Test and evaluate

[`eval_questions.json`](eval_questions.json) has 10 questions. I found the 7 answers myself in the PDFs (page given);
3 questions are about things the documents do not cover.

| # | Question | Expected answer (from the documents) | Where |
|---|---|---|---|
| 1 | Within how many days can a student appeal against an SGRC decision, and to whom? | 15 days, to the Ombudsperson | Grievance Regulations p. 4 |
| 2 | For how long is an Ombudsperson appointed? | 3 years or until age 70, whichever is earlier; one more term allowed | Grievance Regulations p. 4 |
| 3 | How quickly should the Ombudsperson try to resolve an appeal? | within 30 days | Grievance Regulations p. 5 |
| 4 | In the Mentoring Cell, how many freshers does one mentor look after? | 6 freshers per mentor | Anti-ragging p. 13 |
| 5 | For what period can a student found guilty of ragging be rusticated? | 1 to 4 semesters | Anti-ragging p. 20 |
| 6 | Who operates the Anti-Ragging Helpline and when is it available? | the UGC; toll-free, round the clock | Anti-ragging p. 18 |
| 7 | In how many languages does DIKSHA offer learning material? | 33 | NEP booklet p. 13 |
| 8 | What is the hostel fee per semester at CHRIST University Delhi NCR? | not in the documents | – |
| 9 | What minimum CGPA do I need to sit for campus placements? | not in the documents | – |
| 10 | When is the Agentic AI end-semester exam for 6BDA? | not in the documents | – |

`python lab9_rag.py evaluate` asks all 10, fills the table *Question | Expected answer | RAG answer | Source cited |
Correct?* and the accuracy into `outputs/evaluation.md`. "Correct" is checked automatically: the key facts
must be in the answer **and** the right file must be cited; for questions 8–10 the answer must say it could
not find it. ✏️ Read every answer and correct any Y/N the automatic check got wrong.
It also asks questions 1 and 4 to Gemini **without RAG** and puts both answers side by side.

✏️ *Paste the table and accuracy from `outputs/evaluation.md` here.*

| # | Question | Expected answer | RAG answer | Source cited | Correct? (Y/N) |
|---|---|---|---|---|---|
| ✏️ | | | | | |

**Accuracy: ✏️ / 10**

**With vs without RAG:** ✏️ *(from `outputs/evaluation.md`: does the plain LLM give a general or wrong
answer, and does it cite anything?)*

## 7. Task 5: Retrieval experiments

`python lab9_rag.py experiments` repeats the 10 questions for 6 settings (one Chroma database per chunk size,
built once and reused) and writes `outputs/experiments.md`.

| Setting | What changes |
|---|---|
| baseline | chunk 800, overlap 100, k = 4, similarity |
| chunk 400 / chunk 1500 | smaller / bigger chunks (overlap 50 / 187), k = 4 |
| k = 2 / k = 8 | fewer / more chunks given to the model, chunk 800 |
| MMR | `search_type="mmr"` (fetch 20, keep 4 that are relevant **and** different from each other) |

✏️ *Paste the table from `outputs/experiments.md` here.*

| Setting | Chunks | Correct (of 10) | Accuracy | Wrong questions |
|---|---|---|---|---|
| ✏️ | | | | |

**Which setting worked best and why (150–200 words):** ✏️ *Write this from your table.* Things to look at:
whether chunk 400 cut answers in half (e.g. the list of punishments or the Ombudsperson rules), whether chunk 1500
mixed several rules into one chunk so the right one was ranked lower, whether k = 2 missed answers that k = 4 found,
whether k = 8 added noise or made the "I could not find" questions fail, and whether MMR helped questions whose
top chunks were near-duplicates (the anti-ragging PDF repeats the same affidavit text twice).

## 8. How to run it

**Windows:** double-click [`run_lab9.bat`](run_lab9.bat). The first time it installs the packages (5–10 min),
opens `.env` in Notepad for your Gemini key (https://aistudio.google.com/apikey) and downloads the documents.
Then: option **1** (build), **4** (evaluate), **5** (experiments). Google Colab also works: upload the folder and
run the same commands with `!python ...`.

**Manual:**
```bash
cd Lab9
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                               # paste the Gemini key
python get_docs.py
python lab9_rag.py build
python lab9_rag.py evaluate
python lab9_rag.py experiments
python lab9_rag.py chat
python -m pytest -v                                  # 10 offline tests, no key, no download
```

**Screenshots** (`screenshots/`): ✏️ `01_build.png` (chunks + sample chunk), `02_search_scores.png` (top 3 with
scores), `03_reload.png`, `04_evaluation.png` (accuracy), `05_no_rag.png`, `06_experiments.png`.

## 9. Testing (no key needed)

10 offline tests ([`tests/test_lab9.py`](tests/test_lab9.py), [`outputs/offline_test_results.txt`](outputs/offline_test_results.txt))
use the real loaders, splitter, Chroma database and LangChain chain, with a small word-hashing embedding instead of
MiniLM and a fake model instead of Gemini: page metadata, chunk sizes, persistence and reload **without**
re-embedding, the context + sources inside the prompt, k and MMR retrievers, the automatic grading, the 7 + 3
question set, all 6 experiment settings, and `.gitignore` keeping out the key and the database.

## 10. Rubric

| Task | Marks | Where |
|---|---|---|
| 1. Document loading and chunking | 2 | `load_documents()`, `split_documents()`, section 3 |
| 2. Embeddings, vector store with metadata, persistence | 2 | `build_store()`, `load_store()`, `cmd_build()`, section 4 |
| 3. RAG chain with grounded answers and citations | 2 | `make_chain()`, `RAG_PROMPT`, section 5 |
| 4. 10-question evaluation and comparison with no-RAG | 2 | `evaluate()`, section 6 |
| 5. Retrieval experiments and explanation | 2 | `experiments()`, section 7 |

## 11. Files

```
Lab9/
├── lab9_rag.py           # load, split, embed, store, reload, search, chain, evaluate, experiments
├── get_docs.py           # downloads the 3 public PDFs
├── eval_questions.json   # 10 questions, expected answers, key facts, source + page
├── docs/                 # the PDFs (downloaded, not committed) + README with links
├── outputs/              # evaluation.md, experiments.md (+ .json), offline test results
├── screenshots/          # your run screenshots
├── tests/                # 10 offline tests
├── requirements.txt  .env.example  .gitignore  pytest.ini
└── run_lab9.bat / run_lab9.sh
```

---
*AI tools were used for help, as the lab allows. I can explain every line of the code.*
