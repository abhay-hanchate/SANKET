from flood import parse_refs, representative_point, validate_spots


def _spot(spot_id="hindmata", refs="node/1", url="https://example.org/f", quote="Hindmata floods",
          loc_url="", loc_quote=""):
    return {"spot_id": spot_id, "name": spot_id.title(), "osm_refs": refs, "anchor": "bus stop",
            "source_url": url, "evidence_quote": quote, "checked_on": "2026-12-12",
            "location_source_url": loc_url, "location_quote": loc_quote, "note": ""}


def test_valid_spot_has_no_errors():
    assert validate_spots([_spot()]) == []


def test_spot_needs_source_url_quote_and_osm_ref():
    errs = validate_spots([_spot(url=""), _spot("b", quote=" "), _spot("c", refs="")])
    assert len(errs) == 3


def test_bad_osm_ref_is_rejected():
    errs = validate_spots([_spot(refs="way/12;relation/5"), _spot("b", refs="node/abc")])
    assert any("relation/5" in e for e in errs) and any("node/abc" in e for e in errs)


def test_duplicate_spot_id_or_ref_is_rejected():
    errs = validate_spots([_spot("a", refs="way/1"), _spot("a", refs="way/2"), _spot("b", refs="way/1")])
    assert any("duplicate spot_id" in e for e in errs) and any("way/1" in e for e in errs)


def test_location_source_needs_both_url_and_quote():
    errs = validate_spots([_spot(loc_url="https://example.org/l"),
                           _spot("b", refs="node/2", loc_quote="between A and B")])
    assert len(errs) == 2


def test_parse_refs_splits_and_trims():
    assert parse_refs(" way/1 ; node/2 ") == [("way", 1), ("node", 2)]


def test_representative_point_is_mean_of_member_coordinates():
    lon, lat = representative_point([[(72.0, 19.0), (72.2, 19.2)], [(72.1, 19.1)]])
    assert round(lon, 6) == 72.1 and round(lat, 6) == 19.1
