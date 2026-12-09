"""Static color catalog and non-invasive PY workbook integration."""
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

import pytest
from lxml import etree
from openpyxl import load_workbook

from compwaffle.excel import ExcelSettings, build_excel_workbook, main, S
from compwaffle.palettes import DEFAULT_COUNTS, fixed_palettes, sampled_colors

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples/python_in_excel'
CSV = EXAMPLES / 'example_generic_7.csv'


def test_default_catalog_and_packed_rgb(tmp_path):
    path = tmp_path / 'default.xlsx'
    build_excel_workbook(CSV, path)
    ws = load_workbook(path, data_only=True)['palettes']
    formulas = load_workbook(path)['palettes']
    assert ws.parent.sheetnames == ['table', 'waffle', 'palettes']
    assert len(ws.conditional_formatting) == 0
    assert ws.freeze_panes == 'C9'
    assert ws['C6'].value is None
    assert 'DEC2HEX(C6,6)' in formulas['C7'].value
    expected = list(fixed_palettes()) + [
        (name, sampled_colors(name, n), (), '')
        for name in ('rainforest', 'neon', 'viridis', 'cividis', 'plasma', 'coolwarm')
        for n in DEFAULT_COUNTS
    ]
    rows = [r for r in range(11, ws.max_row+1) if ws.cell(r,2).value == 'Preview']
    assert len(rows) == len(expected) == 34
    assert sum(len(p[1]) for p in expected) == 267
    for r, (name, colors, labels, _) in zip(rows, expected):
        assert ws.cell(r, 1).value == name
        for col, hexcode in enumerate(colors, 3):
            swatch = ws.cell(r, col)
            assert swatch.fill.patternType == 'solid'
            assert swatch.fill.fgColor.rgb == 'FF' + hexcode
            assert ws.cell(r+1, col).value == '#' + hexcode
            assert ws.cell(r+2, col).value == int(hexcode, 16)
            assert 'DEC2HEX' in formulas.cell(r+1, col).value
            if labels:
                assert swatch.value == labels[col-3]
        assert ws.cell(r+2, 3+len(colors)).value is None
    assert any('BSD 3-Clause License' in str(c[0].value) for c in ws.iter_rows(min_col=1, max_col=1))


def test_catalog_does_not_change_python_parts_or_existing_styles(tmp_path):
    old, new = tmp_path/'plain.xlsx', tmp_path/'catalog.xlsx'
    build_excel_workbook(CSV, old, replace(ExcelSettings(), palette_counts=()))
    build_excel_workbook(CSV, new)
    with ZipFile(old) as a, ZipFile(new) as b:
        assert set(b.namelist()) - set(a.namelist()) == {'xl/worksheets/sheet3.xml'}
        changed = {name for name in a.namelist() if a.read(name) != b.read(name)}
        assert changed == {'xl/workbook.xml', 'xl/_rels/workbook.xml.rels', '[Content_Types].xml', 'xl/styles.xml'}
        old_styles, new_styles = [etree.fromstring(z.read('xl/styles.xml')) for z in (a, b)]
        for tag in ('fonts', 'fills', 'borders', 'cellXfs'):
            before, after = [root.find(f'{{{S}}}{tag}') for root in (old_styles, new_styles)]
            assert all(etree.tostring(x) == etree.tostring(y) for x, y in zip(before, after))
        sheet = etree.fromstring(b.read('xl/worksheets/sheet3.xml'))
        assert not sheet.xpath('//*[local-name()="c"][@cm or @vm]')
        assert not sheet.xpath('//*[local-name()="f"][contains(text(), "PY(")]')
        assert not sheet.xpath('//*[local-name()="conditionalFormatting"]')
    assert load_workbook(old, read_only=True).sheetnames == ['table', 'waffle']


def test_custom_counts_and_cli(tmp_path):
    path = tmp_path / 'custom.xlsx'
    assert main([str(CSV), '-o', str(path), '--palette-counts', '4', '8']) == 0
    ws = load_workbook(path, data_only=True)['palettes']
    assert len([r for r in range(11, ws.max_row+1) if ws.cell(r,2).value == 'Preview']) == 22
    assert '4, 8' in ws['A3'].value
    assert main([str(CSV), '-o', str(path), '--no-palettes']) == 0
    assert load_workbook(path, read_only=True).sheetnames == ['table', 'waffle']
    with pytest.raises(ValueError, match='palette_counts'):
        build_excel_workbook(CSV, path, replace(ExcelSettings(), palette_counts=(17,)))
