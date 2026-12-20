title: SKiDL 3.1.0 Release
date: 2026-12-20
author: Dave Vandenbout
slug: skidl-three-dot-one-dot-zero-release

Well, SKiDL **3.1.0** is out. Nothing got ripped out and moved into its own package
this time (that was 3.0.0). Mostly, SKiDL got faster. It also got easier to point at your
KiCad libraries, picked up a few SPICE features, and lost some bugs.

**It's faster.** I timed a test circuit of 800 resistor-capacitor pairs plus eight STM32s:

* Building the circuit went from 3.1 seconds to 1.4 seconds, and ERC went from 0.68 seconds
  to 0.11 seconds.
* `import skidl` used to load InSpice (which drags in matplotlib) even if you never simulated
  anything. Now that waits until you use SPICE, so the import dropped from 0.65 seconds to
  0.13 seconds and memory from 81 MB to 32 MB.
* Connecting lots of pins to one net was quadratic: 4,000 pins on a single net took
  22 seconds. Now it takes 0.35 seconds. (Big boards have big ground nets.)
* `Circuit.get_nets()`, merging net names and copying parts are all faster, too.
* SKiDL now requires `simp_sexp` 0.3.3, which parses KiCad files about four times faster
  and writes netlists about three times faster.

**Finding your libraries.** Each KiCad tool still looks for its own `KICADxx_SYMBOL_DIR`
environment variable, but now it falls back to `KICAD_SYMBOL_DIR` if that isn't set.
So one variable can serve every KiCad version you have installed.

**Part searching.** `skidl-part-search` has two new options:

* `--show-sources` tells you which tool, library directories and search database it's using.
  That's handy when a search comes back empty and you don't know why.
* `--no-db` skips the database and searches the libraries directly. It's slow (about
  45 seconds per search versus 2.5 seconds with the database, on my machine), but it always
  sees the libraries as they are right now. `search_parts()` has a matching `use_db` argument.

I also fixed a bug that made the database re-read some libraries on every search.

**SPICE.**

* `V` and `I` sources accept an `ac_value` alongside their DC value for AC analysis.
* Generated netlists include `.option rshunt=1e12`, which puts a huge resistance from every
  node to ground so a floating node doesn't make the circuit matrix singular. That's an
  ngspice option, which is the simulator SKiDL normally drives.
* Subcircuits keep their node order when a pin is left unconnected, and a pin with no
  matching SPICE pin now logs an error instead of crashing with a `NameError`.

**Other stuff.**

* `Circuit.generate_generic_netlist()` writes the netlist SKiDL hands to `schematizer`
  into a file, so you can see what the schematic generator is working from.
* KiCad footprint library tables with quoted `type` fields now load.
* `netlist_to_skidl` keeps net variables distinct from each other and from reserved names (#332).
* Pins no longer carry around stale `p<number>` aliases left over from earlier pin numbers.

Thanks to GitHub users [PohpeDJH](https://github.com/PohpeDJH),
[anirudh12032008](https://github.com/anirudh12032008),
[dulong-lab](https://github.com/dulong-lab),
[umutKaracelebi](https://github.com/umutKaracelebi) and
[3more102](https://github.com/3more102) for their contributions to this release.

See [SKiDL's complete history](https://github.com/devbisme/skidl/blob/master/HISTORY.md) for all the changes
made in each release.

Now you'll have more time to wait for your schematics to generate.
