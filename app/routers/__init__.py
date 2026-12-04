"""Router registry. To add a feature: create app/routers/<feature>.py exposing `router`, then add it below."""
from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    from app.routers import auth, collaboration, discussions, modules, papers, proposals, submissions, term_papers, users

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(modules.router)
    app.include_router(papers.router)
    app.include_router(discussions.router)
    app.include_router(submissions.router)
    app.include_router(proposals.router)
    app.include_router(term_papers.router)
    app.include_router(collaboration.router)
