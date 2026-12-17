from fastapi import FastAPI

from app.categories.repository import CategoriesRepository
from app.categories.router import router as categories_router
from app.categories.service import CategoriesService
from app.core.errors import register_error_handler
from app.core.log import configure_logging
from app.core.middleware import BusinessProcessMiddleware
from app.expenses.repository import ExpensesRepository
from app.expenses.router import router as expenses_router
from app.expenses.service import ExpensesService
from app.seed import seed_categories, seed_expenses, seed_users
from app.users.repository import UsersRepository
from app.users.router import router as users_router
from app.users.service import UsersService


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="Campaign Expense Tracker API")

    expenses_repository = ExpensesRepository(seed_expenses())
    # Temporary prototype adapter: expenses repository answers "has expenses"
    # for categories without categories importing expenses (import-linter).
    # In the DB version this is replaced by FK ON DELETE RESTRICT.
    categories_service = CategoriesService(
        CategoriesRepository(seed_categories()), usage=expenses_repository
    )
    app.state.users_service = UsersService(UsersRepository(seed_users()))
    app.state.categories_service = categories_service
    app.state.expenses_service = ExpensesService(
        expenses_repository, categories_service
    )

    app.add_middleware(BusinessProcessMiddleware)
    register_error_handler(app)

    app.include_router(users_router)
    app.include_router(categories_router)
    app.include_router(expenses_router)
    return app


app = create_app()
