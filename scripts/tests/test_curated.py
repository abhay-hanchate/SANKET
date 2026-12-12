from curated import CAPABILITIES, apply_same_as, validate


def _hosp(key, *members, url="https://example.org/a", quote="Some Road"):
    return [{"key": key, "official_name": key.upper(), "member_source": s, "member_ref": r,
             "address_source_url": url, "address_quote": quote, "note": ""} for s, r in members]


def _cap(key, cap, url="https://example.org/c", quote="has it"):
    return {"key": key, "capability": cap, "source_url": url, "evidence_quote": quote,
            "checked_on": "2026-12-12", "note": ""}


def _rec(source, ref):
    return {"source": {"source": source, "ref": ref}}


def test_valid_files_have_no_errors():
    hosp = _hosp("kem", ("osm", "way/1"), ("living_atlas", "objectid/2"))
    assert validate(hosp, [_cap("kem", "cath_lab")]) == []


def test_capability_without_url_or_quote_is_rejected():
    hosp = _hosp("kem", ("osm", "way/1"))
    errs = validate(hosp, [_cap("kem", "cath_lab", url=""), _cap("kem", "burns", quote=" ")])
    assert len(errs) == 2


def test_unknown_capability_or_hospital_is_rejected():
    hosp = _hosp("kem", ("osm", "way/1"))
    errs = validate(hosp, [_cap("kem", "teleportation"), _cap("nobody", "cath_lab")])
    assert any("teleportation" in e for e in errs) and any("nobody" in e for e in errs)


def test_duplicate_capability_row_is_rejected():
    hosp = _hosp("kem", ("osm", "way/1"))
    assert validate(hosp, [_cap("kem", "nicu"), _cap("kem", "nicu")])


def test_linking_two_records_needs_an_address_source():
    hosp = _hosp("kem", ("osm", "way/1"), ("living_atlas", "objectid/2"), url="", quote="")
    assert validate(hosp, [])


def test_same_ref_in_two_hospitals_is_rejected():
    hosp = _hosp("a", ("osm", "way/1")) + _hosp("b", ("osm", "way/1"))
    assert validate(hosp, [])


def test_vocabulary_has_condition_gates():
    # S3 capability gate needs these (BUILD_SECTIONS.md 1.1)
    for c in ["cath_lab", "stroke_thrombolysis", "trauma_centre", "nicu", "blood_bank", "emergency_24x7"]:
        assert c in CAPABILITIES


def test_same_as_joins_split_groups_and_keeps_others():
    recs = [_rec("osm", "way/1"), _rec("living_atlas", "objectid/2"), _rec("osm", "way/3"), _rec("osm", "node/4")]
    groups = [[0], [1], [2, 3]]
    hosp = _hosp("kem", ("osm", "way/1"), ("living_atlas", "objectid/2"))
    new_groups, key_of, errors = apply_same_as(groups, recs, hosp)
    assert errors == []
    assert sorted(sorted(g) for g in new_groups) == [[0, 1], [2, 3]]
    kem_group = next(g for g in new_groups if 0 in g)
    assert key_of[tuple(sorted(kem_group))] == "kem"


def test_same_as_reports_missing_ref():
    recs = [_rec("osm", "way/1")]
    _, _, errors = apply_same_as([[0]], recs, _hosp("kem", ("osm", "way/1"), ("osm", "way/999")))
    assert errors and "way/999" in errors[0]


def test_same_as_refuses_to_join_two_curated_keys():
    # way/1 and way/2 were already merged by the name rule but are listed as two hospitals
    recs = [_rec("osm", "way/1"), _rec("osm", "way/2")]
    hosp = _hosp("a", ("osm", "way/1")) + _hosp("b", ("osm", "way/2"))
    _, _, errors = apply_same_as([[0, 1]], recs, hosp)
    assert errors
