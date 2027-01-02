# History

## Unreleased

- Fixed incorrect bus slicing #348.
- Fixed `Bus` copies (`bus()`, `bus.copy()`, `2 * bus`) sharing their nets with the original, which connected the buses to each other. Copies now have their own nets, and copying a bus whose nets already have pins raises a `ValueError`, as copying such a net does.
- Fixed part searches with parentheses: terms after a parenthesized group, or a second group, were combined with OR instead of AND, so `(low-noise|dip-8) opamp` also matched parts that are not opamps.
- KiCad 6-10 symbols that extend another symbol now keep their own footprint, footprint filters and other properties instead of getting those of the parent symbol.
- Fixed SPICE netlists silently joining different nets whose names become the same SPICE node name, such as `+5V` and `-5V` (both `_5V`), or `OUT` and `out` (SPICE ignores case). Colliding names now get a numeric suffix; use `node(net)` to get a net's actual node name (#341).
- Fixed SPICE subcircuit parts instantiated from a template converted with `convert_for_spice()` being netlisted with the pins of the template instead of their own, which left their connected pins on unconnected placeholder nodes.
- Placeholder nodes for unconnected SPICE subcircuit pins can no longer collide with a net or with each other.
- SPICE simulation now requires Python 3.12 or later, because the InSpice releases that install on earlier versions don't work there. The rest of SKiDL still runs on earlier versions, where importing `skidl.pyspice` raises an `ImportError` that explains this.
- Fixed `search_footprints()` and `search_footprints_iter()` raising a `TypeError` instead of searching the directories in `footprint_search_paths`.
- Footprint searches now include libraries from nested tables (`(type "Table")` entries in `fp-lib-table`), which is how KiCad 10 refers to its stock libraries.
- Parts derived from another KiCad symbol (using `extends`) now get their own footprint, footprint filters and custom properties instead of their parent's. Properties that are missing or empty are still inherited.
- `config.store()` no longer stores `backup_lib_name` and `backup_lib_file_name` when they're just the defaults derived from the running script, which made every other script use that script's backup library. Delete these entries from an existing `.skidlcfg` file if you didn't set them yourself.
- KiCad libraries, footprints and netlists are now read as UTF-8 instead of Latin-1, so names and descriptions with characters such as `Ω`, `µ` or `π` are no longer garbled. Any bytes that aren't valid UTF-8 are still read as Latin-1. The first use of each library, and the first part search, will be slower as cached libraries and the part search database are updated.
- Repaired 93 garbled strings in 13 of the libraries bundled with SKiDL, such as `π120U30` in `Isolator` and `EcoSmart™` in `Regulator_Switching`.
- Fixed pin lookups by name also returning a different pin whose number matches, such as `part["P4"]` returning both pin `P4` and pin number 4. Names and aliases in the same letter case are now preferred, and case is still ignored if there are none.
- Fixed `generate_xml()` producing malformed XML for any circuit with parts. Part fields are now written as `<field>` elements, and special characters such as `&`, `<` and quotes are escaped.
- Fixed `netlist_to_skidl` generating broken or unsafe Python when text in the netlist contained quotes or backslashes. A crafted netlist could insert code that ran with the generated script (#344).
- Fixed `SchLib` returning the first section loaded from a SPICE library when a different `lib_section` was requested, even in a later session. Each section is now cached separately.

## 3.1.0 (2026-12-20)

- `skidl-part-search` has two new options: `--show-sources` reports the tool, library search paths and part search database in use, and `--no-db` searches the part libraries directly instead of the database. `search_parts()` takes a matching `use_db` argument.
- Fixed the part search database recording some libraries under paths relative to the current directory, which made it re-read them on every search and report a missing `FPGA_Lattice` file.
- Every KiCad tool now falls back to `KICAD_SYMBOL_DIR` when its own `KICADxx_SYMBOL_DIR` isn't set, so one variable can serve all KiCad versions.
- Added `Circuit.generate_generic_netlist()` to write the generic netlist used for schematic generation to a file. That netlist now includes each symbol's pin name style.
- Schematic generation no longer depends on whether parts have footprints.
- `V` and `I` SPICE sources accept an `ac_value` for AC analysis alongside their DC value.
- Generated SPICE netlists include `.option rshunt=1e12`, so floating nodes no longer make the circuit matrix singular.
- Fixed a `NameError` when a connected pin has no matching SPICE pin; the error is now logged as intended.
- SPICE subcircuits keep their node order when a pin is unconnected.
- KiCad footprint library tables with quoted `type` fields now load.
- `netlist_to_skidl` keeps net variables distinct from each other and from reserved names (#332).
- Fixed pins keeping stale `p<number>` aliases: the random alias every new pin starts with, and the old alias after renumbering. A pin whose name equals its number no longer loses that alias when copied.
- Faster circuit building and checking:
  - `import skidl` no longer loads InSpice and matplotlib until SPICE is used (about 0.65 s to 0.13 s, and 81 MB to 32 MB).
  - Connecting many pins to one net is no longer quadratic (4000 pins: 22 s to 0.35 s).
  - Recording where objects are created, ERC net lookups, merging net names, `Circuit.get_nets()` and copying parts are all faster.
- Requires `schematizer >= 0.3.0` and `simp_sexp >= 0.3.3`. The newer `simp_sexp` parses KiCad files and writes netlists faster.

## 3.0.0 (2026-10-16)

- Schematic generation moved into the separate `schematizer` package. `generate_schematic()` is unchanged for users: it emits a generic netlist and hands it to `schematizer`, which does placement, routing, and file writing.
- Dropped schematic generation for KiCad 5. It required the legacy EESCHEMA `.sch` writer, which was retired along with the move; passing `KICAD5` now raises a `ValueError`. All other KiCad 5 outputs (netlist, PCB, XML) still work.
- `generate_svg()` no longer shells out to `netlistsvg` (which is no longer a dependency). It now draws the same placed-and-routed schematic that `generate_schematic()` produces, using the symbol graphics carried in the generic netlist. Hierarchical designs become one linked SVG page per sheet: a subcircuit is drawn in its parent as a clickable rectangle, and every child page links back to its parent and to the top sheet. `flatness` controls this exactly as it does for KiCad output. Consequences: the function now returns the output directory rather than a netlistsvg JSON dict, `layout_options` (an ELK setting) is ignored with a warning, and KiCad 5 SVG output is no longer available.
- `PlacementFailure` and `RoutingFailure` moved to `skidl.errors` and are importable from the top level (`from skidl import PlacementFailure`). The old `skidl.schematics.{place,route}` paths are gone.
- KiCad 10 `.kicad_symdir` symbol libraries (one `.kicad_sym` file per symbol) are now found and loaded, including `extends` and multi-unit symbols.
- The generic netlist passed to `schematizer` now carries part fields, net classes, and the no-connect net so NC flags are drawn.
- Fixed #326: fp-lib-table discovery now works with versioned KiCad preference paths on macOS and other platforms.
- Package configuration (setup and tox) moved into `pyproject.toml`. Testing for Python 3.6, 3.7 and 3.8 was dropped.

## 2.3.0 (2026-07-28)

- Added support for KiCad 10 (`KICAD10` tool identifier) along with KiCad 10 part libraries for testing.
- Fixed crashes when parsing KiCad 10 netlist properties that have no value (value-less boolean properties).
- Schematic generation improvements developed for KiCad 9 were propagated to KiCad 6, 7, and 8.
- Fixed orientation of vertical net labels so they always extend away from their pin (KiCad 6, 7, 8, and 9).
- Fixed missing power symbols (shown as `??`) in generated schematics.
- Corrected hierarchical UUIDs in part and sheet S-expressions so EESCHEMA displays the assigned part references without question marks.
- Fixed multi-unit part reference handling so all units share a single base reference rather than compound references.
- Added anchor-preserving net-label deconfliction that spreads overlapping labels and wires them back to their pins.
- Added a tool-agnostic `SchematicBackend` interface and moved placement/routing decisions into the shared `schematics` module.
- Added an opt-in `grid_blocks` placement option for laying out a bank of like-units in a grid floorplan.
- Added "snap" schematic layout features (decoupling-cap and IC-pin fan-out routing) to the refactored backend.
- Fixed the KiCad 8 library symbol grammar so exported symbols are compatible.
- `netlist_to_skidl` now synthesizes missing ancestor sheets (fixes `KeyError '/'`) and guards value-less KiCad 10 boolean properties.
- Corrected SPICE netlist generation so the order of pins is correct for parts and subcircuits.
- Added support for Python 3.14.
- Added a dedicated SPICE test environment/marker in tox.
- Expanded documentation (CLAUDE.md circuit design API, README KiCad library troubleshooting, list of SKiDL-related third-party tools).

## 2.2.3 (2026-04-08)

- Fixed #287 to remove circular import error that occurs under Windows.

## 2.2.2 (2026-04-03)

- Schematic generation added for KiCad 6, 7, 8 and 9.

## 2.2.1 (2025-12-13)

- Pin aliases are now updated after pin deletion, renaming, renumbering, and swapping.
- Footprint search paths for each version of KiCad are now lists of paths rather than a single path.
- File-like objects (like StringIO) are now accepted for things like netlist generation outputs. 

## 2.2.0 (2025-11-09)

- Fixed creation of SPICE netlists with illegal net names for XSPICE components.
- SQLITE databases are used for part search to improve performance.
- Add `__iter__` to `SchLib` to allow iteration over parts in the library.
- Added skidl-part-search command-line utility for searching part libraries.
- Part searches can now include nested, parenthesized search terms.
- Added handling of storage directory for pickle files and databases to configuration management.
- .skidlcfg is now searched for in platform-appropriate per-user directories.
- Alternate names in KiCad symbols are now added as aliases to part pins.
- Added chained indexing (`prt[name1][name2]`) or attributes (`prt[name1].name2`) to select a single pin from a list of part pins that all match with `name1`.
- Pin names containing spaces are now allowed if they are enclosed in single or double quotes.
- Subcircuit I/O can now be accessed as if it were a Part using bracket ([]) indexing.
- Individual bus lines can now be assigned and accessed by aliases.
- `initialize()` and `finalize()` were added to maintain hierarchy when using `SubCircuit` subclasses.
  
## 2.1.1 (2025-08-31)

- Added a cheatsheet for SKiDL 2.1.0.
- Fixed error in PyPi installation.

## 2.1.0 (2025-08-30)

- Fixed #238: tstamps were incorrectly generated for netlist files.
- [netlist_to_skidl]{.title-ref} now generates hierarchical SKiDL code
  that mirrors the hierarchy found in the netlist.
- Parts can be assigned a part class that stores attributes for a set of
  parts.
- Nets can be assigned a net class that stores attributes for a set of
  nets.
- [SubCircuits]{.title-ref} have taken over the [Group]{.title-ref}
  functionality. ([Group]{.title-ref} has been maintained for backwards
  compatibility.)
- [Circuits]{.title-ref} now include a tree of [Node]{.title-ref}
  objects that stores the hierarchical structure.
- Improved tracking of netlist objects back to the source line where
  they were instantiated.
- InSpice has replaced PySpice to allow the use of newer versions of the
  ngspice simulator.
- [KICAD9]{.title-ref} tool identifier added to support KiCad 9.

## 2.0.1 (2024-12-11)

- Fixed #233: Imported [active_logger]{.title-ref} into
  generate_schematic.py of KiCad 6, 7, 8.
- Fixed #235: Removed merging of multi-segment nets when generating
  netlists, XML, SVG, DOT because it removes pins from existing net
  references. Only merge for schematic generation or SPICE simulation.

## 2.0.0 (2024-11-27)

- No longer compatible with Python 2.
- [\@package]{.title-ref} decorator removed.
- Additional [Part]{.title-ref} attributes can be specified when
  exporting libraries.
- Added [unexpio]{.title-ref} dict to [Interface]{.title-ref} objects
  for accessing I/O without buses expanded into individual nets.
- Added connect() and \_\_iadd\_\_() methods to interconnect
  [Interface]{.title-ref} objects.
- Part libraries are pickled when first loaded for faster access on
  subsequent accesses. The directory for storing the pickled library
  files is specified in the SKiDL configuration file.
- The [KICAD]{.title-ref} tool identifier now points to
  [KICAD8]{.title-ref}.

## 1.2.2 (2024-07-13)

- Added SVG schematic generation feature for KiCad 6, 7, and 8.
- Added backend tool identifiers of [KICAD5]{.title-ref},
  [KICAD6]{.title-ref}, [KICAD7]{.title-ref}, and [KICAD8]{.title-ref}.
- For compatibility, [KICAD]{.title-ref} tool identifier points to
  [KICAD5]{.title-ref}.

## 1.2.1 (2023-07-26)

- [is_url]{.title-ref} function fixed to solve problems with
  [search]{.title-ref} and loading libraries.

## 1.2.0 (2023-07-14)

- Added ability to generate an editable schematic from a Circuit object.
  (Currently only works for KiCad V5.)
- Added Group object for creating hierarchy without using function
  calls.
- [generate_pcb]{.title-ref} now takes an optional list of footprint
  library directories.
- If not explicitly declared, [Part]{.title-ref} objects will load the
  default footprint from their symbol definition.
- Added [empty_footprint_handler()]{.title-ref} for parts without
  footprints that logs errors by default but can be overriden by the
  user.
- Symbol libraries can now be searched on remote repositories by placing
  the URL in the [lib_search_paths]{.title-ref} dictionary. KiCad V6
  symbols are found at
  [https://gitlab.com/kicad/libraries/kicad-symbols/-/raw/master]{.title-ref}
  and V5 symbols are at
  [https://raw.githubusercontent.com/KiCad/kicad-symbols/master/]{.title-ref}.
- [Part]{.title-ref} pins can now be sorted and retrieved in order using
  the [ordered_pins]{.title-ref} property.

## 1.1.0 (2021-10-22)

- Added [generate_pcb()]{.title-ref} function to create a PCB file
  directly from a [Circuit]{.title-ref} object. (Currently only works
  for KiCad.)
- Added [PartTmplt]{.title-ref} shortcut which creates a Part template
  using [dest=TEMPLATE]{.title-ref} implicitly.

## 1.0.0 (2021-05-09)

- Buses can now be created without names and a name will be
  automatically assigned. Or use \"name=\...\" to manually assign a
  name. Or just place a string in the list of arguments and that will be
  used.
- Footprint search can now process directories of footprints without the
  need for an [fp-lib-table]{.title-ref} file.
- [Part]{.title-ref} fields can now be accessed using attributes.
- Creating fields requires use of [Part.fields\[key\]]{.title-ref}
  instead of Part.key.
- Added context manager for [Circuit]{.title-ref} object so Parts/Nets
  can be joined using a [with\...]{.title-ref} statement.
- Adding/removing [Parts]{.title-ref} to/from a [Circuit]{.title-ref}
  can now be done using [+=]{.title-ref} and [-=]{.title-ref}.
- Tags can be added to [Parts]{.title-ref} and [Circuits]{.title-ref}
  for hierarchical naming.
- [Part]{.title-ref} values can now be assigned arbitrary objects
  including units from either PySpice or Pint.
- Multi-function pin names can now be split into a collection of shorter
  aliases, thus reducing the need to access pins using regexes.
- Schematics can now be automatically using the KiCad symbol graphics
  for the parts.
- The library interface now handles the Skywater 130 SPICE libraries.

## 0.0.30 (2020-05-16)

- Added \@package decorator to make subcircuits act like Parts.
- Interfaces now act like dictionaries so the \*\* operator works as
  expected.
- Interface I/O can now be accessed using brackets (\[\]) and via
  attributes (e.g., intfc.a).
- Interface I/O can now be assigned aliases.
- Added tee() function for creating T-junctions in networks.
- Custom ERCs can now be added using the [erc_assert]{.title-ref}
  function.
- Aliases take precedence over default pin names.
- Substring matching in pin names can be enabled/disabled (off by
  default).

## 0.0.29 (2020-01-30)

- Added XSPICE parts capability to SPICE simulations.
- Unconnected XSPICE ports now are set to NULL in SPICE node lists.
- Added no_files() function to disable output to files of netlists,
  ERCs, logs, backup libs.

## 0.0.28 (2019-12-17)

- The `zyc` utility was split into a separate repository and placed on
  PyPi.
- Fixed slicing of grouped part pins so things like `ram['A[1]']` won\'t
  grab `A1`, `A10`, `A11`, etc.

## 0.0.27 (2019-12-16)

- Prevent changing the name of net 0 when generating a SPICE netlist.
- Fixed Pin, Net, Bus and Part iterators so they\'ll work in nested
  loops.
- Part units are automatically added when a part is parsed.
- Files are now opened for reading using latin_1 encoding to allow
  special symbols used by KiCad.
- Part pins can now be aliased directly, e.g. [uc\[5\].aliases +=
  \'gp0\']{.title-ref}.
- Added class method get() to Part to allow finding a part based on
  name, reference, description.
- Refactored ERC functions to allow user-extensibility.
- Created a base object for Circuit, Part, Pin, Net, and Bus objects.
- Added an aliases property to the SKiDL base object so all its children
  could be aliased.
- Updated to perform simulations with ngspice version 30.
- Added a notes property to allow attachment of user notes to Parts,
  Pins, Nets, etc.
- Added net class to net objects for specifying net-specific design
  rules in PCBNEW.
- Ignore multiple pins with the same number in symbols with DeMorgan
  equivalents.
- Fixed problem with non-ASCII chars (e.g. Ohms) in strings.
- Sped-up part/net naming using heap/cache, binary search, sets.
- Sped-up by storing net traversals to avoid recomputation.
- Fixed processing of slices in things like sdram\[\'A\[0:15\]\'\].
- Sped-up part_search() by eliminating unnecessary part parsing.
- Improved schematic generation with graphviz.
- Search now allows AND/OR of parenthesized terms.
- New GUI for searching for parts and footprints.
- Footprint libraries to search are now selected from the global
  fp-lib-table file.
- KiCad library component field values are now stored in a dict in Part
  indexed by the field name or F0, F1, F2\...
- KiCad library component field values are also stored as Part
  attributes using the field name or F0, F1, F2\...
- Added [p]{.title-ref} and [n]{.title-ref} attributes to
  [Part]{.title-ref} object to permit explicit reference to pin numbers
  or names.

## 0.0.26 (2019-01-25)

- `search` command no longer looks in backup library because that leads
  to erroneous hits in all libraries.
- Part objects will now iterate through their pins and len() will return
  the number of pins.
- Updated netlist_to_skidl utility to account for new version of
  kinparse.

## 0.0.25 (2018-12-30)

- Updated website.
- KISYSMOD is no longer used to find part libraries, only
  KICAD_SYMBOL_DIR is used now.

## 0.0.24 (2018-09-15)

- Fixed an error where creating a backup part library for a design would
  create extra pins attached to the nets.

## 0.0.23 (2018-08-25)

- Added Network objects to make it easy to create serial & parallel
  combinations of two-pin parts.
- SKiDL design hierarchy is now embedded in the KiCad netlist that\'s
  generated.

## 0.0.22 (2018-05-XX)

- Added Interface objects for storing complicated sets of I/O signals
  for subsystems.
- ERC no longer redundantly checks every segment of a multi-segment net
  and reports multiple errors.
- copy() function of Part, Bus, Pin, Net objects now returns a scalar
  object while copy(1) returns a list with one object.
- Bus, Pin, and Net objects now have iterators.
- Corrected initialization of KiCad library search paths.

------------------------------------------------------------------------

## 0.0.21 (2018-04-30)

- Added pull() and fetch() methods for getting/creating existing/new Net
  and Bus objects.
- Added drive property to pins to override their default pin function
  attribute.
- Part pins and units can now be accessed as attributes.
- Nets, pins, and buses now support the width property.
- Indexing with brackets now works equivalently for pins, nets, and
  buses.
- Grouped part pins (such as address and data buses) can now be accessed
  using a slice-like notation, e.g. memory\[\'ADDR\[0:7\]\'\].

## 0.0.20 (2018-03-08)

- Matching of pin lists now begins with normal string matching before
  using regexes.
- Added more tests and fixed existing tests.

## 0.0.19 (2018-02-20)

- Selecting part pins now looks for exact match before falling back to
  regex matching.
- PySpice now needs to be manually installed to perform SPICE
  simulations.
- SPICE simulations of subcircuits (.SUBCKT) now supported.
- Improvements/additions to the library of supported SPICE parts.

## 0.0.18 (2018-02-07)

- SPICE simulations of circuits now supported (Python 3 only).

## 0.0.17 (2018-01-23)

- Modularized code into separate files.

## 0.0.16 (2018-01-16)

- Parsing of KiCad EESchema libraries made more robust.
- DEFAULT_TOOL replaced with set_default_tool() function.
- Some code simplification by using a context manager for opening files.

## 0.0.15 (2018-01-09)

- Testing made more robust.

## 0.0.14 (2018-01-05)

- KiCad netlists are now parsed using the external package kinparse.
- Cleaned-up pylint-identified issues.
- Removed absolute file paths to libraries from tests.

## 0.0.13 (2017-08-20)

- Fixed problem where the search function was only returning parts found
  in the last library searched.

## 0.0.12 (2017-04-20)

- Use of builtin now works with Python 2 & 3.
- Started using namedtuple in some places (like net traversal) for
  clarity.
- Corrected pin-to-pin connections so if a net is created, it goes into
  the same Circuit the pins are members of.
- Part templates can now contain a reference to a Circuit object that
  will be applied when the template is instantiated.
- When pins are connected to nets, or nets to nets, the resulting set of
  connected nets are all given the same name.
- Buses are not added to a Circuit object if they are already members of
  it. This fix caused the next problem.
- Buses weren\'t getting added to the Circuit object because they
  already contained a reference to the Circuit. Fixed by clearing ref
  before adding to Circuit.
- Created mini_reset() method to clear circuitry without clearing
  library cache so the libraries don\'t have to be loaded again (slow).
- search() utility now prints the names of libraries as they are
  searched so user sees progress.
- Fixed exceptions if part definition contained non-unicode stuff.
- Hide exceptions that occur when using the show() utility.
- More tests added for NC nets and hand-crafted parts.
- default_circuit and the NC net for the active circuit are now made
  accessible in all modules using \_\_builtin\_\_.
- Corrected error messages that referenced wrong/non-existing variable.
- Inserted NO_LIB for the library if it doesn\'t exist when generating
  KiCad netlists or XML.
- Attributes can now be passed when creating a Circuit object.
- Pins are now associated with part when added to the part.
- Minimum and maximum pins for a part are now computed as needed.
- Each Circuit object now has its own NC net.
- Added tests for bus movement and copying.
- Implemented bus movement between Circuit objects.
- Additional test cases were created.
- Nets and Parts can now be removed from Circuits.
- The circuit that pins and nets are in is now checked before
  connections are made so cross-circuit connections are not created.
- Default members were added to Pin and Part objects so they would
  always exist and not cause errors when missing.
- Implemented moving Parts and Nets from one circuit to another
  (almost).
- Nets with no attached pins are now added to a circuit.
- Re-wrote some tests to account for the presence of no-pin nets in a
  circuit.
- A class method was missing its \'self\' argument.
- Fixed \@subcircuit decorator so it won\'t cause an error if the
  function it decorates doesn\'t have a \'circuit\' keyword argument.
- Split the unit tests across multiple files. Added setup/teardown code.
- Added capability to create multiple, independent Circuit objects to
  which Parts and Nets can be assigned. The default circuit is still the
  target if not Circuit is explicitly referenced.
- Added IOError to exception list for opening a SKiDL part library.

## 0.0.11 (2017-04-04)

- Part libraries in SKiDL format are now supported.
- Parts can now be created on-the-fly and instantiated or added to
  libraries.
- The parts used in a circuit can be stored in a backup SKiDL library
  and used if the original libraries are missing.
- The KiCad standard part libraries were converted to SKiDL libraries
  and placed in skidl.libs.

## 0.0.10 (2017-03-13)

- Nets without pins can now be merged.
- Parts and Pins are now sorted when netlists are generated.
- For an existing Bus, new bus lines can be inserted at any position or
  the bus can be extended.

## 0.0.9 (2017-02-16)

- Use getattr() instead of \_\_class\_\_.\_\_dict\_\_ so that subclasses
  of SKiDL objects can find attributes named within strings without
  searching the \_\_mor\_\_.

## 0.0.8 (2017-01-11)

- skidl_to_netlist now uses templates.
- Default operation of search() is now less exacting.
- Traceback is now suppressed if show() is passed a part name not in a
  library.

## 0.0.7 (2016-09-11)

- Lack of KISYSMOD environment variable no longer causes an exception.
- requirements.txt file now references the requirements from setup.py.
- Changed setup so it generates a pckg_info file with version, author,
  email.

## 0.0.6 (2016-09-10)

- Fixed error caused when trying to find script name when SKiDL is run
  in interactive mode.
- Silenced errors/warnings when loading KiCad part description (.dcm)
  files.

## 0.0.5 (2016-09-07)

- SKiDL now searches for parts with a user-configurable list of library
  search paths.
- Part descriptions and keywords are now loaded from the .dcm file
  associated with a .lib file.

## 0.0.4 (2016-08-27)

- SKiDL scripts can now output netlists in XML format.

## 0.0.3 (2016-08-25)

- Added command-line utility to convert netlists into SKiDL programs.

## 0.0.2 (2016-08-17)

- Changed the link to the documentation.

## 0.0.1 (2016-08-16)

- First release on PyPI.
