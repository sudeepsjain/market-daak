"""parse_subject — NSE corp-action subject line → (type, factor). Pure, no I/O."""

import pytest

from datetime import date

from app.data.corp_actions import parse_subject
from app.db import get_session, upsert_corp_actions


@pytest.mark.parametrize("subject, expected_type, expected_factor", [
    # Face-value splits: factor = new_fv / old_fv
    ("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share", "split", 0.1),
    ("Face Value Split From Rs 2/- To Re 1/-", "split", 0.5),
    ("Stock  Sub-Division from Rs 5 to Rs 1", "split", 0.2),
    # Bonus a:b  → factor = b / (a + b)
    ("Bonus 1:1", "bonus", 0.5),
    ("Bonus 2:1", "bonus", 0.333333),
    ("Bonus 1:2", "bonus", 0.666667),
    ("Bonus issue 3:5", "bonus", 0.625),
    # Rights → type known, factor not derivable from ratio alone
    ("Rights 1:5 @ Premium Rs 100", "rights", None),
    ("Rights 19:41 @ Premium Rs 89/-", "rights", None),
    # Non-price actions → ignored
    ("Dividend - Rs 5 Per Share", None, None),
    ("Annual General Meeting", None, None),
    ("", None, None),
])
def test_parse_subject(subject, expected_type, expected_factor):
    atype, factor = parse_subject(subject)
    assert atype == expected_type
    if expected_factor is None:
        assert factor is None
    else:
        assert factor == pytest.approx(expected_factor, abs=1e-5)


def test_split_factor_is_lt_one_for_dilution():
    _, f = parse_subject("Face Value Split - From Rs 10/- To Re 1/-")
    assert 0 < f < 1


def test_bonus_ratio_direction():
    # "Bonus 1:1" = 1 new per 1 held → 2 total → holder's price basis halves
    assert parse_subject("Bonus 1:1")[1] == pytest.approx(0.5)


async def test_same_action_listed_twice_in_one_fetch_is_stored_once(db):
    """REGRESSION: NSE listed two bonus lines for SIYSIL on one ex-date; the batch
    hit the unique constraint and aborted the whole ingest."""
    row = {"symbol": "SIYSIL", "ex_date": date(2026, 8, 21), "action_type": "bonus", "factor": None}
    batch = [{**row, "subject": "Bonus Ncrps 4:1"}, {**row, "subject": "Bonus Ncrps 3:1"}]
    async with get_session() as s:
        assert await upsert_corp_actions(s, batch) == 1
        assert await upsert_corp_actions(s, batch) == 0
