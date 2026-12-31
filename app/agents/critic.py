import re

def run(report, sources):
    headings = ["## Overview", "## Findings", "## Evidence summary", "## Limitations", "## Conclusion"]
    known = {s["id"] for s in sources}
    cited = set(re.findall(r"\[(S\d+)\]", report))
    checks = [
        ("Required sections", all(h in report for h in headings), 25),
        ("Evidence retrieved", bool(known), 25),
        ("Citation coverage", bool(known) and known <= cited, 25),
        ("Citation integrity", cited <= known, 15),
        ("Limitations disclosed", "not a live web" in report and "not been independently verified" in report, 10),
    ]
    score = sum(weight for _, passed, weight in checks if passed)
    feedback = "\n".join(("PASS" if passed else "NEEDS WORK") + " · " + name for name, passed, _ in checks)
    feedback += "\nChecks assess structure and traceability, not factual correctness."
    if not sources:
        feedback += "\nAdd relevant evidence; rewriting alone cannot fix missing evidence."
    return {"approved": all(passed for _, passed, _ in checks), "feedback": feedback, "score": score, "checks": [{"name": n, "passed": p, "weight": w} for n,p,w in checks]}
