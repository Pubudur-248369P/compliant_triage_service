"""Mask personal data locally, before anything is stored, logged or sent to a model."""
import re

# Order matters: more specific patterns first.
PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("SECRET", re.compile(r"\b(?:pin|otp|cvv|cvc|password|passcode)\s*(?:number|code)?\s*"
                          r"(?:is|was|:|=)\s*(?=\S*\d)\S+", re.I)),
    ("NIC", re.compile(r"\b\d{9}[ ]?[VvXx]\b")),
    ("CARD", re.compile(r"(?<![\d.])\d(?:[ -]?\d){12,18}(?![\d])")),
    ("PHONE", re.compile(r"(?<![\d])(?:\+|00)\d(?:[ -]?\d){8,13}(?!\d)"
                         r"|(?<!\d)0\d{2}[ -]?\d{3}[ -]?\d{4}(?!\d)")),
    ("NIC", re.compile(r"(?<!\d)(?:19|20)\d{2}[0-8]\d{7}(?!\d)")),
    ("PASSPORT", re.compile(r"\b[A-Z]{1,2}\d{7}\b")),
    ("ACCOUNT", re.compile(r"(?<![\d.,])\d(?:[ -]?\d){7,15}(?![\d])")),
    ("ADDRESS", re.compile(r"\b(?:No\.?\s*)?\d+[A-Za-z]?(?:/\d+)*,?\s+(?:[A-Z][\w']+\s+){1,4}"
                           r"(?:Road|Rd|Street|St|Lane|Ln|Avenue|Ave|Mawatha|Place|Gardens)\b")),
]
_NAME = r"[A-Z][a-z'-]+(?:\s+(?:[A-Z]\.?\s*)*[A-Z][a-z'-]+){0,3}"
INTRODUCED_NAME = re.compile(
    rf"(?P<lead>\b(?:[Mm]y name is|[Tt]his is|[Nn]ame\s*:|[Rr]egards,?|[Ss]incerely,?"
    rf"|Mr\.?|Mrs\.?|Ms\.?|Miss|Dr\.?)\s+)(?P<name>{_NAME})")


def mask(text, known_names=()):
    """Return (masked_text, sorted list of the kinds of data that were found)."""
    found = set()
    for label, pattern in PATTERNS:
        text, count = pattern.subn(f"[{label}]", text)
        if count:
            found.add(label)
    for name in known_names:
        # The name on the complaint form, whole and in parts.
        parts = [name.strip(), *[p for p in name.split() if len(p) > 2]]
        for part in sorted(filter(None, parts), key=len, reverse=True):
            text, count = re.subn(rf"(?<!\w){re.escape(part)}(?!\w)", "[NAME]", text, flags=re.I)
            if count:
                found.add("NAME")
    text, count = INTRODUCED_NAME.subn(lambda m: m["lead"] + "[NAME]", text)
    if count:
        found.add("NAME")
    return text, sorted(found)
