import logging

from fastapi import FastAPI

from app.api import admin,auth, dashboard, errors, webhooks
from app.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
get_settings()  # fail at startup, not on the first request, if config is missing

app = FastAPI(title="PR Sentinel", version="0.1.0")
errors.register(app)
app.include_router(webhooks.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"status": "ok"}
