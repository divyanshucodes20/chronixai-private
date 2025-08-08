from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from starlette.middleware.sessions import SessionMiddleware

from chronix.config import DB_URI_ASYNC
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.routes.auth import router as auth_router
from chronix.routes.dev_dashboard import router as dev_dashboard_router
from chronix.routes.dev_refresh import router as dev_refresh_router
from chronix.routes.repo_stats import router as repo_stats_router
from chronix.utils.cron import start_cron_jobs


def create_app():

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if DB_URI_ASYNC:
            log.info("Initializing db_manager")
            db_manager.init(DB_URI_ASYNC)

        start_cron_jobs()
        yield

    app = FastAPI(lifespan=lifespan, default_response_class=ORJSONResponse)

    app.add_middleware(SessionMiddleware, secret_key="supersecret")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8080", "https://chronixai.dev",
            "https://www.chronixai.dev"
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization", "Content-Type", "Access-Control-Allow-Origin"
        ],
    )

    init_app(app)

    return app


def init_app(app: FastAPI):
    routers = [
        auth_router,
        dev_refresh_router,
        dev_dashboard_router,
        repo_stats_router,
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
    import uvicorn
    uvicorn.run("main:app", host="localhost", port=5000, reload=True)
