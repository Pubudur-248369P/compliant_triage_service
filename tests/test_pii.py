import json

import pytest

import pii
from conftest import ROOT


@pytest.mark.parametrize("text,label,secret", [
    ("mail me at kamala.silva@example.com please", "EMAIL", "kamala"),
    ("my NIC is 901234567V ok", "NIC", "901234567"),
    ("my NIC is 199012345678 ok", "NIC", "199012345678"),
    ("card 4111 1111 1111 1111 failed", "CARD", "4111"),
    ("card 4111-1111-1111-1111.", "CARD", "1111"),
    ("call 077 123 4567 now", "PHONE", "4567"),
    ("call 0771234567 now", "PHONE", "0771234567"),
    ("call +94 77 123 4567 now", "PHONE", "4567"),
    ("account 100254789632 is locked", "ACCOUNT", "100254789632"),
    ("passport N1234567 expired", "PASSPORT", "N1234567"),
    ("my pin is 4821 and it fails", "SECRET", "4821"),
    ("I live at 45/2, Galle Road", "ADDRESS", "Galle"),
    ("My name is Nimal Perera and", "NAME", "Perera"),
    ("Mr. K. Fernando called", None, None),
])
def test_masks(text, label, secret):
    masked, kinds = pii.mask(text)
    if label:
        assert label in kinds and secret not in masked


def test_form_name_is_masked_in_any_case():
    masked, _ = pii.mask("nimal here. PERERA is my surname", ["Nimal Perera"])
    assert "nimal" not in masked.lower() and "perera" not in masked.lower()


@pytest.mark.parametrize("text", [
    "The transfer of 45000 rupees on 12 March 2026 is late",
    "I was charged Rs 1,250,000.00 twice", "My PIN is blocked", "This is urgent"])
def test_ordinary_text_is_untouched(text):
    assert pii.mask(text) == (text, [])


def test_every_demo_detail_is_masked():
    event = json.loads((ROOT / "events/sensitive.json").read_text())
    masked, kinds = pii.mask(event["message"], [event["customerName"]])
    assert kinds == ["CARD", "EMAIL", "NAME", "NIC", "PHONE"]
    assert not any(c.isdigit() for c in masked) and "@" not in masked
