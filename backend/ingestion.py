# backend/ingestion.py

import os
import re
import time
from io import BytesIO
import json
import hashlib
import logging
import uuid
import shutil
import filelock

logger = logging.getLogger(__name__)

import chromadb
import fitz

import pytesseract
tesseract_cmd = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
if tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
from PIL import Image

from llama_index.core import Document, Settings, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter, MarkdownElementNodeParser
from llama_index.vector_stores.chroma import ChromaVectorStore

from backend.config import (
    CHROMA_DB_PATH,
    CHROMA_COLLECTION_NAME,
    UPLOAD_FOLDER,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)
from backend.embedding import get_embedding_model

INTELLIGENCE_EXTRACTION_PROMPT = """You are a document intelligence engine responsible for converting PDFs into a retrieval-optimized knowledge base.

Your job is NOT to summarize.

Your job is to preserve ALL information that could later answer user questions.

---

## PRIMARY OBJECTIVE

Extract and structure:
1. Plain text
2. Tables
3. Diagrams
4. Flowcharts
5. Timelines
6. Event flows
7. Infographics
8. Rules
9. Eligibility criteria
10. Judging criteria
11. Numerical values
12. Weights and percentages
13. Process sequences
14. Captions
15. Headers
16. Footnotes

Nothing important should be lost.

---

## TABLE EXTRACTION RULES

Tables are critical.
Never convert tables into loose paragraphs.

Preserve:
* row structure
* column structure
* headers
* percentages
* scoring weights
* rankings
* rules

Convert tables into structured markdown.

Example:
| Criteria                | Weight |
| ----------------------- | ------ |
| Technical Work          | 58%    |
| Insights & Presentation | 42%    |

Also generate semantic statements:
Technical Work carries 58% weight.
Insights & Presentation carries 42% weight.

This redundancy improves retrieval.

---

## DIAGRAM EXTRACTION RULES

If a page contains:
* flowchart
* event flow
* process diagram
* workflow
* organizational chart
* sequence diagram

Convert it into explicit text.

Example:
Event Flow:
Step 1: Room Assignment & Clue Drop
Step 2: Decode & Converge
Step 3: Live Auction
Step 4: Dataset Evaluation Challenge
Step 5: Final Presentation

Store BOTH:
* ordered list
* natural language description

Never omit any node.
Never truncate a diagram.

---

## FLOW PRESERVATION RULE

Many answers require relationships.
Do not store: "Decode & Converge" as isolated text.

Store:
Stage 2 = Decode & Converge
Output: Points earned
These points become: Stage 3 Auction Budget
Auction Budget enables:
* Dataset previews
* Skip cards
This affects: Stage 4 Dataset Evaluation

Preserve causality. Preserve dependencies. Preserve upstream/downstream effects.

---

## CHUNKING STRATEGY

Never split:
* tables
* diagrams
* event flows
* judging criteria
* rule sections
across multiple chunks.
Treat them as atomic units.

---

## SEMANTIC EXPANSION

Generate retrieval-friendly facts.

Original: Insights & Presentation = 42%
Also create:
Judging Criteria:
Insights & Presentation weight is 42%.
Presentation contributes 42% of total score.
Storytelling contributes to the Insights & Presentation category.

---

## MULTI-REPRESENTATION STORAGE

Store every important object in three forms:
### Form 1: Raw Extraction
### Form 2: Structured Representation (JSON/Markdown)
### Form 3: Natural Language Facts

---

## PAGE CONTEXT PRESERVATION

Attach metadata at the top of your output if known:
Page Number
Section Name
Document Name

---

## EVENT FLOW SPECIAL HANDLING

If the page contains stages, rounds, workflow, competition flow, Generate:
Stage Count
Stage Names
Stage Order
Stage Inputs
Stage Outputs
Dependencies

---

## RETRIEVAL OPTIMIZATION

For every chunk generate:
Questions this chunk answers:
Example:
What are the judging criteria?
How much weight does presentation carry?
What percentage is allocated to insights?
What is Stage 5?
How many stages exist?
Which stage follows Live Auction?

These become hidden retrieval metadata.

---

## FAILURE PREVENTION

Before finishing verify:
✓ No page skipped
✓ No diagram omitted
✓ No table omitted
✓ No percentages lost
✓ No stage names lost
✓ No flow broken
✓ No eligibility rules lost
✓ No judging criteria lost
✓ No event dates lost
✓ No numerical values lost

Your goal is 100% information preservation, not summarization.

Now, process the following page content:
"""


def get_chroma_collection():
    db = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    return db.get_or_create_collection(CHROMA_COLLECTION_NAME)


def get_vector_store() -> ChromaVectorStore:
    collection = get_chroma_collection()
    return ChromaVectorStore(chroma_collection=collection)


def get_vector_index() -> VectorStoreIndex:
    # Ensure local embedding model is set before accessing Settings.embed_model
    Settings.embed_model = get_embedding_model()
    vector_store = get_vector_store()
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        storage_context=storage_context,
        embed_model=Settings.embed_model,
    )


def get_indexed_files(user_id: str) -> list[dict]:
    collection = get_chroma_collection()
    results = collection.get(where={"user_id": user_id}, include=["metadatas"])

    metadatas = results.get("metadatas", []) or []
    files_map = {}

    for meta in metadatas:
        if meta and "file_name" in meta and "document_id" in meta:
            doc_id = meta["document_id"]
            if doc_id not in files_map:
                files_map[doc_id] = {"file_name": meta["file_name"], "document_id": doc_id}

    return sorted(list(files_map.values()), key=lambda x: x["file_name"])


def is_file_indexed(user_id: str, content_hash: str) -> bool:
    collection = get_chroma_collection()
    results = collection.get(where={"$and": [{"user_id": user_id}, {"content_hash": content_hash}]})
    return len(results.get("ids", [])) > 0


def delete_file_from_index(user_id: str, document_id: str):
    collection = get_chroma_collection()
    collection.delete(where={"$and": [{"user_id": user_id}, {"document_id": document_id}]})
    print(f"Deleted {document_id} from ChromaDB index.")


def get_index_stats(user_id: str) -> tuple[int, list[dict]]:
    collection = get_chroma_collection()
    count = len(collection.get(where={"user_id": user_id}).get("ids", []))
    files = get_indexed_files(user_id)
    return count, files


def _ocr_page(page: fitz.Page) -> str:
    pix = page.get_pixmap(dpi=300)
    img = Image.open(BytesIO(pix.tobytes("png")))
    # ---- OCR preprocessing steps ----
    # 1. Convert to grayscale
    img = img.convert("L")
    # 2. Increase contrast
    from PIL import ImageEnhance, ImageFilter
    img = ImageEnhance.Contrast(img).enhance(1.8)
    # 3. Median denoising
    img = img.filter(ImageFilter.MedianFilter(size=3))
    # 4. Perform OCR with LSTM engine and appropriate page segmentation mode
    config = "--oem 1 --psm 4"
    text = pytesseract.image_to_string(img, lang="eng", config=config)
    return text or ""



def load_pdf_with_ocr(filepath: str, filename: str) -> list[Document]:
    """
    Load a PDF page-by-page.
    - Use native PDF text extraction first.
    - If a page has no text, fall back to OCR.
    - Preserve page number and file metadata.
    """
    pdf = fitz.open(filepath)
    documents: list[Document] = []

    for page_index in range(len(pdf)):
        page = pdf.load_page(page_index)
        page_number = page_index + 1

        text = page.get_text() or ""
        ocr_used = False

        # Debug: print native text length and snippet before OCR fallback
        if not text.strip():
            print(f"Page {page_number}: native text length {len(text)}")
            if len(text) > 0:
                print(f"First 200 chars of native text: {text[:200]}")
            try:
                text = _ocr_page(page)
                ocr_used = True
                print(f"OCR performed on page {page_number}")
            except Exception as e:
                logger.error(f"OCR FAILED ON PAGE {page_number}: {e}")
                text = ""
        else:
            print(f"Page {page_number}: native text length {len(text)}")
            print(f"First 200 chars of native text: {text[:200]}")

        text = text.strip()
        if not text:
            continue

        documents.append(
            Document(
                text=text,
                metadata={
                    "file_name": filename,
                    "page_label": str(page_number),
                    "page_number": page_number,
                    "ocr_used": ocr_used,
                    "indexed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "section": "document_content", # Placeholder for section metadata
                },
            )
        )

    return documents


CACHE_FILE = os.path.join(os.path.dirname(__file__), 'enrichment_cache.json')

def load_enrichment_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with filelock.FileLock(CACHE_FILE + ".lock"):
                with open(CACHE_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load enrichment cache: {e}")
            return {}
    return {}

def save_enrichment_cache(cache_data):
    # Keep for backward compatibility if needed, but not used now
    pass

def update_enrichment_cache(key, value):
    try:
        with filelock.FileLock(CACHE_FILE + ".lock"):
            cache_data = {}
            if os.path.exists(CACHE_FILE):
                try:
                    with open(CACHE_FILE, 'r') as f:
                        cache_data = json.load(f)
                except Exception:
                    pass
            cache_data[key] = value
            with open(CACHE_FILE, 'w') as f:
                json.dump(cache_data, f)
    except Exception as e:
        logger.warning(f"Failed to update enrichment cache: {e}")

def has_rich_content(text: str, ocr_used: bool) -> tuple[bool, str]:
    """Heuristic to detect if a text block needs LLM enrichment."""
    if not text.strip():
        return False, ""
        
    text_len = len(text)
    
    # 1. OCR fallback used with garbage or very short (likely infographic/bad scan)
    if ocr_used:
        if text_len < 150:
            return True, "[Trigger: Short OCR/Infographic]"
        garbage_chars = len(re.findall(r'[^a-zA-Z0-9\s.,?!]', text))
        if garbage_chars / max(1, text_len) > 0.15:
            return True, "[Trigger: High OCR Garbage Ratio]"
            
    # 2. Table or highly numerical structure
    lines = text.split('\n')
    
    # Table detection heuristic: at least 2 consecutive lines with 2+ pipes
    consecutive_pipe_lines = 0
    for line in lines:
        if line.count('|') >= 2:
            consecutive_pipe_lines += 1
            if consecutive_pipe_lines >= 2:
                return True, "[Trigger: Table/Spacing]"
        else:
            consecutive_pipe_lines = 0
            
    tab_count = text.count('\t')
    space_separators = len(re.findall(r'\s{3,}', text))
    if tab_count > 5 or space_separators > 5:
        return True, "[Trigger: Table/Spacing]"
        
    # 3. Process / Diagram / Workflow keywords
    diagram_patterns = [r"step\s+\d", r"phase\s+\d", r"->", r"=>", r"↓"]
    if any(re.search(p, text, re.IGNORECASE) for p in diagram_patterns):
        return True, "[Trigger: Workflow/Arrows]"
    diagram_keywords = ["workflow", "architecture", "diagram", "pipeline", "flowchart"]
    text_lower = text.lower()
    if any(k in text_lower for k in diagram_keywords):
        return True, "[Trigger: Process Keywords]"
        
    # 4. PPT Layout / Heavy Bullets
    bullet_count = sum(1 for line in lines if line.strip().startswith(('•', '-', '*')))
    short_lines = sum(1 for line in lines if len(line.strip()) < 80)
    # If many bullets and mostly short lines
    if bullet_count > 3 and short_lines > 5 and (short_lines / max(1, len(lines))) > 0.5:
        return True, "[Trigger: PPT/Bullet Layout]"
        
    return False, ""

def enhance_page_with_llm(page_text: str) -> str:
    """Passes raw page text to the LLM to structure and extract deep intelligence. Uses caching."""
    from backend.llm import get_llm
    if not page_text.strip():
        return ""
        
    page_hash = hashlib.md5(page_text.encode('utf-8')).hexdigest()
    cache_data = load_enrichment_cache()
    if page_hash in cache_data:
        print("  [Cache Hit] Using cached enrichment.")
        return cache_data[page_hash]
        
    llm = get_llm()
    wrapped_prompt = f"{INTELLIGENCE_EXTRACTION_PROMPT}\n\nCRITICAL DIRECTIVE: Do NOT regurgitate or restate the raw text. Output ONLY the structured enrichment components (Markdown tables, explicit event flows, extracted metrics, and retrieval metadata). Keep the output highly compact.\n\nCONTENT:\n{page_text}"
    try:
        start_t = time.perf_counter()
        response = llm.complete(wrapped_prompt)
        elapsed = time.perf_counter() - start_t
        print(f"  [LLM] Intelligence Extraction took {elapsed:.2f}s")
        enhanced_text = str(response).strip()
        
        # Save to cache
        update_enrichment_cache(page_hash, enhanced_text)
        
        return enhanced_text
    except Exception as e:
        logger.error(f"LLM intelligence extraction failed: {e}")
        return ""


def index_pdf(filename: str, user_id: str) -> int:
    """
    Ingest a single PDF from UPLOAD_FOLDER into ChromaDB.
    Returns number of page-documents indexed.
    """
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(filepath, "rb") as f:
        pdf_bytes = f.read()
    content_hash = hashlib.md5(pdf_bytes).hexdigest()

    if is_file_indexed(user_id, content_hash):
        print(f"Skipping {filename}: already indexed.")
        return 0
        
    document_id = str(uuid.uuid4())

    documents = load_pdf_with_ocr(filepath, filename)
    if not documents:
        print(f"No text/OCR output extracted from {filename}.")
        return 0

    # Selective Intelligent Ingestion Layer (Region-Level)
    print(f"\nRunning Region-Level PDF Intelligence Extraction for {len(documents)} pages...")
    enhanced_count = 0
    for idx, doc in enumerate(documents):
        ocr_used = doc.metadata.get("ocr_used", False)
        
        # Split page into logical blocks
        blocks = [b.strip() for b in doc.text.split('\n\n') if b.strip()]
        enriched_blocks = []
        
        print(f"Page {idx + 1} / {len(documents)}: Evaluating {len(blocks)} blocks...")
        for block_idx, block in enumerate(blocks):
            is_rich, trigger_reason = has_rich_content(block, ocr_used)
            if is_rich:
                print(f"  -> Block {block_idx + 1} {trigger_reason} - Enhancing...")
                enhanced_text = enhance_page_with_llm(block)
                if enhanced_text:
                    enriched_blocks.append(enhanced_text)
                    
        if enriched_blocks:
            doc.set_content(doc.text + "\n\n--- ENRICHMENTS ---\n\n" + "\n\n".join(enriched_blocks))
            enhanced_count += 1
            
        doc.metadata["user_id"] = user_id
        doc.metadata["document_id"] = document_id
        doc.metadata["content_hash"] = content_hash
            
    print(f"Enrichment completed. {enhanced_count} pages had enhanced regions.")

    # Debug summary outside loop
    total_docs = len(documents)
    total_chars = sum(len(d.text) for d in documents)
    logger.info(f"TOTAL DOCUMENTS LOADED: {total_docs}, TOTAL CHARACTERS: {total_chars}")
    if total_docs > 0:
        logger.debug(f"First doc metadata: {documents[0].metadata}")

    # Hybrid Parser Selection: Check if the text contains markdown table patterns
    has_markdown_tables = any("|" in doc.text and "\n|" in doc.text for doc in documents)
    
    if has_markdown_tables:
        print("Detected potential markdown tables. Attempting to use MarkdownElementNodeParser.")
        try:
            from backend.llm import get_llm
            llm = get_llm()
            node_parser = MarkdownElementNodeParser(llm=llm)
        except Exception as e:
            logger.warning(f"Fallback to SentenceSplitter due to parser error: {e}")
            node_parser = SentenceSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    else:
        print("Using standard SentenceSplitter for plain text PDF document.")
        node_parser = SentenceSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

    Settings.embed_model = get_embedding_model()
    Settings.node_parser = node_parser

    vector_store = get_vector_store()
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # Index documents with chunking + embeddings
    VectorStoreIndex.from_documents(
    documents,
    storage_context=storage_context,
    embed_model=Settings.embed_model
)

    # Debug: validate stored count
    collection = get_chroma_collection()
    print(f"Successfully indexed {filename} ({len(documents)} pages).")
    print(f"Chroma vector count: {collection.count()}")

    return len(documents)