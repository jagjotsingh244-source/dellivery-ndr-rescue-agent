"""Count the cost: what each AI call cost in rupees, for each chat and for today.

At the daily limit we stop asking the AI, and a person takes over. The day is India's day.
"""
from app.foundation import india_clock

# Google's list price in dollars for a million tokens (about 750,000 English words): what we send, what it writes.
PRICES = {"gemini-3.1-flash-lite": (0.25, 1.50),
          "gemini-3.5-flash-lite": (0.30, 2.50),
          "gemini-3.5-flash": (1.50, 9.00),
          "gemini-3.8-flash": (1.50, 7.50)}  # half of this until 31 Dec 2026
RUPEES_PER_DOLLAR = 100  # rounded up on purpose, so we never count too little


def rupees(model, tokens_in, tokens_out):
    """A model without a price here is an error. It must never look free."""
    price_in, price_out = PRICES[model]
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000 * RUPEES_PER_DOLLAR


def add(db, case_id, model, tokens_in, tokens_out):
    db.execute("INSERT INTO ai_calls (case_id, model, rupees, day) VALUES (?, ?, ?, ?)",
               [case_id, model, rupees(model, tokens_in, tokens_out), _today()])


def chat_total(db, case_id):
    return db.execute("SELECT TOTAL(rupees) FROM ai_calls WHERE case_id = ?", [case_id]).fetchone()[0]


def limit_reached(db, limit):
    return db.execute("SELECT TOTAL(rupees) FROM ai_calls WHERE day = ?", [_today()]).fetchone()[0] >= limit


def _today():
    return india_clock.now().date().isoformat()
