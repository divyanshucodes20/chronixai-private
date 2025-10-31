from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from starlette.middleware.sessions import SessionMiddleware

from chronix.config import DB_URI_ASYNC, IS_DEV
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.routes.auth import router as auth_router
from chronix.routes.dev_dashboard import router as dev_dashboard_router
from chronix.routes.dev_refresh import router as dev_refresh_router
from chronix.routes.export import router as export_router
from chronix.routes.feedback import router as feedback_router
from chronix.routes.org_connect import router as org_connect_router
from chronix.routes.org_dashboard import router as org_dashboard_router
from chronix.routes.org_dev_refresh import router as org_dev_refresh_router
from chronix.routes.org_repo_stats import router as org_repo_stats_router
from chronix.routes.repo_stats import router as repo_stats_router


def create_app():

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if DB_URI_ASYNC:
            log.info("Initializing db_manager")
            db_manager.init(DB_URI_ASYNC)
        yield

    app = FastAPI(lifespan=lifespan, default_response_class=ORJSONResponse)

    app.add_middleware(SessionMiddleware, secret_key="supersecret")
    if IS_DEV:
        allowed_origins = ["http://localhost:8080"]
    else:
        allowed_origins = ["https://www.chronixai.dev"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization", "Content-Type", "Access-Control-Allow-Origin",
            "X-PAT-Token"
        ],
    )

    init_app(app)

    return app


def init_app(app: FastAPI):
    routers = [
        auth_router, dev_refresh_router, dev_dashboard_router,
        repo_stats_router, feedback_router, org_connect_router,
        org_dashboard_router, org_repo_stats_router, org_dev_refresh_router,
        export_router
    ]
    for router in routers:
        app.include_router(router)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return ORJSONResponse(status_code=exc.status_code,
                              content={"error": exc.detail})

    @app.exception_handler(Exception)
    async def exception_handler(request: Request, exc: Exception):
        log.exception("Unhandled exception", exc_info=exc)
        return ORJSONResponse(status_code=500,
                              content={"error": "Internal Server Error"})


app = create_app()

if __name__ == '__main__':
    import os

    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
