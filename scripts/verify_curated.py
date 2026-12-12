"""S1.5-S1.7: check every curated quote (capabilities, same-as addresses, flood spots, tunnel reports) against its source page.

    backend\\.venv\\Scripts\\python scripts\\verify_curated.py

For each URL in data/curated/*.csv (hospitals, capabilities, flood_spots, tunnel_reports): fetch it (HTML or PDF), reduce to normalised text
(scripts/page_text.py) and look for the stored quote. Result per row:
  verified        page fetched and the quote is on it
  quote_missing   page fetched but the quote is NOT on it   -> run fails
  not_reachable   site refused scripted requests (403 etc.) or did not answer;
                  the row keeps its manual check date and is shown as such
Writes data/sources/curated_checks.json (fetched_at, HTTP status, sha256 of the page
text) so the UI can say when each value was last machine-checked.
"""
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

import curated
import flood
import tunnels
from page_text import fetch_text, make_client, normalise

OUT = curated.ROOT / "data" / "sources" / "curated_checks.json"


def fetch_all(urls):
    pages = {}
    with make_client() as client:
        def one(url):
            at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                status, text = fetch_text(client, url)
                return url, {"http_status": status, "fetched_at": at, "text": text if status == 200 else None,
                             "error": None if status == 200 else f"HTTP {status}"}
            except (httpx.HTTPError, ValueError) as e:  # network failure or unreadable PDF
                return url, {"http_status": None, "fetched_at": at, "text": None, "error": type(e).__name__}
        with ThreadPoolExecutor(max_workers=8) as pool:
            for url, page in pool.map(one, sorted(urls)):
                pages[url] = page
    return pages


def check(page, quote):
    if page["text"] is None:
        return "not_reachable"
    return "verified" if normalise(quote) in page["text"] else "quote_missing"


def main():
    hospitals, capabilities = curated.load()
    spots = flood.load()
    reports = tunnels.load_reports()
    errors = curated.validate(hospitals, capabilities) + flood.validate_spots(spots) + tunnels.validate_reports(reports)
    if errors:
        print("VALIDATION FAILED:\n  " + "\n  ".join(errors))
        sys.exit(1)

    urls = ({c["source_url"] for c in capabilities} | {h["address_source_url"] for h in hospitals if h["address_source_url"]}
            | {s["source_url"] for s in spots} | {s["location_source_url"] for s in spots if s["location_source_url"]}
            | {r["source_url"] for r in reports})
    pages = fetch_all(urls)

    cap_results = []
    for c in capabilities:
        p = pages[c["source_url"]]
        cap_results.append({"key": c["key"], "capability": c["capability"], "source_url": c["source_url"],
                            "status": check(p, c["evidence_quote"]), "fetched_at": p["fetched_at"],
                            "error": p["error"]})
    addr_results = []
    for h in hospitals:
        if not h["address_source_url"]:
            continue
        p = pages[h["address_source_url"]]
        addr_results.append({"key": h["key"], "member": f"{h['member_source']}:{h['member_ref']}",
                             "source_url": h["address_source_url"], "status": check(p, h["address_quote"]),
                             "fetched_at": p["fetched_at"], "error": p["error"]})

    flood_results = []
    for s in spots:
        for kind, url, quote in (("flooding", s["source_url"], s["evidence_quote"]),
                                 ("location", s["location_source_url"], s["location_quote"])):
            if not url:
                continue
            p = pages[url]
            flood_results.append({"spot_id": s["spot_id"], "kind": kind, "source_url": url,
                                  "status": check(p, quote), "fetched_at": p["fetched_at"], "error": p["error"]})

    tunnel_results = []
    for r in reports:
        p = pages[r["source_url"]]
        tunnel_results.append({"tunnel_key": r["tunnel_key"], "kind": r["finding"], "source_url": r["source_url"],
                               "status": check(p, r["evidence_quote"]), "fetched_at": p["fetched_at"],
                               "error": p["error"]})

    page_log = {u: {"http_status": p["http_status"], "fetched_at": p["fetched_at"], "error": p["error"],
                    "text_sha256": hashlib.sha256(p["text"].encode()).hexdigest() if p["text"] else None}
                for u, p in pages.items()}
    OUT.write_text(json.dumps({
        "id": "curated_checks", "kind": "computed",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": "scripts/verify_curated.py (httpx + pypdf; quote search on normalised page text)",
        "capabilities": cap_results, "addresses": addr_results, "flood_spots": flood_results,
        "tunnel_reports": tunnel_results, "pages": page_log,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    def summary(rows, label):
        counts = {s: sum(r["status"] == s for r in rows) for s in ("verified", "quote_missing", "not_reachable")}
        print(f"{label}: {len(rows)} rows -> " + ", ".join(f"{k} {v}" for k, v in counts.items()))
        for r in rows:
            if r["status"] != "verified":
                what = r.get("capability") or r.get("member") or r.get("kind")
                print(f"  {r['status']:<14} {r.get('key') or r.get('spot_id') or r['tunnel_key']}/{what}  {r['error'] or ''}  {r['source_url']}")
        return counts["quote_missing"]

    print(f"pages fetched: {len(pages)} ({sum(p['text'] is not None for p in pages.values())} readable)")
    missing = (summary(cap_results, "capabilities") + summary(addr_results, "same-as addresses")
               + summary(flood_results, "flood spots") + summary(tunnel_results, "tunnel reports"))
    print("Wrote", OUT.relative_to(curated.ROOT))
    if missing:
        print("VERIFY FAILED: quotes not found on reachable pages")
        sys.exit(1)
    print("VERIFY OK")


if __name__ == "__main__":
    main()
