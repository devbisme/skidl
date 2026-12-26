# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import pytest

from skidl.part_query import _tokenize_query


@pytest.mark.parametrize(
    "query, groups",
    [
        ("opamp (dual|quad)", [["opamp", "dual"], ["opamp", "quad"]]),
        ("(dual|quad) opamp", [["dual", "opamp"], ["quad", "opamp"]]),
        ("a (b|c) d", [["a", "b", "d"], ["a", "c", "d"]]),
        ("(a|b) (c|d)", [["a", "c"], ["a", "d"], ["b", "c"], ["b", "d"]]),
        ("a (b c) d", [["a", "b", "c", "d"]]),
        ("a (b|c) | d", [["a", "b"], ["a", "c"], ["d"]]),
        ("a () b", [["a", "b"]]),
    ],
)
def test_parenthesized_terms(query, groups):
    assert _tokenize_query(query) == groups
