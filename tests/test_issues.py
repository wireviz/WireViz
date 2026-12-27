"""Tests for bugs reported in open issues.

Tests marked as expected failures document bugs that still exist; their
fix removes the marker. The other tests guard bugs that were reported for
a release but do not occur here, so that they do not come back.
"""

import re

import pytest

from wireviz.wireviz import parse


def gv_source(yaml_text, tmp_path):
    parse(yaml_text, output_formats=("gv",), output_dir=tmp_path, output_name="t")
    return (tmp_path / "t.gv").read_text(encoding="utf-8")


@pytest.mark.xfail(reason="#510: pin labels fail in mate connections")
def test_pin_labels_in_mate_connection():
    parse(
        """
connectors:
  X1: {pinlabels: [GND, VCC]}
  X2: {pinlabels: [GND, VCC]}
connections:
  - - X1: [GND]
    - -->
    - X2: [GND]
""",
        return_types="svg",
    )


@pytest.mark.xfail(reason="#465: loops use pin numbers as positions")
def test_loop_uses_the_ports_of_its_pins(tmp_path):
    gv = gv_source(
        """
connectors:
  X1:
    pins: [5, 6, 7]
    loops: [[5, 7]]
cables:
  W1: {wirecount: 1}
connections:
  - - X1: [6]
    - W1: [1]
""",
        tmp_path,
    )
    # Ports are numbered by position: pins 5 and 7 are the first and third.
    assert re.search(r"X1:p1r:e -- X1:p3r:e", gv)


@pytest.mark.xfail(reason="AttributeError instead of the unknown loop pin message")
def test_unknown_loop_pin_is_reported():
    with pytest.raises(Exception, match="Unknown loop pin"):
        parse(
            """
connectors:
  X1:
    pincount: 3
    loops: [[1, 9]]
cables:
  W1: {wirecount: 1}
connections:
  - - X1: [2]
    - W1: [1]
""",
            return_types="svg",
        )


def test_gauge_equivalent_without_gauge():
    # #497
    parse(
        """
connectors:
  X1: {pincount: 1}
cables:
  W1: {wirecount: 1, show_equiv: true}
connections:
  - - X1: [1]
    - W1: [1]
""",
        return_types="svg",
    )


def test_html_color_is_drawn_like_a_named_color(tmp_path):
    # #494: an HTML color code made all wires thicker
    harness = """
connectors:
  X1: {pincount: 2}
  X2: {pincount: 2}
cables:
  W1: {wirecount: 2, colors: [BU, COLOR]}
connections:
  - - X1: [1-2]
    - W1: [1-2]
    - X2: [1-2]
"""

    def wire_colors(color, folder):
        folder.mkdir()
        gv = gv_source(harness.replace("COLOR", color), folder)
        return re.findall(r'color="(#000000:[^"]*)"', gv)

    named = wire_colors("OG", tmp_path / "named")
    html = wire_colors("'#FF8000'", tmp_path / "html")
    assert [c.count(":") for c in html] == [c.count(":") for c in named]


@pytest.mark.xfail(reason="#452: Graphviz fails when all connector pins are hidden")
def test_connector_with_all_pins_hidden():
    # #375
    parse(
        """
connectors:
  X1:
    pincount: 2
    hide_disconnected_pins: true
connections:
  - - X1
""",
        return_types="svg",
    )


@pytest.mark.xfail(reason="#490: DIN template font and background not replaced")
def test_din_template_placeholders_are_replaced(tmp_path):
    parse(
        """
metadata:
  template:
    name: din-6771
options:
  fontname: Courier
  bgcolor: YE
connectors:
  X1: {pincount: 1}
connections:
  - - X1: [1]
""",
        output_formats=("html",),
        output_dir=tmp_path,
        output_name="t",
    )
    html = (tmp_path / "t.html").read_text(encoding="utf-8")
    assert "%fontname%" not in html
    assert "%bgcolor%" not in html


@pytest.mark.xfail(reason="#490: component mate == drawn as a single line")
def test_component_mate_is_drawn_as_double_line(tmp_path):
    gv = gv_source(
        """
connectors:
  X1: {pincount: 1}
  X2: {pincount: 1}
connections:
  - - X1
    - ==
    - X2
""",
        tmp_path,
    )
    assert "#000000:#000000" in gv
