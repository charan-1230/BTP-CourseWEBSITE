"""Router registry. To add a feature: create app/routers/<feature>.py exposing `router`, then add it below."""
from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    from app.routers import auth, users

    app.include_router(auth.router)
    app.include_router(users.router)
    # from app.routers import modules, papers  ... one include_router line per feature
