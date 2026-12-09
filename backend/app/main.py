import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from .settings import get_cors_origins, get_frontend_dist_dir, load_app_env

load_app_env()

from seed_data import seed_initial_data
from .database import Base, SessionLocal, engine
from .routers import (
    attendance,
    auth,
    config,
    documents,
    grades,
    signups,
    tasks,
    users,
    workloads,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="高校实习管理系统 API",
    description="基于 FastAPI + Vue 3 的高校毕业设计与实习过程管理系统",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(tasks.router)
app.include_router(signups.router)
app.include_router(documents.router)
app.include_router(attendance.router)
app.include_router(grades.router)
app.include_router(workloads.router)
app.include_router(config.router)

FRONTEND_DIST = get_frontend_dist_dir()
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if full_path:
            target = (FRONTEND_DIST / full_path).resolve()
            if str(target).startswith(str(FRONTEND_DIST.resolve())) and target.is_file():
                return FileResponse(str(target))
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend build not found")
