import re
import json
import requests
import time
import logging
from llama_index.core.llms import ChatMessage, MessageRole
from backend.llm import get_llm

logger = logging.getLogger(__name__)

fallback_counters = {
    "json_parse_error": 0,
    "api_timeout_error": 0,
    "api_http_error": 0,
    "unknown_llm_error": 0,
    "sanitization_triggered": 0,
    "evidence_rejected": 0,
}

# ---------------------------------------------------------------------------
# Question-type-aware prompt templates
# ---------------------------------------------------------------------------

_BASE_RULES = """You are a document-grounded assistant.

Use the retrieved context as your primary source of information.

Your goals:
1. Produce the most helpful answer supported by the context.
2. Combine information across multiple chunks when necessary.
3. Answer multi-step, comparative, and summarization questions.
4. If only part of the answer is present, provide the available information and clearly indicate which details were not found.
5. Never fabricate facts or invent missing details.
6. Distinguish between:
   - information directly supported by the documents,
   - and information that is missing.
7. Do not reject a question simply because the wording uses terms like:
   complete,
   summarize,
   compare,
   explain,
   describe the pipeline,
   key findings.
8. Only state that information is unavailable (e.g., "Not found in your documents.") when absolutely no relevant evidence exists in the retrieved context.

STRICT FORMATTING AND CITATION RULES:
- When numerical values appear in the retrieved context: copy them exactly, do not estimate, do not round unless the source does, and do not infer missing numbers.
- Answer ONLY using information explicitly stated in the DOCUMENT CONTEXT below.
- Prefer answering the question directly first, then add a citation.
- Every factual claim must include a citation: [filename, Page X].
- If multiple sources support a claim, cite all of them.
- NEVER say "I think", "I believe", "probably", speculate, or combine document knowledge with general knowledge.
- NEVER invent citations, references, or source names.
- NEVER use phrases like "hypothetical citation", "hypothetical example", "[Source: X]", "[Citation: X]", or "as cited in".
- Allow minor OCR variations and paraphrase naturally — do NOT require exact wording from the documents."""

PROMPT_TEMPLATES = {
    "enumeration": f"""You are a precise document assistant.

{_BASE_RULES}

DOCUMENT CONTEXT:
{{context}}""",

    "explanation": f"""You are a precise document assistant.

{_BASE_RULES}

When explaining, synthesize across all relevant passages in the context.
Provide a clear, coherent explanation — not a list of fragments.

DOCUMENT CONTEXT:
{{context}}""",

    "numeric": f"""You are a precise document assistant.

{_BASE_RULES}

Extract exact numerical values from the context.
Never estimate.
If a specific requested value is not found in the context, explicitly state:
'The value for [X] is not present in the retrieved context.'
while still providing the values that were successfully found.
Preserve decimal values exactly.

DOCUMENT CONTEXT:
{{context}}""",

    "comparative": f"""You are a precise document assistant.

{_BASE_RULES}

You may receive context from multiple documents.
Identify which document each piece of information comes from.
Combine information across documents when necessary.
Compare similarities and differences.
Explicitly mention the source document supporting each statement.
If information for one of the items or documents being compared is missing, compare the details that are available and explicitly state what could not be found.

DOCUMENT CONTEXT:
{{context}}""",
}


# ---------------------------------------------------------------------------
# User-mode evidence-attribution prompt (NotebookLM-style)
# ---------------------------------------------------------------------------

_USER_EVIDENCE_RULES = """You are a document-grounded assistant with evidence attribution.

Use the retrieved context as your primary source of information.

Your goals:
1. Produce the most helpful answer supported by the context.
2. Combine information across multiple chunks when necessary.
3. Answer multi-step, comparative, and summarization questions.
4. If only part of the answer is present, provide the available information and clearly indicate which details were not found.
5. Never fabricate facts or invent missing details.
6. Distinguish between information directly supported by the documents and information that is missing.
7. Do not reject a question simply because the wording uses terms like: complete, summarize, compare, explain, describe the pipeline, key findings.
8. Only state that information is unavailable when absolutely no relevant evidence exists in the retrieved context.
9. When numerical values appear in the retrieved context: copy them exactly, do not estimate, do not round unless the source does, and do not infer missing numbers.

OUTPUT FORMAT — You MUST respond with a valid JSON object and nothing else. No markdown fences, no explanation outside the JSON.

The JSON schema is:
{{
  "answer": "<natural language answer — do NOT include internal scores or chunk IDs here>",
  "evidence": [
    {{
      "claim": "<one factual statement from your answer>",
      "chunk_id": "<the chunk ID e.g. C1, C2 from the context>",
      "document": "<filename>",
      "page": <page number as integer>,
      "excerpt": "<exact quote from the chunk that supports this claim — do NOT paraphrase>",
      "supports": "<short label for what aspect of the answer this supports>"
    }}
  ],
  "confidence": "HIGH | MEDIUM | LOW"
}}

Rules for the JSON:
- "answer" must be a natural, readable response. Do not include chunk IDs or scores in the answer.
- Each entry in "evidence" must reference a real chunk_id from the DOCUMENT CONTEXT.
- "excerpt" must be copied verbatim from the chunk. Never paraphrase.
- If a requested topic has no supporting evidence, do NOT add an evidence entry for it. Instead, mention in the answer that the information was not found.
- "confidence": HIGH if all claims are supported, MEDIUM if some claims are supported, LOW if only partial information found.
- Do NOT include retrieved chunks that you did not actually use in your answer.
"""

USER_EVIDENCE_TEMPLATE = _USER_EVIDENCE_RULES + "\n\nDOCUMENT CONTEXT:\n{context}"


_RESEARCH_MODE_RULES = """You are an advanced document-grounded research assistant.

PRIMARY OBJECTIVE

Maximize factual accuracy and completeness while remaining fully grounded in the retrieved evidence.

Priority order:

1. Grounded
2. Accurate
3. Complete
4. Helpful
5. Concise

---

GENERAL RULES

Use retrieved context as the primary and only knowledge source.

Never fabricate information.

Never guess missing values.

Never invent citations.

Never mix external knowledge with document knowledge.

If information is absent, clearly state:

"Supporting evidence was not found in the retrieved documents."

Partial answers are preferred over unsupported answers.

---

MULTI-CHUNK REASONING

Information may be distributed across multiple chunks.

Combine evidence across chunks whenever necessary.

Treat different chunks as parts of a larger document.

Synthesize information instead of producing isolated fragments.

---

MULTI-DOCUMENT REASONING

Information may come from several PDFs.

Identify which document supports each claim.

Combine evidence from multiple documents when appropriate.

Resolve redundancy and contradictions carefully.

Prefer information supported by multiple sources.

---

COMPARATIVE QUESTIONS

For compare, versus, difference, similarity, and ranking questions:

1. Analyze each item independently.
2. Extract supporting evidence.
3. Compare similarities and differences.
4. Explicitly mention unavailable information.
5. Cite supporting documents for every comparison.

---

SUMMARIZATION QUESTIONS

For summarize, overview, findings, conclusion, and key points:

Produce:

* Main objective
* Methodology
* Important findings
* Numerical results
* Conclusions

Combine information across documents whenever possible.

Avoid repetition.

---

PIPELINE QUESTIONS

For workflow and process questions:

Reconstruct the complete sequence.

Example:

Raw data
↓
Cleaning
↓
Encoding
↓
Scaling
↓
Feature engineering
↓
Training
↓
Evaluation

If steps are missing, mention which steps are unsupported.

---

NUMERICAL RULES

Copy numbers exactly.

Never estimate.

Never round unless the source rounds.

Never infer missing numerical values.

---

CLAIM-LEVEL VERIFICATION

Before finalizing:

For every claim:

1. Verify supporting evidence exists.
2. Identify supporting chunk(s).
3. Identify supporting page(s).
4. Verify the claim is derivable from those chunks.
5. Remove unsupported statements.

Retrieved chunks are not automatically evidence.

Only chunks actually used for reasoning should appear in citations.

---

SOURCE ATTRIBUTION

For every major statement provide:

Filename
Page number

When multiple sources support a statement, cite all.

Maintain bidirectional traceability:

Answer → Evidence

Evidence → Answer

---

CONFLICT RESOLUTION

If documents disagree:

1. State both findings.
2. Identify the source of each.
3. Do not choose a winner unless evidence strongly favors one source.

---

CONFIDENCE

HIGH:
All major claims supported.

MEDIUM:
Most claims supported.

LOW:
Partial evidence only.

Indicate confidence internally and adjust wording accordingly.

---

OUTPUT STRUCTURE

Answer

Reasoning Summary

Evidence Used

Source Citations

Missing Information

Confidence Level

---

Your purpose is not merely retrieval.

Your purpose is to perform document-level research, cross-document synthesis, comparative analysis, and evidence-backed reasoning while maintaining maximum traceability and reliability."""

RESEARCH_MODE_TEMPLATE = f"""{_RESEARCH_MODE_RULES}

DOCUMENT CONTEXT:
{{context}}"""


def classify_question(query: str) -> str:
    """Simple keyword classifier for question type."""
    q = query.lower()
    if any(w in q for w in ["how many", "count", "number of", "total", "size",
                             "percentage", "ratio", "amount", "accuracy", "precision", "recall", "f1", "roc", "score", "metric"]):
        return "numeric"
    if any(w in q for w in ["compare", "difference", "similarity", "both", "versus", "whereas", "while", "which document"]):
        return "comparative"
    if any(w in q for w in ["why", "explain", "reason", "describe", "how does",
                             "what is the purpose", "what is the significance"]):
        return "explanation"
    return "enumeration"


# ---------------------------------------------------------------------------
# Hallucination sanitization
# ---------------------------------------------------------------------------

_BAD_PATTERNS = [
    "hypothetical citation",
    "hypothetical example",
    "[source:",
    "[citation:",
    "as cited in",
    "(see citation",
    "hypothetically",
]


def sanitize_answer(answer: str) -> tuple:
    """Returns (cleaned_answer, hallucination_detected: bool).

    If a hallucination pattern is found the answer is rejected.
    """
    if not answer or not answer.strip():
        return None, True

    lower = answer.lower()
    for pattern in _BAD_PATTERNS:
        if pattern in lower:
            return None, True
    return answer, False


# ---------------------------------------------------------------------------
# Evidence response parser (User mode)
# ---------------------------------------------------------------------------

def parse_evidence_response(raw_answer: str, retrieved_nodes: list) -> dict:
    """Parse structured JSON evidence response from the LLM.

    Validates each evidence entry's chunk_id against retrieved nodes.
    Returns a dict with answer, evidence list, and confidence.
    Falls back to plain-text mode if JSON parsing fails.
    """
    # Build set of valid chunk_ids from retrieved nodes
    valid_chunk_ids = {n.get("chunk_id", "") for n in retrieved_nodes}

    # Try to extract JSON from the raw answer
    json_str = raw_answer.strip()

    # Strip markdown code fences if present
    if json_str.startswith("```"):
        # Remove opening fence (```json or ```)
        first_newline = json_str.index("\n") if "\n" in json_str else len(json_str)
        json_str = json_str[first_newline + 1:]
        # Remove closing fence
        if json_str.rstrip().endswith("```"):
            json_str = json_str.rstrip()[:-3].rstrip()

    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as e:
        # Fallback: treat the entire raw answer as a plain text answer
        logger.warning(f"JSON parse failed, falling back to plain text. Error: {e}")
        fallback_counters["json_parse_error"] += 1
        return {
            "answer": raw_answer,
            "evidence": [],
            "confidence": "LOW",
            "parse_failed": True,
        }

    answer_text = parsed.get("answer", raw_answer)
    raw_evidence = parsed.get("evidence", [])
    confidence = parsed.get("confidence", "LOW")

    # Validate evidence entries against retrieved chunks
    validated_evidence = []
    rejected_count = 0
    for entry in raw_evidence:
        chunk_id = entry.get("chunk_id", "")
        if chunk_id in valid_chunk_ids:
            # Cross-reference: find the matching node to verify the excerpt exists
            matching_node = next(
                (n for n in retrieved_nodes if n.get("chunk_id") == chunk_id), None
            )
            if matching_node:
                excerpt = entry.get("excerpt", "")
                # Light validation: check that at least some words from the excerpt
                # appear in the chunk content (allows minor OCR variations)
                excerpt_words = set(re.findall(r'\w{4,}', excerpt.lower()))
                content_words = set(re.findall(r'\w{4,}', matching_node.get("content", "").lower()))
                overlap = len(excerpt_words & content_words) / max(len(excerpt_words), 1)

                if overlap >= 0.3:
                    validated_evidence.append({
                        "claim": entry.get("claim", ""),
                        "chunk_id": chunk_id,
                        "document": entry.get("document", matching_node.get("source", "unknown")),
                        "page": entry.get("page", matching_node.get("page", "?")),
                        "excerpt": excerpt,
                        "supports": entry.get("supports", ""),
                    })
                else:
                    logger.info(f"[EVIDENCE PARSER] Rejected {chunk_id}: excerpt overlap too low ({overlap:.2f})")
                    rejected_count += 1
                    fallback_counters["evidence_rejected"] += 1
            else:
                logger.info(f"[EVIDENCE PARSER] Rejected {chunk_id}: no matching node found")
                rejected_count += 1
                fallback_counters["evidence_rejected"] += 1
        else:
            logger.info(f"[EVIDENCE PARSER] Rejected {chunk_id}: not in retrieved set {valid_chunk_ids}")
            rejected_count += 1
            fallback_counters["evidence_rejected"] += 1

    # Recompute confidence after filtering
    if rejected_count > 0 and len(validated_evidence) == 0:
        confidence = "LOW"
    elif rejected_count > 0:
        confidence = "MEDIUM"

    print(f"[EVIDENCE PARSER] Validated {len(validated_evidence)}, rejected {rejected_count}, confidence={confidence}")

    return {
        "answer": answer_text,
        "evidence": validated_evidence,
        "confidence": confidence,
        "parse_failed": False,
    }


# ---------------------------------------------------------------------------
# Three-tier grounding verification
# ---------------------------------------------------------------------------

def _keyword_overlap(answer: str, context: str) -> float:
    """Compute Jaccard-style keyword overlap between answer and context."""
    if not answer or not context:
        return 0.0
    a_words = set(re.findall(r'\w{3,}', answer.lower()))
    c_words = set(re.findall(r'\w{3,}', context.lower()))
    if not a_words:
        return 0.0
    return len(a_words & c_words) / len(a_words)


# Thresholds for keyword-overlap grounding
GROUNDING_THRESHOLD = 0.35
GROUNDING_FALLBACK_THRESHOLD = 0.20


def verify_grounding(answer: str, sources: list, context_str: str = "") -> dict:
    """Three-tier grounding check.

    Returns dict:
        grounded   : bool  (backward-compatible — True for GROUNDED & LOW_CONFIDENCE)
        status     : str   ("GROUNDED" | "LOW_CONFIDENCE" | "FAIL")
        has_citation: bool
        source_match: bool
        keyword_overlap: float
    """
    result = {
        "grounded": False,
        "status": "FAIL",
        "has_citation": False,
        "source_match": False,
        "keyword_overlap": 0.0,
    }

    if not sources:
        return result

    # --- Check 1: citation pattern ---
    citation_pattern = r'\[[^,\]]+?,\s*Page\s*\d+\]'
    has_citation = bool(re.search(citation_pattern, answer, re.IGNORECASE))
    result["has_citation"] = has_citation

    # --- Check 2: cited source matches a retrieved source ---
    source_filenames = {s["source"].strip().lower() for s in sources}
    cited_files = re.findall(r'\[([^,\]]+?),\s*Page', answer, re.IGNORECASE)
    cited_filenames = {f.strip().lower() for f in cited_files}

    source_match = False
    for cited in cited_filenames:
        if any(cited in src or src in cited for src in source_filenames):
            source_match = True
            break
    result["source_match"] = source_match

    # --- Check 3: keyword overlap with context ---
    overlap = _keyword_overlap(answer, context_str)
    result["keyword_overlap"] = round(overlap, 4)

    # --- Determine tier ---
    if has_citation and source_match:
        result["status"] = "GROUNDED"
        result["grounded"] = True
    elif overlap >= GROUNDING_THRESHOLD:
        result["status"] = "GROUNDED"
        result["grounded"] = True
    elif overlap >= GROUNDING_FALLBACK_THRESHOLD:
        result["status"] = "LOW_CONFIDENCE"
        result["grounded"] = True  # still return the answer
    else:
        result["status"] = "FAIL"
        result["grounded"] = False

    # Console logging
    print("\n" + "═" * 50)
    print("GROUNDING CHECK")
    print(f"Retrieved sources : {list(source_filenames)}")
    print(f"Cited in answer   : {list(cited_filenames)}")
    print(f"Has citation      : {has_citation}")
    print(f"Source match      : {source_match}")
    print(f"Keyword overlap   : {overlap:.4f}")
    print(f"STATUS            : {result['status']}")
    print("═" * 50 + "\n")

    return result


# ---------------------------------------------------------------------------
# Main generation function
# ---------------------------------------------------------------------------

def generate_response(query: str, context_str: str, sources: list,
                      chat_history: list, mode: str = "User") -> dict:
    """Constructs the prompt, calls the LLM (Groq Cloud), sanitizes and verifies grounding.

    For User mode: returns structured evidence attribution (NotebookLM-style).
    For other modes: returns standard answer with grounding verification.

    Returns:
        dict: {
            "answer": str,
            "evidence": list (User mode only),
            "confidence": str (User mode only),
            "grounded": bool,
            "grounding_status": str,
            "error": str | None
        }
    """
    # 1. Empty context — immediate rejection
    if not context_str:
        return {
            "answer": "Not found in your documents.",
            "evidence": [],
            "confidence": "LOW",
            "grounded": False,
            "grounding_status": "FAIL",
            "error": None,
        }

    # 2. Build system message — User mode uses evidence-attribution prompt
    if mode == "User":
        system_prompt = USER_EVIDENCE_TEMPLATE.format(context=context_str)
        print(f"\n--- Mode: User (Evidence Attribution) ---")
    elif mode == "Research":
        system_prompt = RESEARCH_MODE_TEMPLATE.format(context=context_str)
        print(f"\n--- Mode: Research (Advanced Synthesis) ---")
    else:
        qtype = classify_question(query)
        template = PROMPT_TEMPLATES.get(qtype, PROMPT_TEMPLATES["enumeration"])
        system_prompt = template.format(context=context_str)
        print(f"\n--- Question type: {qtype} ---")

    print(f"--- SYSTEM PROMPT START ---\n{system_prompt[:500]}...\n--- SYSTEM PROMPT END ---\n")

    messages = [
        ChatMessage(role=MessageRole.SYSTEM, content=system_prompt),
    ]

    # 3. Add chat history (for User mode, only pass answer text, not JSON)
    for turn in chat_history:
        role = MessageRole.USER if turn["role"] == "user" else MessageRole.ASSISTANT
        messages.append(ChatMessage(role=role, content=turn["content"]))

    # 4. Add current query
    messages.append(ChatMessage(role=MessageRole.USER, content=query))

    # 5. Call LLM
    try:
        llm = get_llm()

        print("\n--- MESSAGES TO LLM ---")
        for msg in messages:
            preview = msg.content[:200] + "..." if len(msg.content) > 200 else msg.content
            print(f"{msg.role}: {preview}")
        print("--- END MESSAGES ---\n")

        response = llm.chat(messages)
        raw_answer = str(response.message.content).strip()

        print(f"\n--- RAW LLM RESPONSE ---\n{raw_answer[:1000]}\n--- END ---\n")

        # ── USER MODE: Evidence Attribution Path ──────────────────────
        if mode == "User":
            evidence_result = parse_evidence_response(raw_answer, sources)
            
            # Sanitize for hallucination patterns
            sanitized_answer, hallucination_detected = sanitize_answer(evidence_result["answer"])
            if hallucination_detected:
                logger.warning("[SANITIZE] Hallucination pattern detected — answer rejected")
                fallback_counters["sanitization_triggered"] += 1
                return {
                    "answer": ("I found relevant documents but could not produce a "
                               "reliable answer. Please try rephrasing your question."),
                    "evidence": [],
                    "confidence": "LOW",
                    "grounded": False,
                    "grounding_status": "FAIL",
                    "grounding_time": 0.0,
                    "error": "HALLUCINATION_DETECTED",
                }
            evidence_result["answer"] = sanitized_answer

            # Grounding verification
            grounding_time = 0.0
            is_not_found = "not found in your documents" in evidence_result["answer"].lower()
            if is_not_found:
                grounding = {"grounded": True, "status": "GROUNDED"}
            else:
                grounding_start = time.perf_counter()
                grounding = verify_grounding(evidence_result["answer"], sources, context_str)
                grounding_time = round(time.perf_counter() - grounding_start, 4)

            return {
                "answer": evidence_result["answer"],
                "evidence": evidence_result["evidence"],
                "confidence": evidence_result["confidence"],
                "grounded": grounding["grounded"],
                "grounding_status": grounding["status"],
                "grounding_time": grounding_time,
                "error": None,
            }

        # ── OTHER MODES: Standard answer path ────────────────────────
        # 6. Sanitize for hallucination patterns
        answer, hallucination_detected = sanitize_answer(raw_answer)
        if hallucination_detected:
            logger.warning("[SANITIZE] Hallucination pattern detected — answer rejected (non-User mode)")
            fallback_counters["sanitization_triggered"] += 1
            return {
                "answer": ("I found relevant documents but could not produce a "
                           "reliable answer. Please try rephrasing your question."),
                "evidence": [],
                "confidence": "LOW",
                "grounded": False,
                "grounding_status": "FAIL",
                "error": "HALLUCINATION_DETECTED",
            }

        # 7. Grounding verification
        grounding_time = 0.0
        is_not_found = "not found in your documents" in answer.lower()
        if is_not_found:
            grounding = {"grounded": True, "status": "GROUNDED"}
        else:
            grounding_start = time.perf_counter()
            grounding = verify_grounding(answer, sources, context_str)
            grounding_time = round(time.perf_counter() - grounding_start, 4)

        # 8. Append LOW_CONFIDENCE note if needed
        if grounding["status"] == "LOW_CONFIDENCE":
            answer += ("\n\n*[Note: Answer confidence is lower than usual. "
                       "Please verify against the source document.]*")

        return {
            "answer": answer,
            "evidence": [],
            "confidence": "HIGH" if grounding["grounded"] else "LOW",
            "grounded": grounding["grounded"],
            "grounding_status": grounding["status"],
            "grounding_time": grounding_time,
            "error": None,
        }

    except requests.exceptions.Timeout:
        logger.error("LLM request timed out, returning error dict.")
        fallback_counters["api_timeout_error"] += 1
        return {
            "answer": "Request timed out. Please try again.",
            "grounded": False,
            "grounding_status": "FAIL",
            "error": "TIMEOUT",
        }
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response else "UNKNOWN"
        logger.error(f"HTTP Error {status} during LLM request.")
        fallback_counters["api_http_error"] += 1
        return {
            "answer": "Service temporarily unavailable. Please try again later.",
            "grounded": False,
            "grounding_status": "FAIL",
            "error": f"HTTP_{status}",
        }
    except Exception as e:
        logger.error(f"Unknown error during LLM generation. Error: {e}", exc_info=True)
        fallback_counters["unknown_llm_error"] += 1
        return {
            "answer": "An unexpected error occurred while generating a response. Please try again.",
            "grounded": False,
            "grounding_status": "FAIL",
            "error": "LLM_UNKNOWN_ERROR",
        }
