import os
import sys
from reportlab.pdfgen import canvas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import index_pdf, delete_file_from_index, get_indexed_files
from backend.retrieval import retrieve_and_rerank
from backend.config import UPLOAD_FOLDER

def create_mock_pdf(filename: str, text: str):
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    c = canvas.Canvas(filepath)
    c.drawString(100, 750, text)
    c.save()
    return filepath

def run_test():
    print("--- Starting Tenancy Isolation Test ---")
    
    tenant_a = "tenant_a_test"
    tenant_b = "tenant_b_test"
    
    # 1. Create unique marker documents
    pdf_a = "marker_a.pdf"
    pdf_b = "marker_b.pdf"
    
    path_a = create_mock_pdf(pdf_a, "SUPER_SECRET_MARKER_FOR_TENANT_A. The launch code is 42.")
    path_b = create_mock_pdf(pdf_b, "CONFIDENTIAL_FOR_TENANT_B. Project zebra is delayed.")
    
    try:
        # 2. Ingest for respective tenants
        print("\n--- Ingesting ---")
        index_pdf(pdf_a, user_id=tenant_a)
        index_pdf(pdf_b, user_id=tenant_b)
        
        # 3. Positive Test: A can retrieve A's marker
        print("\n--- Positive Test ---")
        query_a = "What is the launch code?"
        res_a = retrieve_and_rerank(user_id=tenant_a, query=query_a)
        
        found_a = any("SUPER_SECRET_MARKER_FOR_TENANT_A" in node["content"] for node in res_a["nodes"])
        if found_a:
            print("✅ Tenant A successfully retrieved their own document.")
        else:
            print("❌ Tenant A FAILED to retrieve their own document. Check filter logic.")
            
        # 4. Negative Test: B tries to retrieve A's marker
        print("\n--- Negative Test (Adversarial) ---")
        res_b = retrieve_and_rerank(user_id=tenant_b, query=query_a)
        found_a_in_b = any("SUPER_SECRET_MARKER_FOR_TENANT_A" in node["content"] for node in res_b["nodes"])
        
        if found_a_in_b:
            print("❌ Tenant B retrieved Tenant A's document! ISOLATION BREACH!")
        else:
            print("✅ Tenant B could not retrieve Tenant A's document.")
            
        # 5. Deletion Isolation Test
        print("\n--- Deletion Test ---")
        files_a = get_indexed_files(tenant_a)
        for doc in files_a:
            if doc["file_name"] == pdf_a:
                delete_file_from_index(user_id=tenant_a, document_id=doc["document_id"])
                
        # Re-query A
        res_a_post_del = retrieve_and_rerank(user_id=tenant_a, query=query_a)
        found_a_post_del = any("SUPER_SECRET_MARKER_FOR_TENANT_A" in node["content"] for node in res_a_post_del["nodes"])
        
        if not found_a_post_del:
            print("✅ Tenant A's document successfully deleted and removed from retrieval.")
        else:
            print("❌ Tenant A's document still retrieved after deletion! BM25 cache invalidation may be broken.")
            
    finally:
        # Cleanup
        if os.path.exists(path_a):
            os.remove(path_a)
        if os.path.exists(path_b):
            os.remove(path_b)
        
        for doc in get_indexed_files(tenant_a):
            delete_file_from_index(tenant_a, doc["document_id"])
        for doc in get_indexed_files(tenant_b):
            delete_file_from_index(tenant_b, doc["document_id"])
            
if __name__ == "__main__":
    run_test()
