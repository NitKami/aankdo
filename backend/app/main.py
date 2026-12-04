"""Aankdo API: FastAPI app that also serves the built React frontend."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .routers import ai, auth, data

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Aankdo API", version="1.0.0", description="AI data analyst for small businesses", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],  # Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(data.router)
app.include_router(ai.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"ai_enabled": settings.ai_enabled, "model": settings.model}


# index.html must always be rechecked, or a returning visitor's browser can keep an old copy
# that points at asset files a newer deploy has removed (a blank page). The files in /assets
# have a content hash in their names, so they can be cached forever.
NO_CACHE = {"Cache-Control": "no-cache"}


class ImmutableStatic(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


# Serve the React build (in Docker the build is copied to backend/static)
if (settings.static_dir / "index.html").exists():
    app.mount("/assets", ImmutableStatic(directory=settings.static_dir / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = settings.static_dir / full_path
        if full_path and candidate.is_file() and settings.static_dir in candidate.resolve().parents:
            return FileResponse(candidate, headers=NO_CACHE)
        return FileResponse(settings.static_dir / "index.html", headers=NO_CACHE)
