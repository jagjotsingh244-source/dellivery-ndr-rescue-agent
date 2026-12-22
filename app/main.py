"""Connects the boxes. No rules live here."""
from fastapi import FastAPI

from app.foundation.keys_and_switches import read_settings

settings = read_settings()  # stops here if a key is missing
app = FastAPI(title="Dellivery NDR Rescue", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
def home():
    return {"app": "Dellivery NDR Rescue"}


@app.get("/health")
def health():
    """The outside alarm calls this. No answer means the agent is offline."""
    return {"ok": True}
