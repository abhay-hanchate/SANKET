from page_text import html_to_text, normalise
from verify_curated import check


def page(markup):
    return {"text": normalise(html_to_text(markup))}


def test_quote_found_across_tags_and_typography():
    p = page("<p>Emergency &amp; Casualty services &mdash; open 24&times;7</p><script>x='open 24x7'</script>")
    assert check(p, "Emergency & Casualty services — open 24×7") == "verified"
    assert check(p, "emergency & casualty services - open 24x7") == "verified"


def test_curly_apostrophe_matches_straight():
    assert check(page("St Andrew&rsquo;s Road, Bandra"), "St Andrew's Road, Bandra") == "verified"


def test_missing_quote_is_reported():
    assert check(page("<div>We have a cath lab.</div>"), "24x7 operational cath lab") == "quote_missing"


def test_script_text_is_not_evidence():
    assert check(page("<script>var s='Level 1 Trauma centre'</script>"), "Level 1 Trauma centre") == "quote_missing"


def test_unreachable_page():
    assert check({"text": None}, "anything") == "not_reachable"
