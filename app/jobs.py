import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.config import settings
from app.database import Session, Task, now
from app.workflow.orchestrator import run_workflow

log = logging.getLogger(__name__)
lock = threading.Lock()
pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="agentflow")
ACTIVE = ("queued", "running")


def serialize(task: Task, detail=False):
    result = {key: getattr(task, key) for key in
              ("id", "goal", "status", "stage", "created_at", "updated_at", "mode",
               "model", "rounds", "calls", "elapsed_ms", "score", "error")}
    if detail:
        result.update(report=task.report, review=task.review,
                      sources=json.loads(task.sources), events=json.loads(task.events), plan=json.loads(task.plan))
    return result


def record(task_id, stage, message, event_type=None, duration_ms=None, **changes):
    with Session.begin() as db:
        task = db.get(Task, task_id)
        if task is None:
            return
        events = json.loads(task.events)
        events.append({"stage": stage, "message": message, "at": now(), "type": event_type, "duration_ms": duration_ms})
        task.events = json.dumps(events[-100:], ensure_ascii=False)
        task.stage, task.updated_at = stage, now()
        for key, value in changes.items():
            setattr(task, key, json.dumps(value, ensure_ascii=False) if key in {"sources", "plan"} else value)


def execute(task_id, goal, evidence=""):
    start = time.monotonic()
    try:
        record(task_id, "queued", "Workflow started.", status="running")
        result = run_workflow(goal, lambda stage, message, **changes: record(task_id, stage, message, **changes), evidence=evidence)
        approved = result["approved"]
        record(task_id, "complete", "Structural checks passed." if approved else "Evidence or review checks remain incomplete; draft retained.",
               status="completed" if approved else "unapproved", report=result["report"], review=result["feedback"],
               rounds=result["rounds"], calls=result["calls"], score=result["score"], elapsed_ms=int((time.monotonic()-start)*1000))
    except Exception:
        # Avoid logging exception contents, which may include private prompts or upstream data.
        log.error("Workflow %s encountered an unexpected error.", task_id)
        record(task_id, "failed", "Workflow stopped.", status="failed",
               error="An unexpected error interrupted the workflow. Please retry or check the server configuration.",
               elapsed_ms=int((time.monotonic()-start)*1000))


def start(user_id, goal, evidence=""):
    with lock:
        with Session.begin() as db:
            count = db.scalar(select(func.count()).select_from(Task).where(Task.status.in_(ACTIVE)))
            own_count = db.scalar(select(func.count()).select_from(Task).where(Task.user_id == user_id, Task.status.in_(ACTIVE)))
            if own_count:
                raise HTTPException(409, "You already have an active task. Wait for it to finish.")
            if count >= settings.max_jobs:
                raise HTTPException(503, "The workflow queue is full. Please retry later.")
            task = Task(id=str(uuid4()), user_id=user_id, goal=goal,
                        mode="offline", model="Local evidence engine")
            db.add(task)
            db.flush()
            response = serialize(task, detail=True)
        try:
            pool.submit(execute, task.id, goal, evidence)
        except RuntimeError:
            record(task.id, "failed", "Worker unavailable.", status="failed", error="Please restart the local server and retry.")
            raise HTTPException(503, "Worker unavailable. Please restart the local server.")
        return response


def interrupt_stale():
    with Session.begin() as db:
        db.execute(update(Task).where(Task.status.in_(ACTIVE)).values(
            status="failed", stage="failed", error="The server restarted before this task finished. Please retry.", updated_at=now()))
