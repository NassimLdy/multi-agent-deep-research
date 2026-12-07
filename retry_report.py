# Per-retry report for a run folder: what failed, how many NEW sources the retry found, and the time it added.
# Reads only saved files (raw/*_multi-agent_steps.json). Usage: python retry_report.py evaluation/run3
# Writes <run folder>/retry_report.md (never overwrites).
#
# A retry k = the verifier said "retry" (its feedback says what failed), then search ran again and the verifier
# checked again. Time added by retry k = seconds of that search step + seconds of the verifier step after it.

import glob
import json
import os
import re
import sys


# Describe the retries of one question from its saved steps.
def retries_of(steps: list) -> list:
    out = []
    for i, step in enumerate(steps):
        if step["node"] == "verifier" and step["verdict"] == "retry":
            search = steps[i + 1] if i + 1 < len(steps) and steps[i + 1]["node"] == "search" else None
            check = steps[i + 2] if i + 2 < len(steps) and steps[i + 2]["node"] == "verifier" else None
            if search is None:
                continue
            out.append({"failed": step["feedback"], "new_sources": len(search.get("new_urls", [])),
                        "total_after": search["n_sources"],
                        "time_added_s": round(search["seconds"] + (check["seconds"] if check else 0), 1),
                        "result": (check["verdict"] if check else "?"),
                        "result_feedback": (check["feedback"] if check else "")})
    return out


def main():
    run_dir = sys.argv[1]
    lines = [f"# Retry report: {run_dir}", ""]
    # natural order: q1, q2, ..., q10 (not q1, q10, q2)
    paths = sorted(glob.glob(os.path.join(run_dir, "raw", "q*_multi-agent_steps.json")),
                   key=lambda p: int(re.search(r"q(\d+)_", os.path.basename(p)).group(1)))
    for path in paths:
        q = os.path.basename(path).split("_")[0].upper()
        steps = json.load(open(path))
        first = next((s for s in steps if s["node"] == "search"), None)
        total = sum(s["seconds"] for s in steps)
        lines += [f"## {q}", "", f"Total {total:.1f}s; first search found {len(first.get('new_urls', [])) if first else '?'} "
                  f"source(s).", ""]
        rs = retries_of(steps)
        if not rs:
            lines += ["No retry.", ""]
            continue
        lines += ["| Retry | What failed (verifier feedback) | New sources | Sources after | Time added | Verifier then |",
                  "|---|---|---|---|---|---|"]
        for k, r in enumerate(rs, 1):
            lines.append(f"| {k} | {r['failed'] or '-'} | {r['new_sources']} | {r['total_after']} | "
                         f"{r['time_added_s']}s | {r['result']} |")
        log_path = path.replace("_steps.json", "_stdout.log")
        forced = os.path.exists(log_path) and "forcing verdict" in open(log_path).read()
        lines += ["", "Retry cap reached (verdict forced to ok)." if forced else "", ""]
    text = "\n".join(lines) + "\n"
    with open(os.path.join(run_dir, "retry_report.md"), "x") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
