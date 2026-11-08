"""Verify the HTML-only color adaptation without changing diagram semantics."""

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/_ext'))
from graphviz_theme import STYLE_ID, TABLE_STYLE_ID, FILLED_STYLE_ID, theme_graphviz_images, theme_html, theme_svg


PLAIN = '''<svg xmlns="http://www.w3.org/2000/svg">
<g class="graph"><g class="node"><title>key</title>
<ellipse fill="none" stroke="black" cx="10" cy="10" rx="8" ry="5"/>
<text text-decoration="underline">ID</text></g>
<g class="edge"><path fill="none" stroke="black" stroke-dasharray="5,2"/>
<text>N</text></g></g></svg>'''


class GraphvizThemeTests(unittest.TestCase):
    def test_table_theme_targets_outside_labels_and_preserves_all_source_artwork(self):
        source = '''<svg xmlns="http://www.w3.org/2000/svg">
<g class="com.sun.star.drawing.TableShape">
  <path fill="rgb(114,159,207)" d="M 0,0 L 50,0 50,20 0,20 Z"/>
  <text><tspan fill="rgb(0,0,0)">Cell value</tspan></text>
</g>
<g class="com.sun.star.drawing.TextShape">
  <text><tspan fill="rgb(0,0,0)">Table caption</tspan></text>
  <text><tspan fill="rgb(255,0,0)">Colored indicator</tspan></text>
</g></svg>'''
        themed = theme_svg(source)
        self.assertIn(TABLE_STYLE_ID, themed)
        self.assertIn('g[class="com.sun.star.drawing.TextShape"]', themed)
        self.assertNotIn('[stroke="black"]', themed)
        root = ET.fromstring(themed)
        root.remove(root.find('{http://www.w3.org/2000/svg}style'))
        self.assertEqual(ET.tostring(root), ET.tostring(ET.fromstring(source)))
        self.assertEqual(theme_svg(themed), themed)

    def test_plain_diagram_uses_system_color_without_altering_notation(self):
        themed = theme_svg(PLAIN)
        self.assertIn('color-scheme: light dark', themed)
        self.assertIn('CanvasText', themed)
        root = ET.fromstring(themed)
        root.remove(root.find('{http://www.w3.org/2000/svg}style'))
        self.assertEqual(ET.tostring(root), ET.tostring(ET.fromstring(PLAIN)))
        self.assertEqual(theme_svg(themed), themed)
        cached = themed.replace('only light !important', 'light')
        self.assertEqual(theme_svg(cached), themed)

    def test_embeds_are_marked_without_changing_other_images_or_nesting_pictures(self):
        source = ('<object data="../_images/graphviz-test.svg" class="graphviz"></object>'
                  '<img src="../_images/tb-graph-test.svg" alt="Query tree">'
                  '<img src="../_images/photo.svg" alt="Photo">')
        names = {'graphviz-test.svg', 'tb-graph-test.svg'}
        themed = theme_html(source, names)
        self.assertEqual(themed.count('data-graphviz-theme'), 2)
        self.assertIn('media="print" srcset="../_images/tb-graph-test-light.svg"', themed)
        self.assertIn('<img src="../_images/photo.svg" alt="Photo">', themed)
        self.assertEqual(theme_html(themed, names), themed)
        self.assertIn('data-graphviz-theme/>', theme_html(
            '<img src="../_images/tb-graph-test.svg"/>', names))

    def test_colored_nodes_keep_their_fill_and_ink_while_outside_edges_adapt(self):
        source = PLAIN.replace('fill="none"', 'fill="#dcfce7"', 1).replace(
            '<text text-decoration', '<text x="10" y="13" font-size="10" text-decoration')
        themed = theme_svg(source)
        self.assertIn(FILLED_STYLE_ID, themed)
        self.assertIn('[stroke="black"], [stroke="#000"], [stroke="#000000"] { stroke: CanvasText; }', themed)
        self.assertNotIn('text[x="10"][y="13"] { fill: CanvasText; }', themed)
        root = ET.fromstring(themed)
        root.remove(root.find('{http://www.w3.org/2000/svg}style'))
        self.assertEqual(ET.tostring(root), ET.tostring(ET.fromstring(source)))
        self.assertEqual(theme_svg(themed), themed)

    def test_filled_record_borders_and_cluster_outline_adapt(self):
        source = '''<svg xmlns="http://www.w3.org/2000/svg">
<g class="graph">
<g class="cluster"><polygon fill="none" stroke="black" points="0,0 80,0 80,60 0,60"/></g>
<g class="node" id="node1">
<polygon fill="lightblue" stroke="black" points="10,10 70,10 70,40 10,40"/>
<polyline fill="none" stroke="#000" points="40,10 40,40"/>
<text x="25" y="30" font-size="14">0</text>
<text x="55" y="30" font-size="14">3</text>
</g></g></svg>'''
        themed = theme_svg(source)
        root = ET.fromstring(themed)
        style = root.find('{http://www.w3.org/2000/svg}style')
        self.assertIn('[stroke="black"], [stroke="#000"], [stroke="#000000"] { stroke: CanvasText; }', style.text)
        self.assertNotIn('text[x=', style.text)
        root.remove(style)
        self.assertEqual(ET.tostring(root), ET.tostring(ET.fromstring(source)))
        self.assertEqual(theme_svg(themed), themed)

    def test_array_cell_text_stays_black_but_indices_and_indicators_adapt(self):
        source = '''<svg xmlns="http://www.w3.org/2000/svg"><g class="graph">
<path fill="#dcfce7" stroke="black" d="M0,0 L40,0 L40,40 L0,40 Z"/>
<g class="node" id="node1"><text x="20" y="25" font-size="14">9</text>
<text x="20" y="55" font-size="14">0</text></g>
<g class="node" id="node2"><text x="75" y="25" font-size="14">current</text></g>
</g></svg>'''
        themed = theme_svg(source)
        self.assertIn('text[x="20"][y="55"] { fill: CanvasText; }', themed)
        self.assertIn('text[x="75"][y="25"] { fill: CanvasText; }', themed)
        self.assertNotIn('text[x="20"][y="25"] { fill: CanvasText; }', themed)
        self.assertEqual(theme_svg(themed), themed)

    def test_opaque_graphs_preserve_their_colors(self):
        source = PLAIN.replace('<g class="graph">', '<g class="graph"><polygon fill="white"/>')
        self.assertEqual(theme_svg(source), source)

    def test_only_generated_html_graphviz_assets_are_changed(self):
        with TemporaryDirectory() as directory:
            images = Path(directory) / '_images'
            images.mkdir()
            for name in ('graphviz-test.svg', 'tb-graph-test.svg', 'original.svg'):
                (images / name).write_text(PLAIN)
            builder = SimpleNamespace(format='latex', outdir=directory, imagedir='_images')
            app = SimpleNamespace(builder=builder)
            theme_graphviz_images(app, None)
            self.assertEqual((images / 'graphviz-test.svg').read_text(), PLAIN)
            builder.format = 'html'
            theme_graphviz_images(app, RuntimeError())
            self.assertEqual((images / 'graphviz-test.svg').read_text(), PLAIN)
            theme_graphviz_images(app, None)
            for name in ('graphviz-test.svg', 'tb-graph-test.svg'):
                self.assertIn(STYLE_ID, (images / name).read_text())
                for mode in ('light', 'dark'):
                    variant = images / name.replace('.svg', f'-{mode}.svg')
                    self.assertIn(f'color-scheme: only {mode};', variant.read_text())
            theme_graphviz_images(app, None)
            self.assertFalse(list(images.glob('*-light-light.svg')))
            self.assertEqual((images / 'original.svg').read_text(), PLAIN)


if __name__ == '__main__':
    unittest.main()
