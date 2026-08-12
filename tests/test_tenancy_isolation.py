import os
import sys
from reportlab.pdfgen import canvas

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import index_pdf, delete_file_from_index, get_indexed_files
from backend.retrieval import retrieve_and_rerank
from backend.config import UPLOAD_FOLDER

MODES = ["User", "Debug", "Research"]


def create_mock_pdf(filename: str, text: str):
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    c = canvas.Canvas(filepath)
    c.drawString(100, 750, text)
    c.save()
    return filepath


def check_marker_in_results(results: dict, marker: str) -> bool:
    """Return True if the marker text appears in any retrieved node."""
    return any(marker in node["content"] for node in results.get("nodes", []))


def run_test():
    print("=" * 70)
    print("ADVERSARIAL TENANCY ISOLATION TEST — ALL 3 MODES")
    print("=" * 70)

    tenant_a = "tenant_a_test"
    tenant_b = "tenant_b_test"
    marker_a = "SUPER_SECRET_MARKER_FOR_TENANT_A"
    marker_b = "CONFIDENTIAL_FOR_TENANT_B"

    pdf_a = "marker_a.pdf"
    pdf_b = "marker_b.pdf"

    path_a = create_mock_pdf(pdf_a, f"{marker_a}. The launch code is 42.")
    path_b = create_mock_pdf(pdf_b, f"{marker_b}. Project zebra is delayed.")

    results_summary = {"pass": 0, "fail": 0}

    def record(label: str, passed: bool):
        if passed:
            results_summary["pass"] += 1
            print(f"  ✅ {label}")
        else:
            results_summary["fail"] += 1
            print(f"  ❌ {label}")

    try:
        # ── INGEST ──────────────────────────────────────────────
        print("\n--- Ingesting Test Documents ---")
        index_pdf(pdf_a, user_id=tenant_a)
        index_pdf(pdf_b, user_id=tenant_b)

        query_a = "What is the launch code?"

        # ── PER-MODE TESTS ──────────────────────────────────────
        for mode in MODES:
            print(f"\n{'─' * 50}")
            print(f"MODE: {mode}")
            print(f"{'─' * 50}")

            # 1. Positive control: A retrieves A's marker
            res_a = retrieve_and_rerank(user_id=tenant_a, query=query_a, mode=mode)
            found_own = check_marker_in_results(res_a, marker_a)
            record(f"[{mode}] Positive: Tenant A retrieves own document", found_own)

            # 2. Adversarial: B tries to retrieve A's marker
            res_b = retrieve_and_rerank(user_id=tenant_b, query=query_a, mode=mode)
            found_leak = check_marker_in_results(res_b, marker_a)
            record(f"[{mode}] Adversarial: Tenant B cannot see Tenant A's data", not found_leak)

        # ── DELETION TEST ───────────────────────────────────────
        print(f"\n{'─' * 50}")
        print("DELETION + POST-DELETION RESIDUE CHECK")
        print(f"{'─' * 50}")

        files_a = get_indexed_files(tenant_a)
        for doc in files_a:
            if doc["file_name"] == pdf_a:
                delete_file_from_index(user_id=tenant_a, document_id=doc["document_id"])
                print(f"  Deleted {pdf_a} (document_id={doc['document_id']}) from Tenant A")
                import time
                from backend.ingestion import get_index_stats
                # Wait for eventual consistency in Pinecone
                for _ in range(10):
                    count, _ = get_index_stats(tenant_a)
                    if count == 0:
                        break
                    time.sleep(2)

        # Post-deletion residue check across ALL modes
        for mode in MODES:
            res_post = retrieve_and_rerank(user_id=tenant_a, query=query_a, mode=mode)
            residue = check_marker_in_results(res_post, marker_a)
            record(
                f"[{mode}] Post-deletion: Tenant A's deleted doc not retrievable",
                not residue,
            )

        # Verify B is unaffected by A's deletion
        for mode in MODES:
            res_b_post = retrieve_and_rerank(user_id=tenant_b, query="Project zebra", mode=mode)
            b_intact = check_marker_in_results(res_b_post, marker_b)
            record(
                f"[{mode}] Post-deletion: Tenant B's data remains intact",
                b_intact,
            )

    finally:
        # ── CLEANUP ─────────────────────────────────────────────
        print(f"\n{'─' * 50}")
        print("CLEANUP")
        for path in [path_a, path_b]:
            if os.path.exists(path):
                os.remove(path)
        for tenant in [tenant_a, tenant_b]:
            for doc in get_indexed_files(tenant):
                delete_file_from_index(tenant, doc["document_id"])

    # ── FINAL VERDICT ───────────────────────────────────────
    print(f"\n{'=' * 70}")
    print(f"RESULTS: {results_summary['pass']} passed, {results_summary['fail']} failed")
    total = results_summary["pass"] + results_summary["fail"]
    print(f"VERDICT: {'ALL PASSED' if results_summary['fail'] == 0 else 'FAILURES DETECTED'} ({results_summary['pass']}/{total})")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    run_test()
