from collections import deque
from contextlib import asynccontextmanager
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import DUMMY_HASH, csrf, current_user, hash_password, issue_session, logout, valid_email, verify_password
from app.config import settings
from app.database import Session, Task, User, initialize
from app.jobs import ACTIVE, interrupt_stale, serialize, start
from app.tools.pdf_generator import make_pdf


@asynccontextmanager
async def lifespan(_app):
    initialize()
    interrupt_stale()
    yield


app = FastAPI(title="AgentFlow AI", version="2.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=settings.root / "static"), name="static")
auth_lock = Lock()
attempts = deque()


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80)


class Goal(BaseModel):
    goal: str = Field(min_length=8, max_length=2500)
    evidence: str = Field(default="", max_length=12000)


def auth_budget(request):
    ip = request.client.host if request.client else "unknown"
    with auth_lock:
        time = monotonic()
        while attempts and time - attempts[0][0] > 60:
            attempts.popleft()
        if len(attempts) >= 300 or sum(address == ip for _, address in attempts) >= 20:
            raise HTTPException(429, "Too many sign-in attempts. Please wait a minute.")
        attempts.append((time, ip))


def profile(user):
    return {"id": user.id, "email": user.email, "name": user.name}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(settings.root / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"demo": True, "web": False, "model": "Local evidence engine", "review_rounds": settings.review_rounds, "configured": True}


@app.post("/api/register", dependencies=[Depends(csrf)])
def register(body: Registration, request: Request, response: Response):
    auth_budget(request)
    email, name = body.email.strip().lower(), body.name.strip()
    if not valid_email(email) or not name:
        raise HTTPException(422, "Enter a valid email and name.")
    user = User(id=str(uuid4()), name=name, email=email, password=hash_password(body.password))
    try:
        with Session.begin() as db:
            db.add(user)
    except IntegrityError:
        raise HTTPException(409, "This email is already registered.") from None
    issue_session(user, response)
    return profile(user)


@app.post("/api/login", dependencies=[Depends(csrf)])
def login(body: Credentials, request: Request, response: Response):
    auth_budget(request)
    with Session() as db:
        user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
        valid = verify_password(body.password, user.password if user else DUMMY_HASH)
        if not user or not valid:
            raise HTTPException(401, "Invalid email or password.")
    issue_session(user, response)
    return profile(user)


@app.post("/api/logout", dependencies=[Depends(csrf)])
def signout(request: Request, response: Response):
    logout(request, response)
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return profile(user)


def owned(db, task_id, user_id):
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    if not task:
        raise HTTPException(404, "Task not found.")
    return task


@app.get("/api/tasks")
def tasks(user=Depends(current_user)):
    with Session() as db:
        rows = db.scalars(select(Task).where(Task.user_id == user.id).order_by(Task.created_at.desc()).limit(100)).all()
        return [serialize(t) for t in rows]


@app.post("/api/tasks", status_code=202, dependencies=[Depends(csrf)])
def create_task(body: Goal, user=Depends(current_user)):
    goal = body.goal.strip()
    if len(goal) < 8:
        raise HTTPException(422, "Describe the goal in at least 8 characters.")
    return start(user.id, goal, body.evidence)


@app.get("/api/tasks/{task_id}")
def task_detail(task_id: str, user=Depends(current_user)):
    with Session() as db:
        return serialize(owned(db, task_id, user.id), detail=True)


@app.delete("/api/tasks/{task_id}", dependencies=[Depends(csrf)])
def remove_task(task_id: str, user=Depends(current_user)):
    with Session.begin() as db:
        task = owned(db, task_id, user.id)
        if task.status in ACTIVE:
            raise HTTPException(409, "An active task cannot be deleted.")
        db.delete(task)
    return {"ok": True}


@app.get("/api/tasks/{task_id}/pdf")
def export(task_id: str, user=Depends(current_user)):
    with Session() as db:
        task = owned(db, task_id, user.id)
        if task.status in ACTIVE or not task.report:
            raise HTTPException(409, "No report is available yet.")
        data = make_pdf(serialize(task, detail=True))
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="agentflow-report.pdf"'})
