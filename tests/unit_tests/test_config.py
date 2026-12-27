# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import json

import pytest

from skidl import config_


@pytest.fixture
def make_config(tmp_path, monkeypatch):
    """Return a function to create a config, as done by a script with the given name."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        config_, "_get_default_skidl_storage_dir", lambda: str(tmp_path / "storage")
    )

    def make(script_name):
        monkeypatch.setattr(config_, "get_script_name", lambda: script_name)
        return config_.SkidlConfig("kicad10")

    return make


def _stored(tmp_path):
    return json.loads((tmp_path / "storage" / ".skidlcfg").read_text())


def test_script_specific_backup_lib_is_not_stored(tmp_path, make_config):
    """A stored config shouldn't make other scripts use this script's backup library."""
    config = make_config("first")
    assert config.backup_lib_name == "first"
    config.query_backup_lib = False
    config.store()

    stored = _stored(tmp_path)
    assert not {"backup_lib_name", "backup_lib_file_name", "_script_defaults"} & set(stored)
    # Storing doesn't affect the config that's in use.
    assert config.backup_lib_name == "first"

    config = make_config("second")
    assert config.backup_lib_name == "second"
    assert config.backup_lib_file_name == "second_sklib.py"
    assert config.query_backup_lib is False  # Other settings are still stored.


def test_backup_lib_set_by_user_is_stored(tmp_path, make_config):
    config = make_config("first")
    config.backup_lib_name = "mine"
    config.backup_lib_file_name = "my_parts.py"
    config.store()

    # The settings also have to survive being loaded and stored again.
    for script in ("second", "mine"):
        config = make_config(script)
        assert config.backup_lib_name == "mine"
        assert config.backup_lib_file_name == "my_parts.py"
        config.store()
    assert _stored(tmp_path)["backup_lib_name"] == "mine"
