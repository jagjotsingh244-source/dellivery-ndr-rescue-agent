"""Stand-in for Understand. Knows only the word "yes". Step 3 replaces it with the real thing."""
from app.foundation.handover_shapes import Facts


def read(text):
    said = text.strip().strip(".!").lower()
    return Facts(wants=("yes" if said == "yes" else "unclear",))
