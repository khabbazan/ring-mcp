"""This module provides tests for `make_keep`, the client-side filter Ring lacks.

The following test cases are included:
    - test_success_keeps_a_fresh_ad_with_the_required_word
    - test_success_drops_an_ad_with_an_excluded_word
    - test_success_drops_an_ad_older_than_the_maximum_age
    - test_success_neighbourhood_matches_whole_words_only
"""

from ring_mcp.services.core import make_keep


def test_success_keeps_a_fresh_ad_with_the_required_word() -> None:
    """"""
    keep = make_keep(10, ["پراید"], ["اوراق"])
    assert keep({"title": "پراید ۱۱۱", "age_h": 3})


def test_success_drops_an_ad_with_an_excluded_word() -> None:
    """"""
    keep = make_keep(10, ["پراید"], ["اوراق"])
    assert not keep({"title": "پراید اوراق", "age_h": 3})


def test_success_drops_an_ad_older_than_the_maximum_age() -> None:
    """"""
    keep = make_keep(10, ["پراید"], ["اوراق"])
    assert not keep({"title": "پراید", "age_h": 30})


def test_success_neighbourhood_matches_whole_words_only() -> None:
    """ونک must not match پونک."""
    keep = make_keep(neighbourhoods=["ونک"])
    assert keep({"title": "x", "zone": "تهران، ونک"})
    assert not keep({"title": "x", "zone": "تهران، پونک"})
