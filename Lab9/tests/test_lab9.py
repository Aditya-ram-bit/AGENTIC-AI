"""Offline tests for Lab 9 (no API key, no model download): python -m pytest -v
A tiny word-hashing embedding stands in for MiniLM, and a fake chat model stands in for Gemini,
so the real loaders, splitter, Chroma database and LangChain chain are all tested."""
import hashlib
import json
import math
import re

import pytest
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableLambda

import lab9_rag as rag


class WordHashEmbeddings(Embeddings):
    def _vec(self, text, dim=256):
        v = [0.0] * dim
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % dim] += 1
        n = math.sqrt(sum(x * x for x in v)) or 1
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


PASSAGES = {
    "exam_rules.txt": "Exam Rules. Students must reach the hall 15 minutes early. Mobile phones are not allowed. "
                      "Basic calculators are permitted. " * 20,
    "attendance_rules.txt": "Attendance Rules. 85% attendance is required to write the exam. Medical leave needs "
                            "a certificate within 3 days. " * 20,
    "lab_rules.txt": "Lab Rules. Labs must be submitted on GitHub. Late submissions lose 1 mark per day. " * 20,
}


@pytest.fixture
def docs_dir(tmp_path):
    d = tmp_path / "docs"
    d.mkdir()
    for name, text in PASSAGES.items():
        (d / name).write_text(text, encoding="utf-8")
    return d


@pytest.fixture
def emb():
    return WordHashEmbeddings()


def test_load_and_split_with_metadata(docs_dir):
    docs = rag.load_documents(docs_dir)
    chunks = rag.split_documents(docs)
    assert len(docs) == 3 and len(chunks) > 3
    assert all(len(c.page_content) <= 800 for c in chunks)
    assert {c.metadata["source"] for c in chunks} == set(PASSAGES)
    assert all(c.metadata["page"] >= 1 for c in chunks)


def test_pdf_loader_gives_human_page_numbers(tmp_path):
    from reportlab.pdfgen import canvas
    d = tmp_path / "pdfs"
    d.mkdir()
    c = canvas.Canvas(str(d / "handbook.pdf"))
    for i in range(3):
        c.drawString(72, 720, f"Page text number {i + 1} about hostel rules.")
        c.showPage()
    c.save()
    docs = rag.load_documents(d)
    assert [x.metadata["page"] for x in docs] == [1, 2, 3] and docs[0].metadata["source"] == "handbook.pdf"


def test_chunk_size_changes_the_number_of_chunks(docs_dir):
    docs = rag.load_documents(docs_dir)
    assert len(rag.split_documents(docs, 400, 50)) > len(rag.split_documents(docs, 800, 100)) > \
           len(rag.split_documents(docs, 1500, 187))


def test_store_persists_and_reloads_without_reembedding(docs_dir, tmp_path, emb):
    chunks = rag.split_documents(rag.load_documents(docs_dir))
    rag.build_store(chunks, tmp_path / "db", emb)

    class NoDocEmbedding(WordHashEmbeddings):
        def embed_documents(self, texts):
            raise AssertionError("reload must not embed documents again")

    store = rag.load_store(tmp_path / "db", NoDocEmbedding())
    assert store._collection.count() == len(chunks)
    top = store.similarity_search_with_score("Can I take my phone into the exam hall?", k=3)
    assert len(top) == 3 and top[0][0].metadata["source"] == "exam_rules.txt"
    assert {"source", "page", "chunk_id"} <= set(top[0][0].metadata)


def test_chain_puts_context_with_sources_into_the_prompt(docs_dir, tmp_path, emb):
    store = rag.build_store(rag.split_documents(rag.load_documents(docs_dir)), tmp_path / "db", emb)
    seen = {}

    def fake_llm(prompt_value):
        seen["prompt"] = prompt_value.to_string()
        return "Mobile phones are not allowed (exam_rules.txt, page 1)."

    chain = rag.make_chain(rag.make_retriever(store, k=2), RunnableLambda(fake_llm))
    answer = chain.invoke("Are phones allowed in the exam?")
    assert "exam_rules.txt" in answer
    p = seen["prompt"]
    assert "ONLY the context" in p and rag.NOT_FOUND in p and "[exam_rules.txt, page 1]" in p
    assert "Are phones allowed in the exam?" in p


def test_mmr_and_k_settings(docs_dir, tmp_path, emb):
    store = rag.build_store(rag.split_documents(rag.load_documents(docs_dir)), tmp_path / "db", emb)
    for k in (2, 4, 8):
        assert len(rag.make_retriever(store, k).invoke("late lab submission")) == k
    mmr = rag.make_retriever(store, 4, "mmr").invoke("late lab submission")
    assert len(mmr) == 4


def test_grading():
    q_in = {"in_docs": True, "must_contain": [["15", "fifteen"], ["ombudsperson"]],
            "source": "ugc_student_grievance_regulations_2023.pdf"}
    good = "Within 15 days, to the Ombudsperson (ugc_student_grievance_regulations_2023.pdf, page 4)."
    assert rag.grade(q_in, good) == (True, True)
    assert rag.grade(q_in, "Within 15 days to the Ombudsperson.") == (False, False)       # no citation
    assert rag.grade(q_in, "Within 30 days (ugc_student_grievance_regulations_2023.pdf)")[0] is False
    q_out = {"in_docs": False, "must_contain": [], "source": ""}
    assert rag.grade(q_out, "I could not find this in the documents.")[0] is True
    assert rag.grade(q_out, "The hostel fee is Rs 90,000.")[0] is False


def test_question_set_is_7_plus_3_and_answers_point_to_real_files():
    qs = json.loads(rag.QUESTIONS.read_text(encoding="utf-8"))
    assert len(qs) == 10 and sum(q["in_docs"] for q in qs) == 7
    import get_docs
    for q in qs:
        if q["in_docs"]:
            assert q["source"] in get_docs.SOURCES and q["page"] and q["must_contain"]


def test_experiments_runs_every_setting(docs_dir, tmp_path, emb, monkeypatch):
    monkeypatch.setattr(rag, "db_dir", lambda size=800: tmp_path / f"db_{size}")
    monkeypatch.setattr(rag, "OUTPUTS", tmp_path / "out")
    monkeypatch.setattr(rag, "DOCS", docs_dir)
    monkeypatch.setattr(rag, "load_documents", lambda folder=docs_dir: rag_load(docs_dir))
    llm = FakeListChatModel(responses=["I could not find this in the documents."] * 200)
    res = rag.experiments(llm, pause=0, embeddings=emb)
    assert [r["setting"] for r in res] == [s[0] for s in rag.SETTINGS]
    assert all(r["correct"] == 3 for r in res)          # only the 3 not-in-docs questions are right
    assert (tmp_path / "out" / "experiments.md").exists()


rag_load = rag.load_documents


def test_no_key_or_database_in_git():
    gi = (rag.HERE / ".gitignore").read_text()
    assert ".env" in gi and "chroma_db" in gi
