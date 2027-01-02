# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import os
import os.path

import pytest
from simp_sexp import Sexp

import skidl
from skidl import (
    KICAD5,
    KICAD6,
    KICAD7,
    KICAD8,
    KICAD9,
    KICAD10,
    SKIDL,
    SPICE,
    TEMPLATE,
    Part,
    Pin,
    SchLib,
    SkidlPart,
    generate_netlist,
    lib_search_paths,
    get_default_tool,
    set_default_tool,
)
from skidl.logger import active_logger
from skidl.pin import pin_types
from skidl.tools import ALL_TOOLS, lib_suffixes
from skidl.utilities import to_list, find_and_read_file


def test_missing_lib():
    """Test loading a part from a non-existent library."""
    # Sometimes, loading a part from a non-existent library doesn't throw an
    # exception until the second time it's tried. This detects that error.

    # Don't allow searching backup lib that might exist from previous tests.
    SchLib.reset()
    skidl.config.query_backup_lib = False
    with pytest.raises(FileNotFoundError):
        a = Part("crap", "R")
    with pytest.raises(FileNotFoundError):
        b = Part("crap", "C")


def test_lib_import_1():
    """Test importing a library."""
    # Reset the library.
    SchLib.reset()
    # Import the library.
    lib = SchLib("Device")
    # Assert that the library has parts.
    assert len(lib) > 0


def test_lib_export_1():
    """Test exporting a library."""
    # Reset the library.
    SchLib.reset()
    # Import the library.
    lib = SchLib("Device")
    # Export the library.
    lib.export("./my_device", tool=SKIDL, addtl_part_attrs=["value", "search_text"])
    # Import the exported library.
    my_lib = SchLib("./my_device", tool=SKIDL)
    # Assert that the original and exported libraries have the same number of parts.
    assert len(lib) == len(my_lib)
    # Assert that there are no errors in the logger.
    assert active_logger.error.count == 0
    # Instantiate a part from the exported library.
    my_res = Part(my_lib, "R")
    # Assert that the part has the specified attributes.
    assert hasattr(my_res, "value")
    assert hasattr(my_res, "search_text")
    assert hasattr(my_res, "name")


def test_lib_creation_1():
    """Test creating a library."""
    # Reset the library.
    SchLib.reset()
    # Create a new library.
    lib = SchLib()
    # Create a new part.
    prt1 = SkidlPart(name="Q", dest=TEMPLATE)
    # Add the part to the library.
    lib += prt1
    # Add the part again (duplicate entries are not added).
    lib += prt1
    # Assert that the library has only one part.
    assert len(lib.parts) == 1
    # Assert that a non-existent part is not in the library.
    assert not lib.get_parts(name="QQ")
    # Create another part.
    prt2 = SkidlPart(name="QQ", dest=TEMPLATE)
    # Add pins to the part.
    prt2.add_pins(
        Pin(num=1, name="Q1", func=pin_types.TRISTATE),
        Pin(num=2, name="Q2", func=pin_types.PWRIN),
    )
    # Add the part to the library.
    lib += prt2
    # Add another pin to the part.
    prt2.add_pins(Pin(num=3, name="Q1", func=pin_types.PWROUT))
    # Assert that the library has two parts.
    assert len(lib.parts) == 2
    # Assert that the first part has no pins.
    assert lib["Q"].name == "Q"
    assert len(lib["Q"].pins) == 0
    # Assert that the second part has two pins.
    assert lib["QQ"].name == "QQ"
    assert len(lib["QQ"].pins) == 2


def test_lib_sections_are_cached_separately(tmp_path, monkeypatch):
    """Test that each section of a SPICE library is loaded, cached and pickled by itself."""
    pytest.importorskip("InSpice")

    lib_file = tmp_path / "corner.lib"
    lib_file.write_text(
        """* Library with two process corners.
.lib tt
.subckt dut a b
R1 a b 1k
.ends dut
.endl tt
.lib ff
.subckt dut a b
R1 a b 500
.ends dut
.endl ff
"""
    )
    monkeypatch.setattr(skidl.config, "pickle_dir", str(tmp_path / "pickles"))

    def get_section(lib_section):
        """Return the section used by a part when a given section is requested."""
        lib = SchLib(str(lib_file), tool=SPICE, lib_section=lib_section)
        return lib["dut"].pyspice["lib_section"]

    # Load the sections from the library file and then from the cache.
    SchLib.reset()
    assert get_section("tt") == "tt"
    assert get_section("ff") == "ff"
    assert get_section("tt") == "tt"

    # Clear the cache to load the pickled sections as is done in a new session.
    SchLib.reset()
    assert get_section("ff") == "ff"
    assert get_section("tt") == "tt"


def test_backup_1():
    """Test creating a backup parts library."""
    # Reset the library.
    SchLib.reset()
    # Create parts.
    a = Part("Device", "R", footprint="null")
    b = Part("Device", "C", footprint="null")
    c = Part("Device", "L", footprint="null")
    # Connect parts to keep them from being culled.
    a & b & c
    # Generate netlist and create backup parts library.
    generate_netlist(do_backup=True)
    # Reset the circuit.
    default_circuit.reset()
    # Enable querying the backup library.
    skidl.config.query_backup_lib = True
    # Instantiate parts from the non-existent library (should come from backup library).
    a = Part("crap", "R", footprint="null")
    b = Part("crap", "C", footprint="null")
    # Generate netlist.
    generate_netlist()


def test_backup_2():
    """Test backup parts library with netlist generation."""
    # Reset the library.
    SchLib.reset()
    # Create parts.
    a = Part("Device", "R", footprint="null")
    b = Part("Device", "C", footprint="null")
    c = Part("Device", "L", footprint="null")
    # Place parts in series.
    a & b & c
    # Get the number of pins per net before generating netlist.
    num_pins_per_net_1 = {net.name: len(net) for net in default_circuit.nets}
    # Generate netlist and create backup parts library.
    generate_netlist(do_backup=True)
    # Get the number of pins per net after generating netlist.
    num_pins_per_net_2 = {net.name: len(net) for net in default_circuit.nets}
    # Assert that the number of pins per net is the same before and after generating netlist.
    for nm in num_pins_per_net_1:
        assert num_pins_per_net_1[nm] == num_pins_per_net_2[nm]


def test_backup_3():
    """Test backup parts library with unit connections."""
    # Reset the library.
    SchLib.reset()
    # Create a part with units.
    rn1 = Part("Device", "R_Pack08_Split", footprint="null")
    # Connect units of the part.
    rn1.uA[1] & rn1.uC[3]
    # Generate netlist and create backup parts library.
    generate_netlist(do_backup=True)
    # Reset the circuit.
    default_circuit.reset()
    # Enable querying the backup library.
    skidl.config.query_backup_lib = True
    # Instantiate part from the non-existent library (should come from backup library).
    rn2 = Part("crap", "R_Pack08_Split", footprint="null")
    # Connect units of the part.
    rn2.uA[1] & rn2.uC[3]
    # Generate netlist.
    generate_netlist()


def test_lib_1():
    """Test library import and export."""
    # Reset the library.
    SchLib.reset()
    # Import the KiCad library.
    lib_kicad = SchLib("Device")
    # Export the library.
    lib_kicad.export("Device")
    # Reset the library.
    SchLib.reset()
    # Import the exported library.
    lib_skidl = SchLib("./Device", tool=SKIDL)
    # Assert that the original and exported libraries have the same number of parts.
    assert len(lib_kicad) == len(lib_skidl)
    # Reset the library.
    SchLib.reset()
    # Set the default tool to SKIDL.
    set_default_tool(SKIDL)
    # Disable querying the backup library.
    skidl.config.query_backup_lib = False
    # Instantiate parts from the library.
    a = Part("Device", "R")
    assert a.tool == SKIDL
    assert len(a.pins) == 2
    b = Part("Device", "L")
    assert b.tool == SKIDL
    assert len(b.pins) == 2
    c = Part("Device", "C")
    assert c.tool == SKIDL
    assert len(c.pins) == 2


def test_non_existing_lib_cannot_be_loaded():
    """Test loading a non-existing library."""
    # Reset the library.
    SchLib.reset()
    # Try to load a non-existing library for each tool.
    for tool in ALL_TOOLS:
        with pytest.raises(FileNotFoundError):
            lib = SchLib("non-existing", tool=tool)


def test_part_from_non_existing_lib_cannot_be_instantiated():
    """Test instantiating a part from a non-existing library."""
    # Reset the library.
    SchLib.reset()
    # Try to instantiate a part from a non-existing library for each tool.
    for tool in ALL_TOOLS:
        with pytest.raises((FileNotFoundError, ValueError)):
            part = Part("non-existing", "P", tool=tool)


def check_lib_part(part):
    """Check the integrity of a library part."""
    # Parse lib part to fully instantiate pins, etc.
    part.parse()
    # Get the list of pins.
    pins = to_list(part.get_pins())
    # Raise an exception if the part has no pins.
    if not pins:
        raise Exception(f"Part {part.name} has no pins!")
    # Get the list of pins for each unit.
    unit_pins = []
    for unit in part.unit.values():
        unit_pins.extend(unit.get_pins())
    # Remove duplicates of pins shared between units.
    unit_pins = list(set(unit_pins))
    # Raise an exception if the number of pins in the units doesn't match the total number of pins.
    if part.unit and len(unit_pins) != len(pins):
        raise Exception(
            f"Part {part.name} with {len(unit_pins)} pins in {len(part.unit)} units doesn't match {len(pins)} total part pins!"
        )
    # Raise an exception if the part has no pins.
    if len(part.pins) == 0:
        raise Exception(f"Part {part.name} has no pins: {part.pins}")


def test_lib_kicad_1():
    """Test KiCad library import and part checking."""
    # Reset the library.
    SchLib.reset()
    # Set the library name.
    lib_name = "Device"
    # Import the library.
    lib = SchLib(lib_name)
    # Get the list of part names.
    part_names = [part.name for part in lib.parts]
    # Get the default tool.
    tool = get_default_tool()
    # Read the library file.
    lines = find_and_read_file(
        lib_name, ext=lib_suffixes[tool], paths=lib_search_paths[tool]
    )[0].split("\n")
    # Count the number of parts in the library file.
    part_cnt = len([l for l in lines if l.startswith("ENDDEF")])
    # If no parts are found, parse the library file as an S-expression.
    if not part_cnt:
        nested_list = Sexp("\n".join(lines))
        parts = nested_list.search("kicad_symbol_lib/symbol", ignore_case=True)
        part_cnt = len(parts)
    # Assert that the number of parts in the library file matches the number of parts in the library.
    assert part_cnt == len(part_names)
    # Assert that the number of parts is within the expected range.
    assert part_cnt in (533, 559, 571, 596, 600, 538)
    # Check the integrity of each part in the library.
    for part in lib.parts:
        check_lib_part(part)


def test_lib_kicad_2():
    """Test another KiCad library import and part checking."""
    # Reset the library.
    SchLib.reset()
    # Set the library name.
    lib_name = "4xxx"
    # Import the library.
    lib = SchLib(lib_name)
    # Get the list of part names.
    part_names = [part.name for part in lib.parts]
    # Get the default tool.
    tool = get_default_tool()
    # Read the library file.
    lines = find_and_read_file(
        lib_name, ext=lib_suffixes[tool], paths=lib_search_paths[tool]
    )[0].split("\n")
    # Count the number of parts in the library file.
    part_cnt = len([l for l in lines if l.startswith("ENDDEF")])
    # If no parts are found, parse the library file as an S-expression.
    if not part_cnt:
        nested_list = Sexp("\n".join(lines))
        parts = {
            item[1]: item[2:] for item in nested_list[1:] if item[0].lower() == "symbol"
        }
        part_cnt = len(parts.keys())
    # Assert that the number of parts in the library file matches the number of parts in the library.
    assert part_cnt == len(part_names)
    # Assert that the number of parts is within the expected range.
    assert part_cnt in (44, 48, 49, 51)
    # Check the integrity of each part in the library.
    for part in lib.parts:
        check_lib_part(part)


def test_lib_kicad_top_level_pins():
    """Test KiCad library with top-level pins."""
    # Reset the library.
    SchLib.reset()
    # Set the library name.
    lib_name = "ecad_example"
    try:
        # Try to import the library.
        lib = SchLib(lib_name)
    except FileNotFoundError:
        # No test library exists for this tool.
        return
    # Get the default tool.
    tool = get_default_tool()
    # Get the list of part names.
    part_names = [part.name for part in lib.parts]
    # Open the .kicad_sym file and get the S-expression for each part.
    sexp, _ = find_and_read_file(
        lib_name, ext=lib_suffixes[tool], paths=lib_search_paths[tool]
    )
    nested_list = Sexp(sexp)
    parts = {
        item[1]: item[2:] for item in nested_list[1:] if item[0].lower() == "symbol"
    }
    # Assert that the number of parts in the library file matches the number of parts in the library.
    assert len(parts.keys()) == len(part_names)
    # Check the integrity of each part in the library.
    for name in parts.keys():
        part = lib[name]
    for part in lib.parts:
        check_lib_part(part)


# This test tries to load a library from the KiCad symbol repository.
# If the repository is not available, it will fail with a FileNotFoundError,
# which is expected and marked as an expected failure.
# Possibly the repository is not available because the test is being run in an environment without internet access,
# or because the repository URL has changed or is temporarily down.
@pytest.mark.xfail(raises=(FileNotFoundError,))
def test_lib_kicad_repository():
    """Test KiCad library repository."""
    # Reset the library.
    SchLib.reset()
    # Get the default tool.
    tool = get_default_tool()
    # Set the repository URLs for each tool.
    repo_urls = {
        KICAD5: "https://raw.githubusercontent.com/KiCad/kicad-symbols/master/",
        KICAD6: "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master",
        KICAD7: "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master",
        KICAD8: "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master",
        KICAD9: "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master",
        KICAD10: "https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master",
    }
    # Set the library name.
    lib_name = "4xxx"
    # Set the search paths to the repository URL.
    lib_search_paths[tool] = [repo_urls[tool]]
    # Import the library from the repository.
    lib_4xxx = SchLib(lib_name)
    # Assert that the library has parts.
    assert len(lib_4xxx.parts) > 0
    # Check the integrity of each part in the library.
    for part in lib_4xxx.parts:
        check_lib_part(part)


# Skip this test for KiCad 5 since the custom library doesn't exist in the KiCad 5 format.
@pytest.mark.skipif(
    os.environ.get("SKIDL_TOOL", "") == "KICAD5",
    reason="Custom library not available in KiCad 5",
)
def test_lib_custom():
    """Test custom library."""
    # Reset the library.
    SchLib.reset()
    # Set the library name.
    lib_name = "220-3342-00-0602J"
    # Create a custom library.
    lib = SchLib(lib_name)
    # Check that the part can be instantiated.
    part = lib["220-3342-00-0602J"]


@pytest.mark.parametrize("tool", [KICAD6, KICAD7, KICAD8, KICAD9, KICAD10])
def test_extended_symbol_keeps_its_own_properties(tool, tmp_path):
    """Test that a symbol which extends another only inherits the properties it lacks."""
    (tmp_path / "Derived.kicad_sym").write_text(
        """(kicad_symbol_lib (version 20211014) (generator kicad_symbol_editor)
  (symbol "OPA_SOIC"
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "OPA_SOIC" (id 1) (at 0 0 0))
    (property "Footprint" "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm" (id 2) (at 0 0 0))
    (property "ki_fp_filters" "SOIC*3.9x4.9mm*P1.27mm*" (id 3) (at 0 0 0))
    (property "Manufacturer" "ACME" (id 4) (at 0 0 0))
    (property "Order Code" "OPA-S" (id 5) (at 0 0 0))
    (symbol "OPA_SOIC_1_1"
      (pin input line (at -5.08 0 0) (length 2.54) (name "IN") (number "1"))
      (pin output line (at 5.08 0 180) (length 2.54) (name "OUT") (number "2"))
    )
  )
  (symbol "OPA_MSOP" (extends "OPA_SOIC")
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "OPA_MSOP" (id 1) (at 0 0 0))
    (property "Footprint" "Package_SO:MSOP-8_3x3mm_P0.65mm" (id 2) (at 0 0 0))
    (property "ki_fp_filters" "MSOP*3x3mm*P0.65mm*" (id 3) (at 0 0 0))
    (property "Order Code" "OPA-M" (id 4) (at 0 0 0))
    (property "Pins" "2" (id 5) (at 0 0 0))
  )
  (symbol "OPA_NO_FP" (extends "OPA_SOIC")
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "OPA_NO_FP" (id 1) (at 0 0 0))
    (property "Footprint" "" (id 2) (at 0 0 0))
  )
)
"""
    )
    # Libraries are parsed using the functions of the default tool.
    set_default_tool(tool)
    lib_search_paths[tool] = [str(tmp_path)]
    lib = SchLib("Derived", tool=tool, use_cache=False, use_pickle=False)

    # Properties in the child override those in the parent.
    child = Part(lib, "OPA_MSOP", dest=TEMPLATE)
    assert child.value == "OPA_MSOP"
    assert child.footprint == "Package_SO:MSOP-8_3x3mm_P0.65mm"
    assert child.ki_fp_filters == "MSOP*3x3mm*P0.65mm*"
    assert child.order_code == "OPA-M"

    # Everything else comes from the parent.
    assert child.manufacturer == "ACME"
    assert {pin.name for pin in child.pins} == {"IN", "OUT"}

    # An empty property doesn't replace the one in the parent.
    no_fp = Part(lib, "OPA_NO_FP", dest=TEMPLATE)
    assert no_fp.footprint == "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"

    # The parent isn't changed by the symbols that extend it.
    parent = Part(lib, "OPA_SOIC", dest=TEMPLATE)
    assert parent.footprint == "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
    assert parent.ki_fp_filters == "SOIC*3.9x4.9mm*P1.27mm*"
