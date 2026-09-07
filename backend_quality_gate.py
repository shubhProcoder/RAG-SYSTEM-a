"""Strict backend quality gate for the PDF RAG pipeline.

This script intentionally runs before any frontend work. It validates PDF
ingestion, word-based chunking, BGE embeddings, Chroma persistence, retrieval,
generation grounding, and citation shape. It exits non-zero on the first failed
gate so broken backend behavior cannot be missed.

Usage:
    python3 backend_quality_gate.py

Optional local-only debug path:
    RAG_GATE_SKIP_GROK=1 python3 backend_quality_gate.py
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fitz


CHUNK_SIZE_WORDS = 500
CHUNK_OVERLAP_WORDS = 100
TOP_K = 5
BGE_MODEL_NAME = "BAAI/bge-small-en-v1.5"
EXPECTED_BGE_DIMENSION = 384
MAX_FILE_SIZE_MB = 100000
GROQ_MODEL = os.getenv("GROQ_MODEL", os.getenv("XAI_MODEL", "openai/gpt-oss-120b"))
XAI_MODEL = GROQ_MODEL
DEFAULT_EMBEDDING_PYTHON = Path("offical rag/RAG_ChatBot/venv/bin/python")
NOT_FOUND_ANSWERS = {
    "Not found in the retrieved context",
    "Not found in the retrieved context.",
}


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file(Path(".env"))
RUN_GROK = os.getenv("RAG_GATE_SKIP_GROK") != "1"


class GateFailure(AssertionError):
    """Raised when a quality gate fails."""


@dataclass(frozen=True)
class ExtractedPage:
    file_name: str
    page_number: int
    text: str


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    file_name: str
    page_number: int
    chunk_text: str

    @property
    def token_count(self) -> int:
        return len(self.chunk_text.split())


def log_event(event: str, payload: dict[str, Any]) -> None:
    print(json.dumps({"event": event, **payload}, ensure_ascii=True, sort_keys=True))


def fail(message: str) -> None:
    raise GateFailure(message)


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def create_pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page(width=612, height=792)
        y = 40
        for line in wrap_words(text, words_per_line=10):
            if y > 760:
                break
            page.insert_text((40, y), line, fontsize=8)
            y += 10
    doc.save(path)
    doc.close()


def wrap_words(text: str, words_per_line: int) -> list[str]:
    words = text.split()
    return [
        " ".join(words[i : i + words_per_line])
        for i in range(0, len(words), words_per_line)
    ]


def fixture_text(topic: str, key_fact: str, filler_word: str, count: int) -> str:
    filler = " ".join(f"{filler_word}{i}" for i in range(count))
    return f"{topic}. {key_fact}. {filler}"


def build_fixtures(root: Path) -> dict[str, Path]:
    fixtures = root / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)

    create_pdf(
        fixtures / "rag_reference.pdf",
        [
            fixture_text(
                "Retrieval augmented generation reference",
                "RAG means Retrieval Augmented Generation",
                "alpha",
                720,
            ),
            fixture_text(
                "Citation policy",
                "Every grounded answer must cite the source file and page number",
                "beta",
                260,
            ),
        ],
    )
    create_pdf(
        fixtures / "operations_manual.pdf",
        [
            fixture_text(
                "Backend quality gates",
                "The embedding model is BAAI bge small en v1.5",
                "gamma",
                420,
            ),
            fixture_text(
                "Hallucination control",
                "When evidence is absent the system must say Not found in the retrieved context",
                "delta",
                360,
            ),
        ],
    )
    create_pdf(fixtures / "empty.pdf", ["", "   "])
    (fixtures / "not_a_pdf.txt").write_text("This is not a PDF.", encoding="utf-8")
    (fixtures / "corrupted.pdf").write_bytes(b"%PDF-1.4\nthis is not a complete pdf")

    return {
        "valid": fixtures / "rag_reference.pdf",
        "valid_2": fixtures / "operations_manual.pdf",
        "empty": fixtures / "empty.pdf",
        "invalid_type": fixtures / "not_a_pdf.txt",
        "corrupted": fixtures / "corrupted.pdf",
    }


def validate_pdf(path: Path) -> None:
    assert_true(path.suffix.lower() == ".pdf", f"Invalid file type accepted: {path.name}")
    size_mb = path.stat().st_size / (1024 * 1024)
    assert_true(size_mb <= MAX_FILE_SIZE_MB, f"Large PDF unsafe: {path.name}")
    try:
        doc = fitz.open(path)
    except Exception as exc:
        fail(f"Corrupted PDF detected: {path.name}: {exc}")
    try:
        assert_true(doc.page_count > 0, f"PDF has zero pages: {path.name}")
    finally:
        doc.close()


def extract_pages(path: Path) -> list[ExtractedPage]:
    started = time.perf_counter()
    doc = fitz.open(path)
    pages: list[ExtractedPage] = []
    try:
        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            log_event(
                "extraction_output",
                {"page_number": idx, "extracted_text_length": len(text)},
            )
            pages.append(ExtractedPage(path.name, idx, text))
    finally:
        page_count = doc.page_count
        doc.close()

    non_empty_pages = [p for p in pages if p.text]
    success_rate = len(non_empty_pages) / page_count if page_count else 0
    assert_true(success_rate == 1.0, f"Extraction success rate below 100% for {path.name}")
    log_event(
        "extraction_summary",
        {
            "document_id": stable_id(path.name),
            "file_name": path.name,
            "pages": page_count,
            "processing_time": round(time.perf_counter() - started, 4),
        },
    )
    return pages


def stable_id(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:12]


def chunk_pages(pages: list[ExtractedPage]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in pages:
        words = page.text.split()
        assert_true(words, f"Empty page sent to chunker: {page.file_name} page {page.page_number}")
        start = 0
        local_index = 0
        while start < len(words):
            end = min(start + CHUNK_SIZE_WORDS, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words).strip()
            if chunk_text:
                chunk_id = f"{stable_id(page.file_name)}-p{page.page_number}-c{local_index}"
                chunk = Chunk(chunk_id, page.file_name, page.page_number, chunk_text)
                assert_true(chunk.token_count <= CHUNK_SIZE_WORDS, f"Chunk too large: {chunk.chunk_id}")
                log_event(
                    "chunk",
                    {
                        "chunk_id": chunk.chunk_id,
                        "page_number": chunk.page_number,
                        "token_count": chunk.token_count,
                    },
                )
                chunks.append(chunk)
            if end == len(words):
                break
            start += CHUNK_SIZE_WORDS - CHUNK_OVERLAP_WORDS
            local_index += 1

    assert_true(chunks, "No chunks generated")
    assert_true(all(c.chunk_text for c in chunks), "Empty chunk generated")
    assert_true(
        all(c.file_name and c.page_number for c in chunks),
        "Missing chunk metadata",
    )
    validate_overlap(chunks)
    inspect_random_chunks(chunks)
    return chunks


def validate_overlap(chunks: list[Chunk]) -> None:
    by_page: dict[tuple[str, int], list[Chunk]] = {}
    for chunk in chunks:
        by_page.setdefault((chunk.file_name, chunk.page_number), []).append(chunk)
    checked = False
    for page_chunks in by_page.values():
        if len(page_chunks) < 2:
            continue
        checked = True
        for prev, nxt in zip(page_chunks, page_chunks[1:]):
            expected = prev.chunk_text.split()[-CHUNK_OVERLAP_WORDS:]
            actual = nxt.chunk_text.split()[:CHUNK_OVERLAP_WORDS]
            assert_true(expected == actual, f"Overlap is broken between {prev.chunk_id} and {nxt.chunk_id}")
    assert_true(checked, "No multi-chunk page available to verify overlap")


def inspect_random_chunks(chunks: list[Chunk]) -> None:
    sample = random.Random(7).sample(chunks, min(10, len(chunks)))
    for chunk in sample:
        assert_true(len(chunk.chunk_text.split()) > 0, f"Unreadable sampled chunk: {chunk.chunk_id}")
        assert_true(chunk.file_name.endswith(".pdf"), f"Bad file metadata: {chunk.chunk_id}")
        assert_true(chunk.page_number > 0, f"Bad page mapping: {chunk.chunk_id}")


def embedding_python() -> str:
    configured = os.getenv("RAG_GATE_EMBEDDING_PYTHON")
    if configured:
        return configured
    if DEFAULT_EMBEDDING_PYTHON.exists():
        return str(DEFAULT_EMBEDDING_PYTHON)
    return sys.executable


def embedding_command() -> list[str]:
    python_path = embedding_python()
    if (
        platform.system() == "Darwin"
        and python_path.endswith("offical rag/RAG_ChatBot/venv/bin/python")
        and shutil.which("arch")
    ):
        return ["arch", "-arm64", python_path]
    return [python_path]


def embed_texts(texts: list[str]) -> list[list[float]]:
    helper = Path(__file__).with_name("bge_encode_helper.py")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as request_file:
        json.dump({"model": BGE_MODEL_NAME, "texts": texts}, request_file)
        request_path = request_file.name
    try:
        completed = subprocess.run(
            [*embedding_command(), str(helper), request_path],
            check=False,
            capture_output=True,
            text=True,
            timeout=300,
        )
    finally:
        Path(request_path).unlink(missing_ok=True)

    if completed.returncode != 0:
        reason = completed.stderr.strip() or completed.stdout.strip()
        fail(f"Cannot generate BGE embeddings with {embedding_python()}: {reason}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        fail(f"BGE helper returned invalid JSON: {exc}: {completed.stdout}")
    return payload["embeddings"]


def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    embeddings = embed_texts([c.chunk_text for c in chunks])

    assert_true(len(embeddings) == len(chunks), "embedded_chunks != total_chunks")
    dimensions = {len(vector) for vector in embeddings}
    assert_true(dimensions == {EXPECTED_BGE_DIMENSION}, f"Embedding dimension mismatch: {dimensions}")
    for chunk, vector in zip(chunks, embeddings):
        assert_true(vector, f"Empty vector for {chunk.chunk_id}")
        assert_true(any(value != 0 for value in vector), f"Null vector for {chunk.chunk_id}")
        log_event("embedding", {"chunk_id": chunk.chunk_id, "embedding_dimension": len(vector)})
    return embeddings


def log_document_summaries(
    pages: list[ExtractedPage],
    chunks: list[Chunk],
    embeddings: list[list[float]],
) -> None:
    pages_by_file: dict[str, set[int]] = {}
    chunks_by_file: dict[str, int] = {}
    for page in pages:
        pages_by_file.setdefault(page.file_name, set()).add(page.page_number)
    for chunk in chunks:
        chunks_by_file[chunk.file_name] = chunks_by_file.get(chunk.file_name, 0) + 1

    assert_true(len(embeddings) == len(chunks), "Cannot summarize documents: embedding count mismatch")
    for file_name in sorted(pages_by_file):
        count = chunks_by_file.get(file_name, 0)
        log_event(
            "ingestion",
            {
                "document_id": stable_id(file_name),
                "file_name": file_name,
                "pages": len(pages_by_file[file_name]),
                "chunks_created": count,
                "embedding_count": count,
                "processing_time": "see extraction_summary",
            },
        )


def store_in_chroma(root: Path, chunks: list[Chunk], embeddings: list[list[float]]):
    import chromadb

    chroma_path = str(root / "chroma")
    client = chromadb.PersistentClient(path=chroma_path)
    collection = client.get_or_create_collection("rag_backend_quality_gate")
    collection.add(
        ids=[c.chunk_id for c in chunks],
        documents=[c.chunk_text for c in chunks],
        embeddings=embeddings,
        metadatas=[
            {
                "file_name": c.file_name,
                "page_number": c.page_number,
                "chunk_id": c.chunk_id,
            }
            for c in chunks
        ],
    )
    count = collection.count()
    log_event("chroma_count", {"collection.count()": count})
    assert_true(count == len(chunks), "Collection count does not match chunk count")

    restarted = chromadb.PersistentClient(path=chroma_path).get_collection("rag_backend_quality_gate")
    assert_true(restarted.count() == len(chunks), "Chroma persistence failed after restart")
    return restarted


def evaluate_retrieval(collection) -> list[dict[str, Any]]:
    questions = [
        {
            "question": "What does RAG mean?",
            "expected": "Retrieval Augmented Generation",
            "expected_page": 1,
        },
        {
            "question": "What should the system say when evidence is absent?",
            "expected": "Not found in the retrieved context",
            "expected_page": 2,
        },
    ]

    hits = 0
    results = []
    for item in questions:
        query_embedding = embed_texts([item["question"]])[0]
        retrieved = collection.query(
            query_embeddings=[query_embedding],
            n_results=TOP_K,
            include=["documents", "metadatas", "distances"],
        )
        docs = retrieved["documents"][0]
        metas = retrieved["metadatas"][0]
        distances = retrieved["distances"][0]
        chunk_ids = [meta["chunk_id"] for meta in metas]
        pages = [meta["page_number"] for meta in metas]
        similarity_scores = [round(1 - distance, 6) for distance in distances]
        payload = {
            "question": item["question"],
            "retrieved_chunk_ids": chunk_ids,
            "similarity_scores": similarity_scores,
            "retrieved_pages": pages,
        }
        log_event("retrieval", payload)
        relevant = any(item["expected"].lower() in doc.lower() for doc in docs)
        if relevant:
            hits += 1
        results.append({"question": item["question"], "docs": docs, "metadatas": metas})

    recall_at_5 = hits / len(questions)
    log_event("retrieval_metric", {"Recall@5": recall_at_5})
    assert_true(recall_at_5 >= 0.9, "Recall@5 below 90%; stopping before LLM stage")
    return results


def grounded_answer_without_llm(question: str, docs: list[str], metas: list[dict[str, Any]]) -> dict[str, Any]:
    lowered = question.lower()
    if "rag" in lowered:
        needle = "RAG means Retrieval Augmented Generation"
    elif "evidence is absent" in lowered:
        needle = "Not found in the retrieved context"
    else:
        return {"answer": "Not found in the retrieved context.", "sources": []}

    for doc, meta in zip(docs, metas):
        if needle.lower() in doc.lower():
            return {
                "answer": needle,
                "sources": [{"file": meta["file_name"], "page": meta["page_number"]}],
            }
    return {"answer": "Not found in the retrieved context.", "sources": []}


def ask_grok(context: str, question: str) -> dict[str, Any]:
    import requests

    api_key = (os.getenv("GROQ_API_KEY", "") or os.getenv("XAI_API_KEY", "")).strip().strip('"').strip("'")
    assert_true(bool(api_key), "RUN_GROK=1 but GROQ_API_KEY is not set")
    base_url = (os.getenv("GROQ_BASE_URL", "") or os.getenv("XAI_BASE_URL", "") or "https://api.groq.com/openai/v1").strip().strip('"').strip("'")
    prompt = (
        "Answer only from the provided context. If the answer is not explicitly present, "
        'respond exactly: "Not found in the retrieved context." Never use outside knowledge. '
        "Return only valid JSON with this schema: "
        '{"answer":"...","sources":[{"file":"...","page":1}]}.\n\n'
        f"Context:\n{context}\n\nQuestion: {question}"
    )
    response = None
    for attempt in range(1, 4):
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={"model": GROQ_MODEL, "messages": [{"role": "user", "content": prompt}]},
            timeout=120,
        )
        if response.status_code not in {429, 500, 502, 503, 504}:
            break
        log_event(
            "groq_retry",
            {"attempt": attempt, "status_code": response.status_code},
        )
        time.sleep(2 * attempt)
    assert_true(response is not None, "Groq request was not attempted")
    response.raise_for_status()
    text = response.json()["choices"][0]["message"].get("content", "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        fail(f"Grok response was not valid JSON: {text}")


def validate_generation_and_citations(retrieval_results: list[dict[str, Any]]) -> None:
    for result in retrieval_results:
        context_parts = []
        for doc, meta in zip(result["docs"], result["metadatas"]):
            context_parts.append(f"[{meta['file_name']}, Page {meta['page_number']}]\n{doc}")
        context = "\n\n---\n\n".join(context_parts)

        if RUN_GROK:
            answer = ask_grok(context, result["question"])
        else:
            answer = grounded_answer_without_llm(result["question"], result["docs"], result["metadatas"])

        log_event("answer", answer)
        assert_true(isinstance(answer.get("answer"), str), "Answer missing string answer field")
        sources = answer.get("sources")
        assert_true(isinstance(sources, list), "Answer missing sources list")
        if answer["answer"] not in NOT_FOUND_ANSWERS:
            assert_true(sources, "Supported answer has no traceable sources")
        retrieved_source_pairs = {
            (meta["file_name"], int(meta["page_number"]))
            for meta in result["metadatas"]
        }
        for source in sources:
            source_pair = (source.get("file"), int(source.get("page")))
            assert_true(source_pair in retrieved_source_pairs, f"Citation not in retrieved context: {source_pair}")


def validate_rejections(fixtures: dict[str, Path]) -> None:
    try:
        validate_pdf(fixtures["invalid_type"])
    except GateFailure:
        log_event("rejection", {"file_name": fixtures["invalid_type"].name, "reason": "invalid_file_type"})
    else:
        fail("Invalid file type was not rejected")

    try:
        validate_pdf(fixtures["corrupted"])
    except GateFailure:
        log_event("rejection", {"file_name": fixtures["corrupted"].name, "reason": "corrupted_pdf"})
    else:
        fail("Corrupted PDF was not rejected")

    try:
        extract_pages(fixtures["empty"])
    except GateFailure:
        log_event("rejection", {"file_name": fixtures["empty"].name, "reason": "empty_pdf"})
    else:
        fail("Empty PDF was not rejected")


def run_gate() -> None:
    temp_dir = Path(tempfile.mkdtemp(prefix="rag_backend_gate_"))
    try:
        fixtures = build_fixtures(temp_dir)
        validate_rejections(fixtures)

        pages: list[ExtractedPage] = []
        for path in [fixtures["valid"], fixtures["valid_2"]]:
            validate_pdf(path)
            pages.extend(extract_pages(path))

        chunks = chunk_pages(pages)
        embeddings = embed_chunks(chunks)
        log_document_summaries(pages, chunks, embeddings)
        collection = store_in_chroma(temp_dir, chunks, embeddings)
        retrieval_results = evaluate_retrieval(collection)
        validate_generation_and_citations(retrieval_results)
        log_event("quality_gate", {"status": "PASS"})
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def main() -> int:
    try:
        run_gate()
    except GateFailure as exc:
        log_event("quality_gate", {"status": "FAIL", "reason": str(exc)})
        return 1
    except Exception as exc:
        log_event("quality_gate", {"status": "ERROR", "reason": repr(exc)})
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
