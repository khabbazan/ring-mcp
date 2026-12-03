"""This module provides tests for `filter_specs`.

The following test cases are included:
    - test_success_filter_form_is_parsed_into_typed_specs
"""

from ring_mcp.services import core


async def test_success_filter_form_is_parsed_into_typed_specs(reference_api) -> None:
    """"""
    specs = (await core.filter_specs("car")).unwrap()
    assert specs["price__buy"].kind == "range" and specs["price__buy"].unit == "تومان"
    assert specs["has_image"].kind == "switch"
    assert specs["zone_neighbourhood"].kind == "location"
    assert ("automatic", "اتوماتیک") in specs["gearbox_type"].options
