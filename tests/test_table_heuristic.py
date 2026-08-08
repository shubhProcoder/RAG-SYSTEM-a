import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(ROOT)

from backend.ingestion import has_rich_content

def run_test():
    print("--- Starting Table Heuristic Test ---")
    
    # 1. Normal paragraph (no pipes)
    p1 = "This is a normal paragraph with no pipes. It should not trigger the table heuristic."
    res, reason = has_rich_content(p1, False)
    if not res:
        print("✅ Passed: Normal paragraph")
    else:
        print("❌ Failed: Normal paragraph triggered heuristic")
        
    # 2. Stray pipes (less than 2 lines with 2+ pipes)
    p2 = "This | is | a | test\nBut this line has no pipes."
    res, reason = has_rich_content(p2, False)
    if not res:
        print("✅ Passed: Stray pipes (1 line)")
    else:
        print("❌ Failed: Stray pipes (1 line) triggered heuristic")
        
    # 3. Valid table (2+ consecutive lines with 2+ pipes)
    p3 = "| Col1 | Col2 |\n|---|---|\n| A | B |"
    res, reason = has_rich_content(p3, False)
    if res and reason == "[Trigger: Table/Spacing]":
        print("✅ Passed: Valid markdown table")
    else:
        print("❌ Failed: Valid markdown table did not trigger heuristic")
        
if __name__ == "__main__":
    run_test()
