"""
Lab 9: Building a RAG System with LangChain and Vector Databases
CampusBot Document Assistant (BDA403-6N Agentic AI, 6BDA)
Student: Aditya Ram (24215202)

Pipeline
    docs/*.pdf -> PyPDFLoader -> RecursiveCharacterTextSplitter (800 / 100)
    -> all-MiniLM-L6-v2 embeddings (local, free) -> Chroma (./chroma_db, with file + page metadata)
    -> retriever (k = 4) -> prompt (answer only from context, cite file + page) -> Gemini Flash -> answer

Commands
    python get_docs.py                 download the 3 public documents into docs/
    python lab9_rag.py build           Task 1 + 2: load, split, embed, store, reload, similarity search
    python lab9_rag.py ask "question"  one question
    python lab9_rag.py chat            ask many questions
    python lab9_rag.py evaluate        Task 4: 10 test questions + 2 questions without RAG
    python lab9_rag.py experiments     Task 5: chunk size, k and MMR experiments
"""

import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE / "docs"
OUTPUTS = HERE / "outputs"
QUESTIONS = HERE / "eval_questions.json"
NOT_FOUND = "I could not find this in the documents"

CHUNK_SIZE, CHUNK_OVERLAP, TOP_K = 800, 100, 4
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def db_dir(chunk_size=CHUNK_SIZE):
    return HERE / ("chroma_db" if chunk_size == CHUNK_SIZE else f"chroma_db_{chunk_size}")


# ------------------------------------------------------------------ setup
def load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv(HERE / ".env")
    except ImportError:
        pass


def get_llm():
    load_env()
    key = os.getenv("GEMINI_API_KEY")
    if not key or "paste" in key:
        sys.exit("GEMINI_API_KEY is missing. Put it in Lab9/.env (see .env.example). Free key: aistudio.google.com")
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash"), temperature=0,
                                  google_api_key=key, max_retries=6)


_EMB = None


def get_embeddings():
    """Free local embeddings (no key). Downloaded once (about 90 MB), then cached."""
    global _EMB
    if _EMB is None:
        from langchain_huggingface import HuggingFaceEmbeddings
        _EMB = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
    return _EMB


# ------------------------------------------------------------------ Task 1: load and split
def load_documents(folder=DOCS):
    from langchain_community.document_loaders import PyPDFLoader, TextLoader
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".pdf", ".txt"))
    if not files:
        sys.exit(f"No documents in {folder}. Run: python get_docs.py")
    docs = []
    for f in files:
        loader = PyPDFLoader(str(f)) if f.suffix.lower() == ".pdf" else TextLoader(str(f), encoding="utf-8")
        pages = loader.load()
        for i, d in enumerate(pages):
            # clean metadata: file name + human page number (PyPDFLoader counts from 0)
            d.metadata = {"source": f.name, "page": int(d.metadata.get("page", i)) + 1}
            d.page_content = re.sub(r"[ \t]+", " ", d.page_content)
        docs.extend(pages)
        print(f"  loaded {f.name}: {len(pages)} pages")
    return docs


def split_documents(docs, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap,
                                              separators=["\n\n", "\n", ". ", " ", ""])
    chunks = splitter.split_documents(docs)
    for i, c in enumerate(chunks):
        c.metadata["chunk_id"] = i
    return chunks


# ------------------------------------------------------------------ Task 2: embed and store
def build_store(chunks, persist_dir, embeddings=None):
    from langchain_chroma import Chroma
    if Path(persist_dir).exists():
        shutil.rmtree(persist_dir)
    return Chroma.from_documents(chunks, embedding=embeddings or get_embeddings(),
                                 persist_directory=str(persist_dir), collection_name="campus_docs")


def load_store(persist_dir, embeddings=None):
    """Reload the saved database: no re-embedding of the documents."""
    from langchain_chroma import Chroma
    if not Path(persist_dir).exists():
        return None
    return Chroma(persist_directory=str(persist_dir), embedding_function=embeddings or get_embeddings(),
                  collection_name="campus_docs")


def get_store(chunk_size=CHUNK_SIZE, embeddings=None, docs=None):
    """Reuse the saved database for this chunk size, or build it once."""
    store = load_store(db_dir(chunk_size), embeddings)
    if store is not None and store._collection.count() > 0:
        return store
    docs = docs or load_documents()
    chunks = split_documents(docs, chunk_size, max(50, chunk_size // 8))
    print(f"  building {db_dir(chunk_size).name}: {len(chunks)} chunks")
    return build_store(chunks, db_dir(chunk_size), embeddings)


# ------------------------------------------------------------------ Task 3: the RAG chain
RAG_PROMPT = """You are CampusBot, the document assistant of the School of Sciences, CHRIST University.
Answer the student's question using ONLY the context below, which comes from official documents.

Rules:
- Use only facts that are written in the context. Do not use your own knowledge.
- After the answer, cite every source you used as (file name, page N).
- If the context does not contain the answer, reply exactly: "{not_found}." and nothing else.
- Keep the answer short: 1-3 sentences.

Context:
{{context}}

Question: {{question}}

Answer:""".format(not_found=NOT_FOUND)


def format_docs(docs):
    return "\n\n".join(f"[{d.metadata.get('source')}, page {d.metadata.get('page')}]\n{d.page_content}"
                       for d in docs)


def make_retriever(store, k=TOP_K, search_type="similarity"):
    kwargs = {"k": k}
    if search_type == "mmr":
        kwargs["fetch_k"] = max(20, 4 * k)
    return store.as_retriever(search_type=search_type, search_kwargs=kwargs)


def make_chain(retriever, llm):
    """retriever -> prompt -> LLM -> output parser"""
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.runnables import RunnablePassthrough
    prompt = ChatPromptTemplate.from_template(RAG_PROMPT)
    return ({"context": retriever | format_docs, "question": RunnablePassthrough()}
            | prompt | llm | StrOutputParser())


def text_of(answer):
    """Gemini may return a list of parts; turn any answer into plain text."""
    if isinstance(answer, list):
        return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in answer)
    return str(answer)


# ------------------------------------------------------------------ Task 4: evaluation
def grade(q, answer):
    """Automatic check (you can still change Y/N by hand in the README table).
    In-docs question: every keyword group must appear AND the right file must be cited.
    Not-in-docs question: the answer must say it could not find it."""
    a = answer.lower()
    said_not_found = "could not find" in a
    if not q["in_docs"]:
        return said_not_found, said_not_found
    has_facts = all(any(alt.lower() in a for alt in group) for group in q["must_contain"])
    cited = q["source"].lower().replace(".pdf", "") in a.replace(".pdf", "")
    return has_facts and cited and not said_not_found, cited


def run_questions(chain, questions, pause, label=""):
    rows = []
    for i, q in enumerate(questions, 1):
        try:
            ans = text_of(chain.invoke(q["question"]))
        except Exception as e:
            ans = f"ERROR: {e}"
        correct, cited = grade(q, ans)
        rows.append({"id": q["id"], "question": q["question"], "expected": q["expected"], "answer": ans.strip(),
                     "source_cited": cited, "correct": correct, "in_docs": q["in_docs"]})
        print(f"  {label}Q{q['id']:>2} {'Y' if correct else 'N'}  {ans.strip()[:110]}")
        if i < len(questions):
            time.sleep(pause)
    return rows


def accuracy(rows):
    return sum(r["correct"] for r in rows) / len(rows)


def one_line(s, n=170):
    s = " ".join(str(s).split()).replace("|", "/")
    return s if len(s) <= n else s[: n - 3] + "..."


def evaluation_table(rows):
    out = ["| # | Question | Expected answer | RAG answer | Source cited | Correct? |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['id']} | {one_line(r['question'], 90)} | {one_line(r['expected'], 80)} | "
                   f"{one_line(r['answer'])} | {'Y' if r['source_cited'] else 'N'} | {'Y' if r['correct'] else 'N'} |")
    return "\n".join(out)


def evaluate(llm, pause):
    from langchain_core.messages import HumanMessage
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    store = get_store()
    chain = make_chain(make_retriever(store), llm)
    print(f"\nTask 4: {len(questions)} questions, chunk {CHUNK_SIZE}, k={TOP_K}, similarity search")
    rows = run_questions(chain, questions, pause)
    acc = accuracy(rows)
    print(f"\n  Accuracy: {sum(r['correct'] for r in rows)}/{len(rows)} = {acc:.0%}")

    print("\n  Same 2 questions WITHOUT RAG (plain LLM):")
    no_rag = []
    for q in questions[:1] + questions[3:4]:
        time.sleep(pause)
        try:
            ans = text_of(llm.invoke([HumanMessage(q["question"])]).content)
        except Exception as e:
            ans = f"ERROR: {e}"
        rag = next(r for r in rows if r["id"] == q["id"])
        no_rag.append({"question": q["question"], "expected": q["expected"], "rag": rag["answer"], "no_rag": ans})
        print(f"  Q{q['id']}: {ans.strip()[:150]}")

    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "evaluation.json").write_text(json.dumps({"rows": rows, "no_rag": no_rag}, indent=2), encoding="utf-8")
    md = [f"# Task 4: RAG evaluation ({datetime.now():%d %b %Y %H:%M}, model {os.getenv('GEMINI_MODEL', 'gemini-3.6-flash')})",
          "", f"Settings: chunk_size {CHUNK_SIZE}, overlap {CHUNK_OVERLAP}, k = {TOP_K}, similarity search", "",
          evaluation_table(rows), "", f"**Accuracy: {sum(r['correct'] for r in rows)}/10 = {acc:.0%}**", "",
          "## With RAG vs without RAG", "", "| Question | Expected | With RAG | Without RAG |", "|---|---|---|---|"]
    md += [f"| {one_line(n['question'], 80)} | {one_line(n['expected'], 70)} | {one_line(n['rag'], 150)} | "
           f"{one_line(n['no_rag'], 220)} |" for n in no_rag]
    (OUTPUTS / "evaluation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\nSaved outputs/evaluation.md")
    return rows


# ------------------------------------------------------------------ Task 5: experiments
SETTINGS = [  # (name, chunk_size, k, search_type)
    ("baseline: chunk 800, k=4, similarity", 800, 4, "similarity"),
    ("chunk 400, k=4", 400, 4, "similarity"),
    ("chunk 1500, k=4", 1500, 4, "similarity"),
    ("chunk 800, k=2", 800, 2, "similarity"),
    ("chunk 800, k=8", 800, 8, "similarity"),
    ("chunk 800, k=4, MMR", 800, 4, "mmr"),
]


def experiments(llm, pause, embeddings=None, settings=SETTINGS):
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    docs = None
    results = []
    for name, size, k, st in settings:
        if load_store(db_dir(size), embeddings) is None and docs is None:
            docs = load_documents()
        store = get_store(size, embeddings, docs)
        n_chunks = store._collection.count()
        print(f"\nSetting: {name} ({n_chunks} chunks)")
        rows = run_questions(make_chain(make_retriever(store, k, st), llm), questions, pause, label="   ")
        results.append({"setting": name, "chunk_size": size, "k": k, "search": st, "chunks": n_chunks,
                        "correct": sum(r["correct"] for r in rows), "accuracy": accuracy(rows),
                        "wrong": [r["id"] for r in rows if not r["correct"]], "rows": rows})
        print(f"   accuracy {results[-1]['correct']}/10")
        time.sleep(pause)
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "experiments.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    md = ["# Task 5: retrieval experiments", "", "| Setting | Chunks | Correct (of 10) | Accuracy | Wrong questions |",
          "|---|---|---|---|---|"]
    md += [f"| {r['setting']} | {r['chunks']} | {r['correct']} | {r['accuracy']:.0%} | "
           f"{', '.join('Q%d' % i for i in r['wrong']) or '-'} |" for r in results]
    (OUTPUTS / "experiments.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\nSaved outputs/experiments.md")
    return results


# ------------------------------------------------------------------ commands
def cmd_build():
    print("Task 1: loading and splitting")
    docs = load_documents()
    pages = len(docs)
    chunks = split_documents(docs)
    print(f"\n  {len(docs)} pages from {len({d.metadata['source'] for d in docs})} files -> {len(chunks)} chunks "
          f"(chunk_size={CHUNK_SIZE}, chunk_overlap={CHUNK_OVERLAP})")
    sample = chunks[min(25, len(chunks) - 1)]
    print(f"\n  Sample chunk #{sample.metadata['chunk_id']} ({sample.metadata['source']}, page {sample.metadata['page']}, "
          f"{len(sample.page_content)} characters):\n  " + "-" * 60)
    print("  " + sample.page_content.replace("\n", "\n  "))
    print("  " + "-" * 60)

    print("\nTask 2: embedding with", EMBED_MODEL, "and storing in Chroma")
    t = time.time()
    build_store(chunks, db_dir())
    print(f"  stored {len(chunks)} chunks in {db_dir().name}/ in {time.time() - t:.1f} s")
    t = time.time()
    store = load_store(db_dir())
    print(f"  reloaded {db_dir().name}/ in {time.time() - t:.1f} s without re-embedding: "
          f"{store._collection.count()} chunks")
    query = "What punishments can be given to a student found guilty of ragging?"
    print(f"\n  Similarity search: \"{query}\" (score = distance, lower is closer)")
    for doc, score in store.similarity_search_with_score(query, k=3):
        print(f"\n  score {score:.4f} | {doc.metadata['source']} page {doc.metadata['page']}")
        print("  " + doc.page_content[:400].replace("\n", " ") + " ...")
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "build_summary.json").write_text(json.dumps(
        {"pages": pages, "chunks": len(chunks), "chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP,
         "embedding_model": EMBED_MODEL}, indent=2), encoding="utf-8")


def cmd_ask(questions, llm):
    chain = make_chain(make_retriever(get_store()), llm)
    for q in questions:
        print(f"\nQ: {q}\nA: {text_of(chain.invoke(q))}")


def cmd_chat(llm):
    chain = make_chain(make_retriever(get_store()), llm)
    print("CampusBot document assistant. Ask about ragging rules, student grievances or NEP 2020. 'exit' to stop.")
    while True:
        try:
            q = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in ("exit", "quit"):
            break
        if q:
            print("CampusBot:", text_of(chain.invoke(q)))


def main():
    ap = argparse.ArgumentParser(description="Lab 9 RAG")
    ap.add_argument("command", choices=["build", "ask", "chat", "evaluate", "experiments"])
    ap.add_argument("question", nargs="*")
    a = ap.parse_args()
    load_env()
    pause = float(os.getenv("PAUSE_SECONDS", "5"))
    if a.command == "build":
        return cmd_build()
    llm = get_llm()
    if a.command == "ask":
        return cmd_ask([" ".join(a.question) or "Who runs the Anti-Ragging Helpline?"], llm)
    if a.command == "chat":
        return cmd_chat(llm)
    if a.command == "evaluate":
        return evaluate(llm, pause)
    if a.command == "experiments":
        return experiments(llm, pause)


if __name__ == "__main__":
    main()
