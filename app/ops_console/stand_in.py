"""Stand-in for the test shipment button: always the same reason, in English. Step 5 replaces it."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from app.conversation import stages
from app.foundation.keys_and_switches import read_settings
from app.intake import open_case
from app.timeline.one_file import open_file
from app.tms_client.retry import TmsSaidNo, call

router = APIRouter()


@router.post("/test-chat")
def test_chat():
    try:
        failed = call(read_settings().tms_key, "POST", "/v1/sandbox/ndr",
                      {"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Test"})
    except (TmsSaidNo, OSError):
        raise HTTPException(503, "The TMS did not answer. Please try again.") from None
    with open_file() as db:
        case = open_case.open_case(db, failed, test=True)
    stages.start(case.id)
    return RedirectResponse(f"/c/{case.id}", status_code=303)
