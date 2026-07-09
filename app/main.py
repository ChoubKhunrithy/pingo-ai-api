from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.seed import seed_scenarios
from app.db.session import SessionLocal, engine
from app import models  # noqa: F401  (ensures models are registered on Base.metadata)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables (use Alembic migrations in production instead)
    Base.metadata.create_all(bind=engine)

    # Seed reference data
    db = SessionLocal()
    try:
        seed_scenarios(db)
    finally:
        db.close()

    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for Pingo AI — an AI-powered language learning app.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this to your app's domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Health"])
def root():
    return {"app": settings.APP_NAME, "status": "running", "docs": "/docs"}


@app.get("/health", tags=["Health"])
def health_check():
    return JSONResponse({"status": "ok"})
