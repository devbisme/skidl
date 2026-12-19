# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

"""
Tests for finding the KiCad symbol directories from the
KICAD<version>_SYMBOL_DIR and KICAD_SYMBOL_DIR environment variables.
"""

import pytest

from skidl.tools import tool_modules
from skidl.tools import kicad_lib_paths

KICAD_VERSIONS = ["5", "6", "7", "8", "9", "10"]


@pytest.fixture
def clean_env(monkeypatch):
    """Remove all KiCad symbol-dir variables and record any warnings issued."""
    for version in KICAD_VERSIONS:
        monkeypatch.delenv(f"KICAD{version}_SYMBOL_DIR", raising=False)
    monkeypatch.delenv("KICAD_SYMBOL_DIR", raising=False)

    warnings = []
    monkeypatch.setattr(
        kicad_lib_paths.active_logger,
        "warning",
        lambda msg, *args, **kwargs: warnings.append(msg),
    )
    return monkeypatch, warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_versioned_symbol_dir(clean_env, version):
    """KICAD<version>_SYMBOL_DIR is used when it's the only one set."""
    monkeypatch, warnings = clean_env
    monkeypatch.setenv(f"KICAD{version}_SYMBOL_DIR", "/versioned/symbols")

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == [".", "/versioned/symbols"]
    assert not warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_versioned_symbol_dir_takes_precedence(clean_env, version):
    """KICAD<version>_SYMBOL_DIR is used instead of KICAD_SYMBOL_DIR when both are set."""
    monkeypatch, warnings = clean_env
    monkeypatch.setenv(f"KICAD{version}_SYMBOL_DIR", "/versioned/symbols")
    monkeypatch.setenv("KICAD_SYMBOL_DIR", "/generic/symbols")

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == [".", "/versioned/symbols"]
    assert not warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_generic_symbol_dir_fallback(clean_env, version):
    """KICAD_SYMBOL_DIR is used when KICAD<version>_SYMBOL_DIR isn't set."""
    monkeypatch, warnings = clean_env
    monkeypatch.setenv("KICAD_SYMBOL_DIR", "/generic/symbols")

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == [".", "/generic/symbols"]
    assert not warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_other_version_symbol_dir_ignored(clean_env, version):
    """A symbol-dir variable for a different KiCad version is not used."""
    monkeypatch, warnings = clean_env
    other = "9" if version != "9" else "8"
    monkeypatch.setenv(f"KICAD{other}_SYMBOL_DIR", "/other/symbols")
    monkeypatch.setenv("KICAD_SYMBOL_DIR", "/generic/symbols")

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == [".", "/generic/symbols"]
    assert not warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_empty_versioned_symbol_dir_falls_back(clean_env, version):
    """An empty KICAD<version>_SYMBOL_DIR is treated as unset."""
    monkeypatch, warnings = clean_env
    monkeypatch.setenv(f"KICAD{version}_SYMBOL_DIR", "")
    monkeypatch.setenv("KICAD_SYMBOL_DIR", "/generic/symbols")

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == [".", "/generic/symbols"]
    assert not warnings


@pytest.mark.parametrize("version", KICAD_VERSIONS)
def test_no_symbol_dir_warns(clean_env, version):
    """With neither variable set, only the current directory is searched and a warning names both."""
    monkeypatch, warnings = clean_env

    paths = tool_modules[f"kicad{version}"].default_lib_paths()

    assert paths == ["."]
    assert len(warnings) == 1
    assert f"KICAD{version}_SYMBOL_DIR" in warnings[0]
    assert "KICAD_SYMBOL_DIR" in warnings[0]
