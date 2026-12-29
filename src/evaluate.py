"""Phase 4: how often does search find the expected chunk?"""
from src.search import search

# (question, expected chunk name). Add your own.
TESTS = [
    ("Where is the face count decided?", "analyze_frame"),
    ("What fields does a request need?", "FrameRequest"),
    ("Which function handles the POST request for a frame?", "analyze"),
    ("What does the root URL return?", "root"),
    ("How is the base64 image decoded?", "analyze_frame"),
]

first = top3 = 0
for question, expected in TESTS:
    names = [c["name"] for c in search(question, top=3)]
    first += names[0] == expected
    top3 += expected in names
    print("PASS" if expected in names else "FAIL", question, names)

print(f"\nTop 1: {first}/{len(TESTS)} | Top 3: {top3}/{len(TESTS)}")