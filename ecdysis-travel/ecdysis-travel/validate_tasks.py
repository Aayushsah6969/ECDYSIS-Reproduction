import json
from pathlib import Path
r=Path(__file__).resolve().parent
tr=json.loads((r/"tasks/train.json").read_text()); te=json.loads((r/"tasks/test.json").read_text())
assert len(tr)==40 and len(te)==10
assert [x["id"] for x in tr]==[f"T{i:02d}" for i in range(1,41)]
assert [x["id"] for x in te]==[f"T{i:02d}" for i in range(41,51)]
assert len({x["id"] for x in tr+te})==50
print("PASS: 40 train + 10 held-out tasks; IDs unique.")
print("Train categories:",{c:sum(x["category"]==c for x in tr) for c in sorted({x["category"] for x in tr})})
print("Test categories:",{c:sum(x["category"]==c for x in te) for c in sorted({x["category"] for x in te})})
