"""S9.1 trust metrics from events only."""
import pytest

import cases
import crew
import db
import handshake as hs
import trust


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.sqlite"); db.init_schema(c); db.load_hospitals(c)
    yield c
    c.close()


def case_to(conn, a, b=None):
    t = cases.create(conn, cases.NewCase(condition="stroke"))["case_token"]
    cases.choose_destination(conn, t, a, None)
    if b:
        with conn:
            conn.execute("UPDATE cases SET standby_hospital_id = ? WHERE case_token = ?", (b, t))
    hs.apply(conn, t, a, "hold_sent"); hs.apply(conn, t, a, "accepted")
    return t


def test_no_events_means_unknown(conn):
    s = trust.summary(conn)
    assert s["hospitals"] == [] and s["overall"]["score"] is None and s["tried"] == {"cases": 0, "two_plus": 0}


def test_matched_turned_away_pending_and_two_plus(conn):
    a, b = [r[0] for r in conn.execute("SELECT id FROM hospitals ORDER BY id LIMIT 2")]
    t1 = case_to(conn, a); crew.arrive(conn, t1)                        # matched at a
    t2 = case_to(conn, a, b); m, changes = crew.turned_away(conn, t2)   # not matched at a -> re-routed to b
    assert changes[0]["to"] == b and changes[1]["state"] == "hold_pending"
    case_to(conn, a)                                                     # pending at a
    s = trust.summary(conn)
    [ha] = [h for h in s["hospitals"] if h["hospital_id"] == a]
    assert (ha["claims"], ha["matched"], ha["turned_away"], ha["pending"], ha["score"]) == (3, 1, 1, 1, 0.5)
    assert s["overall"]["score"] == 0.5
    assert s["tried"] == {"cases": 3, "two_plus": 1}  # t2: hold to a, then to b after the refusal
    assert crew.turned_away(conn, "C-NONE00") is None
