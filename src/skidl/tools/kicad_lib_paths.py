# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

"""
Default part library search paths shared by the KiCad tool modules.
"""

import os

from skidl.logger import active_logger


def default_kicad_lib_paths(kicad_version):
    """
    Return the default list of directories to search for KiCad part libraries.

    The current directory is always searched. The KiCad symbol libraries are
    found from the KICAD<version>_SYMBOL_DIR environment variable (e.g.
    KICAD10_SYMBOL_DIR) or, if that isn't set, from KICAD_SYMBOL_DIR.

    Args:
        kicad_version (str): KiCad major version number, e.g. "10".

    Returns:
        list: Directories to search for part libraries.
    """

    # Start search for part libraries in the current directory.
    paths = ["."]

    # Add the location of the default KiCad part libraries.
    env_vars = [f"KICAD{kicad_version}_SYMBOL_DIR", "KICAD_SYMBOL_DIR"]
    for env_var in env_vars:
        symbol_dir = os.environ.get(env_var)
        if symbol_dir:
            paths.append(symbol_dir)
            break
    else:
        active_logger.warning(
            f"Neither the {env_vars[0]} nor the {env_vars[1]} environment variable is set, "
            "so the default KiCad symbol libraries won't be searched."
        )

    return paths
