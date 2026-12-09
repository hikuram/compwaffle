"""Static palette catalog data and OOXML sheet generation.

The approved catalog uses ordinary fills, with no Python cells, macros or
conditional formatting. Existing workbook styles and Python parts are retained.
"""
from __future__ import annotations

from matplotlib import colormaps, __version__ as mpl_version
from matplotlib.colors import to_hex
from lxml import etree

DEFAULT_COUNTS = (4, 6, 8, 12)
TOL_URL = 'https://sronpersonalpages.nl/~pault/'
MPL_URL = 'https://matplotlib.org/stable/gallery/color/colormap_reference.html'
OKABE_URL = 'https://jfly.uni-koeln.de/color/'
CMR_URL = 'https://github.com/1313e/CMasher'
CMR_RAW = 'https://raw.githubusercontent.com/1313e/CMasher/master/src/cmasher/colormaps/'
TOL = {
    'Bright': ('blue red green yellow cyan purple grey', '4477AA EE6677 228833 CCBB44 66CCEE AA3377 BBBBBB'),
    'Vibrant': ('orange blue cyan magenta red teal grey', 'EE7733 0077BB 33BBEE EE3377 CC3311 009988 BBBBBB'),
    'Muted': ('rose indigo sand green cyan wine teal olive purple', 'CC6677 332288 DDCC77 117733 88CCEE 882255 44AA99 999933 AA4499'),
    'Medium-contrast': ('light blue|dark blue|light yellow|dark red|dark yellow|light red', '6699CC 004488 EECC66 994455 997700 EE99AA'),
    'Dark': ('blue red green sapphire maroon pine teal purple magenta brown grey', '4477BB CC4466 228833 2255AA 993366 006644 117788 882288 BB4488 775500 444444'),
    'Light': ('light blue|orange|light yellow|pink|light cyan|mint|pear|olive|pale grey', '77AADD EE8866 EEDD88 FFAABB 99DDFF 44BB99 BBCC33 AAAA00 DDDDDD'),
}
# Exact 8-bit entries from CMasher's 256-entry HEX tables, indexed from 0.
# Copyright (c) 2019-2021, Ellert van der Velden. BSD 3-Clause (see below).
_CMR_INDEX = (0,23,36,46,51,70,73,85,93,102,109,116,139,146,153,162,170,182,185,204,209,219,232,255)
_CMR_DEFAULT = {
    'rainforest': dict(zip(_CMR_INDEX, '000000 1E0520 310344 3B0164 3E0374 322F93 2D3593 174C8D 095888 016482 026D7E 05757B 1A916B 279963 36A058 4FA946 69B031 96B605 A1B701 D6BF4A E0C25E EFCA84 FCD9B8 FFFFFF'.split())),
    'neon': dict(zip(_CMR_INDEX, 'A70C03 B51048 BD0D6B C20888 C40597 C51BCE C422D5 BC3FEC B451F5 A964FB 9F71FD 957DFE 6F9EFA 62A7F7 53AFF3 3EB9EC 2BC1E4 12CCD7 0DCFD3 1EDEB9 27E2B1 3AE99F 56F280 8EFE15'.split())),
}
CMR_LICENSE = '''BSD 3-Clause License
Copyright (c) 2019-2021, Ellert van der Velden
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
* Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
* Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
* Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.'''


def fixed_palettes():
    yield 'Okabe-Ito', '000000 E69F00 56B4E9 009E73 F0E442 0072B2 D55E00 CC79A7'.split(), (), OKABE_URL
    for name, (labels, colors) in TOL.items():
        yield 'Tol ' + name, colors.split(), labels.split('|') if '|' in labels else labels.split(), TOL_URL
    for name in ('Set2', 'tab10', 'Paired'):
        yield name, [to_hex(c)[1:].upper() for c in colormaps[name].colors], (), MPL_URL


def sampled_colors(name, n):
    if name in _CMR_DEFAULT:
        indices = [128] if n == 1 else [round(255*i/(n-1)) for i in range(n)]
        lut = _CMR_DEFAULT[name]
        if all(i in lut for i in indices):
            return [lut[i] for i in indices]
        try:
            import cmasher as cmr
        except ImportError as exc:
            raise RuntimeError('Install cmasher to generate CMasher sample counts other than the built-in defaults: pip install cmasher') from exc
        return [to_hex(colormaps['cmr.'+name](i))[1:].upper() for i in indices]
    cmap = colormaps[name]
    indices = [cmap.N//2] if n == 1 else [round((cmap.N-1)*i/(n-1)) for i in range(n)]
    return [to_hex(cmap(i))[1:].upper() for i in indices]


def contrast(hexcode):
    rgb = [int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
    linear = [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb]
    l = sum(x*y for x,y in zip(linear,(.2126,.7152,.0722)))
    return '182432' if l > .179 else 'FFFFFF'



def add_palette_sheet(files: dict[str, bytes], counts: tuple[int, ...]) -> None:
    """Append a static catalog to the existing Python in Excel package.

    The existing style indices, worksheet IDs, relationship IDs and Python
    metadata are left intact. No generic XLSX writer roundtrip is performed.
    """
    from .excel import S, R, PKG, CT, Q, xml_bytes, cell, common_sheet, col_letter

    counts = tuple(dict.fromkeys(counts))
    if not counts or any(type(n) is not int or not 1 <= n <= 16 for n in counts):
        raise ValueError("palette_counts must contain integers from 1 to 16, or be empty to omit the catalog")
    fixed = list(fixed_palettes())
    continuous = [
        (name, sampled_colors(name, n), (), CMR_URL if name in _CMR_DEFAULT else MPL_URL)
        for name in ('rainforest', 'neon', 'viridis', 'cividis', 'plasma', 'coolwarm')
        for n in counts
    ]

    # Extend the existing shared styles, never renumber styles used by PY cells.
    styles = etree.fromstring(files['xl/styles.xml'])
    fonts = styles.find(Q(S, 'fonts'))
    fills = styles.find(Q(S, 'fills'))
    borders = styles.find(Q(S, 'borders'))
    xfs = styles.find(Q(S, 'cellXfs'))

    def append(parent, tag, **attrs):
        idx = len(parent)
        node = etree.SubElement(parent, Q(S, tag), **attrs)
        parent.set('count', str(len(parent)))
        return idx, node

    def font(color, bold=False, size=10):
        idx, el = append(fonts, 'font')
        if bold:
            etree.SubElement(el, Q(S, 'b'))
        etree.SubElement(el, Q(S, 'sz'), val=str(size))
        etree.SubElement(el, Q(S, 'color'), rgb='FF'+color)
        etree.SubElement(el, Q(S, 'name'), val='Aptos')
        return idx

    def fill(color):
        idx, el = append(fills, 'fill')
        pf = etree.SubElement(el, Q(S, 'patternFill'), patternType='solid')
        etree.SubElement(pf, Q(S, 'fgColor'), rgb='FF'+color)
        etree.SubElement(pf, Q(S, 'bgColor'), indexed='64')
        return idx

    def xf(font_id, fill_id=0, border_id=0, align='left', wrap=False):
        idx, el = append(xfs, 'xf', numFmtId='0', fontId=str(font_id),
                         fillId=str(fill_id), borderId=str(border_id), xfId='0',
                         applyFont='1', applyFill='1', applyBorder='1', applyAlignment='1')
        etree.SubElement(el, Q(S, 'alignment'), horizontal=align, vertical='center',
                         wrapText='1' if wrap else '0')
        return idx

    dark_font = font('182432')
    white_font = font('FFFFFF')
    gray_font = font('5B6877')
    title_font = font('FFFFFF', True, 12)
    band_style = xf(title_font, fill('256B72'))
    note_style = xf(gray_font, align='left', wrap=True)
    centered_note = xf(gray_font, align='center')
    row_label = xf(gray_font, align='right')
    hex_style = xf(dark_font, align='center')
    rgb_style = xf(dark_font, fill('EDF3F5'), align='right')
    input_style = xf(5, fill('E7F1FD'), align='right')
    edge_id, edge = append(borders, 'border')
    for side in ('left', 'right', 'top', 'bottom'):
        sub = etree.SubElement(edge, Q(S, side), style='thin')
        etree.SubElement(sub, Q(S, 'color'), rgb='FFCBD5DF')
    etree.SubElement(edge, Q(S, 'diagonal'))
    swatches = {}
    for _, colors, _, _ in fixed + continuous:
        for color in colors:
            if color not in swatches:
                swatches[color] = xf(dark_font if contrast(color) == '182432' else white_font,
                                     fill(color), edge_id, 'center', True)

    root = common_sheet(last_ref='R1', active=False)
    view = root.find(Q(S, 'sheetViews')).find(Q(S, 'sheetView'))
    view.set('zoomScale', '85')
    etree.SubElement(view, Q(S, 'pane'), xSplit='2', ySplit='8', topLeftCell='C9',
                     activePane='bottomRight', state='frozen')
    etree.SubElement(view, Q(S, 'selection'), pane='bottomRight', activeCell='C9', sqref='C9')
    cols = etree.SubElement(root, Q(S, 'cols'))
    for lo, hi, width in ((1, 1, 27), (2, 2, 12), (3, 18, 12)):
        etree.SubElement(cols, Q(S, 'col'), min=str(lo), max=str(hi), width=str(width), customWidth='1')
    data = etree.SubElement(root, Q(S, 'sheetData'))
    merges = []

    def row(n, height):
        return etree.SubElement(data, Q(S, 'row'), r=str(n), ht=str(height), customHeight='1')

    def band(n, text, style=band_style):
        r = row(n, 25)
        for j in range(1, 19):
            cell(r, j, n, text if j == 1 else None, style=style)
        merges.append(f'A{n}:R{n}')

    def note(n, text, height=24):
        r = row(n, height)
        cell(r, 1, n, text, style=note_style)
        merges.append(f'A{n}:R{n}')

    band(1, 'COMPWAFFLE  |  PALETTE CATALOG', 1)
    note(2, 'Pick colors from any palette. Copy HEX as values into waffle!B21 onward (Fill color). RGB24 is also provided for numeric workflows.')
    note(3, 'Continuous sample counts: '+', '.join(map(str, counts))+'  |  Fixed palettes use all native colors. Regenerate to change the sample counts.')
    band(4, 'SELECTED COLORS  |  Collect RGB24 values (up to 16)')
    r5 = row(5, 18); r6 = row(6, 22); r7 = row(7, 18)
    cell(r5, 2, 5, 'Position', style=row_label)
    cell(r6, 1, 6, 'Paste RGB24 values here', style=4)
    cell(r6, 2, 6, 'RGB24', style=row_label)
    cell(r7, 1, 7, 'Copy HEX to waffle!B21', style=4)
    cell(r7, 2, 7, 'HEX', style=row_label)
    for j in range(3, 19):
        col = col_letter(j)
        cell(r5, j, 5, j-2, style=centered_note)
        cell(r6, j, 6, style=input_style)
        cell(r7, j, 7, style=hex_style,
             formula=f'IF(ISNUMBER({col}6),IF(AND({col}6>=0,{col}6<=16777215,{col}6=INT({col}6)),"#"&DEC2HEX({col}6,6),"Invalid"),"")',
             cached='')
    note(8, 'Selection stores codes only. Static swatches below do not need conditional formatting, macros, or Python in Excel.')
    band(9, '01  |  FIXED QUALITATIVE PALETTES')
    note(10, 'Original discrete colors, no interpolation. Tol follows the author’s August 2026 recommended order.')

    def palette(n, name, colors, labels, url):
        preview = row(n, 29); hx = row(n+1, 18); packed = row(n+2, 18)
        cell(preview, 1, n, name, style=4)
        cell(packed, 1, n+2, f'{len(colors)} colors', style=note_style)
        for r, rn, label in ((preview, n, 'Preview'), (hx, n+1, 'HEX'), (packed, n+2, 'RGB24')):
            cell(r, 2, rn, label, style=row_label)
        for j, color in enumerate(colors, 3):
            cell(preview, j, n, labels[j-3] if labels else None, style=swatches[color])
            cell(hx, j, n+1, formula=f'"#"&DEC2HEX({col_letter(j)}{n+2},6)',
                 cached='#'+color, style=hex_style)
            cell(packed, j, n+2, int(color, 16), style=rgb_style)
        row(n+3, 6)
        return n+4

    n = 11
    for item in fixed:
        n = palette(n, *item)
    band(n, '02  |  CONTINUOUS MAPS — precomputed samples'); n += 1
    note(n, 'Equal spacing on the native color index grid, including endpoints. These are color sources, not categorical accessibility guarantees.'); n += 1
    for item in continuous:
        n = palette(n, *item)
    band(n, '03  |  SOURCES AND ATTRIBUTION'); n += 1
    for text in (
        'Paul Tol — qualitative schemes (August 2026): '+TOL_URL,
        'Okabe–Ito: '+OKABE_URL,
        'Matplotlib '+mpl_version+': '+MPL_URL,
        'CMasher: '+CMR_URL+' | https://doi.org/10.21105/joss.02004',
        'rainforest HEX: '+CMR_RAW+'rainforest/rainforest_hex.txt',
        'neon HEX: '+CMR_RAW+'neon/neon_hex.txt',
        'Default CMasher samples: exact 8-bit entries from the public 256-entry lookup tables (2026-12-09). Other sample counts may use installed CMasher data.',
        'Sampling: equally spaced native lookup indices, rounded; one color uses the midpoint. RGB24 = R × 65536 + G × 256 + B.',
        'CMasher license: https://github.com/1313e/CMasher/blob/master/LICENSE',
    ):
        note(n, text); n += 1
    for paragraph in CMR_LICENSE.split('\n\n'):
        # License is retained in full, with separate wrapped rows for legibility.
        note(n, paragraph, max(24, 15 * ((len(paragraph)+155)//156) + 12)); n += 1
    root.find(Q(S, 'dimension')).set('ref', f'A1:R{n-1}')
    merged = etree.SubElement(root, Q(S, 'mergeCells'), count=str(len(merges)))
    for ref in merges:
        etree.SubElement(merged, Q(S, 'mergeCell'), ref=ref)
    dvs = etree.SubElement(root, Q(S, 'dataValidations'), count='1')
    dv = etree.SubElement(dvs, Q(S, 'dataValidation'), type='whole', operator='between',
                         allowBlank='1', showErrorMessage='1', errorTitle='RGB24',
                         error='Enter an integer from 0 to 16777215.', sqref='C6:R6')
    etree.SubElement(dv, Q(S, 'formula1')).text = '0'
    etree.SubElement(dv, Q(S, 'formula2')).text = '16777215'
    etree.SubElement(root, Q(S, 'pageMargins'), left='0.4', right='0.4', top='0.6', bottom='0.6', header='0.3', footer='0.3')

    workbook = etree.fromstring(files['xl/workbook.xml'])
    rels = etree.fromstring(files['xl/_rels/workbook.xml.rels'])
    types = etree.fromstring(files['[Content_Types].xml'])
    etree.SubElement(workbook.find(Q(S, 'sheets')), Q(S, 'sheet'), name='palettes', sheetId='3', **{Q(R, 'id'):'rId13'})
    etree.SubElement(rels, Q(PKG, 'Relationship'), Id='rId13', Type=R+'/worksheet', Target='worksheets/sheet3.xml')
    etree.SubElement(types, Q(CT, 'Override'), PartName='/xl/worksheets/sheet3.xml', ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
    files['xl/workbook.xml'] = xml_bytes(workbook)
    files['xl/_rels/workbook.xml.rels'] = xml_bytes(rels)
    files['[Content_Types].xml'] = xml_bytes(types)
    files['xl/styles.xml'] = xml_bytes(styles)
    files['xl/worksheets/sheet3.xml'] = xml_bytes(root)
