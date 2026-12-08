from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, add_missing_columns, engine
from app.routers import tasks


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    add_missing_columns(engine)
    yield


app = FastAPI(
    title="Task API",
    description="A simple REST API for managing tasks.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(tasks.router)
