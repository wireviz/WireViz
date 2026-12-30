import pytest

from wireviz.wireviz import parse
from wireviz.wv_bom import BomCategory


def parse_cable_bom(cable, pins):
    harness = {
        "connectors": {
            "X1": {"pincount": len(pins)},
            "X2": {"pincount": len(pins)},
        },
        "cables": {"C1": cable},
        "connections": [
            [{"X1": pins}, {"C1": pins}, {"X2": pins}],
        ],
    }
    return parse(harness, return_types="harness")


def quantities_for_category(harness, category):
    return [
        item["qty"] for item in harness.bom.values() if item["category"] == category
    ]


@pytest.mark.xfail(reason="#490: cable length not summed in BOM")
def test_cable_length_is_used_in_aggregated_bom_quantity():
    harness = parse_cable_bom(
        {"type": "Test cable", "wirecount": 1, "length": "0.2 m"},
        [1],
    )

    assert quantities_for_category(harness, BomCategory.CABLE) == pytest.approx([0.2])


@pytest.mark.xfail(reason="#490: bundle wire lengths not summed in BOM")
def test_bundle_wire_lengths_are_used_in_aggregated_bom_quantities():
    harness = parse_cable_bom(
        {
            "category": "bundle",
            "type": "Test bundle",
            "wirecount": 2,
            "colors": ["RD", "BU"],
            "length": "0.25 m",
        },
        [1, 2],
    )

    assert quantities_for_category(harness, BomCategory.WIRE) == pytest.approx(
        [0.25, 0.25]
    )


def test_non_aggregated_cable_length_remains_a_bom_attribute():
    harness = parse_cable_bom(
        {
            "type": "Test cable",
            "wirecount": 1,
            "length": "0.2 m",
            "sum_amounts_in_bom": False,
        },
        [1],
    )

    assert quantities_for_category(harness, BomCategory.CABLE) == [1]
    cable_hash = next(
        bom_hash
        for bom_hash, item in harness.bom.items()
        if item["category"] == BomCategory.CABLE
    )
    assert cable_hash.amount.number == pytest.approx(0.2)


@pytest.mark.xfail(reason="#490: documented 'unit' field rejected")
def test_additional_component_accepts_documented_unit():
    harness = parse_cable_bom(
        {
            "wirecount": 1,
            "additional_components": [{"type": "Clips", "qty": 2, "unit": "pcs"}],
        },
        [1],
    )

    clip_hash = next(key for key in harness.bom if key.description == "Clips")
    assert harness.bom[clip_hash]["qty"] == 2
    assert clip_hash.qty_unit == "pcs"


def parse_additional_bom_item(item):
    return parse(
        {
            "connectors": {"X1": {"pincount": 1}, "X2": {"pincount": 1}},
            "cables": {"C1": {"wirecount": 1}},
            "connections": [[{"X1": [1]}, {"C1": [1]}, {"X2": [1]}]],
            "additional_bom_items": [item],
        },
        return_types="harness",
    )


@pytest.mark.xfail(reason="#490: documented 'description'/'unit' rejected")
def test_additional_bom_item_accepts_documented_description_and_unit():
    harness = parse_additional_bom_item(
        {"description": "Labels", "qty": 2, "unit": "pcs"}
    )

    label_hash = next(key for key in harness.bom if key.description == "Labels")
    assert harness.bom[label_hash]["qty"] == 2
    assert label_hash.qty_unit == "pcs"


@pytest.mark.xfail(reason="#490: standalone qty has no default")
def test_additional_bom_item_defaults_to_one():
    harness = parse_additional_bom_item({"type": "Labels"})

    label_hash = next(key for key in harness.bom if key.description == "Labels")
    assert harness.bom[label_hash]["qty"] == 1


@pytest.mark.xfail(reason="#490: standalone amount not multiplied by qty")
def test_additional_bom_item_sums_amounts():
    harness = parse_additional_bom_item(
        {"type": "Heatshrink", "qty": 2, "amount": "10 mm"}
    )

    heatshrink_hash = next(
        key for key in harness.bom if key.description == "Heatshrink"
    )
    assert harness.bom[heatshrink_hash]["qty"] == 20
    assert heatshrink_hash.qty_unit == "mm"


def item_quantities(harness, description):
    return [
        entry["qty"]
        for key, entry in harness.bom.items()
        if key.description == description
    ]


@pytest.mark.xfail(reason="#490: documented terminations multiplier rejected")
def test_terminations_multiplier_counts_connected_wires():
    harness = parse_cable_bom(
        {
            "wirecount": 3,
            "additional_components": [
                {"type": "Ferrule", "qty_multiplier": "terminations"}
            ],
        },
        [1, 2, 3],
    )

    assert item_quantities(harness, "Ferrule") == [3]


@pytest.mark.xfail(reason="#490: explicit qty 0 with a length multiplier becomes 1")
def test_zero_quantity_with_length_multiplier():
    harness = parse_cable_bom(
        {
            "wirecount": 1,
            "length": "3 m",
            "additional_components": [
                {"type": "Clips", "qty": 0, "qty_multiplier": "length"}
            ],
        },
        [1],
    )

    # A zero row may also be left out of the BOM.
    assert all(qty == 0 for qty in item_quantities(harness, "Clips"))


@pytest.mark.xfail(reason="#490: length multiplier fails on a cable without length")
def test_length_multiplier_on_cable_without_length():
    parse_cable_bom(
        {
            "wirecount": 1,
            "additional_components": [{"type": "Sleeve", "qty_multiplier": "length"}],
        },
        [1],
    )


@pytest.mark.xfail(reason="#490: standalone BOM item loses its designators")
def test_additional_bom_item_keeps_designators():
    harness = parse_additional_bom_item(
        {"type": "Labels", "qty": 2, "designators": ["X1"]}
    )

    label_entry = next(e for k, e in harness.bom.items() if k.description == "Labels")
    assert "X1" in label_entry["designators"]


@pytest.mark.xfail(reason="wirecount multiplier also counts the shield")
def test_wirecount_multiplier_does_not_count_shield():
    harness = parse_cable_bom(
        {
            "wirecount": 2,
            "shield": True,
            "additional_components": [
                {"type": "Ferrule", "qty_multiplier": "wirecount"}
            ],
        },
        [1, 2],
    )

    assert item_quantities(harness, "Ferrule") == [2]


@pytest.mark.xfail(reason="#452: BOM quantities not formatted as in v0.4.1")
def test_bom_quantities_are_formatted(tmp_path):
    parse(
        {
            "connectors": {
                "X1": {
                    "pincount": 1,
                    "additional_components": [
                        {"type": "Whole", "qty": 2.0},
                        {"type": "Fraction", "qty": 1.66665},
                    ],
                },
            },
            "connections": [[{"X1": [1]}]],
        },
        output_formats=("tsv",),
        output_dir=tmp_path,
        output_name="bom",
    )

    tsv_file = next(tmp_path.glob("bom*.tsv"))
    header, *lines = tsv_file.read_text(encoding="utf-8").splitlines()
    columns = header.split("\t")
    qty, description = columns.index("Qty"), columns.index("Description")
    rows = {cells[description]: cells[qty] for cells in (l.split("\t") for l in lines)}
    assert rows["Whole"] == "2"
    assert rows["Fraction"] == "1.667"
