"""Router registry. To add a feature: create app/routers/<feature>.py exposing `router`, then add it below."""
from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    from app.routers import auth, discussions, modules, papers, submissions, users

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(modules.router)
    app.include_router(papers.router)
    app.include_router(discussions.router)
    app.include_router(submissions.router)
