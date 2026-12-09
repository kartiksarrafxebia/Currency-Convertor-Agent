from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from config import describe
from main import MAX_MESSAGE_LENGTH, ask_covertor, clean_answer, create_currency_covertor_agent, friendly_error

ROOT = Path(__file__).resolve().parent

app = FastAPI(title="Currency Converter Agent")
templates = Jinja2Templates(directory=ROOT / "templates")  # absolute path: works from any folder

# Browser tab id -> its chat. Each chat has its own lock, so one person's question never makes
# other people wait; only a second message from the *same* tab waits for the first to finish.
sessions: dict[str, dict] = {}
sessions_lock = threading.Lock()

_agent = None                    # built on the first question, so the page opens even without an API key
_agent_lock = threading.Lock()


def get_agent():
    global _agent
    with _agent_lock:
        if _agent is None:
            _agent = create_currency_covertor_agent()   # raises a clear error if the API key is missing
        return _agent


def session(session_id: str) -> dict:
    with sessions_lock:
        return sessions.setdefault(session_id, {"history": [], "lock": threading.Lock()})


class ChatIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)


class ResetIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)


@app.exception_handler(RequestValidationError)
def readable_validation_error(request: Request, exc: RequestValidationError):
    """Return one plain sentence instead of FastAPI's error list (the page shows `detail` as text)."""
    kinds = {(tuple(e.get("loc", ())), e.get("type")) for e in exc.errors()}
    if (("body", "message"), "string_too_long") in kinds:
        detail = f"Your message is too long. The limit is {MAX_MESSAGE_LENGTH} characters."
    elif (("body", "message"), "string_too_short") in kinds:
        detail = "Please type a question first."
    else:
        detail = "The request was not valid. Reload the page and try again."
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    """Render the chat page (templates/index.html)."""
    return templates.TemplateResponse(request, "index.html", {"max_length": MAX_MESSAGE_LENGTH})


@app.post("/api/chat")
def chat(req: ChatIn):
    message = req.message.strip()
    if not message:                          # only spaces: never sent to the agent
        return {"error": "Please type a question first."}
    s = session(req.session_id)
    with s["lock"]:
        try:
            answer, s["history"] = ask_covertor(get_agent(), s["history"], message)
        except Exception as e:
            return {"error": friendly_error(e)}
    return {"answer": clean_answer(answer)}


@app.get("/api/info")
def info():
    return {"model": describe()}


@app.post("/api/reset")
def reset(req: ResetIn):
    with sessions_lock:
        sessions.pop(req.session_id, None)
    return {"ok": True}
