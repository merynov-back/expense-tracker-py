from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.categories.router import router as categories_router
from app.core.config import get_database_url
from app.core.db import (
    TransactionRunner,
    check_database,
    create_engine,
    create_sessionmaker,
)
from app.core.errors import register_error_handler
from app.core.health import router as health_router
from app.core.log import configure_logging
from app.core.middleware import BusinessProcessMiddleware
from app.expenses.router import router as expenses_router
from app.users.router import router as users_router
from app.users.service import create_authenticator


def create_app(database_url: str | None = None) -> FastAPI:
    configure_logging()
    url = database_url or get_database_url()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(url)
        try:
            await check_database(engine)
            runner = TransactionRunner(create_sessionmaker(engine))
            app.state.transaction_runner = runner
            app.state.authenticator = create_authenticator(runner)
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Campaign Expense Tracker API", lifespan=lifespan)
    app.add_middleware(BusinessProcessMiddleware)
    register_error_handler(app)

    app.include_router(health_router)
    app.include_router(users_router)
    app.include_router(categories_router)
    app.include_router(expenses_router)
    return app


app = create_app()
