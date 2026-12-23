"""Clear errors: turns the TMS's codes into a reason the chat can act on.

A real no is never asked again, because the answer won't change. The customer has to give us
something else, such as a pincode the courier does deliver to.
"""
REASONS = {
    "NOT_SERVICEABLE": "pincode_not_served",
    "BAD_PINCODE": "pincode_wrong",
    "BAD_ADDRESS": "address_incomplete",
    "BAD_DATE": "slot_not_allowed",
    "SUNDAY": "slot_not_allowed",
    "BAD_SLOT": "slot_not_allowed",
    "OPTED_OUT": "opted_out",
    "NOT_FOUND": "no_such_shipment",
    "UNAUTHORIZED": "key_not_working",
    "RATE_LIMITED": "no_answer",
    "INTERNAL": "no_answer",
}


def reason(problem):
    """`problem` is what retry.call raised. A code we don't know is "unknown", never a guess."""
    status = getattr(problem, "status", None)
    if status is None or status >= 500:
        return "no_answer"
    error = problem.answer.get("error") if isinstance(problem.answer, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    return REASONS.get(code, "unknown")
