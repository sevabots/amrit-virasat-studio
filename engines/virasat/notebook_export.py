# -*- coding: utf-8 -*-
"""
notebook_export.py — notebook outputs as files people use, and pictures drawn with correct Gurmukhi
═══════════════════════════════════════════════════════════════════════════════════════════════════
Files      Markdown · HTML · Word (.docx) · PDF · CSV · Excel (.xlsx) · JSON · PowerPoint (.pptx) ·
           Anki flashcards (.txt, File → Import in Anki) · PNG · SVG
Pictures   slides (16:9 or 9:16 for Shorts), infographics, mind maps — drawn with Qt, which shapes
           Gurmukhi correctly with the bundled Mukta Mahee font. 10 styles:
           classic · dark · whiteboard · heritage · watercolor · retro · papercraft · kawaii ·
           chalkboard · minimal

Word, HTML, CSV, JSON and Anki use only the standard library. PDF/PNG/SVG need PySide6 (the Studio's Qt).
PowerPoint uses python-pptx (MIT) and Excel uses XlsxWriter (BSD) — both in requirements.txt.
"""
from __future__ import annotations

import csv
import html
import json
import math
import random
import re
import zipfile
from pathlib import Path

try:
    import amrit_paths
    ROOT = Path(amrit_paths.ROOT)
except Exception:
    ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "assets" / "fonts"
FONT_FAMILY = "Mukta Mahee"

STYLES = {
    "classic": {"bg": "#f4efe4", "fg": "#1d1a14", "accent": "#b3541e", "accent2": "#2f5d62", "muted": "#6b5f4e",
                "card": "#fffaf0", "label": "Classic · ਕਲਾਸਿਕ"},
    "dark": {"bg": "#0f141a", "fg": "#e8ecf1", "accent": "#f0923b", "accent2": "#4fb3bf", "muted": "#9aa5b1",
             "card": "#18212b", "label": "Dark · ਗੂੜ੍ਹਾ"},
    "whiteboard": {"bg": "#ffffff", "fg": "#1b2430", "accent": "#1f6fb2", "accent2": "#d1495b", "muted": "#5b6673",
                   "card": "#f2f5f9", "label": "Whiteboard · ਚਿੱਟਾ ਬੋਰਡ"},
    "heritage": {"bg": "#fbf3e4", "fg": "#3b1d12", "accent": "#c2410c", "accent2": "#7c1d1d", "muted": "#7a5a44",
                 "card": "#fff8ec", "label": "Heritage · ਵਿਰਾਸਤ (ਫੁਲਕਾਰੀ)"},
    "watercolor": {"bg": "#fbfaf7", "fg": "#2a3340", "accent": "#4d7fb0", "accent2": "#e39b6a", "muted": "#6a7380",
                   "card": "#ffffff", "label": "Watercolor · ਪਾਣੀ ਰੰਗ"},
    "retro": {"bg": "#f3e9d2", "fg": "#23395b", "accent": "#e4572e", "accent2": "#17a398", "muted": "#5c6b80",
              "card": "#fbf5e6", "label": "Retro print · ਪੁਰਾਣੀ ਛਪਾਈ"},
    "papercraft": {"bg": "#e9e4da", "fg": "#2d2a26", "accent": "#3c7a5c", "accent2": "#d98c3f", "muted": "#6d665c",
                   "card": "#f8f5ef", "label": "Paper-craft · ਕਾਗ਼ਜ਼"},
    "kawaii": {"bg": "#fff3f8", "fg": "#4a3b52", "accent": "#ff6fae", "accent2": "#5cc0e0", "muted": "#8a7a92",
               "card": "#ffffff", "label": "Kawaii · ਪਿਆਰਾ"},
    "chalkboard": {"bg": "#23382e", "fg": "#f1f1e8", "accent": "#f7d774", "accent2": "#9fd3c7", "muted": "#b9c7bd",
                   "card": "#2c4538", "label": "Chalkboard · ਤਖ਼ਤੀ"},
    "minimal": {"bg": "#fafafa", "fg": "#111111", "accent": "#111111", "accent2": "#777777", "muted": "#666666",
                "card": "#ffffff", "label": "Minimal · ਸਾਦਾ"},
}


def style(name: str) -> dict:
    return STYLES.get(name, STYLES["classic"])


# ══ Markdown (the subset the notebook writes) ══════════════════════════════════════════════════
def _inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"&lt;(/?)(sub|sup|b|i|summary|details)&gt;", r"<\1\2>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"(?<![\w_])_([^_\s](?:[^_]*?[^_\s])?)_(?![\w_])", r"<i>\1</i>", t)   # not the ____ blanks
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def md_blocks(md: str) -> list:
    """[(kind, payload)] — kinds: h1..h4, p, ul, ol, quote, table, code, raw."""
    lines = md.replace("\r\n", "\n").split("\n")
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            lang = s[3:].strip()
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i])
                i += 1
            out.append(("code", (lang, "\n".join(body))))
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            out.append((f"h{len(m.group(1))}", m.group(2)))
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\|?\s*:?-{2,}", lines[i].strip()):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append(("table", rows))
            continue
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]))
                i += 1
            out.append(("ul", items))
            continue
        if re.match(r"^\d+[.)]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+[.)]\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+[.)]\s+", "", lines[i]))
                i += 1
            out.append(("ol", items))
            continue
        if s.startswith(">"):
            q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip())
                i += 1
            out.append(("quote", " ".join(q)))
            continue
        if s.startswith("<details") or s.startswith("<sub>"):
            out.append(("raw", s))
            i += 1
            continue
        para = [s]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,4}\s|[-*]\s|\d+[.)]\s|>|\||```)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append(("p", " ".join(para)))
    return out


CSS = """body{font-family:'Mukta Mahee','Noto Sans Gurmukhi','Gurmukhi MN','Raavi',sans-serif;max-width:860px;margin:32px auto;
padding:0 20px;line-height:1.6;color:#1d1a14;background:#fffdf8}h1,h2,h3{line-height:1.25}h1{color:#b3541e}
blockquote{border-left:4px solid #b3541e;margin:12px 0;padding:6px 14px;color:#5b4d3b;background:#f7efe2}
table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border:1px solid #d8cdbb;padding:6px 8px;vertical-align:top}
th{background:#f1e6d3}code,pre{background:#f3eee6;border-radius:4px}pre{padding:10px;overflow:auto}sub{color:#7a6b58}"""


PRINT_CSS = """body{font-family:'Mukta Mahee',sans-serif;color:#1d1a14}h1{color:#b3541e;font-size:20pt}h2{font-size:15pt}
h3{font-size:13pt}blockquote{color:#5b4d3b;margin-left:12px}table{border-collapse:collapse}td,th{border:1px solid #c9bda9;padding:4px}
th{background:#f1e6d3}li{margin-bottom:2px}"""


def md_to_html(md: str, title: str = "", css: str = CSS) -> str:
    body = []
    for kind, val in md_blocks(md):
        if kind.startswith("h"):
            body.append(f"<{kind}>{_inline(val)}</{kind}>")
        elif kind == "p":
            body.append(f"<p>{_inline(val)}</p>")
        elif kind in ("ul", "ol"):
            body.append(f"<{kind}>" + "".join(f"<li>{_inline(x)}</li>" for x in val) + f"</{kind}>")
        elif kind == "quote":
            body.append(f"<blockquote>{_inline(val)}</blockquote>")
        elif kind == "table":
            head, rows = val[0], val[1:]
            body.append("<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head) + "</tr>" +
                        "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
        elif kind == "code":
            lang, code = val
            body.append(f"<pre class=\"{html.escape(lang)}\">{html.escape(code)}</pre>")
        elif kind == "raw":
            body.append(val)
    return (f"<!doctype html><html lang=\"pa\"><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>"
            f"<style>{css}</style></head><body>" + "\n".join(body) + "</body></html>")


def save_markdown(md: str, path) -> Path:
    p = Path(path)
    p.write_text(md, encoding="utf-8")
    return p


def save_html(md: str, path, title: str = "") -> Path:
    p = Path(path)
    p.write_text(md_to_html(md, title), encoding="utf-8")
    return p


# ══ Word (.docx), standard library ═══════════════════════════════════════════════════════════
_DOCX_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Mukta Mahee" w:hAnsi="Mukta Mahee" w:cs="Mukta Mahee"/>
<w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-GB" w:bidi="pa-IN"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="240"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:color w:val="B3541E"/><w:sz w:val="44"/><w:szCs w:val="44"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:color w:val="B3541E"/><w:sz w:val="36"/><w:szCs w:val="36"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="200"/><w:outlineLvl w:val="1"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:sz w:val="30"/><w:szCs w:val="30"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="2"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="567"/></w:pPr>
<w:rPr><w:i/><w:iCs/><w:color w:val="5B4D3B"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="567" w:hanging="283"/></w:pPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>
<w:top w:val="single" w:sz="4" w:color="D8CDBB"/><w:left w:val="single" w:sz="4" w:color="D8CDBB"/><w:bottom w:val="single" w:sz="4" w:color="D8CDBB"/>
<w:right w:val="single" w:sz="4" w:color="D8CDBB"/><w:insideH w:val="single" w:sz="4" w:color="D8CDBB"/><w:insideV w:val="single" w:sz="4" w:color="D8CDBB"/>
</w:tblBorders></w:tblPr></w:style></w:styles>"""


def _x(t: str) -> str:
    return html.escape(t, quote=False).replace("\u0000", "")


def _runs(text: str) -> str:
    """Word runs for **bold** and *italic* inside a paragraph."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|(?<![\w*])\*(?!\s).+?(?<!\s)\*(?![\w*]))", re.sub(r"<[^>]+>", "", text)):
        if not part:
            continue
        rpr = ""
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            part, rpr = part[2:-2], "<w:rPr><w:b/><w:bCs/></w:rPr>"
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part, rpr = part[1:-1], "<w:rPr><w:i/><w:iCs/></w:rPr>"
        out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{_x(part)}</w:t></w:r>')
    return "".join(out)


def _para(text: str, style: str = "") -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{ppr}{_runs(text)}</w:p>"


def save_docx(md: str, path, title: str = "") -> Path:
    body = [_para(title, "Title")] if title else []
    for kind, val in md_blocks(md):
        if kind == "h1" and title and val.strip() == title.strip():
            continue
        if kind.startswith("h"):
            body.append(_para(val, {"h1": "Heading1", "h2": "Heading1", "h3": "Heading2", "h4": "Heading3"}[kind]))
        elif kind == "p":
            body.append(_para(val))
        elif kind == "ul":
            body += [_para("• " + x, "ListParagraph") for x in val]
        elif kind == "ol":
            body += [_para(f"{n}. " + x, "ListParagraph") for n, x in enumerate(val, 1)]
        elif kind == "quote":
            body.append(_para(val, "Quote"))
        elif kind == "table":
            rows = "".join("<w:tr>" + "".join(
                f'<w:tc><w:tcPr><w:tcW w:w="0" w:type="auto"/></w:tcPr>{_para(("**" + c + "**") if r == 0 and c else c)}</w:tc>'
                for c in cells) + "</w:tr>" for r, cells in enumerate(val))
            body.append(f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="5000" w:type="pct"/></w:tblPr>{rows}</w:tbl>')
            body.append("<w:p/>")
        elif kind == "code":
            body += [_para(x) for x in val[1].split("\n") if x.strip()]
        elif kind == "raw":
            t = re.sub(r"<[^>]+>", " ", val).strip()
            if t:
                body.append(_para(t))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" '
           'w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '</Relationships>')
    drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
             '</Relationships>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + _x(title) + '</dc:title>'
            '<dc:creator>Amrit Virasat Studio</dc:creator></cp:coreProperties>')
    p = Path(path)
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", _DOCX_STYLES)
        z.writestr("word/_rels/document.xml.rels", drels)
        z.writestr("docProps/core.xml", core)
    return p


# ══ tables, flashcards, quiz ═════════════════════════════════════════════════════════════════
def save_csv(columns: list, rows: list, path) -> Path:
    p = Path(path)
    with p.open("w", encoding="utf-8-sig", newline="") as f:          # BOM: Excel opens Gurmukhi correctly
        w = csv.writer(f)
        if columns:
            w.writerow(columns)
        w.writerows(rows)
    return p


def save_xlsx(columns: list, rows: list, path, sheet: str = "Sheet1") -> Path:
    import xlsxwriter
    p = Path(path)
    wb = xlsxwriter.Workbook(str(p))
    ws = wb.add_worksheet(re.sub(r"[\[\]:*?/\\]", " ", sheet)[:31] or "Sheet1")
    head = wb.add_format({"bold": True, "bg_color": "#F1E6D3", "border": 1, "text_wrap": True, "valign": "top",
                          "font_name": FONT_FAMILY})
    cell = wb.add_format({"text_wrap": True, "valign": "top", "border": 1, "font_name": FONT_FAMILY})
    r0 = 0
    if columns:
        ws.write_row(0, 0, columns, head)
        r0 = 1
    for i, r in enumerate(rows):
        ws.write_row(r0 + i, 0, [str(x) for x in r], cell)
    width = max([len(columns)] + [len(r) for r in rows]) if (columns or rows) else 0
    for c in range(width):
        longest = max([len(str(columns[c])) if c < len(columns) else 0] +
                      [len(str(r[c])) for r in rows if c < len(r)] + [6])
        ws.set_column(c, c, min(60, max(10, longest * 0.9)))
    if columns:
        ws.freeze_panes(1, 0)
    wb.close()
    return p


def save_anki(cards: list, path, deck: str = "Amrit Virasat", tags: str = "virasat") -> Path:
    """Anki text import file: File → Import, it reads the deck and fields from the header lines."""
    p = Path(path)
    tag = re.sub(r"\s+", "_", tags.strip())
    lines = ["#separator:tab", "#html:true", f"#deck:{deck}", "#notetype:Basic", "#tags column:3"]
    for c in cards:
        front = html.escape(str(c.get("front", ""))).replace("\t", " ").replace("\n", "<br>")
        back = html.escape(str(c.get("back", ""))).replace("\t", " ").replace("\n", "<br>")
        if c.get("ref"):
            back += f"<br><small>{html.escape(str(c['ref']))}</small>"
        lines.append(f"{front}\t{back}\t{tag}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def quiz_markdown(d: dict, title: str = "") -> str:
    """Printable quiz: questions first, answer key at the end."""
    L = [f"# {title or 'Quiz · ਕੁਇਜ਼'}", ""]
    qs = d.get("questions") or []
    for i, q in enumerate(qs, 1):
        L.append(f"**{i}. {q.get('q', '')}**")
        L += [f"- {'ABCDEF'[j]}. {o}" for j, o in enumerate(q.get("options") or [])]
        L.append("")
    L += ["## ਜਵਾਬ · Answer key", ""]
    for i, q in enumerate(qs, 1):
        a = q.get("answer", 0)
        L.append(f"{i}. **{'ABCDEF'[a] if isinstance(a, int) and a < 6 else a}** — {q.get('why', '')} "
                 f"{('[' + q['ref'] + ']') if q.get('ref') else ''}".rstrip())
    return "\n".join(L) + "\n"


def save_json(d, path) -> Path:
    p = Path(path)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


# ══ Qt: fonts, text, styles ═════════════════════════════════════════════════════════════════
_qt = {"app": None, "family": None}


def qt_ready() -> bool:
    try:
        import PySide6  # noqa: F401  (only checks that Qt is installed)
        return True
    except ImportError:
        return False


def ensure_qt() -> str:
    """A Qt GUI application (offscreen when there is none) and the Gurmukhi font. Returns the family."""
    import os
    from PySide6.QtGui import QGuiApplication, QFontDatabase
    if QGuiApplication.instance() is None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:  # a QApplication (not only QGuiApplication), so screens made later in the same process still work
            from PySide6.QtWidgets import QApplication as _App
        except ImportError:
            _App = QGuiApplication
        _qt["app"] = _App([])
    if _qt["family"] is None:
        fam = None
        for f in ("MuktaMahee-Regular.ttf", "MuktaMahee-Bold.ttf"):
            fid = QFontDatabase.addApplicationFont(str(FONTS / f))
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            fam = fam or (fams[0] if fams else None)
        _qt["family"] = fam or FONT_FAMILY
    return _qt["family"]


def _doc(html_text: str, width: float, px: int, color: str, family: str, align: str = "left", bold: bool = False,
         line: float = 1.25):
    from PySide6.QtGui import QTextDocument, QFont
    d = QTextDocument()
    f = QFont(family)
    f.setPixelSize(int(px))
    f.setBold(bold)
    d.setDefaultFont(f)
    d.setDocumentMargin(0)
    d.setDefaultStyleSheet(f"body{{color:{color}}} li{{margin-bottom:{int(px * 0.45)}px}}")
    d.setHtml(f'<div style="color:{color};text-align:{align};line-height:{int(line * 100)}%">{html_text}</div>')
    d.setTextWidth(width)
    return d


def draw_text(p, rect, html_text: str, px: int, color: str, family: str, align: str = "left", bold: bool = False,
              valign: str = "top", min_px: int = 14, line: float = 1.25) -> float:
    """Draw rich text inside rect, shrinking the size until it fits. Returns the height used."""
    x, y, w, h = rect
    size = px
    d = _doc(html_text, w, size, color, family, align, bold, line)
    while d.size().height() > h and size > min_px:
        size = max(min_px, int(size * 0.92))
        d = _doc(html_text, w, size, color, family, align, bold, line)
    used = min(h, d.size().height())
    dy = {"top": 0, "middle": (h - used) / 2, "bottom": h - used}[valign]
    p.save()
    p.translate(x, y + dy)
    d.drawContents(p)
    p.restore()
    return used


def _c(hexcol: str, alpha: int = 255):
    from PySide6.QtGui import QColor
    c = QColor(hexcol)
    c.setAlpha(alpha)
    return c


def paint_background(p, W: int, H: int, name: str, seed: int = 1):
    """Background and the style's decoration."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QRadialGradient, QPainterPath, QPen, QBrush, QPolygonF
    st = style(name)
    rnd = random.Random(seed)
    p.fillRect(0, 0, W, H, _c(st["bg"]))
    p.setPen(Qt.NoPen)
    u = min(W, H) / 1080
    if name == "heritage":                       # phulkari-like diamond bands top and bottom
        band = 46 * u
        for yb in (0, H - band):
            p.fillRect(QRectF(0, yb, W, band), _c(st["accent2"]))
            n = int(W / band) + 2
            for i in range(n):
                cx = i * band + band / 2
                cy = yb + band / 2
                col = st["accent"] if i % 2 else "#e8b04b"
                poly = QPolygonF([QPointF(cx, cy - band * 0.38), QPointF(cx + band * 0.38, cy),
                                  QPointF(cx, cy + band * 0.38), QPointF(cx - band * 0.38, cy)])
                p.setBrush(_c(col))
                p.drawPolygon(poly)
                p.setBrush(_c(st["bg"]))
                p.drawEllipse(QPointF(cx, cy), band * 0.08, band * 0.08)
    elif name == "watercolor":
        for _ in range(7):
            cx, cy = rnd.uniform(0, W), rnd.uniform(0, H)
            r = rnd.uniform(180, 420) * u
            g = QRadialGradient(QPointF(cx, cy), r)
            col = st["accent"] if rnd.random() < 0.5 else st["accent2"]
            g.setColorAt(0, _c(col, 70))
            g.setColorAt(0.7, _c(col, 25))
            g.setColorAt(1, _c(col, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(cx, cy), r * rnd.uniform(0.8, 1.3), r)
    elif name == "retro":
        step = 22 * u
        for i in range(int(W * 0.35 / step)):
            for j in range(int(H * 0.45 / step)):
                rr = max(0.0, (1 - (i + j) / (W * 0.35 / step)) * step * 0.42)
                if rr > 0.6:
                    p.setBrush(_c(st["accent2"], 120))
                    p.drawEllipse(QPointF(W - i * step - step / 2, H - j * step - step / 2), rr, rr)
        p.fillRect(QRectF(0, 0, W, 18 * u), _c(st["accent"]))
        p.fillRect(QRectF(0, 26 * u, W, 8 * u), _c(st["accent2"]))
    elif name == "papercraft":
        for k, (col, dx) in enumerate(((st["accent2"], 0), (st["accent"], 40))):
            path = QPainterPath()
            path.moveTo(0, H)
            base = H * (0.86 + 0.05 * k)
            path.lineTo(0, base)
            for x in range(0, W + 120, 120):
                path.quadTo(x + 60, base - (38 + 20 * k) * u * (1 if (x // 120) % 2 else -0.4), x + 120, base)
            path.lineTo(W, H)
            path.closeSubpath()
            p.setBrush(_c("#000000", 28))
            p.drawPath(path.translated(0, -8 * u))
            p.setBrush(_c(col, 235))
            p.drawPath(path.translated(dx * u, 0))
    elif name == "kawaii":
        for _ in range(26):
            cx, cy = rnd.uniform(0, W), rnd.uniform(0, H)
            if W * 0.08 < cx < W * 0.92 and H * 0.12 < cy < H * 0.88:
                continue
            r = rnd.uniform(6, 18) * u
            p.setBrush(_c(st["accent"] if rnd.random() < 0.5 else st["accent2"], 140))
            p.drawEllipse(QPointF(cx, cy), r, r)
    elif name == "chalkboard":
        for _ in range(int(W * H / 900)):
            p.setBrush(_c("#ffffff", rnd.randint(4, 16)))
            p.drawEllipse(QPointF(rnd.uniform(0, W), rnd.uniform(0, H)), 1.2, 1.2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_c("#8b5a2b"), 22 * u))
        p.drawRect(QRectF(11 * u, 11 * u, W - 22 * u, H - 22 * u))
        p.setPen(Qt.NoPen)
    elif name == "whiteboard":
        p.setPen(QPen(_c("#e3e8ef"), 1))
        for x in range(0, W, int(60 * u) or 60):
            p.drawLine(x, 0, x, H)
        for y in range(0, H, int(60 * u) or 60):
            p.drawLine(0, y, W, y)
        p.setPen(Qt.NoPen)
    elif name == "classic":
        p.fillRect(QRectF(0, 0, 18 * u, H), _c(st["accent"]))


# ══ slides (5 Smart Designer Layouts: Hero · Feature Grid · Split Callout · Timeline · Editorial) ══
def slide_image(deck: dict, i: int, style_name: str = "classic", size=(1920, 1080), eyebrow: str = ""):
    """QImage of slide i (0 = title slide) with automatic multi-layout designer polish."""
    from PySide6.QtGui import QImage, QPainter, QPen
    from PySide6.QtCore import QRectF, Qt
    fam = ensure_qt()
    W, H = size
    st = style(style_name)
    s = deck["slides"][i]
    n = len(deck["slides"])
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    paint_background(p, W, H, style_name, seed=i + 7)
    u = min(W, H) / 1080
    vertical = H > W
    pad = (76 if vertical else 112) * u
    top = (86 if style_name in ("heritage", "retro") else 68) * u
    # Top progress bar
    p.fillRect(QRectF(0, H - 56 * u if style_name == "heritage" else 0, W * (i + 1) / max(1, n), 10 * u), _c(st["accent"]))
    title = html.escape(s.get("title", ""))
    bullets = [str(b).strip() for b in (s.get("bullets") or []) if str(b).strip()]

    if i == 0:
        # Layout 1: Hero Title Slide with bold left accent pillar
        y = H * (0.28 if vertical else 0.23)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(st["accent"]))
        p.drawRoundedRect(QRectF(pad - 28 * u, y - 10 * u, 12 * u, H * 0.34), 6 * u, 6 * u)
        if eyebrow:
            draw_text(p, (pad, y - 66 * u, W - 2 * pad, 56 * u), html.escape(eyebrow).upper(), int(28 * u), st["accent"], fam, bold=True)
        used = draw_text(p, (pad, y, W - 2 * pad, H * 0.36), title, int((106 if vertical else 100) * u), st["fg"], fam,
                         bold=True, line=1.05)
        sub = deck.get("title", "") if deck.get("title", "") != s.get("title", "") else ""
        sub_html = html.escape(sub) if sub else "  ·  ".join(html.escape(b) for b in bullets[:4])
        draw_text(p, (pad, y + used + 36 * u, W - 2 * pad, H * 0.28), sub_html, int(42 * u), st["muted"], fam)
    else:
        if eyebrow:
            draw_text(p, (pad, top, W - 2 * pad, 42 * u), html.escape(eyebrow), int(25 * u), st["accent"], fam, bold=True)
        th = draw_text(p, (pad, top + 46 * u, W - 2 * pad, (260 if vertical else 180) * u), title,
                       int((82 if vertical else 74) * u), st["fg"], fam, bold=True, line=1.05)
        y0 = top + 46 * u + th + 32 * u
        avail_h = max(180 * u, H - y0 - 125 * u)
        avail_w = W - 2 * pad

        has_years = sum(1 for b in bullets if re.search(r"\b(?:1[4-9]\d{2}|20\d{2})\b", b)) >= 2
        if has_years and not vertical and 2 <= len(bullets) <= 5:
            # Layout 2: Visual Horizontal Timeline Spine
            mid_y = y0 + avail_h * 0.48
            p.setPen(QPen(_c(st["accent"], 190), 6 * u))
            p.drawLine(int(pad + 40 * u), int(mid_y), int(W - pad - 40 * u), int(mid_y))
            cw = (avail_w - 24 * u * (len(bullets) - 1)) / len(bullets)
            for k, b in enumerate(bullets):
                cx = pad + k * (cw + 24 * u)
                p.setPen(Qt.NoPen)
                p.setBrush(_c(st["accent"] if k % 2 == 0 else st["accent2"]))
                p.drawEllipse(QRectF(cx + cw / 2 - 22 * u, mid_y - 22 * u, 44 * u, 44 * u))
                draw_text(p, (cx + cw / 2 - 22 * u, mid_y - 22 * u, 44 * u, 44 * u), str(k + 1),
                          int(24 * u), "#ffffff", fam, bold=True, align="center", valign="middle")
                card_y = y0 if k % 2 == 0 else (mid_y + 38 * u)
                card_h = max(120 * u, (mid_y - 38 * u - y0) if k % 2 == 0 else (y0 + avail_h - mid_y - 38 * u))
                p.setBrush(_c(st["card"], 235))
                p.drawRoundedRect(QRectF(cx, card_y, cw, card_h), 18 * u, 18 * u)
                draw_text(p, (cx + 18 * u, card_y + 14 * u, cw - 36 * u, card_h - 28 * u), html.escape(b),
                          int(32 * u), st["fg"], fam, valign="middle", min_px=int(18 * u))
        elif len(bullets) >= 3 and i % 3 == 1:
            # Layout 3: Numbered Feature Card Grid (2×2 on widescreen, stacked on vertical)
            cols = 1 if vertical else 2
            rows = math.ceil(len(bullets[:4]) / cols)
            gx, gy = 26 * u, 24 * u
            cw = (avail_w - gx * (cols - 1)) / cols
            ch = min(280 * u, (avail_h - gy * (rows - 1)) / rows)
            for k, b in enumerate(bullets[:4]):
                r, c = divmod(k, cols)
                cx = pad + c * (cw + gx)
                cy = y0 + r * (ch + gy)
                p.setPen(Qt.NoPen)
                p.setBrush(_c(st["card"], 232))
                p.drawRoundedRect(QRectF(cx, cy, cw, ch), 22 * u, 22 * u)
                p.setBrush(_c(st["accent"] if k % 2 == 0 else st["accent2"]))
                p.drawEllipse(QRectF(cx + 22 * u, cy + 22 * u, 54 * u, 54 * u))
                draw_text(p, (cx + 22 * u, cy + 22 * u, 54 * u, 54 * u), str(k + 1),
                          int(28 * u), "#ffffff", fam, bold=True, align="center", valign="middle")
                draw_text(p, (cx + 92 * u, cy + 18 * u, cw - 114 * u, ch - 36 * u), html.escape(b),
                          int((40 if vertical else 36) * u), st["fg"], fam, valign="middle", min_px=int(18 * u))
        elif len(bullets) >= 2 and i % 3 == 2 and not vertical:
            # Layout 4: Split Spotlight Callout (Left hero quote card + Right clean list)
            lw = avail_w * 0.43
            rw = avail_w - lw - 34 * u
            p.setPen(Qt.NoPen)
            p.setBrush(_c(st["accent"], 230))
            p.drawRoundedRect(QRectF(pad, y0, lw, avail_h), 24 * u, 24 * u)
            draw_text(p, (pad + 34 * u, y0 + 34 * u, lw - 68 * u, avail_h - 68 * u),
                      f"“{html.escape(bullets[0])}”", int(44 * u), "#ffffff", fam, bold=True, valign="middle", min_px=int(22 * u))
            p.setBrush(_c(st["card"], 228))
            p.drawRoundedRect(QRectF(pad + lw + 34 * u, y0, rw, avail_h), 24 * u, 24 * u)
            bl = "".join(f"<li style='margin-bottom:14px'>{html.escape(b)}</li>" for b in bullets[1:])
            draw_text(p, (pad + lw + 62 * u, y0 + 30 * u, rw - 56 * u, avail_h - 60 * u),
                      f'<ul style="margin-left:0">{bl}</ul>', int(40 * u), st["fg"], fam, valign="middle", min_px=int(18 * u))
        elif bullets:
            # Layout 5: Clean Editorial Card with Left Accent Bar
            p.setPen(Qt.NoPen)
            p.setBrush(_c(st["card"], 230))
            p.drawRoundedRect(QRectF(pad, y0, avail_w, avail_h), 24 * u, 24 * u)
            p.setBrush(_c(st["accent"]))
            p.drawRoundedRect(QRectF(pad, y0, 12 * u, avail_h), 6 * u, 6 * u)
            bl = "".join(f"<li style='margin-bottom:14px'>{html.escape(b)}</li>" for b in bullets)
            draw_text(p, (pad + 38 * u, y0 + 28 * u, avail_w - 64 * u, avail_h - 56 * u),
                      f'<ul style="margin-left:0">{bl}</ul>', int((52 if vertical else 46) * u), st["fg"], fam,
                      line=1.08, min_px=int(18 * u))

    foot_y = H - (70 if style_name != "heritage" else 100) * u
    foot_col = "#fbf8f2" if style_name == "papercraft" else st["muted"]
    draw_text(p, (pad, foot_y, W * 0.6, 40 * u), html.escape(s.get("ref", "")), int(24 * u), foot_col, fam)
    draw_text(p, (W - pad - 200 * u, foot_y, 200 * u, 40 * u), f"{i + 1} / {n}", int(24 * u), foot_col, fam, align="right")
    p.end()
    return img


def render_slides(deck: dict, out_dir, style_name: str = "classic", size=(1920, 1080), eyebrow: str = "") -> list:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pngs = []
    for i in range(len(deck["slides"])):
        f = out / f"slide_{i + 1:02d}.png"
        slide_image(deck, i, style_name, size, eyebrow).save(str(f))
        pngs.append(f)
    return pngs


def images_pdf(pngs: list, path) -> Path:
    """One page per image (slides or an infographic) — page size follows the image."""
    from PySide6.QtGui import QPdfWriter, QPainter, QImage, QPageSize
    from PySide6.QtCore import QSizeF, QMarginsF, QRectF
    from PySide6.QtGui import QPageLayout
    ensure_qt()
    p = Path(path)
    first = QImage(str(pngs[0]))
    wr = QPdfWriter(str(p))
    wr.setResolution(96)
    wr.setCreator("Amrit Virasat Studio")
    wr.setPageSize(QPageSize(QSizeF(first.width() * 25.4 / 96, first.height() * 25.4 / 96), QPageSize.Millimeter))
    wr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
    painter = QPainter(wr)
    for k, f in enumerate(pngs):
        img = QImage(str(f))
        if k:
            wr.newPage()
        r = painter.viewport()
        painter.drawImage(QRectF(0, 0, r.width(), r.height()), img)
    painter.end()
    return p


def save_pdf(md: str, path, title: str = "") -> Path:
    """Report as an A4 PDF with real (selectable) text and correct Gurmukhi."""
    from PySide6.QtGui import QTextDocument, QPdfWriter, QPageSize, QFont, QPageLayout
    from PySide6.QtCore import QMarginsF
    fam = ensure_qt()
    p = Path(path)
    wr = QPdfWriter(str(p))
    wr.setPageSize(QPageSize(QPageSize.A4))
    wr.setPageMargins(QMarginsF(18, 18, 18, 18), QPageLayout.Millimeter)
    wr.setResolution(150)
    wr.setTitle(title)
    wr.setCreator("Amrit Virasat Studio")
    d = QTextDocument()
    f = QFont(fam)
    f.setPointSizeF(11)
    d.setDefaultFont(f)
    d.setHtml(md_to_html(md, title, PRINT_CSS))
    d.print_(wr)
    return p


def save_pptx(deck: dict, path, style_name: str = "classic", pictures: list | None = None, title: str = "") -> Path:
    """PowerPoint. Editable text boxes in the style's colours (default), or the rendered slide pictures
    (`pictures`, exact look). Speaker notes carry each slide's notes."""
    from pptx import Presentation
    from pptx.util import Emu, Pt
    from pptx.dml.color import RGBColor
    st = style(style_name)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)          # 16:9
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]
    rgb = lambda h: RGBColor.from_string(h.lstrip("#").upper())       # noqa: E731
    for i, s in enumerate(deck["slides"]):
        sl = prs.slides.add_slide(blank)
        if pictures:
            sl.shapes.add_picture(str(pictures[i]), 0, 0, W, H)
        else:
            bg = sl.background.fill
            bg.solid()
            bg.fore_color.rgb = rgb(st["bg"])
            bar = sl.shapes.add_shape(1, 0, 0, int(W * (i + 1) / len(deck["slides"])), Emu(90000))
            bar.fill.solid()
            bar.fill.fore_color.rgb = rgb(st["accent"])
            bar.line.fill.background()
            if i == 0:
                tb = sl.shapes.add_textbox(Emu(900000), Emu(2000000), W - Emu(1800000), Emu(1600000))
                tf = tb.text_frame
                tf.word_wrap = True
                r = tf.paragraphs[0].add_run()
                r.text = s.get("title", "")
                r.font.size, r.font.bold, r.font.name = Pt(48), True, FONT_FAMILY
                r.font.color.rgb = rgb(st["fg"])
                sub = deck.get("title", "") if deck.get("title", "") != s.get("title", "") else " · ".join(s.get("bullets") or [])
                if sub:
                    para = tf.add_paragraph()
                    rr = para.add_run()
                    rr.text = sub
                    rr.font.size, rr.font.name = Pt(24), FONT_FAMILY
                    rr.font.color.rgb = rgb(st["muted"])
            else:
                tb = sl.shapes.add_textbox(Emu(800000), Emu(500000), W - Emu(1600000), Emu(1100000))
                tf = tb.text_frame
                tf.word_wrap = True
                r = tf.paragraphs[0].add_run()
                r.text = s.get("title", "")
                r.font.size, r.font.bold, r.font.name = Pt(36), True, FONT_FAMILY
                r.font.color.rgb = rgb(st["fg"])
                bb = sl.shapes.add_textbox(Emu(800000), Emu(1750000), W - Emu(1600000), H - Emu(2600000))
                bf = bb.text_frame
                bf.word_wrap = True
                for k, b in enumerate(s.get("bullets") or []):
                    para = bf.paragraphs[0] if k == 0 else bf.add_paragraph()
                    rr = para.add_run()
                    rr.text = "• " + b
                    rr.font.size, rr.font.name = Pt(24 if len(b) < 90 else 20), FONT_FAMILY
                    rr.font.color.rgb = rgb(st["fg"])
                    para.space_after = Pt(10)
            if s.get("ref"):
                fb = sl.shapes.add_textbox(Emu(800000), H - Emu(600000), Emu(6000000), Emu(400000))
                fr = fb.text_frame.paragraphs[0].add_run()
                fr.text = s["ref"]
                fr.font.size, fr.font.name = Pt(12), FONT_FAMILY
                fr.font.color.rgb = rgb(st["muted"])
        notes = s.get("notes") or s.get("narration") or ""
        if notes:
            sl.notes_slide.notes_text_frame.text = notes
    prs.core_properties.title = title or deck.get("title", "")
    prs.core_properties.author = "Amrit Virasat Studio"
    p = Path(path)
    prs.save(str(p))
    return p


# ══ infographic (Visual Header Banner + KPI Cards + Connected Timeline Flow) ═══════════════
def infographic_image(d: dict, style_name: str = "classic", size=(1080, 1920)):
    from PySide6.QtGui import QImage, QPainter, QPen
    from PySide6.QtCore import QRectF, Qt
    fam = ensure_qt()
    W, H = size
    st = style(style_name)
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    paint_background(p, W, H, style_name, seed=3)
    u = W / 1080
    pad = 64 * u
    # Top accent header banner
    banner_h = 280 * u
    p.setPen(Qt.NoPen)
    p.setBrush(_c(st["accent"], 235))
    p.drawRoundedRect(QRectF(pad, 56 * u, W - 2 * pad, banner_h), 28 * u, 28 * u)
    y = 84 * u
    y += draw_text(p, (pad + 32 * u, y, W - 2 * pad - 64 * u, 160 * u), html.escape(d.get("title", "")),
                   int(66 * u), "#ffffff", fam, bold=True, align="center", line=1.10)
    y += 10 * u
    draw_text(p, (pad + 32 * u, y, W - 2 * pad - 64 * u, 84 * u), html.escape(d.get("subtitle", "")),
              int(30 * u), "#f5f5fa", fam, align="center")
    y = 56 * u + banner_h + 34 * u

    stats = d.get("stats") or []
    if stats:
        gap = 22 * u
        bw = (W - 2 * pad - gap * (len(stats) - 1)) / len(stats)
        bh = 200 * u
        for k, s in enumerate(stats):
            x = pad + k * (bw + gap)
            p.setPen(Qt.NoPen)
            p.setBrush(_c("#000000", 42))
            p.drawRoundedRect(QRectF(x + 4 * u, y + 6 * u, bw, bh), 24 * u, 24 * u)
            p.setBrush(_c(st["card"], 242))
            p.drawRoundedRect(QRectF(x, y, bw, bh), 24 * u, 24 * u)
            p.setBrush(_c(st["accent"] if k % 2 == 0 else st["accent2"]))
            p.drawRoundedRect(QRectF(x, y, bw, 12 * u), 6 * u, 6 * u)
            draw_text(p, (x + 14 * u, y + 26 * u, bw - 28 * u, 100 * u), html.escape(str(s.get("value", ""))),
                      int(64 * u), st["accent"] if k % 2 == 0 else st["accent2"], fam, bold=True, align="center", valign="middle")
            draw_text(p, (x + 14 * u, y + 126 * u, bw - 28 * u, 60 * u), html.escape(str(s.get("label", ""))),
                      int(26 * u), st["muted"], fam, align="center")
        y += bh + 40 * u

    pts = d.get("points") or []
    foot_h = 100 * u
    if pts:
        avail = H - y - foot_h - 20 * u
        ch = min(250 * u, (avail - 20 * u * (len(pts) - 1)) / len(pts))
        spine_x = pad + 44 * u
        # Vertical flow connector spine behind badges
        if len(pts) > 1:
            p.setPen(QPen(_c(st["accent"], 145), 6 * u))
            p.drawLine(int(spine_x), int(y + ch / 2), int(spine_x), int(y + (len(pts) - 1) * (ch + 20 * u) + ch / 2))
        for k, pt in enumerate(pts):
            p.setPen(Qt.NoPen)
            p.setBrush(_c(st["card"], 238))
            p.drawRoundedRect(QRectF(pad + 96 * u, y, W - 2 * pad - 96 * u, ch), 20 * u, 20 * u)
            p.setBrush(_c(st["accent"] if k % 2 == 0 else st["accent2"]))
            p.drawEllipse(QRectF(spine_x - 32 * u, y + ch / 2 - 32 * u, 64 * u, 64 * u))
            draw_text(p, (spine_x - 32 * u, y + ch / 2 - 32 * u, 64 * u, 64 * u), str(k + 1), int(32 * u), "#ffffff", fam,
                      bold=True, align="center", valign="middle")
            body = (f"<b>{html.escape(str(pt.get('heading', '')))}</b><br>" if pt.get("heading") else "") + \
                html.escape(str(pt.get("text", ""))) + \
                (f' <span style="color:{st["muted"]};font-size:small">[{html.escape(str(pt["ref"]))}]</span>' if pt.get("ref") else "")
            draw_text(p, (pad + 122 * u, y + 14 * u, W - 2 * pad - 144 * u, ch - 28 * u), body, int(31 * u), st["fg"], fam,
                      valign="middle", min_px=int(16 * u))
            y += ch + 20 * u
    draw_text(p, (pad, H - foot_h, W - 2 * pad, 76 * u), html.escape(d.get("footer", "")), int(25 * u), st["muted"], fam,
              align="center", valign="middle")
    p.end()
    return img


def save_infographic(d: dict, path, style_name: str = "classic", size=(1080, 1920)) -> Path:
    p = Path(path)
    infographic_image(d, style_name, size).save(str(p))
    return p


# ══ mind map (layout shared with the interactive viewer) ═════════════════════════════════════
GAP1, GAP2, MARGIN = 70, 56, 30


def _default_measure(t, lv):
    return min(320, 40 + 13 * len(t)), 44 if lv else 64


def mind_map_layout(d: dict, W: float | None = None, H: float | None = None, measure=None) -> list:
    """Nodes [{id, text, level, x, y, w, h, parent, branch}] — the center in the middle, branches split right and
    left, leaves beside their branch. `measure(text, level) -> (w, h)` sizes the boxes. W/H default to the
    tight size from mind_map_size()."""
    measure = measure or _default_measure
    if W is None or H is None:
        W, H = mind_map_size(d, measure)
    nodes = []
    cw, chh = measure(d.get("center", ""), 0)
    nodes.append({"id": "c", "text": d.get("center", ""), "level": 0, "x": W / 2 - cw / 2, "y": H / 2 - chh / 2,
                  "w": cw, "h": chh, "parent": None, "branch": -1})
    br = d.get("branches") or []
    sides = {"R": [b for k, b in enumerate(br) if k % 2 == 0], "L": [b for k, b in enumerate(br) if k % 2 == 1]}
    for side, items in sides.items():
        if not items:
            continue
        sizes = [max(1, len(b.get("leaves") or [])) for b in items]
        total = sum(sizes)
        y = float(MARGIN)
        span = H - 2 * MARGIN
        for b, n in zip(items, sizes):
            k = br.index(b)
            band = span * n / total
            bw, bh = measure(b.get("name", ""), 1)
            bx = W / 2 + cw / 2 + GAP1 if side == "R" else W / 2 - cw / 2 - GAP1 - bw
            by = y + band / 2 - bh / 2
            bid = f"b{k}"
            nodes.append({"id": bid, "text": b.get("name", ""), "level": 1, "x": bx, "y": by, "w": bw, "h": bh,
                          "parent": "c", "branch": k})
            leaves = b.get("leaves") or []
            for j, leaf in enumerate(leaves):
                lw, lh = measure(leaf, 2)
                ly = y + band * (j + 0.5) / max(1, len(leaves)) - lh / 2
                lx = (bx + bw + GAP2) if side == "R" else (bx - GAP2 - lw)
                nodes.append({"id": f"{bid}l{j}", "text": leaf, "level": 2, "x": lx, "y": ly, "w": lw, "h": lh,
                              "parent": bid, "branch": k})
            y += band
    return nodes


def paint_mind_map(p, nodes: list, style_name: str = "classic", family: str = FONT_FAMILY, selected: str | None = None,
                   scale: float = 1.0):
    from PySide6.QtCore import QRectF, QPointF, Qt
    from PySide6.QtGui import QPen, QPainterPath, QFont
    st = style(style_name)
    palette = [st["accent"], st["accent2"], "#8e6c8a", "#4f8a5b", "#b8860b", "#3f6c99"]
    byid = {n["id"]: n for n in nodes}
    for n in nodes:
        if n["parent"]:
            a, b = byid[n["parent"]], n
            ax = a["x"] + a["w"] if b["x"] > a["x"] else a["x"]
            bx = b["x"] if b["x"] > a["x"] else b["x"] + b["w"]
            ay, by = a["y"] + a["h"] / 2, b["y"] + b["h"] / 2
            path = QPainterPath(QPointF(ax, ay))
            mx = (ax + bx) / 2
            path.cubicTo(QPointF(mx, ay), QPointF(mx, by), QPointF(bx, by))
            p.setPen(QPen(_c(palette[n["branch"] % len(palette)], 200), (4 if n["level"] == 1 else 2.5) * scale))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
    for n in nodes:
        r = QRectF(n["x"], n["y"], n["w"], n["h"])
        col = st["fg"] if n["level"] == 0 else palette[n["branch"] % len(palette)]
        if n["level"] == 0:
            p.setPen(Qt.NoPen)
            p.setBrush(_c(st["accent"]))
            txt = "#ffffff"
        elif n["level"] == 1:
            p.setPen(Qt.NoPen)
            p.setBrush(_c(col))
            txt = "#ffffff"
        else:
            p.setPen(QPen(_c(col), 2 * scale))
            p.setBrush(_c(st["card"]))
            txt = st["fg"]
        if n["id"] == selected:
            p.setPen(QPen(_c(st["fg"]), 4 * scale))
        p.drawRoundedRect(r, n["h"] / 2, n["h"] / 2)
        f = QFont(family)
        f.setPixelSize(int((26 if n["level"] == 0 else 20 if n["level"] == 1 else 18) * scale))
        f.setBold(n["level"] < 2)
        p.setFont(f)
        p.setPen(_c(txt))
        p.drawText(r.adjusted(10 * scale, 0, -10 * scale, 0), Qt.AlignCenter | Qt.TextWordWrap, n["text"])


def _qt_measure(family: str, scale: float = 1.0):
    from PySide6.QtGui import QFont, QFontMetricsF

    def m(text, level):
        f = QFont(family)
        f.setPixelSize(int((26 if level == 0 else 20 if level == 1 else 18) * scale))
        f.setBold(level < 2)
        fm = QFontMetricsF(f)
        w = min(340 * scale, fm.horizontalAdvance(text) + 40 * scale)
        lines = max(1, math.ceil((fm.horizontalAdvance(text) + 40 * scale) / (340 * scale)))
        return w, fm.height() * lines + (26 if level == 0 else 18) * scale
    return m


def mind_map_size(d: dict, measure=None) -> tuple:
    """Tight canvas: as wide as the widest branch + leaf on each side, as tall as the leaves need."""
    measure = measure or _default_measure
    br = d.get("branches") or []
    cw, chh = measure(d.get("center", ""), 0)
    side_w = {}
    rows = {"R": 0, "L": 0}
    leaf_h = 44
    for k, b in enumerate(br):
        side = "R" if k % 2 == 0 else "L"
        bw = measure(b.get("name", ""), 1)[0]
        lws = [measure(x, 2) for x in b.get("leaves") or []]
        lw = max([w for w, _ in lws] + [0])
        leaf_h = max([h for _, h in lws] + [leaf_h])
        side_w[side] = max(side_w.get(side, 0), GAP1 + bw + (GAP2 + lw if lw else 0))
        rows[side] += max(1, len(lws))
    half = max(side_w.values() or [200]) + cw / 2 + MARGIN
    H = max(chh + 2 * MARGIN, max(rows.values() or [1]) * (leaf_h + 16) + 2 * MARGIN, 360)
    return int(2 * half), int(H)


def save_mind_map(d: dict, path, style_name: str = "classic") -> Path:
    """PNG or SVG (by the file extension)."""
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtCore import QSize, QRectF
    fam = ensure_qt()
    m = _qt_measure(fam)
    W, H = mind_map_size(d, m)
    nodes = mind_map_layout(d, W, H, m)
    p = Path(path)
    if p.suffix.lower() == ".svg":
        from PySide6.QtSvg import QSvgGenerator
        gen = QSvgGenerator()
        gen.setFileName(str(p))
        gen.setSize(QSize(W, H))
        gen.setViewBox(QRectF(0, 0, W, H))
        gen.setTitle(d.get("center", "mind map"))
        painter = QPainter(gen)
    else:
        img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    paint_background(painter, W, H, style_name if style_name in ("classic", "dark", "whiteboard", "minimal",
                                                                  "chalkboard", "kawaii") else "minimal")
    paint_mind_map(painter, nodes, style_name, fam)
    painter.end()
    if p.suffix.lower() != ".svg":
        img.save(str(p))
    return p


def mind_map_opml(d: dict, path) -> Path:
    """OPML outline (opens in mind-map apps such as XMind, MindNode, Freeplane)."""
    e = lambda t: html.escape(str(t), quote=True)      # noqa: E731
    body = "".join(f'<outline text="{e(b.get("name", ""))}">' + "".join(f'<outline text="{e(x)}"/>' for x in b.get("leaves") or [])
                   + "</outline>" for b in d.get("branches") or [])
    p = Path(path)
    p.write_text(f'<?xml version="1.0" encoding="UTF-8"?><opml version="2.0"><head><title>{e(d.get("center", ""))}</title>'
                 f'</head><body><outline text="{e(d.get("center", ""))}">{body}</outline></body></opml>', encoding="utf-8")
    return p


# ══ one call per output kind (used by the Notebook screen) ════════════════════════════════════
FORMATS = {
    "text": [("md", "Markdown"), ("docx", "Word"), ("pdf", "PDF"), ("html", "Web page")],
    "data_table": [("xlsx", "Excel"), ("csv", "CSV"), ("md", "Markdown"), ("docx", "Word")],
    "flashcards": [("anki", "Anki (.txt)"), ("csv", "CSV"), ("docx", "Word"), ("pdf", "PDF")],
    "quiz": [("docx", "Word (with answer key)"), ("pdf", "PDF"), ("csv", "CSV"), ("md", "Markdown")],
    "mind_map": [("png", "Picture (PNG)"), ("svg", "SVG"), ("opml", "OPML outline"), ("md", "Markdown")],
    "slide_deck": [("pptx", "PowerPoint (editable)"), ("pptx_pictures", "PowerPoint (exact look)"), ("pdf", "PDF"),
                   ("png", "Pictures (PNG)")],
    "infographic": [("png", "Picture (PNG)"), ("pdf", "PDF")],
}


def formats_for(kind: str) -> list:
    return FORMATS.get(kind, FORMATS["text"])


def export(kind: str, data: dict, md: str, fmt: str, out_base, title: str = "", style_name: str = "classic") -> list:
    """Write one output in one format next to out_base (path without extension). Returns the files."""
    base = Path(out_base)
    base.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in data.items() if not str(k).startswith("_")}
    if fmt == "md":
        return [save_markdown(md if kind != "quiz" else quiz_markdown(clean, title), base.with_suffix(".md"))]
    if fmt == "html":
        return [save_html(md, base.with_suffix(".html"), title)]
    if fmt == "json":
        return [save_json(clean, base.with_suffix(".json"))]
    if kind == "data_table" and fmt in ("csv", "xlsx"):
        fn = save_csv if fmt == "csv" else save_xlsx
        return [fn(clean.get("columns") or [], clean.get("rows") or [], base.with_suffix("." + fmt))]
    if kind == "flashcards":
        cards = clean.get("cards") or []
        if fmt == "anki":
            return [save_anki(cards, base.with_name(base.name + "_anki").with_suffix(".txt"), deck=title or "Amrit Virasat")]
        if fmt == "csv":
            return [save_csv(["front", "back", "ref"], [[c.get("front", ""), c.get("back", ""), c.get("ref", "")] for c in cards],
                             base.with_suffix(".csv"))]
    if kind == "quiz":
        qmd = quiz_markdown(clean, title)
        if fmt == "csv":
            rows = [[q.get("q", "")] + (list(q.get("options") or []) + ["", "", "", ""])[:4] +
                    ["ABCD"[q.get("answer", 0)] if q.get("answer", 0) < 4 else "", q.get("why", ""), q.get("ref", "")]
                    for q in clean.get("questions") or []]
            return [save_csv(["question", "A", "B", "C", "D", "answer", "why", "ref"], rows, base.with_suffix(".csv"))]
        md = qmd
    if kind == "mind_map":
        if fmt in ("png", "svg"):
            return [save_mind_map(clean, base.with_suffix("." + fmt), style_name)]
        if fmt == "opml":
            return [mind_map_opml(clean, base.with_suffix(".opml"))]
    if kind == "slide_deck":
        if fmt == "pptx":
            return [save_pptx(clean, base.with_suffix(".pptx"), style_name, title=title)]
        pngs = render_slides(clean, base.parent / (base.name + "_slides"), style_name, eyebrow=title)
        if fmt == "pptx_pictures":
            return [save_pptx(clean, base.with_name(base.name + "_pictures").with_suffix(".pptx"), style_name, pngs, title)]
        if fmt == "pdf":
            return [images_pdf(pngs, base.with_suffix(".pdf"))]
        return pngs
    if kind == "infographic":
        png = save_infographic(clean, base.with_suffix(".png"), style_name)
        return [png] if fmt == "png" else [images_pdf([png], base.with_suffix(".pdf"))]
    if fmt == "docx":
        return [save_docx(md, base.with_suffix(".docx"), title)]
    if fmt == "pdf":
        return [save_pdf(md, base.with_suffix(".pdf"), title)]
    raise ValueError(f"format {fmt} is not available for {kind}")
