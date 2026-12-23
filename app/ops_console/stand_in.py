"""Stand-in for the Ops console: a plain list and a button for a test chat. Step 5 replaces it."""
from html import escape

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from app.conversation import stages
from app.foundation.keys_and_switches import read_settings
from app.intake import open_case, start_in_time
from app.timeline.one_file import open_file
from app.tms_client.retry import TmsSaidNo, call
from app.write_back.give_up import needs_a_person

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def home():
    with open_file() as db:
        stuck = {case: f"needs a person: {why}" for case, why in needs_a_person(db).items()}
        rows = [(c["awb"], c["brand"], c["reason"], stuck.get(c["id"], c["stage"]), "late" * start_in_time.is_late(c))
                for c in db.execute("SELECT * FROM cases ORDER BY rowid DESC LIMIT 50")]
    lines = "".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Dellivery NDR Rescue</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{{font:16px/1.5 system-ui;max-width:760px;margin:32px auto;padding:0 16px}}td,th{{text-align:left;padding:6px 12px 6px 0}}div{{overflow-x:auto}}</style><h1>Dellivery NDR Rescue</h1>
<p>Start a test chat to play a customer whose delivery failed.</p><form method="post" action="/test-chat"><button>Start a test chat</button></form><h2>Cases</h2>
<div><table><tr><th>Shipment<th>Brand<th>Reason<th>Stage<th>Started</tr>{lines}</table></div></html>"""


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
