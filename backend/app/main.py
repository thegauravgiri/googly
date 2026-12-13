from __future__ import annotations

import contextlib
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import engine, init_db
from app.routers import (
    assets,
    auth,
    chats,
    health,
    integrations_google,
    integrations_mcp,
    invites,
    kb,
    mcp_server,
    memories,
    references,
    search,
    settings as settings_router,
    skills,
    social_designs,
    spaces,
    team,
)
from app.security import GooglyError
from app.seed import run_seed
from app.services.firestore_sync import firestore_sync

logger = logging.getLogger("googly")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with contextlib.AsyncExitStack() as _stack:
        await init_db()
        if firestore_sync.enabled:
            await firestore_sync.hydrate_sqlite(engine)
        await run_seed()
        # --- Backend Engineer 2 Hook: Enter MCP session manager context here if mounted ---
        # e.g., await _stack.enter_async_context(googly_mcp.session_manager.run())
        yield
        await firestore_sync.close()


app = FastAPI(
    title="Googly — GDG Kathmandu Community AI Workspace API",
    version=settings.app_version,
    description=(
        "Authoritative FastAPI backend for Googly (GDG Kathmandu · DevFest Nepal 2026). "
        "Includes Knowledge Base, Skills Studio, Memory, References, Auth/RBAC, AI Chat, "
        "Social Studio, Google Docs OAuth2, and Bidirectional MCP."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(GooglyError)
async def googly_error_handler(_request: Request, exc: GooglyError) -> JSONResponse:
    body: dict[str, str] = {"detail": exc.detail}
    if exc.code:
        body["code"] = exc.code
    return JSONResponse(
        status_code=exc.status_code,
        content=body,
        headers=exc.headers,
    )


# --- Core Platform & Knowledge Domain Routers (Backend Engineer 1) ---
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(invites.router)
app.include_router(team.router)
app.include_router(settings_router.router)
app.include_router(spaces.router)
app.include_router(kb.router)
app.include_router(skills.router)
app.include_router(references.router)
app.include_router(memories.router)
app.include_router(search.router)

# --- AI, Integrations, Social Studio & MCP Routers (Backend Engineer 2) ---
app.include_router(assets.router)
app.include_router(chats.router)
app.include_router(integrations_google.router)
app.include_router(integrations_mcp.router)
app.include_router(social_designs.router)
app.include_router(mcp_server.router)
