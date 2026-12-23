"""Connects the boxes. No rules live here."""
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.channels import test_door, voice_call, web_chat
from app.conversation import stages
from app.foundation.keys_and_switches import read_settings
from app.intake import timer
from app.ops_console import chat_and_timeline, light_the_path, live_list, new_test_shipment
from app.understand.count_cost import PRICES
from app.write_back.save_first import unfinished

if read_settings().ai_model not in PRICES:  # read_settings stops here if a key is missing
    raise SystemExit("AI_MODEL is not a model we know the price of. Fix it in the settings file.")


@asynccontextmanager
async def finish_old_work(app):
    """Before the first visitor, note what a restart interrupted. Then finish it on the side."""
    threading.Thread(target=stages.after_restart, args=[unfinished()], daemon=True).start()
    if read_settings().timer_on:
        threading.Thread(target=timer.keep_looking, daemon=True).start()
        threading.Thread(target=timer.keep_trying, daemon=True).start()
    yield


app = FastAPI(title="Dellivery NDR Rescue", lifespan=finish_old_work, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(live_list.router)
app.include_router(chat_and_timeline.router)
app.include_router(light_the_path.router)
app.include_router(new_test_shipment.router)
app.include_router(web_chat.router)
app.include_router(voice_call.router)
app.include_router(test_door.router)


@app.exception_handler(RequestValidationError)
def wrong_format(request, error):
    """The default answer repeats what was sent, and that could include a key."""
    return JSONResponse({"detail": "This request is not in the right format."}, 422)


@app.get("/health")
def health():
    """The outside alarm calls this. No answer means the agent is offline."""
    return {"ok": True}
