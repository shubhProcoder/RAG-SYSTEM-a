import os
import sys
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import load_enrichment_cache, update_enrichment_cache

def worker(worker_id):
    for i in range(10):
        update_enrichment_cache(f"key_{worker_id}_{i}", f"value_{worker_id}_{i}")

def run_test():
    print("--- Starting Cache Concurrency Test ---")
    
    threads = []
    for i in range(5):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        t.start()
        
    for t in threads:
        t.join()
        
    final_data = load_enrichment_cache()
    keys_written = sum(1 for k in final_data.keys() if k.startswith("key_"))
    
    # 5 workers * 10 writes = 50 writes. If all writes succeeded, we should have 50 keys.
    if keys_written == 50:
        print("✅ Cache concurrency test passed. All writes successful.")
    else:
        print(f"❌ Cache concurrency test failed. Expected 50 keys, got {keys_written}.")

if __name__ == "__main__":
    run_test()
