import pytest

from skidl.mixins import PinMixin
from skidl.pin import Pin
from skidl.utilities import Rgx


class DummyPart(PinMixin):
    """Minimal object using PinMixin for testing."""

    def __init__(self):
        super().__init__()
        # Attributes used by PinMixin methods
        self.name = "DUMMY"
        self.ref = "D1"
        self.unit = {}


def make_part_with_pins(pins):
    p = DummyPart()
    for pin in pins:
        p.add_pins(pin)
    return p


def test_rmv_pins_removes_by_number_and_name():
    # Create pins
    p1 = Pin(num=1, name="A")
    p2 = Pin(num=2, name="B")
    part = make_part_with_pins([p1, p2])

    # Remove by number and by name
    part.rmv_pins(1, "B")

    # Expect both pins removed (no pins left)
    assert len(part.pins) == 0


def test_swap_pins_swaps_num_and_name():
    p1 = Pin(num=1, name="ONE")
    p1.orig_id = "ONE"
    p2 = Pin(num=2, name="TWO")
    p2.orig_id = "TWO"
    part = make_part_with_pins([p1, p2])

    # Swap by numeric id and name id.
    part.swap_pins(1, "TWO")

    # After swap the pins' numbers and names should be exchanged but not the orig_id values.
    nums = {pin.name: pin.num for pin in part.pins}
    assert part[1].orig_id == "TWO"
    assert part["ONE"].orig_id == "TWO"
    assert part[2].orig_id == "ONE"
    assert part["TWO"].orig_id == "ONE"


def test_rename_pin_changes_name():
    p1 = Pin(num=1, name="OLD")
    part = make_part_with_pins([p1])

    part.rename_pin(1, "NEW")

    assert part.pins[0].name == "NEW"
    assert part[1].name == "NEW"
    assert part["NEW"].num == "1"


def test_renumber_pin_changes_number():
    p1 = Pin(num=1, name="P")
    part = make_part_with_pins([p1])

    part.renumber_pin("P", 99)

    assert part.pins[0].num == "99"
    assert part[99].num == "99"
    assert part["P"].num == "99"


def make_pcf8574():
    """Make a part with the pinout of a PCF8574 I/O expander."""
    names = "A0 A1 A2 P0 P1 P2 P3 VSS P4 P5 P6 P7 INT SCL SDA VDD".split()
    return make_part_with_pins(
        [Pin(num=num, name=name) for num, name in enumerate(names, 1)]
    )


def pin_nums(pins):
    """Return the numbers of one or more pins as a sorted list of integers."""
    return sorted(int(pin.num) for pin in (pins if isinstance(pins, list) else [pins]))


def test_get_pins_name_differs_from_pin_number_alias_only_by_case():
    part = make_pcf8574()

    # Pin P4 is pin number 9. Pin number 4 has the automatic alias "p4".
    assert pin_nums(part["P4"]) == [9]
    assert pin_nums(part.get_pins("P4", only_search_names=True)) == [9]
    assert pin_nums(part["p4"]) == [4]

    # Same for a range of pins and for a regular expression.
    assert [int(pin.num) for pin in part["P[0:7]"]] == [4, 5, 6, 7, 9, 10, 11, 12]
    assert pin_nums(part[Rgx("P[0-7]")]) == [4, 5, 6, 7, 9, 10, 11, 12]

    # And also when selecting from a list of pins.
    assert pin_nums(part["P[0:7]"]["P4"]) == [9]
    assert pin_nums(part["P[0:7]"].P4) == [9]

    # The name still counts if the aliases of the pin were replaced.
    part.pins[8].aliases = "LED"
    assert pin_nums(part["P4"]) == [9]


def test_get_pins_still_ignores_case_if_nothing_matches_exactly():
    part = make_pcf8574()

    assert pin_nums(part["sda"]) == [15]
    assert pin_nums(part[Rgx("s.*")]) == [14, 15]
    assert pin_nums(part["P9"]) == [9]  # No pin is named P9, so get pin number 9.
    assert pin_nums(part[Rgx("P(9|10)")]) == [9, 10]
    assert pin_nums(part.get_pins()) == list(range(1, 17))


def test_get_pins_names_differing_only_by_case():
    # A 7-segment decoder has BCD input A and segment output a.
    part = make_part_with_pins([Pin(num=7, name="A"), Pin(num=13, name="a")])

    assert pin_nums(part["A"]) == [7]
    assert pin_nums(part["a"]) == [13]


def test_get_pins_only_names_skips_pin_number_alias():
    part = make_part_with_pins([Pin(num=1, name="s1"), Pin(num=2, name="p1")])

    assert pin_nums(part.get_pins("p1", only_search_names=True)) == [2]
