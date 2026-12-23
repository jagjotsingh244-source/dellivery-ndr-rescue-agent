"""Fake TMS: copies the real one, and fails on purpose in the ways the real one can.

The real one lost no answer in 60 writes, so it can't show us that our retries are safe.
test_fake_tms.py asks both the same questions, so the copy can't quietly drift away from the real one.
Not copied, because nothing uses them: webhooks.
"""
import json
import random
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SERVED = {"400013", "560034"}
INDIA = timezone(timedelta(hours=5, minutes=30))


class No(Exception):
    def __init__(self, status, code, message):
        self.status, self.answer = status, {"error": {"code": code, "message": message}}


class FakeTms:
    def __init__(self, seed=1):
        self.down = False      # every call fails
        self.errors = 0        # this many calls fail before any work is done
        self.lost = 0          # this many calls do the work, but the answer never arrives
        self.error_rate = 0.0  # the same two, by chance
        self.lost_rate = 0.0
        self.calls_a_minute = 30
        self.now = lambda: datetime.now(INDIA)  # full_journey.py sets a fixed day
        self.served = set(SERVED)
        self.keys = set()      # every key we were called with
        self.bookings = []     # every booking made, as (shipment, date, slot)
        self.shipments, self.failures = {}, []
        self._answers, self._calls = {}, defaultdict(list)
        self._chance, self._lock = random.Random(seed), threading.RLock()

    def add(self, awb=None, reason="CUSTOMER_NOT_REACHABLE", language="en", name="Asha Test"):
        awb = awb or f"DLVF{len(self.failures):05}"
        address = {"line1": "1 Test Road", "city": "Mumbai", "pincode": "400013"}
        failure = {"ndr_id": f"NDR{len(self.failures):05}", "awb": awb, "brand": "Plum", "reason_code": reason,
                   "courier_remark": "test", "attempt_no": 1,
                   "attempted_at": self.now().isoformat(timespec="seconds"),
                   "payment_mode": "COD", "cod_amount": 499, "address": address, "items": [],
                   "customer": {"name": name, "phone": "PHONE", "preferred_language": language}}
        self.failures.append(failure)
        self.shipments[awb] = {"awb": awb, "status": "NDR", "next_attempt": None, "address": dict(address),
                               "payment_mode": "COD", "payment_link": None, "opted_out": False, "timeline": []}
        return failure

    def answer(self, method, url, key, ticket, body):
        """(status, answer, headers), or None when the answer gets lost."""
        with self._lock:
            self.keys.add(key)
            wait = self._too_many(key)
            if wait:
                return *_no(429, "RATE_LIMITED", "Too many requests"), {"Retry-After": str(wait)}
            broken = 500, {"error": {"code": "INTERNAL", "message": "Upstream timeout"}}, {}
            if self.down or self._happens("errors"):
                return broken
            try:
                status, answer = self._work(method, urlsplit(url), key, ticket, body)
            except No as no:
                return no.status, no.answer, {}
            if self._happens("lost"):
                return self._chance.choice([None, broken])  # silence, or an error although it worked
            return status, answer, {}

    def _happens(self, trouble):
        left = getattr(self, trouble)
        if left:
            setattr(self, trouble, left - 1)
            return True
        return self._chance.random() < getattr(self, {"errors": "error_rate", "lost": "lost_rate"}[trouble])

    def _too_many(self, key):
        now = time.monotonic()
        calls = self._calls[key] = [t for t in self._calls[key] if t > now - 60]
        if self.calls_a_minute and len(calls) >= self.calls_a_minute:
            return int(calls[0] + 60 - now) + 1
        calls.append(now)

    def _work(self, method, url, key, ticket, body):
        if key in ("", "Bearer ", "Bearer bad"):
            raise No(401, "UNAUTHORIZED", "Missing or invalid API key")
        parts = url.path.strip("/").split("/")[1:]
        if method == "GET" and parts == ["ndr"]:
            return 200, self._list({name: values[0] for name, values in parse_qs(url.query).items()})
        if method == "GET" and parts[0] == "pincodes":
            return 200, {"pincode": parts[1], "valid": _six_digits(parts[1]), "serviceable": parts[1] in self.served}
        if method == "POST" and parts == ["sandbox", "ndr"]:
            return 201, self.add(None, body["reason_code"], body["language"], body["customer_name"])
        if parts[0] != "shipments":
            raise No(404, "NOT_FOUND", "No such route")
        shipment = self.shipments.get(parts[1])
        if shipment is None:
            raise No(404, "NOT_FOUND", "No such shipment")
        if method == "GET":
            return 200, shipment
        if ticket and (key, ticket) in self._answers:
            return 200, self._answers[key, ticket]  # seen before: the old answer, and nothing changes
        action = {"reattempt": self._reattempt, "address": self._address, "payment-mode": self._prepaid,
                  "rto": self._return, "opt-out": self._opt_out}.get(parts[2])
        if action is None:
            raise No(404, "NOT_FOUND", "Unknown action")
        if shipment["opted_out"]:
            raise No(409, "OPTED_OUT", "Customer opted out of messages")
        action(shipment, body)
        answer = json.loads(json.dumps({k: v for k, v in shipment.items() if k != "timeline"}))
        if ticket:
            self._answers[key, ticket] = answer
        return 200, answer

    def _list(self, ask):
        found = self.failures
        if "awb" in ask:
            found = [f for f in found if f["awb"] == ask["awb"]]
        if "status" in ask:
            found = [f for f in found if (self.shipments[f["awb"]]["status"] == "NDR") == (ask["status"] == "open")]
        page, size = int(ask.get("page", 1)), min(int(ask.get("per_page", 50)), 50)
        return {"data": found[(page - 1) * size:page * size], "page": page, "per_page": size, "total": len(found),
                "next_page": page + 1 if page * size < len(found) else None}

    def _reattempt(self, shipment, body):
        today = self.now().date()
        first, last = today.isoformat(), (today + timedelta(days=3)).isoformat()
        day = str(body.get("date"))
        if first <= day <= last and date.fromisoformat(day).weekday() == 6:
            raise No(422, "SUNDAY", "No deliveries on Sunday")
        if not first <= day <= last:
            raise No(422, "BAD_DATE", f"date must be between {first} and {last}")
        if body.get("slot") not in ("morning", "afternoon", "evening"):
            raise No(422, "BAD_SLOT", "slot must be morning, afternoon or evening")
        shipment.update(status="REATTEMPT_SCHEDULED", next_attempt={"date": day, "slot": body["slot"]})
        shipment["timeline"].append({"event": "REATTEMPT_SCHEDULED", "detail": f"{day} {body['slot']}"})
        self.bookings.append((shipment["awb"], day, body["slot"]))

    def _address(self, shipment, body):
        if not body.get("line1"):
            raise No(422, "BAD_ADDRESS", "line1 is required")
        if not _six_digits(str(body.get("pincode"))):
            raise No(422, "BAD_PINCODE", "pincode must be 6 digits")
        if body["pincode"] not in self.served:
            raise No(422, "NOT_SERVICEABLE", "We do not deliver to this pincode")
        shipment["address"] = {name: body[name] for name in ("line1", "landmark", "city", "pincode") if name in body}
        shipment["timeline"].append({"event": "ADDRESS_UPDATED", "detail": body["pincode"]})

    def _prepaid(self, shipment, body):
        """The case stays open, with no delivery date. The customer pays with the link."""
        if body.get("mode") != "prepaid":
            raise No(422, "BAD_MODE", "mode must be prepaid")  # a guess: we never asked the real one this
        link = "https://pay.dellivery.example/" + shipment["awb"]
        shipment.update(payment_mode="PREPAID_PENDING", payment_link=link)
        shipment["timeline"].append({"event": "PAYMENT_LINK_SENT", "detail": link})

    def _return(self, shipment, body):
        """Back to the seller. The real one still accepts a booking after this, so this one does too."""
        shipment.update(status="RTO_CONFIRMED")
        shipment["timeline"].append({"event": "RTO_CONFIRMED", "detail": body.get("reason", "")})

    def _opt_out(self, shipment, body):
        shipment["opted_out"] = True
        shipment["timeline"].append({"event": "OPTED_OUT", "detail": ""})


def _no(status, code, message):
    no = No(status, code, message)
    return no.status, no.answer


def _six_digits(pincode):
    return len(pincode) == 6 and pincode.isdecimal()


def serve(tms):
    """Puts the fake on a real port, so our code talks to it over the network. Returns the server."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")
            answer = tms.answer(self.command, self.path, self.headers.get("Authorization", ""),
                                self.headers.get("Idempotency-Key"), body)
            if answer is None:
                self.close_connection = True  # the line goes dead
                return
            status, reply, headers = answer
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())
        do_GET = do_POST

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        request_queue_size = 100

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=[0.05], daemon=True).start()
    return server
