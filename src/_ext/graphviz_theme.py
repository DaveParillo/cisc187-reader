"""Adapt diagram ink and external table labels to the HTML color scheme."""

import re
import json
import xml.etree.ElementTree as ET
from html import escape, unescape
from pathlib import Path
from urllib.parse import urlsplit


SVG = '{http://www.w3.org/2000/svg}'
STYLE_ID = 'graphviz-color-scheme'
TABLE_STYLE_ID = 'table-color-scheme'
FILLED_STYLE_ID = 'graphviz-filled-color-scheme'
SCHEME_RULES = '''
  :root { color-scheme: light dark; }
  @media print { :root { color-scheme: only light !important; } }
'''
STYLE = f'''<style id="{STYLE_ID}">{SCHEME_RULES}
  .node text, .edge text {{ fill: CanvasText; }}
  [stroke="black"], [stroke="#000"], [stroke="#000000"] {{ stroke: CanvasText; }}
  [fill="black"], [fill="#000"], [fill="#000000"] {{ fill: CanvasText; }}
</style>'''
TABLE_STYLE = f'''<style id="{TABLE_STYLE_ID}">{SCHEME_RULES}
  g[class="com.sun.star.drawing.TextShape"] text {{ fill: CanvasText; }}
  g[class="com.sun.star.drawing.TextShape"] [fill="rgb(0,0,0)"] {{ fill: CanvasText; }}
</style>'''
BLACK = {'black', '#000', '#000000'}
CLEAR = {'none', 'transparent'}


def shape_bounds(element):
    """Bounds in Graphviz's SVG coordinates, including array cell backgrounds."""
    kind = element.tag.removeprefix(SVG)
    if kind == 'ellipse':
        x, y, rx, ry = (float(element.get(key)) for key in ('cx', 'cy', 'rx', 'ry'))
        return x - rx, y - ry, x + rx, y + ry
    if kind == 'rect':
        x, y, width, height = (float(element.get(key, '0')) for key in ('x', 'y', 'width', 'height'))
        return x, y, x + width, y + height
    if kind in ('polygon', 'path'):
        coordinates = element.get('points', element.get('d', ''))
        values = list(map(float, re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?', coordinates)))
        if values and len(values) % 2 == 0:
            return min(values[::2]), min(values[1::2]), max(values[::2]), max(values[1::2])
    return None


def theme_filled_svg(source, graph):
    """Adapt outside ink while keeping colored nodes and array cells intact."""
    parents = {child: parent for parent in graph.iter() for child in parent}
    fills = []
    for element in graph.iter():
        if element.get('fill', 'none').lower() in CLEAR:
            continue
        parent = element
        while parent is not graph and parent.get('class') != 'edge':
            parent = parents[parent]
        if parent is graph and (bounds := shape_bounds(element)):
            fills.append(bounds)

    def on_fill(text):
        x = float(text.get('x', '0'))
        y = float(text.get('y', '0')) - float(text.get('font-size', '14')) * 0.35
        return any(left <= x <= right and top <= y <= bottom
                   for left, top, right, bottom in fills)

    rules = [
        '[stroke="black"], [stroke="#000"], [stroke="#000000"] { stroke: CanvasText; }',
        '.edge [fill="black"] { fill: CanvasText; }',
    ]
    # Borders adapt even when the enclosed cell's fill and text stay fixed.
    for text in graph.iter(SVG + 'text'):
        if text.get('fill', 'black').lower() in BLACK and not on_fill(text):
            selector = f'text[x={json.dumps(text.get("x"))}][y={json.dumps(text.get("y"))}]'
            rules.append(selector + ' { fill: CanvasText; }')
    style = (f'<style id="{FILLED_STYLE_ID}">{SCHEME_RULES}'
             + '\n'.join(rules) + '\n</style>')
    if FILLED_STYLE_ID in source:
        return re.sub(r'<style id="' + FILLED_STYLE_ID + r'">.*?</style>',
                      lambda _: style, source, count=1, flags=re.S)
    return re.sub(r'(<svg\b[^>]*>)', lambda m: m[1] + '\n' + style, source, count=1)


def theme_svg(source):
    """Adapt diagram ink or outside table labels; preserve cell colors."""
    if FILLED_STYLE_ID in source:
        root = ET.fromstring(source)
        return theme_filled_svg(source, root.find(f".//{SVG}g[@class='graph']"))
    if TABLE_STYLE_ID in source:
        return re.sub(r'<style id="' + TABLE_STYLE_ID + r'">.*?</style>',
                      lambda _: TABLE_STYLE, source, count=1, flags=re.S)
    if STYLE_ID in source:
        return re.sub(r'<style id="' + STYLE_ID + r'">.*?</style>',
                      lambda _: STYLE, source, count=1, flags=re.S)
    root = ET.fromstring(source)
    if root.find(f".//{SVG}g[@class='com.sun.star.drawing.TableShape']") is not None:
        return re.sub(r'(<svg\b[^>]*>)', lambda m: m[1] + '\n' + TABLE_STYLE,
                      source, count=1)
    graph = root.find(f".//{SVG}g[@class='graph']")
    if graph is None:
        return source
    background = graph.find(f'{SVG}polygon')
    if background is not None and background.get('fill', 'black') not in CLEAR:
        return source
    for element in graph.iter():
        for paint in ('fill', 'stroke'):
            if element.get(paint, 'none').lower() not in BLACK | CLEAR:
                return theme_filled_svg(source, graph)
    for node in graph.findall(f"{SVG}g[@class='node']"):
        for element in node.iter():
            if element.tag in {SVG + name for name in ('ellipse', 'polygon', 'path', 'rect', 'circle')}:
                if element.get('fill', 'black') not in CLEAR:
                    return theme_filled_svg(source, graph)
    # Keep Graphviz's SVG, namespaces, links, and geometry intact.
    return re.sub(r'(<svg\b[^>]*>)', lambda m: m[1] + '\n' + STYLE,
                  source, count=1)


def theme_graphviz_images(app, exception):
    if exception is not None or app.builder.format != 'html':
        return
    images = Path(app.builder.outdir) / app.builder.imagedir
    themed_images = set()
    for path in images.glob('*.svg'):
        if path.stem.endswith(('-light', '-dark')):
            continue
        source = path.read_text(encoding='utf-8')
        if (not path.name.startswith(('graphviz-', 'tb-graph-'))
                and 'com.sun.star.drawing.TableShape' not in source):
            continue
        themed = theme_svg(source)
        if themed != source:
            path.write_text(themed, encoding='utf-8')
        if not any(marker in themed for marker in (STYLE_ID, TABLE_STYLE_ID, FILLED_STYLE_ID)):
            continue
        themed_images.add(path.name)
        for mode in ('light', 'dark'):
            variant = themed.replace('color-scheme: light dark;',
                                     f'color-scheme: only {mode};')
            path.with_stem(f'{path.stem}-{mode}').write_text(variant, encoding='utf-8')
    for path in Path(app.builder.outdir).rglob('*.html'):
        source = path.read_text(encoding='utf-8')
        themed = theme_html(source, themed_images)
        if themed != source:
            path.write_text(themed, encoding='utf-8')


def theme_html(source, themed_images):
    """Mark adaptive embeds; provide a native light image source for printing."""
    def embed(match):
        tag = match[0]
        if 'data-graphviz-theme' in tag:
            return tag
        attribute = 'src' if match[1] == 'img' else 'data'
        url = re.search(r'\b' + attribute + r'="([^"]+)"', tag)
        if url is None:
            return tag
        path = unescape(url[1])
        if Path(urlsplit(path).path).name not in themed_images:
            return tag
        marked = re.sub(r'(\s*/?>)$', r' data-graphviz-theme\1', tag, count=1)
        if match[1] == 'object':
            return marked
        light = re.sub(r'\.svg(?=$|[?#])', '-light.svg', path)
        return (f'<picture><source media="print" srcset="{escape(light, quote=True)}">'
                + marked + '</picture>')
    return re.sub(r'<(img|object)\b[^>]*>', embed, source)


def setup(app):
    app.add_css_file('graphviz-theme.css')
    app.add_js_file('graphviz-theme.js')
    app.connect('build-finished', theme_graphviz_images)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
