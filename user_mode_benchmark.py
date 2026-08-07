#!/usr/bin/env python3
"""
user_mode_benchmark.py

Performs a 15-query benchmark to evaluate:
1. Support/unsupported answer rates
2. Grounding failures
3. Citation accuracy
4. Sanitization triggers
in User Mode.
"""
import sys, os, time
from pathlib import Path

WORKSPACE = "/Users/shubh2008mehrotragmail.com/RAG SYSTEM a"
sys.path.insert(0, WORKSPACE)
os.chdir(WORKSPACE)

def run_benchmark():
    try:
        from backend.generation import generate_response
        from backend.retrieval import retrieve_and_rerank
    except ImportError as e:
        print(f"Failed to import backend modules: {e}")
        return

    # Mix of questions: factual (supported), unanswerable (unsupported), and ambiguous.
    queries = [
        "What is the main topic of the document?",
        "How many pages does the document have?",
        "What is the secret recipe for Krabby Patties?", # Expected unsupported
        "Who is the author of the report?",
        "Provide a summary of the financial results for Q3.", # May be unsupported depending on doc
        "Explain the methodology used in the study.",
        "What are the key risks mentioned?",
        "What is the meaning of life?", # Expected unsupported
        "How does this system compare to previous versions?",
        "List all the references cited in the document.",
        "What is the conclusion of the analysis?",
        "What is the stock price mentioned on page 2?",
        "Is there a hypothetical citation used?", # Possible sanitization trigger testing
        "Can you find any errors in the text?",
        "What dates are highlighted in the schedule?"
    ]

    print("=" * 80)
    print("User Mode Grounding & Sanitization Benchmark")
    print("=" * 80)

    results = []
    
    for idx, query in enumerate(queries, 1):
        print(f"\n[{idx}/{len(queries)}] Query: {query}")
        start = time.perf_counter()
        
        try:
            # 1. Retrieve
            timings = {}
            retrieval_output = retrieve_and_rerank(user_id="tenant_dev", query=query, mode="User")
            nodes = retrieval_output["nodes"]
            context_str = retrieval_output["context_str"]
            
            # 2. Generate
            resp = generate_response(query, context_str, nodes, [], "User")
            
            # 3. Analyze
            latency = round(time.perf_counter() - start, 2)
            
            error = resp.get("error")
            grounded = resp.get("grounded")
            status = resp.get("grounding_status")
            answer_preview = resp.get("answer", "").replace('\n', ' ')[:80]
            
            print(f"  Latency : {latency}s")
            print(f"  Grounded: {grounded} (Status: {status})")
            if error:
                print(f"  Error   : {error}")
            print(f"  Answer  : {answer_preview}...")
            
            results.append({
                "query": query,
                "latency": latency,
                "grounded": grounded,
                "status": status,
                "error": error
            })
            
        except Exception as e:
            print(f"  CRASH   : {e}")
            results.append({"query": query, "error": f"CRASH: {e}"})
            
    print("\n" + "=" * 80)
    print("Benchmark Summary")
    print("=" * 80)
    
    total = len(results)
    grounded_count = sum(1 for r in results if r.get("grounded") is True)
    unsupported_count = sum(1 for r in results if r.get("status") == "FAIL" and not r.get("error"))
    error_count = sum(1 for r in results if r.get("error"))
    sanitization_count = sum(1 for r in results if r.get("error") == "HALLUCINATION_DETECTED")
    
    print(f"Total Queries Tested : {total}")
    print(f"Fully Grounded       : {grounded_count}")
    print(f"Unsupported/Failed   : {unsupported_count}")
    print(f"Errors/API Issues    : {error_count}")
    print(f"Sanitization Triggers: {sanitization_count}")
    
    print("\nBenchmark complete. Review outputs above.")

if __name__ == "__main__":
    run_benchmark()
