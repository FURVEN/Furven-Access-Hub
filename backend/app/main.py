import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import access, admin, auth, me
from app.seed import seed

logging.basicConfig(level=logging.INFO)

settings = get_settings()


# Development fallbacks shipped in config.py / .env.example / docker-compose.yml.
_DEV_JWT_SECRETS = {"change-me-in-production", "dev-only-secret-change-me"}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    if settings.jwt_secret in _DEV_JWT_SECRETS:
        logging.getLogger(__name__).warning(
            "JWT_SECRET is a known development default. Anyone can forge login "
            "tokens with it - set a strong, unique JWT_SECRET before deploying."
        )
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(
    title=settings.app_name,
    description="Lightweight authentication, authorization, and license-based access hub.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(admin.router)
app.include_router(access.router)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
