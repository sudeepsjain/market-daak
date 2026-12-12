"""Reports must present the price as a dated close, never as a live price."""

from datetime import date

import pytest

from app.config import SUPPORTED_LANGUAGES
from app.report.report_labels import get_labels
from app.report.sections import hero_section
from app.report.sections_kyc import company_snapshot

QUOTE = {"last_price": 2646.6, "change_percent": -0.88, "net_change": -23.5,
         "as_of": date(2026, 12, 11)}


def _hero(quote, language="english"):
    return hero_section("TCS", "Tata Consultancy Services", quote, {}, {}, {}, "full", language)


def test_hero_shows_dated_closing_price():
    html = _hero(QUOTE)
    assert "Closing Price · 11 Dec 2026" in html
    assert "Current Market Price" not in html


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_every_language_has_its_own_label_and_the_date(language):
    label = get_labels(language)["close_label"]
    assert label != get_labels("english")["close_label"]
    assert f"{label} · 11 Dec 2026" in _hero(QUOTE, language)


def test_kyc_card_shows_dated_close_not_today():
    html = company_snapshot("TCS", "Tata Consultancy Services", QUOTE, {})
    assert "Closing Price" in html
    assert "on 11 Dec 2026" in html
    assert "CMP" not in html
    assert "today" not in html


def test_missing_date_is_left_out():
    quote = {**QUOTE, "as_of": None}
    assert "Closing Price</div>" in _hero(quote)
    assert "None" not in company_snapshot("TCS", "TCS", quote, {})
