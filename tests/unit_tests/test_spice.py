# -*- coding: utf-8 -*-

# The MIT License (MIT) - Copyright (c) Dave Vandenbout.

import os
import sys

import pytest

# Skip entire module unless SPICE testing is enabled.
if os.getenv("TEST_SPICE") != "1":
    pytest.skip("Skip SPICE tests", allow_module_level=True)

# InSpice (needed by skidl.pyspice) requires Python 3.12 or later. This checks the
# version rather than using importorskip() so that a missing InSpice still fails
# on the Python versions where it should have been installed.
if sys.version_info < (3, 12):
    pytest.skip("InSpice requires Python 3.12 or later", allow_module_level=True)

try:
    import matplotlib.pyplot as plt
except ModuleNotFoundError:
    # If matplotlib is not found, it's probably because SPICE tests
    # are not being run anyway. So just eat the exception.
    pass

from skidl import *
from skidl.pyspice import *

show_plots = False


@pytest.mark.spice
def test_lib_import_1():
    lib = SchLib("lt1083", tool=SPICE)
    assert len(lib) > 0
    for p in lib.get_parts():
        print(p)


@pytest.mark.spice
def test_lib_import_2():
    with pytest.raises(FileNotFoundError):
        lib = SchLib("lt1074", tool=SPICE)


@pytest.mark.spice
def test_lib_export_1():
    set_default_tool(SPICE)
    lib = SchLib("lt1083", tool=SPICE)
    lib.export("my_lt1083", tool=SKIDL)
    # Doesn't work because of "pyspice={...}" placed in exported library.
    # my_lib = SchLib('my_lt1083', tool=SKIDL)
    # assert len(lib) == len(my_lib)


@pytest.mark.spice
def test_xspice_1():
    set_default_tool(SPICE)
    # Component declarations showing various XSPICE styles.
    vin = sinev(offset=1.65 @ u_V, amplitude=1.65 @ u_V, frequency=1e4)

    adc = Part(
        "pyspice",
        "A",
        io="anlg_in[],dig_out[]",
        model=XspiceModel(
            "adc",
            "adc_bridge",
            in_low=1.65 @ u_V,
            in_high=1.65 @ u_V,
            rise_delay=1e-9 @ u_s,
            fall_delay=1e-9 @ u_s,
        ),
        tool=SKIDL,
    )

    buf_tmp = A(
        io=["buf_in, buf_out"],
        model=XspiceModel(
            "buf",
            "d_buffer",
            rise_delay=1e-9 @ u_s,
            fall_delay=1e-9 @ u_s,
            input_load=1e-12 @ u_s,
        ),
        dest=TEMPLATE,
    )
    buf = buf_tmp()

    dac = A(
        io=["dig_in[]", "anlg_out[]"],
        model=XspiceModel("dac", "dac_bridge", out_low=0.0 @ u_V, out_high=3.3 @ u_V),
    )

    r = R(value=1 @ u_kOhm)

    # Create a part with no connections to test NULL SPICE connections.
    # buf2 = buf_tmp()
    # buf2["buf_in"] += NC

    # Connections: sine wave -> ADC bridge -> buffer -> DAC bridge.
    # Attach to first pin in ADC anlg_in vector of pins.
    vin["p, n"] += adc["anlg_in"][0], gnd
    # Attach first pin of ADC dig_out vector to buffer.
    adc["dig_out"][0] += buf["buf_in"]
    # Attach buffer output to first pin of DAC dig_in vector of pins.
    buf["buf_out"] += dac["dig_in"][0]
    # Attach first pin of DAC anlg_out vector to load resistor.
    r["p,n"] += dac["anlg_out"][0], gnd

    circ = generate_netlist()
    print(circ)
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=1 @ u_us, end_time=2 @ u_ms)
    time = waveforms.time
    vin = waveforms[node(vin["p"])]
    vout = waveforms[node(r["p"])]

    print("{:^7s}{:^7s}".format("vin", "vout"))
    print("=" * 15)
    for v1, v2 in zip(vin.as_ndarray(), vout.as_ndarray()):
        print(f"{v1:6.2f} {v2:6.2f}")


@pytest.mark.spice
def test_part_convert_for_spice():

    vcc = Part("Device", "Battery", value=5 @ u_V)
    r1 = Part("Device", "R", value=1 @ u_kOhm)
    r2 = Part("Device", "R", value=2 @ u_kOhm)

    vcc.convert_for_spice(V, {"+": "p", "-": "n"})
    r1.convert_for_spice(R, {1: "p", 2: "n"})
    r2.convert_for_spice(R, {1: "p", 2: "n"})

    vin, vout, gnd = Net("Vin"), Net("Vout"), Net("GND")
    vin.netio = "i"
    vout.netio = "o"
    gnd.netio = "o"

    gnd & vcc["- +"] & vin & r1 & vout & r2 & gnd

    generate_svg()

    set_default_tool(SPICE)
    circ = generate_netlist()
    print(circ)
    sim = Simulator.factory().simulation(circ)
    analysis = sim.dc(V1=slice(0, 5, 0.5))

    dc_vin = analysis.Vin
    dc_vout = analysis.Vout

    print("{:^7s}{:^7s}".format("Vin (V)", " Vout (V)"))
    print("=" * 15)
    for v, i in zip(dc_vin.as_ndarray(), dc_vout.as_ndarray()):
        print(f"{v:6.2f} {i:6.2f}")


@pytest.mark.spice
def test_subcircuit_1():
    global gnd

    set_default_tool(SPICE)

    vin = V(ref="VIN", dc_value=8 @ u_V)  # Input power supply.

    vreg = Part("NCP1117", "ncp1117_33-x")  # Voltage regulator from ON Semi part lib.
    vreg[1].aliases += "IN"  # Set pin 1 to be the IN pin.
    vreg[2].aliases += "OUT"  # Set pin 2 to be the OUT pin.
    vreg[3].aliases += "GND"  # Set pin 3 to be the GND pin.
    print(vreg)  # Print vreg pin names.

    r = R(value=470 @ u_Ohm)  # Load resistor on regulator output.

    # Connect vreg input to vin and output to load resistor.
    vreg["IN", "OUT"] += vin["p"], r[1]
    gnd += vin["n"], r[2], vreg["GND"]  # Ground connections for everybody.

    # Simulate the voltage regulator subcircuit.
    # circ = generate_netlist(libs='SpiceLib') # Pass-in the library where the voltage regulator subcircuit is stored.
    # Pass-in the library where the voltage regulator subcircuit is stored.
    circ = generate_netlist()
    print(circ)
    sim = Simulator.factory().simulation(circ)
    # Ramp vin from 0->10V and observe regulator output voltage.
    dc_vals = sim.dc(VIN=slice(0, 10, 0.1))

    # Get the input and output voltages.
    inp = dc_vals[node(vin["p"])]
    outp = dc_vals[node(vreg["OUT"])]

    # Plot the regulator output voltage vs. the input supply voltage. Note that the regulator
    # starts to operate once the input exceeds 4V and the output voltage clamps at 3.3V.
    figure = plt.figure(1)
    plt.title("NCP1117-3.3 Regulator Output Voltage vs. Input Voltage")
    plt.xlabel("Input Voltage (V)")
    plt.ylabel("Output Voltage (V)")
    plt.plot(inp, outp)

    if show_plots:
        plt.show()


@pytest.mark.spice
def test_subcircuit_unconnected_pin(tmp_path):
    reset()
    set_default_tool(SPICE)

    lib_file = tmp_path / "tri.lib"
    lib_file.write_text(
        "* tri\n.subckt tri p1 p2 p3\nR1 p1 p2 1k\nR2 p2 p3 1k\n.ends\n"
    )
    tri = Part(SchLib(str(lib_file), tool=SPICE), "tri")
    a, c = Net("a"), Net("c")
    tri[1] += a
    tri[3] += c  # p2 is left unconnected.

    # c has to land on port p3, so p2 must get a placeholder node.
    line = [l for l in str(generate_netlist()).splitlines() if l.startswith("X")]
    assert line == [f"{tri.ref} a NC_{tri.ref}_2 c tri"]


@pytest.mark.spice
@pytest.mark.parametrize("unconnected", [False, True])
def test_subcircuit_converted_template_pins(tmp_path, unconnected):
    reset()
    set_default_tool(SPICE)

    lib_file = tmp_path / "tri.lib"
    lib_file.write_text(
        "* tri\n.subckt tri p1 p2 p3\nR1 p1 p2 1k\nR2 p2 p3 1k\n.ends\n"
    )
    lib = SchLib(str(lib_file), tool=SPICE)
    model = Part(lib, "tri", dest=TEMPLATE)
    template = Part(lib, "tri", dest=TEMPLATE)
    # The physical pin order differs from the SPICE model's port order.
    template.convert_for_spice(model, {1: 3, 2: 2, 3: 1})

    expected = []
    for i in (1, 2):
        tri = template(ref=f"X{i}")
        tri[1] += Net(f"a{i}")
        tri[3] += Net(f"c{i}")
        if not unconnected:
            tri[2] += Net(f"b{i}")
        middle = f"NC_{tri.ref}_2" if unconnected else f"b{i}"
        expected.append(f"{tri.ref} c{i} {middle} a{i} tri")

    # Use the actual instance's nets in converted port order, including any gap.
    lines = [l for l in str(generate_netlist()).splitlines() if l.startswith("X")]
    assert lines == expected


def test_unconnected_pin_node_names_are_unique(tmp_path):
    reset()
    set_default_tool(SPICE)

    lib_file = tmp_path / "tri.lib"
    lib_file.write_text(
        "* tri\n.subckt tri p1 p2 p3\nR1 p1 p2 1k\nR2 p2 p3 1k\n.ends\n"
    )
    lib = SchLib(str(lib_file), tool=SPICE)
    # Both refs legalize to "X_1", and the net (in another case) already uses the
    # placeholder name of their unconnected pin p2.
    tris = [Part(lib, "tri", ref=ref) for ref in ("X+1", "X-1")]
    net, c = Net("nc_x_1_2"), Net("c")
    for tri in tris:
        tri[1] += net
        tri[3] += c

    # Generating the netlist again must give the same names.
    for _ in range(2):
        lines = str(generate_netlist()).splitlines()
        nodes = [l.split()[1:4] for l in lines if l.startswith("X")]
        assert nodes == [
            ["nc_x_1_2", "NC_X_1_2_2", "c"],
            ["nc_x_1_2", "NC_X_1_2_3", "c"],
        ]


def test_colliding_net_names():
    reset()
    set_default_tool(SPICE)

    # All three names legalize to "_5V".
    pos, neg, legal = Net("+5V"), Net("-5V"), Net("_5V")
    r1, r2, r3 = (R(value=1 @ u_kOhm) for _ in range(3))
    pos & r1 & neg & r2 & legal & r3 & pos
    Net(5)  # An unused net with an integer name must not stop the netlist.

    lines = str(generate_netlist()).splitlines()
    nodes = [node(pos), node(neg), node(legal)]
    assert len(set(nodes)) == 3
    assert node(legal) == "_5V"  # A legal name keeps its node name.
    assert [l.split()[1:3] for l in lines if l.startswith("R")] == [
        [nodes[0], nodes[1]],
        [nodes[1], nodes[2]],
        [nodes[2], nodes[0]],
    ]

    # reset() forgets the names. A name returned by node() stays valid when a
    # colliding net is added later.
    reset()
    set_default_tool(SPICE)
    neg = Net("-5V")
    assert node(neg) == "_5V"
    pos = Net("+5V")
    pos & R(value=1 @ u_kOhm) & neg
    lines = str(generate_netlist()).splitlines()
    assert node(neg) == "_5V"
    assert node(pos) != "_5V"
    assert [l.split()[1:3] for l in lines if l.startswith("R")] == [
        [node(pos), node(neg)]
    ]


def test_net_names_differing_by_case():
    reset()
    set_default_tool(SPICE)

    # SPICE ignores case, so these must not share a node. "Out_2" checks that a
    # suffixed name also avoids existing names regardless of case.
    upper, lower, suffixed = Net("OUT"), Net("out"), Net("Out_2")
    r1, r2, r3 = (R(value=1 @ u_kOhm) for _ in range(3))
    upper & r1 & lower & r2 & suffixed & r3 & upper

    lines = str(generate_netlist()).splitlines()
    nodes = [node(upper), node(lower), node(suffixed)]
    assert nodes == ["OUT", "out_3", "Out_2"]
    assert [l.split()[1:3] for l in lines if l.startswith("R")] == [
        [nodes[0], nodes[1]],
        [nodes[1], nodes[2]],
        [nodes[2], nodes[0]],
    ]


def _dc_and_ac_response(circ, net_node):
    """
    Return the DC operating-point voltage and the AC magnitudes at a node.

    Each analysis gets its own simulation: running a second analysis on the
    same simulation object returns the results of the first.
    """
    import numpy as np

    op = Simulator.factory().simulation(circ).operating_point()
    dc = float(op[net_node][0])

    ac = (
        Simulator.factory()
        .simulation(circ)
        .ac(
            start_frequency=10 @ u_Hz,
            stop_frequency=1 @ u_kHz,
            number_of_points=3,
            variation="dec",
        )
    )
    ac_mag = np.abs(np.array(ac[net_node]))

    return dc, ac_mag


@pytest.mark.spice
def test_voltage_source_dc_and_ac():
    """A voltage source with both DC and AC values drives a resistive divider."""
    reset()
    set_default_tool(SPICE)

    vs = V(dc_value=2 @ u_V, ac_value=1 @ u_V)
    r1 = R(value=1 @ u_kOhm)
    r2 = R(value=3 @ u_kOhm)
    vs["p"] & r1 & r2 & gnd & vs["n"]

    circ = generate_netlist()
    line = [l for l in str(circ).splitlines() if l.startswith(vs.ref)]
    assert line == [f"{vs.ref} {node(vs['p'])} 0 DC 2V AC 1V"]

    # Divider ratio is 3k / (1k + 3k) = 0.75 for both the DC and AC components.
    dc, ac_mag = _dc_and_ac_response(circ, node(r2["p"]))
    assert dc == pytest.approx(1.5, rel=1e-6)
    assert len(ac_mag) > 1
    assert ac_mag == pytest.approx(0.75, rel=1e-6)


@pytest.mark.spice
def test_current_source_dc_and_ac():
    """A current source with both DC and AC values drives a resistor."""
    reset()
    set_default_tool(SPICE)

    cs = I(dc_value=1 @ u_mA, ac_value=2 @ u_mA)
    r = R(value=1 @ u_kOhm)
    cs["p"] & r & gnd & cs["n"]

    circ = generate_netlist()
    line = [l for l in str(circ).splitlines() if l.startswith(cs.ref)]
    assert line == [f"{cs.ref} {node(cs['p'])} 0 DC 1mA AC 2mA"]

    # SPICE current sources push current out of the minus node and into the
    # plus node, so the DC voltage across the 1k resistor at the plus node is -1V.
    dc, ac_mag = _dc_and_ac_response(circ, node(r["p"]))
    assert dc == pytest.approx(-1.0, rel=1e-6)
    assert len(ac_mag) > 1
    assert ac_mag == pytest.approx(2.0, rel=1e-6)


@pytest.mark.spice
def test_model_1():
    reset()
    set_default_tool(SPICE)

    # Create a power supply for all the following circuitry.
    pwr = V(dc_value=5 @ u_V)
    pwr["n"] += gnd
    vcc = pwr["p"]

    # Create a logic inverter using a transistor and a few resistors.
    @subcircuit
    def inverter(inp, outp):
        """When inp is driven high, outp is pulled low by transistor. When inp is driven low, outp is pulled high by resistor."""
        q = BJT(model="2n2222a")  # NPN transistor.
        # Resistor attached between transistor collector and VCC.
        rc = R(value=1 @ u_kOhm)
        rc[1, 2] += vcc, q["c"]
        # Resistor attached between transistor base and input.
        rb = R(value=10 @ u_kOhm)
        rb[1, 2] += inp, q["b"]
        # Transistor emitter attached to ground.
        q["e"] += gnd
        # Inverted output comes from junction of the transistor collector and collector resistor.
        outp += q["c"]

    # Create a pulsed voltage source to drive the input of the inverters. I set the rise and fall times to make
    # it easier to distinguish the input and output waveforms in the plot.
    vs = PULSEV(
        initial_value=0,
        pulsed_value=5 @ u_V,
        pulse_width=0.8 @ u_ms,
        period=2 @ u_ms,
        rise_time=0.2 @ u_ms,
        fall_time=0.2 @ u_ms,
    )  # 1ms ON, 1ms OFF pulses.
    vs["n"] += gnd

    # Create three inverters and cascade the output of one to the input of the next.
    outp = Net() * 3  # Create three nets to attach to the outputs of each inverter.
    inverter(vs["p"], outp[0])  # First inverter is driven by the pulsed voltage source.
    inverter(outp[0], outp[1])  # Second inverter is driven by the output of the first.
    inverter(outp[1], outp[2])  # Third inverter is driven by the output of the second.

    # Simulate the cascaded inverters.
    circ = (
        generate_netlist()
    )  # Pass-in the library where the transistor model is stored.
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=5 @ u_ms)

    # Get the waveforms for the input and output.
    time = waveforms.time
    inp = waveforms[node(vs["p"])]
    outp = waveforms[
        node(outp[2])
    ]  # Get the output waveform for the final inverter in the cascade.

    # Plot the input and output waveforms. The output will be the inverse of the input since it passed
    # through three inverters.
    figure = plt.figure(1)
    plt.title("Output Voltage vs. Input Voltage")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, inp)
    plt.plot(time * 1000, outp)
    plt.legend(("Input Voltage", "Output Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()


@pytest.mark.spice
def test_all_parts():

    ###############################################################################
    # NCP1117 voltage regulator.
    ###############################################################################

    reset()
    set_default_tool(SPICE)
    gnd = Net("0")
    vin = V(dc_value=8 @ u_V)  # Input power supply
    splib = SchLib("NCP1117")
    vreg = Part(splib, "ncp1117_33-x")  # Voltage regulator.
    vreg[1].aliases += "IN"  # Set pin 1 to be the IN pin.
    vreg[2].aliases += "OUT"  # Set pin 2 to be the OUT pin.
    vreg[3].aliases += "GND"  # Set pin 3 to be the GND pin.
    r = R(value=470 @ u_Ohm)
    print(vreg)
    vreg["IN", "OUT"] += vin["p"], r[1]
    gnd += vin["n"], r[2], vreg["GND"]
    print(gnd)
    print(vreg["IN"].net)
    print(vreg["OUT"].net)
    print(node(vreg["IN"]))
    print(node(vin["p"]))

    # Simulate the voltage regulator subcircuit.
    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    dc_vals = sim.dc(**{vin.ref: slice(0, 10, 0.1)})

    # Get the input and output voltages.
    inp = dc_vals[node(vin["p"])]
    outp = dc_vals[node(vreg["OUT"])]

    # Plot the input and output waveforms. The output will be the inverse of the input since it passed
    # through three inverters.
    figure = plt.figure(1)
    plt.title("Output Voltage vs. Input Voltage")
    plt.xlabel("Input Voltage (V)")
    plt.ylabel("Output Voltage (V)")
    plt.plot(inp, outp)
    if show_plots:
        plt.show()

    ###############################################################################
    # Current-controlled switch.
    ###############################################################################

    reset()  # Clear out the existing circuitry from the previous example.

    # Create a switch, power supply, drain resistor, and an input pulse source.
    # sw = CCS(model='CCS1')
    vdc = V(dc_value=10 @ u_V)  # 10V power supply.
    rl = R(value=4.7 @ u_kOhm)  # load resistor in series with power supply.
    isrc = PULSEI(
        initial_value=0 @ u_mA,
        pulsed_value=2 @ u_mA,
        pulse_width=1 @ u_ms,
        period=2 @ u_ms,
    )  # 1ms ON, 1ms OFF pulses.
    vsrc = V(dc_value=0 @ u_V)
    vdc["p", "n"] += rl[1], gnd  # Connect power supply to load resistor and ground.
    # Connect negative terminal of pulse source to ground.
    isrc["p", "n"] += vsrc["n"], gnd
    vsrc["p"] += gnd
    sw = CCS(source=vsrc, model="CCS1", initial_state="OFF")
    sw["p", "n"] += rl[2], gnd

    # Simulate the transistor amplifier. This requires a SPICE library containing a model of the 2N2222A transistor.
    # Pass the directory to the SPICE model library when creating circuit.
    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=5 @ u_ms)

    # Get the input source and amplified output waveforms.
    time = waveforms.time
    vout = waveforms[node(sw["p"])]  # Voltage at drain of the MOSFET.

    # Plot the input and output waveforms.
    figure = plt.figure(1)
    plt.title("Current-Controlled Switch Inverter Output Voltage vs. Time")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    # plt.plot(time*1000, vin)
    plt.plot(time * 1000, vout)
    plt.legend(("Input Voltage", "Output Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # Voltage-controlled switch.
    ###############################################################################

    reset()  # Clear out the existing circuitry from the previous example.

    # Create a switch, power supply, drain resistor, and an input pulse source.
    # sw = VCS(model='VCS1', initial_state='OFF')
    sw = VCS(model="VCS1")
    vdc = V(dc_value=10 @ u_V)  # 10V power supply.
    rl = R(value=4.7 @ u_kOhm)  # load resistor in series with power supply.
    vs = PULSEV(
        initial_value=0 @ u_V,
        pulsed_value=2 @ u_V,
        pulse_width=1 @ u_ms,
        period=2 @ u_ms,
    )  # 1ms ON, 1ms OFF pulses.
    vdc["p", "n"] += rl[2], gnd  # Connect power supply to load resistor and ground.
    vs["n"] += gnd  # Connect negative terminal of pulse source to ground.
    sw["ip", "in"] += vs["p"], gnd
    sw["op", "on"] += rl[1], gnd

    # Simulate the transistor amplifier. This requires a SPICE library containing a model of the 2N2222A transistor.
    # Pass the directory to the SPICE model library when creating circuit.
    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=5 @ u_ms)

    # Get the input source and amplified output waveforms.
    time = waveforms.time
    vin = waveforms[node(vs["p"])]  # Input source voltage.
    vout = waveforms[node(sw["op"])]  # Voltage at drain of the MOSFET.

    # Plot the input and output waveforms.
    figure = plt.figure(1)
    plt.title("Voltage-Controlled Switch Inverter Output Vs. Input Voltage")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, vin)
    plt.plot(time * 1000, vout)
    plt.legend(("Input Voltage", "Output Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # MOSFET switch.
    ###############################################################################

    reset()  # Clear out the existing circuitry from the previous example.

    # Create a transistor, power supply, drain resistor, and an input pulse source.
    q = M(
        model="MOD1"
    )  # N-channel MOSFET. The model is stored in a directory of SPICE .lib files.
    vdc = V(dc_value=10 @ u_V)  # 10V power supply.
    rd = R(value=4.7 @ u_kOhm)  # Drain resistor in series with power supply.
    vs = PULSEV(
        initial_value=0 @ u_V,
        pulsed_value=5 @ u_V,
        pulse_width=1 @ u_ms,
        period=2 @ u_ms,
    )  # 1ms ON, 1ms OFF pulses.
    # Connect MOSFET pins to ground, drain resistor and pulse source.
    q["s", "d", "g", "b"] += gnd, rd[1], vs["p"], gnd
    vdc["p", "n"] += rd[2], gnd  # Connect power supply to drain resistor and ground.
    vs["n"] += gnd  # Connect negative terminal of pulse source to ground.

    # Simulate the transistor amplifier. This requires a SPICE library containing a model of the 2N2222A transistor.
    # Pass the directory to the SPICE model library when creating circuit.
    circ = generate_netlist()
    print(circ)
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=5 @ u_ms)

    # Get the input source and amplified output waveforms.
    time = waveforms.time
    vin = waveforms[node(q["g"])]  # Input source voltage.
    vout = waveforms[node(q["d"])]  # Voltage at drain of the MOSFET.

    # Plot the input and output waveforms.
    figure = plt.figure(1)
    plt.title("MOSFET Inverter Output Vs. Input Voltage")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, vin)
    plt.plot(time * 1000, vout)
    plt.legend(("Input Voltage", "Output Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # Transistor amplifier.
    ###############################################################################

    reset()  # Clear out the existing circuitry from the previous example.

    # Create a transistor, power supply, bias resistors, collector resistor, and an input sine wave source.
    # 2N2222A NPN transistor. The model is stored in a directory of SPICE .lib files.
    q = BJT(model="2n2222a")
    vdc = V(dc_value=5 @ u_V)  # 5V power supply.
    rs = R(value=5 @ u_kOhm)  # Source resistor in series with sine wave input voltage.
    rb = R(value=25 @ u_kOhm)  # Bias resistor from 5V to base of transistor.
    rc = R(value=1 @ u_kOhm)  # Load resistor connected to collector of transistor.
    # 1 KHz sine wave input source.
    vs = SINEV(amplitude=0.01 @ u_V, frequency=1 @ u_kHz)
    # Connect transistor CBE pins to load & bias resistors and ground.
    q["c", "b", "e"] += rc[1], rb[1], gnd
    # Connect other end of load and bias resistors to power supply's positive terminal.
    vdc["p"] += rc[2], rb[2]
    vdc["n"] += gnd  # Connect negative terminal of power supply to ground.
    # Connect source resistor from input source to base of transistor.
    rs[1, 2] += vs["p"], q["b"]
    vs["n"] += gnd  # Connect negative terminal of input source to ground.

    # Simulate the transistor amplifier. This requires a SPICE library containing a model of the 2N2222A transistor.
    # Pass the directory to the SPICE model library when creating circuit.
    circ = generate_netlist()
    print(circ)
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=5 @ u_ms)

    # Get the input source and amplified output waveforms.
    time = waveforms.time
    vin = waveforms[node(vs["p"])]  # Input source voltage.
    # Amplified output voltage at collector of the transistor.
    vout = waveforms[node(q["c"])]

    # Plot the input and output waveforms.
    figure = plt.figure(1)
    plt.title("Transistor Amplifier Output Voltage vs. Input Voltage")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, vin)
    plt.plot(time * 1000, vout)
    plt.legend(("Input Voltage", "Output Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # Resistor-Diode driven by pulses.
    ###############################################################################

    reset()

    # Create a pulsed voltage source, a resistor, and a capacitor.
    vs = PULSEV(
        initial_value=-5 @ u_V,
        pulsed_value=5 @ u_V,
        pulse_width=1 @ u_ms,
        period=2 @ u_ms,
    )  # 1ms ON, 1ms OFF pulses.
    r = R(value=100 @ u_Ohm)  # 1 Kohm resistor.
    d = D(model="DI_BAV21W")  # Diode.
    # Connect the diode between the positive source terminal and one of the resistor terminals.
    d["p", "n"] += vs["p"], r[1]
    # Connect the negative battery terminal and the other resistor terminal to ground.
    gnd += vs["n"], r[2]

    # Simulate the circuit.
    circ = generate_netlist()  # Create the PySpice Circuit object from the SKiDL code.
    print(circ)
    sim = Simulator.factory().simulation(circ)
    # Run a transient simulation from 0 to 10 msec.
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=10 @ u_ms)

    # Get the simulation data.
    time = waveforms.time  # Time values for each point on the waveforms.
    # Voltage on the positive terminal of the pulsed voltage source.
    pulses = waveforms[node(vs["p"])]
    res_voltage = waveforms[node(r[1])]  # Voltage on the resistor.

    # Plot the pulsed source and capacitor voltage values versus time.
    figure = plt.figure(1)
    plt.title("Resistor Voltage Vs. Input Voltage Passed Through Diode")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, pulses)  # Plot pulsed source waveform.
    plt.plot(time * 1000, res_voltage)  # Plot resistor charging waveform.
    plt.legend(("Source Pulses", "Resistor Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # Current through resistor.
    ###############################################################################

    reset()  # This will clear any previously defined circuitry.

    # Create and interconnect the components.
    # Create a voltage source named "VS" with an initial value of 1 volt.
    vs = V(ref="VS", dc_value=1 @ u_V)
    r1 = R(value=1 @ u_kOhm)  # Create a 1 Kohm resistor.
    # Connect one end of the resistor to the positive terminal of the voltage source.
    vs["p"] += r1[1]
    # Connect the other end of the resistor and the negative terminal of the source to ground.
    gnd += vs["n"], r1[2]

    # Simulate the circuit.
    # Translate the SKiDL code into a PyCircuit Circuit object.
    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    # Run a DC simulation where the voltage ramps from 0 to 1V by 0.1V increments.
    dc_vals = sim.dc(VS=slice(0, 1, 0.1))

    # Get the voltage applied to the resistor and the current coming out of the voltage source.
    # Get the voltage applied by the positive terminal of the source.
    voltage = dc_vals[node(vs["p"])]
    # Get the current coming out of the positive terminal of the voltage source.
    current = -dc_vals["VS"]

    # Print a table showing the current through the resistor for the various applied voltages.
    print("{:^7s}{:^7s}".format("V", " I (mA)"))
    print("=" * 15)
    for v, i in zip(voltage.as_ndarray(), current.as_ndarray() * 1000):
        print(f"{v:6.2f} {i:6.2f}")

    # Create a plot of the current (Y coord) versus the applied voltage (X coord).
    figure = plt.figure(1)
    plt.title("Resistor Current vs. Applied Voltage")
    plt.xlabel("Voltage (V)")
    plt.ylabel("Current (mA)")
    # Plot X=voltage and Y=current (in milliamps, so multiply it by 1000).
    plt.plot(voltage, current * 1000)
    if show_plots:
        plt.show()

    ###############################################################################
    # Resistor-capacitor driven by pulses.
    ###############################################################################

    reset()

    # Create a pulsed voltage source, a resistor, and a capacitor.
    # 1ms ON, 1ms OFF pulses.
    vs = PULSEV(
        initial_value=0, pulsed_value=5 @ u_V, pulse_width=1 @ u_ms, period=2 @ u_ms
    )
    r = R(value=1 @ u_kOhm)  # 1 Kohm resistor.
    c = C(value=1 @ u_uF)  # 1 uF capacitor.
    # Connect the resistor between the positive source terminal and one of the capacitor terminals.
    r["+", "-"] += vs["p"], c[1]
    # Connect the negative battery terminal and the other capacitor terminal to ground.
    gnd += vs["n"], c[2]

    # Simulate the circuit.
    circ = generate_netlist()  # Create the PySpice Circuit object from the SKiDL code.
    sim = Simulator.factory().simulation(circ)
    # Run a transient simulation from 0 to 10 msec.
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=10 @ u_ms)

    # Get the simulation data.
    time = waveforms.time  # Time values for each point on the waveforms.
    # Voltage on the positive terminal of the pulsed voltage source.
    pulses = waveforms[node(vs["p"])]
    cap_voltage = waveforms[node(c[1])]  # Voltage on the capacitor.

    # Plot the pulsed source and capacitor voltage values versus time.
    figure = plt.figure(1)
    plt.title("Capacitor Voltage vs. Source Pulses")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, pulses)  # Plot pulsed source waveform.
    plt.plot(time * 1000, cap_voltage)  # Plot capacitor charging waveform.
    plt.legend(("Source Pulses", "Capacitor Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()

    ###############################################################################
    # Resistor-inductor driven by pulses.
    ###############################################################################

    reset()

    # Create a pulsed voltage source, a resistor, and a capacitor.
    # 1ms ON, 1ms OFF pulses.
    vs = PULSEV(
        initial_value=0, pulsed_value=5 @ u_V, pulse_width=1 @ u_ms, period=2 @ u_ms
    )
    r = R(value=10 @ u_Ohm)  # 1 Kohm resistor.
    l = L(value=10 @ u_mH)  # 1 uF inductor.
    # Connect the resistor between the positive source terminal and one of the inductor terminals.
    r[1, 2] += vs["p"], l[1]
    # Connect the negative battery terminal and the other capacitor terminal to ground.
    gnd += vs["n"], l[2]

    # Simulate the circuit.
    circ = generate_netlist()  # Create the PySpice Circuit object from the SKiDL code.
    sim = Simulator.factory().simulation(circ)
    # Run a transient simulation from 0 to 10 msec.
    waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=10 @ u_ms)

    # Get the simulation data.
    time = waveforms.time  # Time values for each point on the waveforms.
    # Voltage on the positive terminal of the pulsed voltage source.
    pulses = waveforms[node(vs["p"])]
    ind_voltage = waveforms[node(l[1])]  # Voltage on the capacitor.

    # Plot the pulsed source and capacitor voltage values versus time.
    figure = plt.figure(1)
    plt.title("Inductor Voltage vs. Source Pulses")
    plt.xlabel("Time (ms)")
    plt.ylabel("Voltage (V)")
    plt.plot(time * 1000, pulses)  # Plot pulsed source waveform.
    plt.plot(time * 1000, ind_voltage)  # Plot capacitor charging waveform.
    plt.legend(("Source Pulses", "Inductor Voltage"), loc=(1.1, 0.5))
    if show_plots:
        plt.show()


#
# Can't get this one to work.
#
# def test_555():
#     # Load the package for drawing graphs.
#     import matplotlib.pyplot as plt

#     # Omit the following line if you're not using a Jupyter notebook.
#     # %matplotlib inline
#     # from skidl.pyspice import gnd

#     lib_search_paths[SPICE].append(
#         "/media/devb/Main/TEMP/ngspice-33/examples/p-to-n-examples"
#     )

#     reset()  # Clear out the existing circuitry from the previous example.
#     set_default_tool(SPICE)
#     gnd = Net("0")
#     # Create a pulsed voltage source, a resistor, and a capacitor.
#     v2 = V(ref="V2", dc_value=5 @ u_V)
#     vreset = PULSEV(
#         ref="VRESET",
#         initial_value=0,
#         pulsed_value=5 @ u_V,
#         delay_time=1 @ u_us,
#         rise_time=1 @ u_us,
#         fall_time=1 @ u_us,
#         pulse_width=30 @ u_ms,
#         period=50 @ u_ms,
#     )
#     ra = R(ref="RA", value=1 @ u_kOhm)
#     rb = R(ref="RB", value=5 @ u_kOhm)
#     c = C(ref="C", value=0.5 @ u_uF)
#     ccont = C(ref="Ccont", value=0.5 @ u_uF)
#     rl = R(ref="RL", value=1 @ u_kOhm)
#     ra["+", "-"] += v2["p"], rb["+"]
#     rl["+"] += v2["p"]
#     c["+"] += rb["-"]
#     x1 = Part("TLC555.LIB", "TLC555")
#     # x1 = Part('NE555','NE555')
#     c["+"] += x1["THRES"], x1["TRIG"]
#     x1["RESET"] += vreset["p"]
#     x1["OUT"] += rl["-"]
#     x1["DISC"] += rb["+"]

#     x1["VCC"] += v2["p"]
#     x1["CONT"] += ccont["+"]
#     x1["GND"] += gnd
#     gnd += v2["n"], c["-"], vreset["n"], ccont["-"]
#     # Simulate the circuit.
#     circ = generate_netlist()  # Create the PySpice Circuit object from the SKiDL code.
#     sim = circ.simulator()  # Get a simulator for the Circuit object.
#     # Run a transient simulation from 0 to 100 msec.
#     waveforms = sim.transient(step_time=0.01 @ u_ms, end_time=100 @ u_ms)
#     # Get the simulation data.
#     time = waveforms.time  # Time values for each point on the waveforms.
#     # TLC 555 pin names below
#     # Voltage on the positive terminal of the pulsed voltage source.
#     thres = waveforms[node(x1["THRES"])]
#     out = waveforms[node(x1["OUT"])]
#     disc = waveforms[node(x1["DISC"])]
#     figure = plt.figure(1)
#     plt.title("555 Timer output vs threshold vs. discharge")
#     plt.xlabel("Time (ms)")
#     plt.ylabel("Voltage (V)")
#     plt.plot(time * 1000, thres)
#     plt.plot(time * 1000, out)
#     plt.plot(time * 1000, disc)
#     plt.legend(("Threshold", "Output Voltage", "Discharge"), loc=(1.1, 0.5))
#     plt.show()


@pytest.mark.spice
# @pytest.mark.xfail(raises=(FileNotFoundError))
def test_skywater_1():

    reset()
    set_default_tool(SPICE)

    sky_lib = SchLib(
        "sky130.lib.spice",
        recurse=True,
        lib_section="tt",
    )

    nfet_wl = Parameters(W=1.26, L=0.15)
    pfet_wl = Parameters(W=1.26, L=0.15)

    pfet = Part(sky_lib, "sky130_fd_pr__pfet_01v8", params=pfet_wl, dest=TEMPLATE)
    nfet = Part(sky_lib, "sky130_fd_pr__nfet_01v8", params=nfet_wl, dest=TEMPLATE)

    def oscope(waveforms, *nets, ymin=-0.4, ymax=2.4):

        fig, axes = plt.subplots(
            nrows=len(nets),
            sharex=True,
            squeeze=False,
            subplot_kw={"ylim": (ymin, ymax)},
            gridspec_kw=None,
        )
        traces = axes[:, 0]

        num_traces = len(traces)
        trace_hgt = 1.0 / num_traces
        trace_lbl_position = dict(
            rotation=0, horizontalalignment="right", verticalalignment="center", x=-0.01
        )

        for i, (net, trace) in enumerate(zip(nets, traces), 1):
            trace.set_ylabel(net.name, trace_lbl_position)
            trace.set_position([0.1, (num_traces - i) * trace_hgt, 0.8, trace_hgt])
            trace.plot(waveforms.time, waveforms[node(net)])

        if show_plots:
            plt.show()

    def counter(*bits, time_step=1.0 @ u_ns, vmin=0.0 @ u_V, vmax=1.8 @ u_V):
        for bit in bits:
            pulse = PULSEV(
                initial_value=vmax,
                pulsed_value=vmin,
                pulse_width=time_step,
                period=2 * time_step,
            )
            pulse["p, n"] += bit, gnd
            time_step = 2 * time_step

    def pwr(dc_value=1.8 @ u_V):
        vdd_ps = V(ref="Vdd_ps", dc_value=dc_value)
        vdd_ps["p, n"] += Net("Vdd"), gnd
        return vdd_ps["p"]

    @subcircuit
    def inverter(a=None, out=None):
        a = a or Net()
        out = out or Net()
        qp = pfet()
        qn = nfet()

        gnd & qn.b
        vdd & qp.b
        vdd & qp["s,d"] & out & qn["d,s"] & gnd
        a & qn.g & qp.g
        return Interface(a=a, out=out)

    @subcircuit
    def nand(a=None, b=None, out=None):
        a = a or Net()
        b = b or Net()
        out = out or Net()
        q1, q2 = 2 * pfet
        q3, q4 = 2 * nfet

        vdd & q1.b & q2.b
        gnd & q3.b & q4.b
        vdd & (q1["s,d"] | q2["s,d"]) & out & q3["d,s"] & q4["d,s"] & gnd
        a & q1.g & q3.g
        b & q2.g & q4.g
        return Interface(a=a, b=b, out=out)

    @subcircuit
    def xor(a=None, b=None, out=None):
        a = a or Net()
        b = b or Net()
        out = out or Net()
        a_inv, b_inv = inverter(), inverter()
        a_inv.a += a
        b_inv.a += b

        an, abn, bn, bbn = 4 * nfet
        ap, abp, bp, bbp = 4 * pfet

        vdd & abp["s,d"] & bp["s,d"] & out & an["d,s"] & bn["d,s"] & gnd
        vdd & ap["s,d"] & bbp["s,d"] & out & abn["d,s"] & bbn["d,s"] & gnd

        a & ap.g & an.g
        a_inv.out & abp.g & abn.g
        b & bp.g & bn.g
        b_inv.out & bbp.g & bbn.g

        vdd & ap.b & abp.b & bp.b & bbp.b
        gnd & an.b & abn.b & bn.b & bbn.b

        return Interface(a=a, b=b, out=out)

    @subcircuit
    def full_adder(a=None, b=None, cin=None, s=None, cout=None):
        a = a or Net()
        b = b or Net()
        cin = cin or Net()
        s = s or Net()
        cout = cout or Net()
        ab_sum = Net()
        xor()["a,b,out"] += a, b, ab_sum
        xor()["a,b,out"] += ab_sum, cin, s

        nand1, nand2, nand3 = nand(), nand(), nand()
        nand1["a,b"] += ab_sum, cin
        nand2["a,b"] += a, b
        nand3["a,b,out"] += nand1.out, nand2.out, cout
        return Interface(a=a, b=b, cin=cin, s=s, cout=cout)

    @subcircuit
    def adder(a, b, cin, s, cout):
        width = len(s)
        fadds = [full_adder() for _ in range(width)]
        for i in range(width):
            fadds[i]["a, b, s"] += a[i], b[i], s[i]
            if i == 0:
                fadds[i].cin += cin
            else:
                fadds[i].cin += fadds[i - 1].cout
        cout += fadds[-1].cout

    def integerize(waveforms, *nets, threshold=0.9 @ u_V):
        def binarize():
            binary_vals = []
            for net in nets:
                binary_vals.append([v > threshold for v in waveforms[node(net)]])
            return binary_vals

        int_vals = []
        for bin_vector in zip(*reversed(binarize())):
            int_vals.append(int(bytes([ord("0") + b for b in bin_vector]), base=2))
        return int_vals

    def sample(sample_times, times, *int_vals):
        sample_vals = [[] for _ in int_vals]
        sample_times = list(reversed(sample_times))
        sample_time = sample_times.pop()
        for time, *int_vec in zip(times, *int_vals):
            if sample_time < float(time):
                for i, v in enumerate(int_vec):
                    sample_vals[i].append(v)
                try:
                    sample_time = sample_times.pop()
                except IndexError:
                    break
        return sample_vals

    @subcircuit
    def weak_inverter(a=None, out=None):
        a = a or Net()
        out = out or Net()
        weak_nfet_wl = Parameters(W=1.0, L=8.0)
        weak_pfet_wl = Parameters(W=1.0, L=8.0)
        qp = Part(sky_lib, "sky130_fd_pr__pfet_01v8", params=weak_pfet_wl)
        qn = Part(sky_lib, "sky130_fd_pr__nfet_01v8", params=weak_nfet_wl)

        gnd & qn.b
        vdd & qp.b
        vdd & qp["s,d"] & out & qn["d,s"] & gnd
        a & qn.g & qp.g

        return Interface(a=a, out=out)

    @subcircuit
    def sram_bit(wr=None, in_=None, out=None):
        wr = wr or Net()
        in_ = in_ or Net()
        out = out or Net()
        in_inv = inverter()
        inv12, inv34 = weak_inverter(), weak_inverter()
        m5, m6 = nfet(), nfet()

        inv12["a, out"] += inv34["out, a"]
        m5.s & out & inv12.out
        m6.s & inv34.out
        in_ & m5.d
        in_ & in_inv["a, out"] & m6.d
        wr & m5.g & m6.g
        gnd & m5.b & m6.b

        return Interface(wr=wr, in_=in_, out=out)

    @subcircuit
    def latch_bit(wr=None, in_=None, out=None):
        wr = wr or Net()
        in_ = in_ or Net()
        out = out or Net()
        inv_in, inv_out, inv_wr = inverter(), inverter(), inverter()
        q_in, q_latch = nfet(), nfet()
        in_ & q_in["s,d"] & inv_in["a, out"] & inv_out["a, out"] & out
        inv_in.a & q_latch["s,d"] & out
        q_in.g & wr
        q_in.b & gnd
        wr & inv_wr.a
        q_latch.g & inv_wr.out
        q_latch.b & gnd

        return Interface(wr=wr, in_=in_, out=out)

    @subcircuit
    def reg_bit(wr=None, in_=None, out=None):
        wr = wr or Net()
        in_ = in_ or Net()
        out = out or Net()
        master, slave = latch_bit(), latch_bit()
        wr_inv = inverter()
        wr_inv.a += wr
        in_ & master["in_, out"] & slave["in_, out"] & out
        wr_inv.out & master.wr
        wr & slave.wr

        return Interface(wr=wr, in_=in_, out=out)

    @subcircuit
    def register(wr, in_, out):
        width = len(out)
        reg_bits = [reg_bit() for _ in range(width)]
        for i, rb in enumerate(reg_bits):
            rb["wr, in_, out"] += wr, in_[i], out[i]

    @subcircuit
    def cntr(clk, out):
        global gnd
        width = len(out)
        zero = Bus(width)
        gnd += zero
        nxt = Bus(width)
        adder(out, zero, vdd, nxt, Net())
        register(clk, nxt, out)

    reset()

    vdd = pwr()
    clk = Net("clk")
    cnt = Bus("CNT", 3)
    counter(clk)
    cntr(clk, cnt)

    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    waveforms = sim.transient(step_time=0.01 @ u_ns, end_time=30 @ u_ns)

    oscope(waveforms, clk, *cnt)


@pytest.mark.spice
# @pytest.mark.xfail(raises=(FileNotFoundError))
def test_skywater_2():

    reset()
    set_default_tool(SPICE)

    vs = V(ref="VS", dc_value=1 @ u_V)
    r = R(value=1 @ u_Ohm)
    sky_lib = SchLib(
        "sky130.lib.spice",
        recurse=True,
        lib_section="tt",
    )

    nfet = Part(sky_lib, "sky130_fd_pr__nfet_01v8", params=Parameters(L=8, W=0.55))
    vs["p"] & r & nfet["d, s"] & gnd & vs["n"]
    nfet.g & nfet.d
    nfet.b & nfet.s

    circ = generate_netlist()
    sim = Simulator.factory().simulation(circ)
    dc_vals = sim.dc(VS=slice(0, 10, 0.1))

    # Get the voltage applied to the resistor and the current coming out of the voltage source.
    # Get the voltage applied by the positive terminal of the source.
    voltage = dc_vals[node(vs["p"])]
    # Get the current coming out of the positive terminal of the voltage source.
    current = -dc_vals["VS"]

    # Print a table showing the current through the resistor for the various applied voltages.
    print("{:^7s}{:^7s}".format("V", " I (mA)"))
    print("=" * 15)
    for v, i in zip(voltage.as_ndarray(), current.as_ndarray() * 1000):
        print(f"{v:6.2f} {i:6.2f}")

    # Create a plot of the current (Y coord) versus the applied voltage (X coord).
    figure = plt.figure(1)
    plt.title("Resistor Current vs. Applied Voltage")
    plt.xlabel("Voltage (V)")
    plt.ylabel("Current (mA)")
    # Plot X=voltage and Y=current (in milliamps, so multiply it by 1000).
    plt.plot(voltage, current * 1000)
    if show_plots:
        plt.show()


@pytest.mark.spice
def test_templates_1():
    reset()

    part_templates = {}
    r_template = Part(
        "Device",
        "R",
        TEMPLATE,
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    r_spice = next(filter(lambda x: x.name == "R", pyspice_lib.parts))
    r_template.convert_for_spice(r_spice, {1: "p", 2: "n"})
    part_templates["R"] = r_template

    @subcircuit
    def ckt():
        vin, vout, gnd = Net("VI"), Net("VO"), Net("GND")

        r1, r2 = 2 * part_templates["R"]
        r1.value = "1K"  # Set upper resistor value.
        r2.value = "500"  # Set lower resistor value.

        vin += r1[1]  # Connect the input to the upper resistor.
        gnd += r2[2]  # Connect the lower resistor to ground.
        vout += r1[2], r2[1]  # Output comes from the connection of the two resistors.

        return Interface(vin=vin, vout=vout, gnd=gnd)

    def test_sample():
        sub_circuit = ckt()

        vs = Part("pyspice", "V", tool=SKIDL, ref="VS", dc_value=1 @ u_V)
        vs["p"] += sub_circuit["VI"]
        vs["n"] += sub_circuit["GND"]

        ERC()  # Check for electrical rule violations.
        circ = generate_netlist(
            file="/dev/null",
        )  # Generate the netlist, but don't write it to a file.

    set_default_tool(SPICE)
    test_sample()
