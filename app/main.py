"""Connects the boxes. No rules live here."""
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.channels import test_door, web_chat
from app.foundation.keys_and_switches import read_settings
from app.ops_console import stand_in as ops_console

read_settings()  # stops here if a key is missing
app = FastAPI(title="Dellivery NDR Rescue", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(ops_console.router)
app.include_router(web_chat.router)
app.include_router(test_door.router)


@app.exception_handler(RequestValidationError)
def wrong_format(request, error):
    """The default answer repeats what was sent, and that could include a key."""
    return JSONResponse({"detail": "This request is not in the right format."}, 422)


@app.get("/health")
def health():
    """The outside alarm calls this. No answer means the agent is offline."""
    return {"ok": True}
