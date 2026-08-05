import os, sys

# Ensure project root in PYTHONPATH
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import delete_file_from_index, index_pdf
from backend.retrieval import retrieve_and_rerank

# 1. LlamaIndex version
try:
    import llama_index
    print('llama_index version:', getattr(llama_index, '__version__', 'unknown'))
except Exception as e:
    print('Failed to import llama_index:', e)

# 2. BM25Retriever import path and availability
bm25_available = False
bm25_path = None
try:
    # Attempt to import via backend.retrieval's fallback logic
    from backend.retrieval import BM25Retriever
    if BM25Retriever is not None:
        import inspect
        bm25_path = inspect.getfile(BM25Retriever)
        bm25_available = True
        print('BM25Retriever import succeeded')
        print('BM25Retriever file path:', bm25_path)
    else:
        print('BM25Retriever is None')
except Exception as e:
    print('BM25Retriever import failed:', e)

print('BM25 available:', bm25_available)

# 3. Re-index PDF
filename = 'Data Desk.pdf'
print('\n--- Re-indexing PDF ---')
try:
    # mock delete
    delete_file_from_index(user_id="tenant_dev", document_id="all")
    count = index_pdf(filename, user_id="tenant_dev")
    print(f'Indexed {count} pages from {filename}')
except Exception as e:
    print('Indexing error:', e)

# 4. Run query
query = 'who qualifies for the program in data desk'
print('\n--- Retrieval ---')
result = retrieve_and_rerank(user_id="tenant_dev", query=query)

# The retrieve_and_rerank function already prints BEFORE and AFTER tables.
# 5. Generate final answer
from backend.generation import generate_response
print('\n--- Generation ---')
answer_dict = generate_response(query, result.get('context_str', ''), result.get('nodes', []), [])
print('Final answer:', answer_dict.get('answer'))
print('Grounded:', answer_dict.get('grounded'))
