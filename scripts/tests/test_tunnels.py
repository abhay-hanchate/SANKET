from tunnels import group_connected, is_road_tunnel, line_length_m, validate_reports


def _rep(key="coastal_sb", refs="way/1", finding="no_signal_reported", url="https://example.org/t",
         quote="no mobile network", reported_on="2024-04-24"):
    return {"tunnel_key": key, "osm_refs": refs, "finding": finding, "reported_on": reported_on,
            "source_url": url, "evidence_quote": quote, "checked_on": "2026-12-12", "note": ""}


def test_ways_sharing_a_node_are_one_tunnel():
    ways = {1: [10, 11, 12], 2: [12, 13], 3: [20, 21], 4: [21, 22], 5: [30, 31]}
    assert sorted(sorted(g) for g in group_connected(ways)) == [[1, 2], [3, 4], [5]]


def test_road_tunnel_filter():
    assert is_road_tunnel({"highway": "motorway", "tunnel": "yes"})
    assert is_road_tunnel({"highway": "residential", "tunnel": "yes"})
    assert not is_road_tunnel({"highway": "service", "tunnel": "building_passage"})  # under a building
    assert not is_road_tunnel({"highway": "footway", "tunnel": "yes"})               # not for ambulances
    assert not is_road_tunnel({"highway": "primary", "layer": "-1"})                 # no tunnel tag
    assert not is_road_tunnel({"waterway": "drain", "tunnel": "culvert"})


def test_line_length_of_one_degree_latitude():
    assert abs(line_length_m([(72.8, 19.0), (72.8, 20.0)]) - 111_195) < 100


def test_valid_report_has_no_errors():
    assert validate_reports([_rep()]) == []


def test_report_needs_known_finding_source_quote_and_date():
    errs = validate_reports([_rep(finding="maybe"), _rep(url=""), _rep(quote=""), _rep(reported_on="April")])
    assert len(errs) == 4


def test_report_bad_ref_is_rejected():
    assert validate_reports([_rep(refs="node/5")])
