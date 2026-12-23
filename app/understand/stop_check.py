"""STOP check: is the whole message just a stop word? It needs no AI, so it works when the AI is down.

"landmark bus stop" is an address, so finding the word inside a message is not enough.
Any other wording, such as "mujhe message mat bhejo", goes to the AI.
"""
import unicodedata

STOP_WORDS = {
    "stop",                          # English and Hinglish
    "roko", "रोको", "स्टॉप",           # Hindi
    "niruthu", "நிறுத்து", "ஸ்டாப்",    # Tamil
}


def is_stop(text):
    words = plain_words(text)
    return len(words) == 1 and words[0] in STOP_WORDS


def plain_words(text):
    """The words in small letters, without punctuation or emoji."""
    text = unicodedata.normalize("NFKC", text).lower()
    # Keep letters, numbers and the vowel signs of Hindi and Tamil. Anything else becomes a space.
    kept = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text)
    return [word for word in kept.split() if any(c.isalnum() for c in word)]
