import pytest

from build_titco_facts import FACTS, build, get_path

SRC = {"pct_transferred": 71.0, "a": {"Yes": {"median": 14.0}, "No": {"median": 1.5}}}


def test_get_path_reads_nested_values():
    assert get_path(SRC, "a.Yes.median") == 14.0


def test_missing_path_fails_loudly():
    with pytest.raises(KeyError):
        get_path(SRC, "a.Maybe.median")


def test_facts_take_every_number_from_the_source():
    spec = [{"id": "t", "text_en": "{x}% then {y} h", "values": {"x": "pct_transferred", "y": "a.Yes.median"}}]
    (f,) = build(SRC, spec)
    assert f["text_en"] == "71.0% then 14.0 h" and f["values"]["y"] == {"path": "a.Yes.median", "value": 14.0}


def test_every_real_fact_has_a_caveat_or_scope():
    assert all(f.get("scope") for f in FACTS)
