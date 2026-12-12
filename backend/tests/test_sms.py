"""S8.1: family messages logged on destination set, hospital change and arrival, in the family's language."""
import pytest

import cases
import crew
import db
import handshake as hs
import sms


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.sqlite"); db.init_schema(c); db.load_hospitals(c)
    yield c
    c.close()


def rows(conn, token):
    return [dict(r) for r in conn.execute("SELECT * FROM sms_log WHERE case_token = ? ORDER BY id", (token,))]


def test_three_triggers_in_marathi_to_the_demo_recipient(conn):
    a, b = "h:osm:way/113716576", conn.execute("SELECT id FROM hospitals WHERE id != 'h:osm:way/113716576' LIMIT 1").fetchone()[0]
    t = cases.create(conn, cases.NewCase(condition="stroke", family_language="mr"))["case_token"]
    cases.choose_destination(conn, t, a, None)
    with conn:
        conn.execute("UPDATE cases SET standby_hospital_id = ? WHERE case_token = ?", (b, t))
    hs.apply(conn, t, a, "hold_sent"); hs.apply(conn, t, a, "declined", {"reason": "no_bed"}); hs.after_no(conn, t, a)
    crew.arrive(conn, t)
    crew.arrive(conn, t)  # second tap: no second message
    r = rows(conn, t)
    assert [x["trigger"] for x in r] == ["destination_set", "hospital_changed", "arrived"]
    assert all(x["language"] == "mr" and x["phone_masked"] == sms.DEMO_RECIPIENT and x["recipient_role"] == "family" for x in r)
    assert "P D Hinduja" in r[0]["text"] and r[0]["text"].endswith(f"/family/{t}")
    assert "stroke" not in " ".join(x["text"] for x in r).lower()  # no diagnosis
    assert conn.execute("SELECT status FROM cases WHERE case_token = ?", (t,)).fetchone()[0] == "arrived"


def test_same_destination_again_sends_nothing_and_language_defaults_to_english(conn):
    a = "h:osm:way/113716576"
    t = cases.create(conn, cases.NewCase(condition="other"))["case_token"]
    cases.choose_destination(conn, t, a, None)
    cases.choose_destination(conn, t, a, None)
    [r] = rows(conn, t)
    assert r["language"] == "en" and r["text"].startswith("Goldline: The ambulance is taking your family member to P D Hinduja")


def test_listing_filters_newest_first(conn):
    a = "h:osm:way/113716576"
    t1 = cases.create(conn, cases.NewCase(condition="other", family_language="hi"))["case_token"]
    t2 = cases.create(conn, cases.NewCase(condition="other", family_language="en"))["case_token"]
    cases.choose_destination(conn, t1, a, None); cases.choose_destination(conn, t2, a, None); crew.arrive(conn, t1)
    assert [m["trigger"] for m in sms.listing(conn, case=t1)] == ["arrived", "destination_set"]
    assert {m["case_token"] for m in sms.listing(conn, language="en")} == {t2}
    assert len(sms.listing(conn, role="family")) == 3 and sms.listing(conn, role="hospital") == []
    assert all(m["demo_recipient"] for m in sms.listing(conn))
