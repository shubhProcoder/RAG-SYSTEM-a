import os
import sys
import importlib.util
import inspect

# Ensure project root is in PYTHONPATH
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import delete_file_from_index, index_pdf
from backend.retrieval import retrieve_and_rerank
from backend.generation import generate_response

# Verify llama-index version
try:
    import llama_index
    print('llama_index version:', getattr(llama_index, '__version__', 'unknown'))
except Exception as e:
    print('Failed to import llama_index:', e)

# Load BM25Retriever via file path (fallback if package import fails)
try:
    # pyrefly: ignore [missing-import]
    from llama_index.retrievers.bm25.base import BM25Retriever
    print('BM25Retriever import succeeded (package)')
    bm25_available = True
except Exception:
    bm25_path = os.path.join(os.path.expanduser('~'), 'RAG SYSTEM a', '.venv', 'lib', 'python3.11', 'site-packages', 'llama_index', 'retrievers', 'bm25', 'base.py')
    if os.path.exists(bm25_path):
        spec = importlib.util.spec_from_file_location('bm25_mod', bm25_path)
        bm25_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bm25_mod)
        BM25Retriever = bm25_mod.BM25Retriever
        print('BM25Retriever import succeeded (file path)')
        bm25_available = True
    else:
        print('BM25Retriever not found')
        bm25_available = False
print('BM25 available:', bm25_available)

# Re-index the PDF (Data Desk.pdf should be in UPLOAD_FOLDER)
filename = 'Data Desk.pdf'
print('\n--- Re-indexing PDF ---')
try:
    delete_file_from_index(user_id="tenant_dev", document_id="all") # mock since script doesn't know doc_id, or better just re-index
    count = index_pdf(filename, user_id="tenant_dev")
    print(f'Indexed {count} pages from {filename}')
except Exception as e:
    print('Indexing error:', e)

# Run query
query = 'who qualifies for the program in data desk'
print('\n--- Retrieval ---')
result = retrieve_and_rerank(user_id="tenant_dev", query=query)

# BEFORE / AFTER rerank tables are printed inside retrieve_and_rerank
if not result.get('nodes'):
    print('No nodes returned')

# Generate final answer
print('\n--- Generation ---')
answer_dict = generate_response(query, result.get('context_str', ''), result.get('nodes', []), [])
print('Final answer:', answer_dict.get('answer'))
print('Grounded:', answer_dict.get('grounded'))
