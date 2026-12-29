# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import pytest

from skidl import Part, netlist_to_skidl, generate_netlist, TEMPLATE, Net, subcircuit
from skidl.netlist_to_skidl import HierarchicalConverter


def test_parser_1():
    """Test the parser with a simple netlist."""

    @subcircuit
    def sub1(n1, n2):
        # Create resistor and capacitor parts as templates.
        r = Part("Device", "R", dest=TEMPLATE)
        c = Part("Device", "C", dest=TEMPLATE)

        # Create a simple circuit with two parallel branches in series.
        n1 & (r(value=0.001) | c(value=0.001)) & (r(value=0.002) | c(value=0.002)) & n2

    @subcircuit
    def main():
        # Create global nets
        i, o = Net(), Net()

        # Create subcircuits
        sub1(i, o)
        sub1(i, o)

    main()

    # Generate a netlist file and string from the circuit.
    netlist = generate_netlist(file_="test_parser_1.net")

    # Get comparison tuple for the original circuit.
    original_tuple = default_circuit.to_tuple()

    # Convert the netlist back to SKiDL code.
    netlist_to_skidl(netlist, output_dir="./test_parser_1")

    # Create __init__.py file in the output directory so import will work.
    with open("./test_parser_1/__init__.py", "w") as f:
        f.write("import main\n")

    default_circuit.mini_reset()

    # Import and execute the generated SKiDL code.
    import sys
    import os

    sys.path.insert(0, os.path.abspath("./test_parser_1"))
    import test_parser_1

    # Get the default circuit created by the generated SKiDL code.
    new_circuit = test_parser_1.__builtins__["default_circuit"]

    # Get comparison tuple for the reconstructed circuit.
    new_tuple = new_circuit.to_tuple()

    # Check that the original and new circuits are the same.
    assert original_tuple == new_tuple


def test_parser_boolean_property_without_value():
    """Test parsing a netlist with a property that has no value.

    KiCad 10 exports boolean component properties (e.g. exclude_from_bom,
    exclude_from_sim) as `(property (name "..."))` without a `(value ...)`
    child. The parser must treat the missing value as an empty string
    instead of crashing. (Upstream issue: devbisme/skidl PR #317.)
    """

    # Minimal KiCad 10 style netlist with a valueless boolean property.
    netlist = """
(export
    (version "E")
    (design
        (source "test.kicad_sch")
        (date "2026-07-02T16:56:33")
        (tool "Eeschema 10.0.3")
        (sheet
            (number "1")
            (name "/")
            (tstamps "/")))
    (components
        (comp
            (ref "P5")
            (value "MOUNTING_HOLE")
            (footprint "Footprints:MountingHole_3.2mm_M3_DIN965_Pad")
            (libsource
                (lib "ecc83-pp")
                (part "CONN_1")
                (description ""))
            (property
                (name "Sheetname")
                (value ""))
            (property
                (name "exclude_from_bom"))
            (sheetpath
                (names "/")
                (tstamps "/"))
            (tstamps "00000000-0000-0000-0000-000054a5890a")))
    (nets
        (net
            (code "1")
            (name "GND")
            (class "Default")
            (node
                (ref "P5")
                (pin "1")
                (pintype "passive")))))
"""

    # Parsing must not raise and the boolean property value must be "".
    converter = HierarchicalConverter(netlist)
    part = converter.netlist.parts[0]
    prop_values = {prop.name: prop.value for prop in part.properties}
    assert prop_values["exclude_from_bom"] == ""
    assert prop_values["Sheetname"] == ""

    # The full netlist-to-SKiDL conversion must also succeed.
    code = netlist_to_skidl(netlist)
    assert "P5" in code


def test_parser_missing_root_sheet():
    """Hierarchy whose root sheet is not enumerated must still convert.

    Some exporters (cs-native netlists) list only the leaf sheets, so a net
    spanning two subsheets has a lowest-common-ancestor sheet ('/') that is
    absent from the design/sheet block. The converter must synthesize the
    missing ancestor instead of raising ``KeyError: '/'`` in analyze_nets.
    """
    netlist = """
(export (version "E")
  (design
    (sheet (number "1") (name "/sub_a/") (tstamps "/a/"))
    (sheet (number "2") (name "/sub_b/") (tstamps "/b/")))
  (components
    (comp (ref "R1") (value "1k")
      (libsource (lib "Device") (part "R"))
      (sheetpath (names "/sub_a/") (tstamps "/a/")))
    (comp (ref "R2") (value "2k")
      (libsource (lib "Device") (part "R"))
      (sheetpath (names "/sub_b/") (tstamps "/b/"))))
  (nets
    (net (code "1") (name "/SHARED")
      (node (ref "R1") (pin "2"))
      (node (ref "R2") (pin "1")))
    (net (code "2") (name "/sub_a/A")
      (node (ref "R1") (pin "1")))
    (net (code "3") (name "/sub_b/B")
      (node (ref "R2") (pin "2")))))
"""
    import tempfile
    import os

    out_dir = tempfile.mkdtemp()
    # Must not raise KeyError: '/'.
    netlist_to_skidl(netlist, output_dir=out_dir)

    files = set(os.listdir(out_dir))
    # One @subcircuit file per leaf sheet, plus a synthesized top and a main.
    assert {"main.py", "top.py", "sub_a.py", "sub_b.py"} <= files
    top = open(os.path.join(out_dir, "top.py")).read()
    # The shared net is passed from the synthesized root into both subsheets.
    assert "sub_a(" in top and "sub_b(" in top
    assert "SHARED" in top


def test_netlist_to_skidl_colliding_net_names():
    """Nets whose names legalize to the same identifier must stay separate (#332)."""
    from skidl import Circuit

    with Circuit() as ckt:
        r1 = Part("Device", "R", footprint="Resistor_SMD:R_0805_2012Metric")
        r2 = Part("Device", "R", footprint="Resistor_SMD:R_0805_2012Metric")
        tp, tn = Net("Net-(U2-T+)"), Net("Net-(U2-T-)")
        r1[1] += tp
        r2[1] += tn
        r1[2] += r2[2]
        netlist = ckt.generate_netlist()

    code = netlist_to_skidl(netlist)

    # Each net gets its own identifier and keeps exactly one of the two pins.
    import re

    assigned = re.findall(r"^\s+(\w+) = Net\('(Net-\(U2-T[+-]\))'\)", code, re.M)
    assert len(assigned) == 2
    idents = [ident for ident, _ in assigned]
    assert len(set(idents)) == 2
    for ident in idents:
        conns = re.findall(rf"^\s+{ident} \+= (.*)$", code, re.M)
        assert len(conns) == 1
        assert len(conns[0].split(",")) == 1


def test_netlist_to_skidl_reserved_net_names():
    """Net names must not reuse component refs, sheet names, or SKiDL/Python names."""
    import re
    from skidl import Circuit

    with Circuit() as ckt:
        fp = "Resistor_SMD:R_0805_2012Metric"
        r1 = Part("Device", "R", footprint=fp, ref="R1")
        r2 = Part("Device", "R", footprint=fp, ref="R2")
        nets = [Net("R1"), Net("Part"), Net("class")]
        r1[1] += nets[0]
        r2[1] += nets[0]
        r1[2] += nets[1]
        r2[2] += nets[2]
        netlist = ckt.generate_netlist()

    code = netlist_to_skidl(netlist)

    # Variables bound to nets must be distinct from parts and SKiDL/Python names.
    net_vars = dict(
        (name, ident)
        for ident, name in re.findall(r"^\s+(\w+) = Net\('([^']*)'\)", code, re.M)
    )
    assert {"R1", "Part", "class"} <= set(net_vars)
    assert not {"R1", "R2", "Part", "class"} & set(net_vars.values())
    assert len(set(net_vars.values())) == len(net_vars)

    # Parts keep their own names and each net keeps its own pins.
    assert re.search(r"^\s+R1 = Part\(", code, re.M)
    conns = re.findall(rf"^\s+{net_vars['R1']} \+= (.*)$", code, re.M)
    assert conns == ["R1['1'], R2['1']"]


def test_netlist_to_skidl_escapes_string_fields():
    """Netlist strings with quotes, backslashes, or newlines stay literals (#344)."""
    import ast

    lib = "Lib'1"
    part = "Part'1"
    value = "10k' + str(__import__('os').system('echo pwned')) + '"
    footprint = "FP'1\\dir"
    description = 'line1\nline2\' "quoted"'
    ref = "R'1"
    pin_num = "1' + str(1) + '"
    net_name = "/NET' + str(1) + '"

    def kicad_escape(text):
        return text.replace("\\", "\\\\").replace('"', '\\"')

    netlist = f"""
(export (version "E")
  (design (source "board.kicad_sch") (tool "Eeschema 8.0.6")
    (sheet (number "1") (name "/") (tstamps "/")))
  (components
    (comp (ref "{kicad_escape(ref)}") (value "{kicad_escape(value)}")
      (footprint "{kicad_escape(footprint)}")
      (property (name "Description") (value "{kicad_escape(description)}"))
      (libsource (lib "{kicad_escape(lib)}") (part "{kicad_escape(part)}"))
      (sheetpath (names "/") (tstamps "/"))
      (tstamps "00000000-0000-4000-8000-000000000001")))
  (nets
    (net (code "1") (name "{kicad_escape(net_name)}")
      (node (ref "{kicad_escape(ref)}") (pin "{kicad_escape(pin_num)}")))))
"""

    code = netlist_to_skidl(netlist)
    tree = ast.parse(code)

    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef))
    net_call = next(
        n.value
        for n in func.body
        if isinstance(n, ast.Assign)
        and isinstance(n.value, ast.Call)
        and getattr(n.value.func, "id", None) == "Net"
    )
    assert isinstance(net_call.args[0], ast.Constant)
    assert net_call.args[0].value == net_name

    part_call = next(
        n.value
        for n in func.body
        if isinstance(n, ast.Assign)
        and isinstance(n.value, ast.Call)
        and getattr(n.value.func, "id", None) == "Part"
    )
    assert [a.value for a in part_call.args] == [lib, part]
    assert all(isinstance(a, ast.Constant) for a in part_call.args)
    kw = {k.arg: k.value for k in part_call.keywords}
    assert all(isinstance(v, ast.Constant) for v in kw.values())
    assert kw["value"].value == value
    assert kw["footprint"].value == footprint
    assert kw["description"].value == description
    assert kw["ref"].value == ref

    aug = next(n for n in func.body if isinstance(n, ast.AugAssign))
    assert isinstance(aug.value, ast.Subscript)
    assert isinstance(aug.value.slice, ast.Constant)
    assert aug.value.slice.value == pin_num
