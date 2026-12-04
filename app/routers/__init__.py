"""Router registry. To add a feature: create app/routers/<feature>.py exposing `router`, then add it below."""
from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    # from app.routers import auth, modules, papers
    # app.include_router(auth.router)
    pass
