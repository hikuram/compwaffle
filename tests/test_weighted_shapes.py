"""Corner overrides are averaged by cell occupancy in all renderers."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
import numpy as np
import pytest

from compwaffle import CornerShape, WaffleStyle, build_layout, cell_path
from compwaffle.geometry import draw_waffle
from compwaffle.excel import PY_ENGINE, PY_DRAW_FUNCTIONS
from test_excel_examples import _load_inline_engine


# The expected shapes are given explicitly, independently of the implementation.
# A blank override uses the default for that individual parameter.
@pytest.mark.parametrize('values,overrides,mode,expected', [
    ([75, 25], [(0.1, 0.8), (0.3, -0.8)], 0, [(0.15, 0.4)]),
    ([20, 30, 50], [(0.5, 1), (0.1, -1), (None, None)], 0,
     [(0.23, 0.0)]),
    ([25, 75], [(0.4, None), (None, -0.8)], 0, [(0.25, -0.55)]),
    ([25, 25], [(0.4, 0.8), (0.2, -0.8)], 1, [(0.25, 0.1)]),
    ([25, 0], [(0.4, -1), (None, None)], 1, [(0.25, -0.1)]),
    ([100, 0], [(0.5, -1), (None, None)], 0, [(0.5, -1)]),
    ([60, 40], [(None, None), (None, None)], 0, [(0.2, 0.2)]),
    ([35, 65], [(0.5, -1), (0.5, -1)], 0, [(0.5, -1)]),
    ([100, 50], [(0.1, 0.8), (0.4, -0.8)], 1,
     [(0.1, 0.8), (0.3, -0.3)]),
    # Reference-normalized: the first component is 100 parts, the second 25.
    ([40, 10], [(0.1, 0.8), (0.4, -0.8)], 2,
     [(0.1, 0.8), (0.25, -0.05)]),
])
def test_weighted_shapes_match_across_renderers(values, overrides, mode, expected):
    default = (0.2, 0.2)
    keys = list('ABC'[:len(values)])
    shapes = {key: tuple(d if v is None else v for v, d in zip(pair, default))
              for key, pair in zip(keys, overrides) if pair != (None, None)}
    style = WaffleStyle(corner_span=default[0], corner_bend=default[1], shape_map=shapes)
    options = [mode, 1, 1, .78, .12, .18, 100, *default, 0, 4, -30]
    data = dict(zip(keys, values))
    if mode == 2:
        data = {key: 100 * value / values[0] for key, value in data.items()}
    layout = build_layout(data, columns=len(expected), mode='percent' if mode == 0 else 'absolute',
                          value_per_cell=None if mode == 0 else 100)
    palette = dict(zip(keys, ['#4477AA', '#DDAA55', '#66A6A0']))
    fig, ax = plt.subplots()
    embedded = {}
    exec(PY_ENGINE, embedded)
    exec(PY_DRAW_FUNCTIONS, embedded)
    engines = [_load_inline_engine(), embedded]
    figures = [fig]
    try:
        draw_waffle(ax, layout, palette, style=style)
        for engine in engines:
            figures.append(engine['cw_draw_row'](
                values, [int(palette[key][1:], 16) for key in keys],
                np.array(overrides, dtype=float).T, [2] * len(keys),
                [1] + [0] * (len(keys)-1), options))
        for figure in figures:
            patches = figure.axes[0].patches
            backgrounds = [p for p in patches if isinstance(p, PathPatch) and p.get_zorder() == 2]
            outlines = [p for p in patches if isinstance(p, PathPatch) and p.get_zorder() == 4]
            segments = [p for p in patches if isinstance(p, Rectangle) and p.get_zorder() == 3]
            assert len(backgrounds) == len(outlines) == len(expected)
            assert all(p.get_clip_path() is not None for p in segments)
            for i, (bg, outline, (span, bend)) in enumerate(zip(backgrounds, outlines, expected)):
                path = cell_path(i * 1.12, 0, 1, .78, CornerShape(span, bend))
                for patch in (bg, outline):
                    np.testing.assert_array_equal(patch.get_path().codes, path.codes)
                    np.testing.assert_allclose(patch.get_path().vertices, path.vertices, atol=1e-12)
    finally:
        for figure in figures:
            plt.close(figure)


def test_empty_cell_uses_default_shape():
    style = WaffleStyle(corner_span=.2, corner_bend=.2, shape_map={'A': (.4, -.8)})
    fig, ax = plt.subplots()
    try:
        artists = draw_waffle(ax, build_layout({'A': 50}, mode='absolute', columns=2,
                                               value_per_cell=100), {'A': 'blue'}, style=style)
        backgrounds = [p for p in artists if isinstance(p, PathPatch) and p.get_zorder() == 2]
        np.testing.assert_allclose(backgrounds[1].get_path().vertices,
                                   cell_path(1.12, 0, 1, .78, style.default_shape()).vertices)
    finally:
        plt.close(fig)
