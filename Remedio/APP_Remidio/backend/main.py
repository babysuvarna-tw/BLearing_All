from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db.session import create_tables
from api.routes import upload, accounts, repos, remediation


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    create_tables()
    yield


app = FastAPI(
    title="Remidio API",
    description="AI-driven vulnerability remediation pipeline",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, prefix="/api", tags=["Upload"])
app.include_router(accounts.router, prefix="/api", tags=["Accounts"])
app.include_router(repos.router, prefix="/api", tags=["Repositories"])
app.include_router(remediation.router, prefix="/api", tags=["Remediation"])


@app.get("/health")
def health():
    return {"status": "ok", "service": "remidio-api"}
