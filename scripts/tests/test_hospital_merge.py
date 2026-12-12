from hospital_merge import cluster, distance_m, names_match


def test_same_name_variants_match():
    assert names_match("BYL Nair hospital", "Nair Hospital")
    assert names_match("L.T.Muncipal Medical College and Sion Hospital", "Sion Hospital")
    assert names_match("Rajawadi Hospital", "RAJAWADI MUNICIPAL GENERAL HOSPITAL")


def test_acronym_matches_full_name():
    assert names_match("KEM HOSPITAL", "King Edward Memorial Hospital")


def test_different_names_do_not_match():
    assert not names_match("Sion Hospital", "Nair Hospital")
    assert not names_match("Hospital", "General Hospital")  # nothing identifying left
    assert not names_match("KEM", "Kasturba Hospital")


def test_distance_known_value():
    # 0.001 deg latitude is ~111 m everywhere
    assert 110 < distance_m(72.84, 19.0, 72.84, 19.001) < 112


def test_cluster_merges_only_close_matching_names():
    recs = [
        {"name": "Sion Hospital", "lon": 72.8598, "lat": 19.0364},
        {"name": "L.T. Municipal Medical College and Sion Hospital", "lon": 72.8582, "lat": 19.0369},  # ~175 m
        {"name": "Sion Hospital", "lon": 72.8590, "lat": 19.0360},  # ~95 m from #0
        {"name": "Sion Hospital", "lon": 72.90, "lat": 19.10},  # far away: separate
        {"name": "Shah Nursing Home", "lon": 72.8597, "lat": 19.0365},  # close but different name
    ]
    groups, near = cluster(recs)
    as_sets = sorted(sorted(g) for g in groups)
    assert [0, 1, 2] in as_sets  # 1 joins via #2 (within 150 m of it)
    assert [3] in as_sets and [4] in as_sets
    assert any({i, j} == {0, 4} for i, j, _ in near)


def test_dotted_initials_join():
    assert names_match("Grant Medical College and J.J. Hospital,Byculla", "GRANT GOVERNMENT MEDICAL COLLEGE & SIR JJ GROUP OF HOSPITALS")


def test_point_inside_matching_outline_merges_beyond_150m():
    # a 0.01-degree (~1 km) campus outline; the directory point is ~450 m from its centre
    ring = [(72.84, 19.00), (72.85, 19.00), (72.85, 19.01), (72.84, 19.01), (72.84, 19.00)]
    recs = [
        {"name": "King Edward Memorial Hospital", "lon": 72.845, "lat": 19.005, "rings": [ring]},
        {"name": "KEM HOSPITAL", "lon": 72.849, "lat": 19.007},
        {"name": "Tata Memorial Hospital", "lon": 72.841, "lat": 19.001},  # inside, different name
    ]
    groups, _ = cluster(recs)
    assert sorted(sorted(g) for g in groups) == [[0, 1], [2]]
