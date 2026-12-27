# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import pytest

from skidl import KICAD6, KICAD7, KICAD8, KICAD9, KICAD10, TEMPLATE, Part, SchLib

# "Own" replaces its parent's properties, "Bare" doesn't have any, and "Blank" has empty ones.
LIB = """(kicad_symbol_lib (version 20211014) (generator kicad_symbol_editor)
  (symbol "Base"
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "Base" (id 1) (at 0 0 0))
    (property "Footprint" "Lib:BaseFP" (id 2) (at 0 0 0))
    (property "Datasheet" "base.pdf" (id 3) (at 0 0 0))
    (property "ki_fp_filters" "Base*" (id 4) (at 0 0 0))
    (property "Mfr Part" "BASE-1" (id 5) (at 0 0 0))
    (property "Only Base" "kept" (id 6) (at 0 0 0))
    (symbol "Base_1_1"
      (pin input line (at -5.08 0 0) (length 2.54) (name "IN" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      (pin output line (at 5.08 0 180) (length 2.54) (name "OUT" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
    )
  )
  (symbol "Own" (extends "Base")
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "Own" (id 1) (at 0 0 0))
    (property "Footprint" "Lib:OwnFP" (id 2) (at 0 0 0))
    (property "Datasheet" "own.pdf" (id 3) (at 0 0 0))
    (property "ki_fp_filters" "Own*" (id 4) (at 0 0 0))
    (property "Mfr Part" "OWN-1" (id 5) (at 0 0 0))
    (property "Pins" "clobbered" (id 6) (at 0 0 0))
  )
  (symbol "Bare" (extends "Base")
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "Bare" (id 1) (at 0 0 0))
  )
  (symbol "Blank" (extends "Base")
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "Blank" (id 1) (at 0 0 0))
    (property "Footprint" "" (id 2) (at 0 0 0))
    (property "ki_fp_filters" "" (id 4) (at 0 0 0))
  )
)
"""


@pytest.fixture(params=[KICAD6, KICAD7, KICAD8, KICAD9, KICAD10])
def get_part(request, tmp_path):
    lib_file = tmp_path / "DerivedProps.kicad_sym"
    lib_file.write_text(LIB)
    lib = SchLib(str(lib_file), tool=request.param, use_cache=False, use_pickle=False)
    return lambda name: Part(lib, name, tool=request.param, dest=TEMPLATE)


def test_derived_part_uses_own_properties(get_part):
    part = get_part("Own")
    assert part.footprint == "Lib:OwnFP"
    assert part.fplist == ["Lib:OwnFP"]
    assert part.ki_fp_filters == "Own*"
    assert part.mfr_part == "OWN-1"
    assert part.value == "Own"
    assert part.datasheet == "own.pdf"
    # Properties that aren't in the derived symbol still come from the parent.
    assert part.only_base == "kept"
    # Properties can't replace SKiDL's own part attributes.
    assert [pin.name for pin in part.pins] == ["IN", "OUT"]


@pytest.mark.parametrize("name", ["Bare", "Blank"])
def test_derived_part_inherits_missing_properties(get_part, name):
    part = get_part(name)
    assert part.footprint == "Lib:BaseFP"
    assert part.fplist == ["Lib:BaseFP"]
    assert part.ki_fp_filters == "Base*"
    assert part.mfr_part == "BASE-1"
    assert part.value == name


def test_parent_part_is_unchanged_by_derived_part(get_part):
    get_part("Own")
    part = get_part("Base")
    assert part.footprint == "Lib:BaseFP"
    assert part.fplist == ["Lib:BaseFP"]
    assert part.ki_fp_filters == "Base*"
