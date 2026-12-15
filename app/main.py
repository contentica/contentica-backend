import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import re

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from . import activity, auth, catalog, collections, favorites, trajectories
from .config import GatewaySettings

PATH_PATTERN = re.compile(r"/[A-Za-z0-9._/-]+")
MAX_BODY_BYTES = 65_536
REQUEST_HEADERS = {"authorization", "accept", "content-type"}
RESPONSE_HEADERS = {"content-type", "www-authenticate", "allow"}


def create_gateway(settings: GatewaySettings | None = None) -> FastAPI:
    settings = settings or GatewaySettings()
    upstreams = {
        "identity": httpx.URL(str(settings.identity_url)),
        "catalog": httpx.URL(str(settings.catalog_url)),
        "learning": httpx.URL(str(settings.learning_url)),
    }
    route_services = {
        "auth": "identity",
        "users": "identity",
        "directions": "catalog",
        "materials": "catalog",
        "programs": "catalog",
        "favorites": "learning",
        "trajectories": "learning",
        "collections": "learning",
        "activity": "learning",
    }

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as http:
            app.state.http = http
            yield

    app = FastAPI(title="Контентика API", version="2.0.0", lifespan=lifespan, redirect_slashes=False)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/health", tags=["system"], responses={503: {"description": "One or more services unavailable"}})
    async def health(request: Request) -> JSONResponse:
        async def service_ready(url: httpx.URL) -> bool:
            try:
                response = await request.app.state.http.get(url.join("/health"), timeout=2)
                return response.status_code == 200
            except httpx.RequestError:
                return False

        ready = await asyncio.gather(*(service_ready(url) for url in upstreams.values()))
        states = {name: "ok" if status else "unavailable" for name, status in zip(upstreams, ready, strict=True)}
        status = "ok" if all(ready) else "unavailable"
        return JSONResponse({"status": status, "services": states}, status_code=200 if all(ready) else 503)

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
    async def forward(path: str, request: Request) -> Response:
        segments = path.split("/")
        service = route_services.get(segments[0])
        if service is None or any(part in {"", ".", ".."} for part in segments):
            raise HTTPException(404, "Маршрут не найден")
        if PATH_PATTERN.fullmatch(request.url.path) is None:
            raise HTTPException(404, "Маршрут не найден")

        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY_BYTES:
                raise HTTPException(413, "Запрос слишком большой")
            body.extend(chunk)

        url = upstreams[service].copy_with(path=request.url.path, query=request.scope["query_string"])
        headers = {key: value for key, value in request.headers.items() if key in REQUEST_HEADERS}
        try:
            upstream = await request.app.state.http.request(request.method, url, headers=headers, content=bytes(body))
        except httpx.RequestError:
            raise HTTPException(503, "Сервис временно недоступен") from None
        response_headers = {key: value for key, value in upstream.headers.items() if key in RESPONSE_HEADERS}
        return Response(upstream.content, status_code=upstream.status_code, headers=response_headers)

    def public_openapi() -> dict:
        if app.openapi_schema is None:
            routers = [auth.router, catalog.router, favorites.router, trajectories.router, collections.router, activity.router]
            routes = [*app.routes, *(route for router in routers for route in router.routes)]
            app.openapi_schema = get_openapi(title=app.title, version=app.version, routes=routes)
        return app.openapi_schema

    app.openapi = public_openapi
    return app


app = create_gateway()
