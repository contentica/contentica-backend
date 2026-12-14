from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from .config import DatabaseSettings, LearningSettings
from .db import Db
from .peers import Peers


def create_service(title: str, settings: DatabaseSettings, *routers: APIRouter) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(
            settings.database_url.get_secret_value(),
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        try:
            if isinstance(settings, LearningSettings):
                with httpx.Client(timeout=3, trust_env=False) as http:
                    app.state.peers = Peers(http, settings)
                    yield
            else:
                yield
        finally:
            engine.dispose()

    app = FastAPI(title=title, version="2.0.0", lifespan=lifespan, redirect_slashes=False)
    app.state.settings = settings
    for router in routers:
        app.include_router(router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": issue["loc"], "msg": issue["msg"], "type": issue["type"]}
            for issue in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.get("/health", tags=["system"], responses={503: {"description": "PostgreSQL unavailable"}})
    def health(db: Db):
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return {"status": "ok"}

    return app
