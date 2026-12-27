# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

"""
Assignment of KiCad symbol properties to parts, shared by the KiCad tool modules.
"""


def set_symbol_props(part, props):
    """
    Set a part's footprint list and attributes from its symbol properties.

    Attributes that SKiDL has already defined for the part are left alone. The
    exception is attributes that came from the properties of a parent symbol
    (i.e., the part's symbol extends another one): a derived symbol's own
    properties replace those, unless they're empty. This matches KiCad, where an
    empty footprint or footprint filter is inherited from the parent.

    Args:
        part (Part): Part to be updated. If its symbol is derived, then the
            attributes of the parent must already have been copied to it.
        props (dict): Symbol properties keyed by their lower-case names. The value
            of each property is stored in its third element.
    """

    footprint = props["footprint"][2]
    if footprint or not part.fplist:
        part.fplist = [footprint]

    # Names of the attributes set from symbol properties. For a derived part,
    # this starts off with the ones copied from its parent.
    prop_attrs = set(vars(part).get("_symbol_prop_attrs", ()))
    inherited = frozenset(prop_attrs)
    already_defined = frozenset(vars(part))

    for prop_name, prop in props.items():
        attr = prop_name.replace(" ", "_").replace("/", "_")
        value = prop[2]
        if attr in already_defined and not (attr in inherited and value):
            continue
        setattr(part, attr, value)
        prop_attrs.add(attr)

    part._symbol_prop_attrs = prop_attrs
