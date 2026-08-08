import sys
from backend.config import validate_config
from backend.llm import setup_global_llm
from backend.embedding import setup_global_embedding
from backend.retrieval import retrieve_and_rerank
from backend.generation import generate_response

validate_config()
setup_global_llm()
setup_global_embedding()

query = "Describe the complete preprocessing pipeline from raw data to model-ready dataset."
print(f"Query: {query}")

print("\n--- Retrieving ---")
retrieval = retrieve_and_rerank(user_id="tenant_dev", query=query, mode="User")
print(f"Retrieved {len(retrieval['nodes'])} chunks.")

print("\n--- Generating Response ---")
response = generate_response(
    query=query,
    context_str=retrieval['context_str'],
    sources=retrieval['nodes'],
    chat_history=[],
    mode="User"
)

print("\n\n--- Final Answer ---")
print(response['answer'])

print(f"\n--- Confidence: {response.get('confidence')} ---")
evidence = response.get('evidence', [])
print(f"\n--- Evidence ({len(evidence)}) ---")
for ev in evidence:
    print(f"- Claim: {ev.get('claim')}")
    print(f"  Source: {ev.get('document')} Page {ev.get('page')}")
    print(f"  Excerpt: {ev.get('excerpt')}")
    print(f"  Supports: {ev.get('supports')}\n")
