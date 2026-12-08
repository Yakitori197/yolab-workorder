import json
from pathlib import Path

stats = json.loads(Path("coverage.json").read_text())["totals"]
for label, covered, total, minimum in [
    ("lines", "covered_lines", "num_statements", 90),
    ("branches", "covered_branches", "num_branches", 80),
]:
    value = 100 * stats[covered] / stats[total]
    print(f"{label}: {value:.2f}%")
    if value < minimum:
        raise SystemExit(f"Required {minimum}% {label}")
