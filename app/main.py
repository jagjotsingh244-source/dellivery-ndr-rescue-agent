"""Connects the boxes. No rules live here."""
from fastapi import FastAPI

app = FastAPI(title="Dellivery NDR Rescue", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
def home():
    return {"app": "Dellivery NDR Rescue"}


@app.get("/health")
def health():
    """The outside alarm calls this. No answer means the agent is offline."""
    return {"ok": True}
