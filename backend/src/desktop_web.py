"""Loopback-only browser interface to the single-user desktop runner."""
import asyncio
import json
import re
import shutil
import sqlite3
import tempfile
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask

from .desktop import run
from . import desktop_gemini
from .ai_catalog import CatalogError

OUTPUT = Path(__file__).resolve().parents[2] / "desktop-output"
ADDRESS = "127.0.0.1:8766"
ORIGIN = "http://" + ADDRESS
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
busy = asyncio.Lock()
last_error = ""


@app.middleware("http")
async def local_only(request, call_next):
    if request.headers.get("host") != ADDRESS or (
        request.method == "POST" and request.headers.get("origin") != ORIGIN
    ):
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("desktop.html"))


@app.get("/model-settings")
def model_settings():
    key, model = desktop_gemini.config()
    return {"has_key":bool(key), "model":model}


@app.post("/model-settings/{action}")
async def configure_model(action: str, request: Request):
    if action not in {"discover","save"}:
        raise HTTPException(404)
    raw = bytearray()
    async for block in request.stream():
        raw.extend(block)
        if len(raw)>8192:
            raise HTTPException(413)
    try:
        body = json.loads(raw)
        stored_key, selected = desktop_gemini.config()
        new_key = body.get("key") or ""
        if not isinstance(new_key,str) or len(new_key)>4096:
            raise ValueError()
        key = new_key.strip() or stored_key
        choices = [item["id"] for item in await desktop_gemini.models(key)]
        if action == "save":
            selected = body.get("model")
            if selected not in choices:
                raise HTTPException(400,"Choose a model listed for this key.")
            # Retain a key override only if explicitly supplied or previously saved.
            override = new_key.strip() or (json.loads(desktop_gemini.SETTINGS.read_text(encoding="utf-8")).get("key")
                                           if desktop_gemini.SETTINGS.exists() else None)
            desktop_gemini.save(override, selected)
        return {"models":choices, "model":selected}
    except CatalogError as exc:
        raise HTTPException(400,str(exc)) from None
    except (ValueError,AttributeError):
        raise HTTPException(400,"Invalid settings.") from None


@app.get("/status")
def status():
    history = OUTPUT / "history.sqlite3"
    jobs = []
    if history.is_file():
        with sqlite3.connect(history) as db:
            rows = db.execute("SELECT id,status,clips FROM jobs ORDER BY rowid DESC LIMIT 30").fetchall()
        for job, state, clips in rows:
            jobs.append({"id":job, "status":state, "clips":[Path(p).name for p in json.loads(clips)]})
    return {"busy":busy.locked(), "error":last_error, "jobs":jobs}


@app.get("/clips/{job}/{name}")
def clip(job: str, name: str):
    if not re.fullmatch("[a-f0-9]{32}",job) or not re.fullmatch(r"clip-[1-9]\d*\.mp4",name):
        raise HTTPException(404)
    path = OUTPUT / job / name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="video/mp4")


@app.post("/generate")
async def generate(request: Request):
    global last_error
    if busy.locked():
        raise HTTPException(409,"A video is already processing.")
    await busy.acquire()
    scratch = None
    try:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        limit = 8_000_000_000
        if request.headers.get("content-type") == "application/octet-stream":
            scratch = tempfile.TemporaryDirectory(dir=OUTPUT)
            source = str(Path(scratch.name) / "upload.mp4")
            limit = min(limit, max(0, shutil.disk_usage(OUTPUT).free - 1024**3))
            size = 0
            with open(source,"wb") as f:
                async for block in request.stream():
                    size += len(block)
                    if size > limit:
                        raise HTTPException(413,"Upload exceeds the available disk space or 8 GB limit.")
                    f.write(block)
            if not size:
                raise HTTPException(400,"Choose a video file.")
        else:
            raw = bytearray()
            async for block in request.stream():
                if len(raw) + len(block) > 4096:
                    raise HTTPException(400,"URL too long.")
                raw.extend(block)
            source = raw.decode("utf-8").strip()
            u = urlsplit(source)
            if u.scheme not in {"https","http"} or u.hostname not in {"youtube.com","www.youtube.com","m.youtube.com","youtu.be"}:
                raise HTTPException(400,"Enter a YouTube URL.")
        last_error = ""
    except BaseException:
        busy.release()
        if scratch:
            scratch.cleanup()
        raise

    async def process():
        global last_error
        try:
            await asyncio.to_thread(run, [source], OUTPUT, request.query_params.get("ai")=="1")
        except desktop_gemini.GeminiError as exc:
            last_error = str(exc)
        except Exception as exc:
            last_error = f"Generation failed ({type(exc).__name__}). Check the source or try a local video file."
        finally:
            busy.release()
            if scratch:
                scratch.cleanup()
    return Response(status_code=202, background=BackgroundTask(process))


if __name__ == "__main__":
    import threading
    threading.Timer(1, lambda: webbrowser.open(ORIGIN)).start()
    uvicorn.run(app, host="127.0.0.1", port=8766)
