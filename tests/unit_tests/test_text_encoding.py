# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import os
import pickle
import re
from pathlib import Path

import pytest

import skidl
from skidl import (
    KICAD5,
    KICAD6,
    KICAD7,
    KICAD8,
    KICAD9,
    KICAD10,
    TEMPLATE,
    Circuit,
    Part,
    SchLib,
    part_query,
    schlib,
)
from skidl.netlist_to_skidl import netlist_to_skidl
from skidl.utilities import find_and_read_file, open_text, to_text

NAME = "π120Ω"
DESCR = "1µs isolator, 5kΩ, ±2°C, 日本"

SEXP_LIB = f"""(kicad_symbol_lib (version 20211014) (generator kicad_symbol_editor)
  (symbol "{NAME}"
    (property "Reference" "U" (id 0) (at 0 0 0))
    (property "Value" "{NAME}" (id 1) (at 0 0 0))
    (property "ki_description" "{DESCR}" (id 4) (at 0 0 0))
    (property "Description" "{DESCR}" (id 5) (at 0 0 0))
    (symbol "{NAME}_1_1"
      (pin input line (at 0 0 0) (length 2.54) (name "Vµ" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
    )
  )
)
"""

KICAD5_LIB = f"""EESchema-LIBRARY Version 2.4
#encoding utf-8
#
DEF {NAME} U 0 40 Y Y 1 F N
F0 "U" 0 100 50 H V C CNN
F1 "{NAME}" 0 -100 50 H V C CNN
F2 "" 0 0 50 H I C CNN
F3 "" 0 0 50 H I C CNN
DRAW
X Vµ 1 -200 0 100 R 50 50 1 1 I
ENDDRAW
ENDDEF
#
#End Library
"""

KICAD5_DCM = f"EESchema-DOCLIB  Version 2.0\n#\n$CMP {NAME}\nD {DESCR}\n$ENDCMP\n#\n#End Doc Library\n"


def _garbled(text):
    """Return UTF-8 text as it was misread by earlier versions of SKiDL."""
    return text.encode("utf-8").decode("latin_1")


@pytest.fixture
def lib_dir(tmp_path, monkeypatch):
    """Use empty directories for libraries, pickles and the search database."""
    monkeypatch.setitem(skidl.config, "pickle_dir", str(tmp_path / "pickles"))
    monkeypatch.setitem(vars(skidl.config), "pickle_dir", str(tmp_path / "pickles"))
    libs = tmp_path / "libs"
    libs.mkdir()
    (tmp_path / "pickles").mkdir()
    SchLib.reset()
    yield libs
    SchLib.reset()


def _write_sexp_lib(lib_dir):
    path = lib_dir / "Utf8Lib.kicad_sym"
    path.write_text(SEXP_LIB, encoding="utf-8")
    return str(path)


@pytest.mark.parametrize("tool", [KICAD5, KICAD6, KICAD7, KICAD8, KICAD9, KICAD10])
def test_library_is_read_as_utf8(lib_dir, tool):
    if tool == KICAD5:
        path = lib_dir / "Utf8Lib.lib"
        path.write_text(KICAD5_LIB, encoding="utf-8")
        (lib_dir / "Utf8Lib.dcm").write_text(KICAD5_DCM, encoding="utf-8")
    else:
        path = _write_sexp_lib(lib_dir)
    part = Part(SchLib(str(path), tool=tool), NAME, tool=tool, dest=TEMPLATE)
    assert part.name == NAME
    assert part.value == NAME
    assert part.description == DESCR
    assert part.pins[0].name == "Vµ"


def test_symdir_is_read_as_utf8(lib_dir):
    symdir = lib_dir / "Utf8Dir.kicad_symdir"
    symdir.mkdir()
    (symdir / "part.kicad_sym").write_text(SEXP_LIB, encoding="utf-8")
    lib = SchLib(str(symdir), tool=KICAD10)
    assert Part(lib, NAME, tool=KICAD10, dest=TEMPLATE).description == DESCR


def test_text_that_is_not_utf8_is_read_as_latin_1(tmp_path):
    """SPICE models often have a Latin-1 degree or micro sign."""
    contents = "* 25°C, 5µA\r\n".encode("latin_1") + "Ω\n".encode("utf-8")
    path = tmp_path / "model.lib"
    path.write_bytes(contents)
    with open_text(str(path)) as fp:
        assert fp.read() == "* 25°C, 5µA\nΩ\n"
    assert find_and_read_file(str(path))[0] == "* 25°C, 5µA\nΩ\n"
    # File contents fetched from a URL are bytes.
    assert to_text(contents) == "* 25°C, 5µA\r\nΩ\n"


def test_byte_order_mark_is_skipped(tmp_path):
    path = tmp_path / "bom.lib"
    path.write_text(KICAD5_LIB, encoding="utf-8-sig")
    with open_text(str(path)) as fp:
        assert fp.read().startswith("EESchema-LIBRARY")


def test_pickled_library_from_earlier_version_is_replaced(lib_dir, monkeypatch):
    path = _write_sexp_lib(lib_dir)

    # Create a pickled library like those made before libraries were read as UTF-8.
    lib = SchLib(path, tool=KICAD10)
    del lib.lib_reader_version
    lib.parts[0].description = _garbled(DESCR)
    (pickle_file,) = os.listdir(skidl.config.pickle_dir)
    pickle_file = os.path.join(skidl.config.pickle_dir, pickle_file)
    with open(pickle_file, "wb") as f:
        pickle.dump(lib, f)

    SchLib.reset()
    assert SchLib(path, tool=KICAD10)[NAME].description == DESCR

    # The replacement is up-to-date, so it's used instead of reading the library again.
    SchLib.reset()
    monkeypatch.setattr(
        skidl.tools.tool_modules[KICAD10], "load_sch_lib", lambda *a, **k: 1 / 0
    )
    assert SchLib(path, tool=KICAD10)[NAME].description == DESCR


def test_search_db_from_earlier_version_is_updated(lib_dir, tmp_path):
    path = _write_sexp_lib(lib_dir)
    db = part_query.PartSearchDB(db_dir=str(tmp_path), tool=KICAD10)
    db.add_lib(path)

    # Make the database look like one made before libraries were read as UTF-8.
    db._cur.execute("UPDATE parts SET part_name = ?", (_garbled(NAME),))
    db._cur.execute("PRAGMA user_version = 0")
    db._conn.commit()
    db._conn.close()

    for _ in range(2):  # The second time, there's nothing to update.
        db = part_query.PartSearchDB(db_dir=str(tmp_path), tool=KICAD10)
        rows = db._cur.execute("SELECT part_name, description FROM parts").fetchall()
        assert [tuple(row) for row in rows] == [(NAME, DESCR)]
        version = db._cur.execute("PRAGMA user_version").fetchone()[0]
        assert version == schlib.LIB_READER_VERSION
        db._conn.close()


def test_netlist_round_trip_keeps_utf8(lib_dir, tmp_path):
    path = _write_sexp_lib(lib_dir)
    circuit = Circuit()
    part = Part(SchLib(path, tool=KICAD10), NAME, tool=KICAD10, circuit=circuit)
    part.footprint = "Lib:FP"
    netlist_file = tmp_path / "design.net"
    circuit.generate_netlist(file_=str(netlist_file), tool=KICAD10)
    assert NAME in netlist_file.read_text(encoding="utf-8")
    assert NAME in netlist_to_skidl(str(netlist_file))


def test_footprints_are_read_as_utf8(tmp_path):
    lib = tmp_path / "Lib.pretty"
    lib.mkdir()
    (lib / "FP.kicad_mod").write_text(
        f'(footprint "FP"\n  (descr "{DESCR}")\n)\n', encoding="utf-8"
    )
    tool = skidl.get_default_tool()
    original = skidl.footprint_search_paths[tool]
    try:
        skidl.footprint_search_paths[tool] = [str(lib)]
        part_query.footprint_cache.reset()
        found = [i for i in part_query.search_footprints_iter("5kΩ") if i[0] == "MODULE"]
        assert [i[3] for i in found] == ["FP"]
    finally:
        skidl.footprint_search_paths[tool] = original
        part_query.footprint_cache.reset()


def test_bundled_libraries_are_not_garbled():
    """The SKiDL versions of the KiCad libraries were made from text misread as Latin-1."""
    # UTF-8 bytes that were read as Latin-1. Those after the first may be escaped.
    garbled = re.compile(r"[\u00c2-\u00f4](?:[\u0080-\u00bf]|\\x[89ab][0-9a-f])")
    lib_files = list((Path(skidl.__file__).parent / "tools/skidl/libs").glob("*.py"))
    assert lib_files
    bad = [f.name for f in lib_files if garbled.search(f.read_text(encoding="utf-8"))]
    assert not bad
