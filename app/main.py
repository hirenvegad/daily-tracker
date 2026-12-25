from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models
from .config import settings
from .database import Base, engine
from .routers import activities, auth, entries, export, goals, habits

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Daily Tracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(habits.router)
app.include_router(activities.router)
app.include_router(entries.router)
app.include_router(goals.router)
app.include_router(export.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
