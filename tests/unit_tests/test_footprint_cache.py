# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import pytest

import skidl
from skidl import part_query
from skidl.part_query import FootprintCache

# KiCad 6 wrote library table entries with unquoted name/type/uri fields,
# while KiCad 7 and later quote them.
FP_LIB_TABLE_ENTRIES = [
    ('(lib (name MyLib)(type KiCad)(uri "{uri}")(options "")(descr ""))', "KiCad 6"),
    (
        '(lib (name "MyLib")(type "KiCad")(uri "{uri}")(options "")(descr ""))',
        "KiCad 7+",
    ),
]


@pytest.mark.parametrize("entry,style", FP_LIB_TABLE_ENTRIES)
def test_footprint_cache_loads_kicad_library_table(tmp_path, entry, style):
    """Footprint libraries must be cached whether or not the table quotes its fields."""
    lib_dir = tmp_path / "MyLib.pretty"
    lib_dir.mkdir()
    (lib_dir / "R_0805.kicad_mod").write_text("(module R_0805)\n")
    (tmp_path / "fp-lib-table").write_text(
        "(fp_lib_table\n  (version 20211014)\n  " + entry.format(uri=lib_dir) + "\n)\n"
    )

    cache = FootprintCache()
    cache.load(str(tmp_path))

    assert list(cache.keys()) == ["MyLib"], f"{style} entry was skipped"
    assert cache["MyLib"]["path"] == str(lib_dir)
    assert list(cache["MyLib"]["modules"].keys()) == ["R_0805"]


def _make_lib(directory, name, *footprints):
    """Create a footprint library and return its table entry."""
    lib_dir = directory / f"{name}.pretty"
    lib_dir.mkdir(parents=True)
    for footprint in footprints:
        (lib_dir / f"{footprint}.kicad_mod").write_text(
            f'(footprint "{footprint}"\n  (descr "test {footprint}")\n'
            '  (pad "1" smd rect)\n  (pad "2" smd rect)\n)\n'
        )
    return _entry(name, "KiCad", lib_dir)


def _entry(name, type_, uri):
    return f'(lib (name "{name}") (type "{type_}") (uri "{uri}") (options "") (descr ""))'


def _write_table(path, *entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(["(fp_lib_table", "(version 7)", *entries, ")"]))
    return path


@pytest.fixture
def warnings(monkeypatch):
    """Collect the warnings issued while loading the cache."""
    msgs = []
    monkeypatch.setattr(part_query.active_logger, "bare_warning", msgs.append)
    return msgs


@pytest.fixture
def search_paths():
    """Use an empty footprint cache and return a function to set the search paths."""
    tool = skidl.get_default_tool()
    original = skidl.footprint_search_paths[tool]
    part_query.footprint_cache.reset()

    def set_paths(paths):
        skidl.footprint_search_paths[tool] = paths
        part_query.footprint_cache.reset()

    yield set_paths
    set_paths(original)


def _search(terms):
    return [
        (item[1], item[3])
        for item in part_query.search_footprints_iter(terms)
        if item[0] == "MODULE"
    ]


def test_footprint_cache_loads_nested_table(tmp_path, monkeypatch, warnings):
    """KiCad 10 refers to its stock libraries through another table."""
    monkeypatch.setenv("TEST_STOCK_DIR", str(tmp_path / "stock"))
    _write_table(
        tmp_path / "stock" / "fp-lib-table",
        _make_lib(tmp_path / "stock", "Stock", "R_0805"),
        _make_lib(tmp_path / "stock", "Shared", "OLD"),
    )
    _write_table(
        tmp_path / "user" / "fp-lib-table",
        _make_lib(tmp_path / "user", "Shared", "NEW"),
        _entry("KiCad", "Table", "${TEST_STOCK_DIR}/fp-lib-table"),
    )

    cache = FootprintCache()
    cache.load(str(tmp_path / "user"))

    assert set(cache) == {"Stock", "Shared"}
    assert list(cache["Stock"]["modules"]) == ["R_0805"]
    # The library in the user's own table has priority, whatever the order of the entries.
    assert list(cache["Shared"]["modules"]) == ["NEW"]
    assert not warnings


def test_footprint_cache_loads_table_file(tmp_path):
    table = _write_table(tmp_path / "my-table", _make_lib(tmp_path, "MyLib", "R_0805"))
    cache = FootprintCache()
    cache.load(str(table))
    assert list(cache) == ["MyLib"]


def test_footprint_cache_survives_bad_nested_tables(tmp_path, warnings):
    """Missing or circular tables get a warning, but the other libraries still load."""
    table = tmp_path / "fp-lib-table"
    _write_table(
        table,
        _entry("Missing", "Table", tmp_path / "missing" / "fp-lib-table"),
        _entry("Circular", "Table", table),
        _entry("Undefined", "Table", "${NO_SUCH_VAR_XYZ}/fp-lib-table"),
        _entry("Off", "Table", table).replace("(descr", "(disabled) (descr"),
        _make_lib(tmp_path, "MyLib", "R_0805"),
    )
    cache = FootprintCache()
    cache.load(str(tmp_path))
    assert list(cache) == ["MyLib"]
    assert len(warnings) == 3


def test_search_footprints_uses_every_search_path(tmp_path, search_paths, capsys):
    """The search used to raise a TypeError because it loaded the whole list as one path."""
    _write_table(
        tmp_path / "a" / "fp-lib-table", _make_lib(tmp_path / "a", "LibA", "R_0805")
    )
    _make_lib(tmp_path / "b", "LibB", "R_0603")
    # An empty path means no fp-lib-table was found, so it's ignored.
    search_paths([str(tmp_path / "a"), "", str(tmp_path / "b" / "LibB.pretty")])

    assert _search("R_") == [("LibA", "R_0805"), ("LibB", "R_0603")]
    assert _search("R_0603 #pads=2") == [("LibB", "R_0603")]  # From the filled cache.

    skidl.search_footprints("R_0805")
    assert "LibA: R_0805" in capsys.readouterr().out


def test_search_footprints_accepts_single_path(tmp_path, search_paths):
    """A bare string worked before, so it should continue to do so."""
    _make_lib(tmp_path, "MyLib", "R_0805")
    search_paths(str(tmp_path / "MyLib.pretty"))
    assert _search("R_0805") == [("MyLib", "R_0805")]
