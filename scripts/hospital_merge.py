"""Pure merge/dedupe logic for S1.4 (no I/O, unit-tested in scripts/tests).

Rule (plan.md §8): two records are the same hospital when their names match
and they are within 150 m, or one lies inside the other's mapped outline
(big campuses such as KEM or JJ are wider than 150 m). "Names match" is decided only from the text of the
names themselves, never guessed:
  * after normalising (lower-case, punctuation removed, generic words such as
    "hospital", "municipal", "general" dropped), one token set equals or
    contains the other, or
  * one name is the initials of the other ("KEM" = King Edward Memorial).
Records within 150 m whose names do not match are NOT merged; they are listed
as "near_different_name" so a person can check them.
"""
import math
import re

MERGE_RADIUS_M = 150.0

# Words that describe the kind of place rather than which place it is.
GENERIC = {
    "hospital", "hospitals", "hosp", "municipal", "muncipal", "general", "medical", "college", "colleges",
    "and", "the", "of", "group", "govt", "government", "dr", "shri", "shree", "sir", "smt",
    "centre", "center", "pvt", "ltd", "trust", "multispeciality", "multispecialty", "speciality", "specialty",
}
# Short forms used in Mumbai directories, mapped to their full word.
SHORT = {"mcgm": "", "bmc": "", "mc": "", "gen": "general", "hosp": "hospital"}


def _join_dotted_initials(s: str) -> str:
    # "j.j. hospital" -> "jj hospital", "l.t.muncipal" -> "lt muncipal", "b.y.l. nair" -> "byl nair"
    return re.sub(r"\b((?:[a-z]\.){2,})", lambda m: m.group(1).replace(".", "") + " ", s)


def tokens(name: str) -> list[str]:
    s = _join_dotted_initials((name or "").lower())
    s = re.sub(r"[^a-z0-9 ]+", " ", s.replace("&", " and "))
    out = []
    for w in s.split():
        w = SHORT.get(w, w)
        if w and w not in GENERIC:
            out.append(w)
    return out


def initials(name: str) -> str:
    s = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower())
    words = [w for w in s.split() if w not in {"hospital", "hospitals", "and", "the", "of"}]
    return "".join(w[0] for w in words)


def names_match(a: str, b: str) -> bool:
    ta, tb = set(tokens(a)), set(tokens(b))
    if ta and tb and (ta <= tb or tb <= ta):
        return True
    # acronym: a single short token equal to the initials of the other name
    for x, y in ((a, b), (b, a)):
        tx = tokens(x)
        if len(tx) == 1 and 2 <= len(tx[0]) <= 6 and tx[0] == initials(y):
            return True
    return False


def point_in_ring(lon: float, lat: float, ring: list[tuple[float, float]]) -> bool:
    """Ray casting; ring is a list of (lon, lat)."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def distance_m(lon1, lat1, lon2, lat2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def cluster(records: list[dict]) -> tuple[list[list[int]], list[tuple[int, int, float]]]:
    """records: dicts with name, lon, lat and optional rings (outer rings of a mapped outline).
    Same hospital = names match AND (within 150 m OR one point lies inside the other's outline).
    Returns (groups of indexes, near pairs with different names)."""
    parent = list(range(len(records)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    # grid of ~150 m cells so we only compare neighbours
    cell = MERGE_RADIUS_M / 111000
    grid: dict[tuple[int, int], list[int]] = {}
    for i, r in enumerate(records):
        grid.setdefault((int(r["lon"] // cell), int(r["lat"] // cell)), []).append(i)

    near_diff = []
    for i, r in enumerate(records):
        cx, cy = int(r["lon"] // cell), int(r["lat"] // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((cx + dx, cy + dy), []):
                    if j <= i:
                        continue
                    d = distance_m(r["lon"], r["lat"], records[j]["lon"], records[j]["lat"])
                    if d > MERGE_RADIUS_M:
                        continue
                    if names_match(r["name"], records[j]["name"]):
                        parent[find(i)] = find(j)
                    else:
                        near_diff.append((i, j, round(d)))

    # big campuses: a point inside a matching hospital outline is the same hospital,
    # however far it is from the outline's centre
    for a, ra in enumerate(records):
        for ring in ra.get("rings") or []:
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            for b, rb in enumerate(records):
                if a == b or not (min(xs) <= rb["lon"] <= max(xs) and min(ys) <= rb["lat"] <= max(ys)):
                    continue
                if point_in_ring(rb["lon"], rb["lat"], ring) and names_match(ra["name"], rb["name"]):
                    parent[find(a)] = find(b)

    groups: dict[int, list[int]] = {}
    for i in range(len(records)):
        groups.setdefault(find(i), []).append(i)
    merged = [sorted(g) for g in groups.values()]
    near_diff = [(i, j, d) for i, j, d in near_diff if find(i) != find(j)]
    return merged, near_diff
