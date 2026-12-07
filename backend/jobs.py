"""
Where research jobs are kept on disk, and how their progress is read back.

Each job gets a folder data/jobs/<id>/ holding:
    status.json   queued / running / done / failed, plus times
    log.txt       every line the agents printed, used for live progress
    result.json   the final state from graph.py (sources, verdict, report text)
    report.docx   the Word report
"""
import json
import os
import re
import secrets
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
JOBS_DIR = Path(os.environ.get("RO_JOBS_DIR", PROJECT_DIR / "data" / "jobs"))

ID_PATTERN = re.compile(r"^[a-f0-9]{12}$")
LINE_PATTERN = re.compile(r"^\[(\w+)\]\s?(.*)$")
AGENTS = ("planner", "search", "verifier", "synthesizer", "orchestrator", "backend")


def valid_id(job_id: str) -> bool:
    return bool(ID_PATTERN.match(job_id or ""))


def new_job(question: str, jobs_dir: Path = None) -> str:
    jobs_dir = jobs_dir or JOBS_DIR
    job_id = secrets.token_hex(6)
    folder = jobs_dir / job_id
    folder.mkdir(parents=True)
    write_status(folder, {"id": job_id, "question": question, "state": "queued", "created": time.time()})
    (folder / "log.txt").touch()
    return job_id


def read_status(folder: Path) -> dict:
    return json.loads((folder / "status.json").read_text())


def write_status(folder: Path, status: dict) -> None:
    tmp = folder / "status.json.tmp"
    tmp.write_text(json.dumps(status, indent=2))
    tmp.replace(folder / "status.json")   # swap in one step, so a reader never sees half a file


# The agents' printed lines, e.g. "[verifier] answered by source 1: 'Who created LangGraph?'"
def read_events(folder: Path, limit: int = 400) -> list:
    path = folder / "log.txt"
    if not path.exists():
        return []
    events = []
    for line in path.read_text(errors="replace").splitlines():
        match = LINE_PATTERN.match(line.strip())
        if match and match.group(1) in AGENTS:
            events.append({"agent": match.group(1), "text": match.group(2)[:500]})
    return events[-limit:]


def read_result(folder: Path):
    path = folder / "result.json"
    return json.loads(path.read_text()) if path.exists() else None


def recent_jobs(jobs_dir: Path = None, limit: int = 10) -> list:
    jobs_dir = jobs_dir or JOBS_DIR
    if not jobs_dir.exists():
        return []
    found = []
    for folder in jobs_dir.iterdir():
        if folder.is_dir() and valid_id(folder.name) and (folder / "status.json").exists():
            s = read_status(folder)
            found.append({k: s.get(k) for k in ("id", "question", "state", "created")})
    return sorted(found, key=lambda s: s["created"] or 0, reverse=True)[:limit]
