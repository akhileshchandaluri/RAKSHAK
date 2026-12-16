"""Build the EL report: markdown parts -> pandoc docx on the RVCE template -> cover, styles, contents.

    python3 build.py [--pages pages.json]

Numbers come from paper/results.tex, references from paper/main.bbl (IEEEtran formatting).
"""
import json, re, subprocess, sys, zipfile, shutil, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path("/home/user/RAKSHAK")
OUT = HERE / "out"; OUT.mkdir(exist_ok=True)
TPL = HERE / "tpl_filled.docx"
PAGES = json.loads((HERE / "pages.json").read_text()) if (HERE / "pages.json").exists() else {}

# ---------------------------------------------------------------- macros
macros = {}
for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$", (REPO / "paper/results.tex").read_text(), re.M):
    v = m.group(2).replace("{,}", ",")
    v = re.sub(r"\\times10\^\{(-?\d+)\}", lambda k: " × 10^" + k.group(1) + "^", v)
    if re.fullmatch(r"\d{4,}", v):
        v = f"{int(v):,}"
    v = v.replace("-", "\u2212") if re.fullmatch(r"-?[\d.,]+", v) else v
    macros[m.group(1)] = v

GREEK = {"Delta", "Omega", "Theta", "Lambda", "Sigma", "Phi", "Psi", "Gamma", "Pi", "Xi", "Upsilon"}
def fill(s):
    def rep(k):
        name = k.group(1)
        if name in GREEK:
            return k.group(0)
        if name not in macros:
            if os.environ.get("DRAFT"):
                return "??"
            raise SystemExit(f"undefined macro {name}")
        return macros[name]
    return re.sub(r"\\([A-Z][A-Za-z]+)(?:\{\})?", rep, s)

# ---------------------------------------------------------------- references from the paper's bbl
bbl = (REPO / "paper/main.bbl").read_text()
entries, prev_author = {}, None
for m in re.finditer(r"\\bibitem\{([^}]+)\}\s*(.*?)(?=\n\\bibitem|\n\\end\{thebibliography\})", bbl, re.S):
    key, t = m.group(1), m.group(2)
    t = re.sub(r"\\BIBentry\w+", "", t)
    t = re.sub(r"\\hskip[^\\]*\\relax", " ", t)
    t = re.sub(r"\\url\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\\emph\{([^}]*)\}", r"*\1*", t)
    t = t.replace("\\newblock", "").replace("``", "\u201c").replace("''", "\u201d").replace("---", "\u2014").replace("--", "\u2013")
    t = t.replace("\\'i", "í").replace("\\'\\i", "í").replace("\\v{z}", "ž").replace("\\'c", "ć").replace("\\'a", "á").replace("\\'e", "é").replace("\\\"o", "ö").replace("\\~n", "ñ").replace("\\&", "&").replace("~", " ").replace("\\_", "_").replace("\\%", "%")
    t = re.sub(r"\\[a-zA-Z]+\s*", "", t)
    t = t.replace("{", "").replace("}", "")
    t = re.sub(r"\s+", " ", t).strip()
    if t.startswith("\u2014\u2014") or t.startswith("------"):
        t = prev_author + t.lstrip("\u2014-")
    else:
        prev_author = t.split(", \u201c")[0] if ", \u201c" in t else None
    entries[key] = t

order = []
def cite(k):
    keys = [x.strip().lstrip("@") for x in k.group(1).split(";")]
    nums = []
    for key in keys:
        if key not in entries:
            raise SystemExit(f"citation {key} not in bbl")
        if key not in order:
            order.append(key)
        nums.append(order.index(key) + 1)
    return "[" + ", ".join(str(n) for n in nums) + "]"

# ---------------------------------------------------------------- assemble markdown
md = "\n\n".join((HERE / f"part{i}.md").read_text() for i in (1, 2, 3))
md = fill(md)
md = re.sub(r"\[(@[^\]]+)\]", cite, md)

# display equations: typeset with LaTeX (Bookman to match the body) and placed as images, because
# LibreOffice draws pandoc's OMML badly (lost braces, bars and operator superscripts)
EQ = OUT / "eq"; EQ.mkdir(exist_ok=True)
EQ_TEX = r"""\documentclass[11pt,border=0pt]{standalone}
\usepackage{amsmath,amssymb}\usepackage{bookman}\usepackage[italic]{mathastext}
\begin{document}\makebox[7.2in][c]{$\displaystyle %s$}\llap{(%s)}\end{document}
"""
def equation(k):
    tex = k.group(1).strip()
    num = re.search(r"\\qquad\s*\((\d+)\)$", tex)
    body = tex[:num.start()].rstrip()
    src = EQ_TEX % (body, num.group(1))
    name = f"eq{num.group(1)}"
    if not (EQ / f"{name}.png").exists() or (EQ / f"{name}.tex").read_text() != src:
        (EQ / f"{name}.tex").write_text(src)
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"], cwd=EQ, check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-png", "-r", "400", "-singlefile", f"{name}.pdf", name], cwd=EQ, check=True)
    return (f'\n\n::: {{custom-style="Equation"}}\n![Equation ({num.group(1)})](out/eq/{name}.png){{width=7.2in}}\\ \n:::\n\n')
md = re.sub(r"\n?\$\$(.+?)\$\$\n?", equation, md, flags=re.S)

figs, tabs = {}, {}
for m in re.finditer(r"FIG:([a-z]+)\|", md):
    figs[m.group(1)] = len(figs) + 1
for m in re.finditer(r"TAB:([a-z]+)\|", md):
    tabs[m.group(1)] = len(tabs) + 1
def short(c, n=82):
    c = re.sub(r"\s+", " ", c).split(". ")[0].split(": ")[0].rstrip(".")
    return c if len(c) <= n else c[:n].rsplit(" ", 1)[0] + "\u2026"
fig_caps = [(figs[k], short(c)) for k, c in re.findall(r"FIG:([a-z]+)\|\s*([^\]]+)\]", md)]
tab_caps = [(tabs[k], short(re.sub(r"\s*\[[^\]]*\]", "", c.strip()))) for k, c in re.findall(r"TAB:([a-z]+)\|\s*(.+)", md)]
md = re.sub(r"FIG:([a-z]+)\|\s*", lambda k: f"Fig. {figs[k.group(1)]}: ", md)
md = re.sub(r"TAB:([a-z]+)\|\s*", lambda k: f"Table {tabs[k.group(1)]}: ", md)
md = re.sub(r"\[\[fig:([a-z]+)\]\]", lambda k: f"Fig. {figs[k.group(1)]}", md)
md = re.sub(r"\[\[tab:([a-z]+)\]\]", lambda k: f"Table {tabs[k.group(1)]}", md)
assert "[[" not in md and "FIG:" not in md and "TAB:" not in md

# references chapter
def xesc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def ref_xml(i, t):
    parts = re.split(r"(\*[^*]+\*)", t)
    runs = "".join(f'<w:r><w:rPr><w:i/></w:rPr><w:t xml:space="preserve">{xesc(p[1:-1])}</w:t></w:r>' if p.startswith("*") else
                   f'<w:r><w:t xml:space="preserve">{xesc(p)}</w:t></w:r>' for p in parts if p)
    return f'<w:p><w:pPr><w:pStyle w:val="RefEntry"/></w:pPr><w:r><w:t xml:space="preserve">[{i}]</w:t></w:r><w:r><w:tab/></w:r>{runs}</w:p>'
refs = "\n\n# 12. References\n\n```{=openxml}\n" + "\n".join(ref_xml(i + 1, entries[k]) for i, k in enumerate(order)) + "\n```\n"
md += refs

# contents, list of figures and tables (raw openxml with dot leaders; page numbers from a previous pass)
heads = re.findall(r"^(#{1,2}) (.+?)(?: \{\.unnumbered\})?$", md, re.M)
def toc_line(text, level, page, style="TOCLine"):
    ind = 0 if level == 1 else 400
    bold = "<w:b/>" if level == 1 else ""
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (f'<w:p><w:pPr><w:pStyle w:val="{style}"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="10400"/></w:tabs>'
            f'<w:ind w:left="{ind}"/></w:pPr><w:r><w:rPr>{bold}</w:rPr><w:t xml:space="preserve">{esc}</w:t></w:r>'
            f'<w:r><w:rPr>{bold}</w:rPr><w:tab/><w:t>{page}</w:t></w:r></w:p>')
toc = ["```{=openxml}"]
for h, text in heads:
    if text.startswith("Abstract"):
        continue
    toc.append(toc_line(text, len(h), PAGES.get("h:" + text, "")))
toc.append("```")
lof = ["```{=openxml}"] + [toc_line(f"Fig. {n}: {c}", 2, PAGES.get(f"f:{n}", "")) for n, c in fig_caps] + ["```"]
lot = ["```{=openxml}"] + [toc_line(f"Table {n}: {c}", 2, PAGES.get(f"t:{n}", "")) for n, c in tab_caps] + ["```"]
PB = '```{=openxml}\n<w:p><w:r><w:br w:type="page"/></w:r></w:p>\n```'
front = (md.split("# 1. Introduction")[0].rstrip() + "\n\n" + PB +
         "\n\n# Contents {.unnumbered}\n\n" + "\n".join(toc) + "\n\n" + PB +
         "\n\n# List of Figures {.unnumbered}\n\n" + "\n".join(lof) +
         "\n\n# List of Tables {.unnumbered}\n\n" + "\n".join(lot) + "\n\n" + PB + "\n\n")
body = "# 1. Introduction" + md.split("# 1. Introduction", 1)[1]
# a page break before every chapter (level-1 heading) except the first
body = body.replace("\n# 12. References", "\n" + PB + "\n\n# 12. References")
md = front + body
(OUT / "report.md").write_text(md)
(OUT / "captions.json").write_text(json.dumps({"figs": fig_caps, "tabs": tab_caps, "heads": [t for _, t in heads]}))

# ---------------------------------------------------------------- pandoc
subprocess.run(["pandoc", str(OUT / "report.md"), "-o", str(OUT / "body.docx"), "--reference-doc", str(TPL),
                "--resource-path", str(HERE), "-f", "markdown+pipe_tables+tex_math_dollars+raw_attribute"], check=True)

# ---------------------------------------------------------------- post-process
work = OUT / "work"
if work.exists(): shutil.rmtree(work)
with zipfile.ZipFile(OUT / "body.docx") as z: z.extractall(work)
doc = (work / "word/document.xml").read_text()

# cover page from the filled template (body content up to its sectPr), plus its logo relationship
TZ = zipfile.ZipFile(TPL)
tdoc = TZ.read("word/document.xml").decode()
cover = re.search(r"<w:body>(.*)<w:sectPr", tdoc, re.S).group(1)
cover = cover[:cover.rfind("</w:tbl>") + 8]          # the template's trailing blank pages are dropped
rep_on = cover.index(">REPORT ON")
p_start = cover.rfind("<w:p ", 0, rep_on); prev_end = cover.rfind("</w:p>", 0, p_start); prev_start = cover.rfind("<w:p ", 0, prev_end)
if "<w:t" not in cover[prev_start:prev_end]:             # one empty spacer less above "REPORT ON"
    cover = cover[:prev_start] + cover[prev_end + 6:]
trels = TZ.read("word/_rels/document.xml.rels").decode()
logo_rid = re.search(r'Id="(rId\d+)"[^>]*Target="media/image1.png"', trels) or re.search(r'Target="media/image1.png"[^>]*Id="(rId\d+)"', trels)
logo_rid = logo_rid.group(1)
rels = (work / "word/_rels/document.xml.rels").read_text()
rels = rels.replace("</Relationships>", '<Relationship Id="rIdCoverLogo" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/cover_logo.png"/></Relationships>')
(work / "word/_rels/document.xml.rels").write_text(rels)
(work / "word/media/cover_logo.png").write_bytes(TZ.read("word/media/image1.png"))
cover = cover.replace(f'r:embed="{logo_rid}"', 'r:embed="rIdCoverLogo"')
# the cover is its own section (no header/footer via titlePg of the main section); page numbers start at 0
troot = re.search(r"<w:document [^>]*>", tdoc).group(0)
for ns in ("a", "pic"):
    if f"xmlns:{ns}=" not in troot:
        uri = re.search(rf'xmlns:{ns}="([^"]+)"', doc).group(1)
        troot = troot[:-1] + f' xmlns:{ns}="{uri}">'
doc = re.sub(r"<w:document [^>]*>", troot, doc, count=1)
last = cover.rfind("</w:p>")
tail = cover[last:]
ev = cover.index("Project Evaluators")
cover = cover[:ev] + cover[ev:].replace('<w:spacing w:line="360" w:lineRule="auto"/>', '<w:spacing w:after="0" w:line="300" w:lineRule="auto"/>')
cover = re.sub(r"<w:trPr>", "<w:trPr><w:cantSplit/>", cover)
doc = doc.replace("<w:body>", "<w:body>" + cover, 1)
# the first body paragraph (the Abstract heading) starts a new page
k = doc.index("<w:p>", doc.index(cover[-200:]) + 200)
k2 = doc.index("<w:pPr>", k) + len("<w:pPr>")
doc = doc[:k2] + "<w:pageBreakBefore />" + doc[k2:]
doc = re.sub(r"(<w:sectPr[^>]*>)", r'\1', doc)
doc = re.sub(r"(<w:cols\b[^>]*/>)(?=(?:(?!</w:sectPr>).)*<w:titlePg ?/>)", r'<w:pgNumType w:start="0" />\1', doc, flags=re.S)
# images centred
doc = doc.replace('<w:pStyle w:val="CaptionedFigure" />', '<w:pStyle w:val="CaptionedFigure" /><w:jc w:val="center" />')
(work / "word/document.xml").write_text(doc)

# styles: body in Bookman Old Style 12 pt, 1.5 lines, justified; headings bold; captions; table grid
st = (work / "word/styles.xml").read_text()
FONT = '<w:rFonts w:ascii="Bookman Old Style" w:hAnsi="Bookman Old Style" w:cs="Bookman Old Style" w:eastAsia="Bookman Old Style"/>'
def style(sid, name, ppr, rpr, based="Normal", kind="paragraph"):
    return (f'<w:style w:type="{kind}" w:customStyle="1" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="{based}"/>'
            f'<w:qFormat/><w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')
new = {
    "BodyText": style("BodyText", "Body Text", '<w:spacing w:before="0" w:after="120" w:line="336" w:lineRule="auto"/><w:jc w:val="both"/>', FONT + '<w:sz w:val="23"/><w:szCs w:val="23"/>'),
    "FirstParagraph": style("FirstParagraph", "First Paragraph", "", "", based="BodyText"),
    "Compact": style("Compact", "Compact", '<w:spacing w:before="20" w:after="20" w:line="264" w:lineRule="auto"/><w:jc w:val="left"/>', FONT + '<w:sz w:val="20"/><w:szCs w:val="20"/>', based="BodyText"),
    "ImageCaption": style("ImageCaption", "Image Caption", '<w:keepLines/><w:spacing w:before="60" w:after="240" w:line="264" w:lineRule="auto"/><w:jc w:val="center"/>', FONT + '<w:i/><w:sz w:val="20"/><w:szCs w:val="20"/>'),
    "TableCaption": style("TableCaption", "Table Caption", '<w:keepNext/><w:spacing w:before="200" w:after="80"/><w:jc w:val="center"/>', FONT + '<w:b/><w:sz w:val="20"/><w:szCs w:val="20"/>'),
    "CaptionedFigure": style("CaptionedFigure", "Captioned Figure", '<w:keepNext/><w:spacing w:before="160" w:after="0"/><w:jc w:val="center"/>', ""),
    "ListBody": style("ListBody", "List Body", '<w:spacing w:before="20" w:after="60" w:line="300" w:lineRule="auto"/><w:jc w:val="both"/>', FONT + '<w:sz w:val="22"/><w:szCs w:val="22"/>'),
    "Equation": style("Equation", "Equation", '<w:keepLines/><w:spacing w:before="100" w:after="140" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/>', ""),
    "TOCLine": style("TOCLine", "TOC Line", '<w:spacing w:before="0" w:after="0" w:line="234" w:lineRule="auto"/>', FONT + '<w:sz w:val="19"/><w:szCs w:val="19"/>'),
    "RefEntry": style("RefEntry", "Reference Entry", '<w:spacing w:before="0" w:after="70" w:line="250" w:lineRule="auto"/><w:ind w:left="480" w:hanging="480"/><w:jc w:val="left"/>', FONT + '<w:sz w:val="19"/><w:szCs w:val="19"/>'),
    "SourceCode": style("SourceCode", "Source Code", '<w:spacing w:after="0"/>', '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/><w:sz w:val="18"/>'),
    "VerbatimChar": f'<w:style w:type="character" w:customStyle="1" w:styleId="VerbatimChar"><w:name w:val="Verbatim Char"/><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="20"/></w:rPr></w:style>',
}
for sid, xml in new.items():
    st = re.sub(rf'<w:style [^>]*w:styleId="{sid}".*?</w:style>', "", st, flags=re.S)
    st = st.replace("</w:styles>", xml + "</w:styles>")
def heading(level, size, before, after):
    return (f'<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="{before}" w:after="{after}"/><w:outlineLvl w:val="{level-1}"/></w:pPr>'
            f'<w:rPr>{FONT}<w:b/><w:bCs/><w:color w:val="000000"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>')
for level, size, b, a in ((1, 30, 120, 200), (2, 25, 240, 100), (3, 23, 180, 80)):
    st = re.sub(rf'(<w:style [^>]*w:styleId="Heading{level}"[^>]*>.*?<w:basedOn [^>]*/>.*?)(<w:pPr>.*?</w:pPr>)?\s*(<w:rPr>.*?</w:rPr>)',
                lambda k: k.group(1) + heading(level, size, b, a), st, count=1, flags=re.S)
# pandoc's "Table" style: grid borders, header shading
tbl_style = ('<w:style w:type="table" w:styleId="Table"><w:name w:val="Table"/><w:basedOn w:val="TableNormal"/><w:tblPr>'
             '<w:jc w:val="center"/><w:tblBorders><w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
             '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/><w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
             '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="7F7F7F"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="7F7F7F"/></w:tblBorders>'
             '<w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr>'
             '<w:tblStylePr w:type="firstRow"><w:rPr><w:b/></w:rPr><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="E7EDF5"/></w:tcPr></w:tblStylePr></w:style>')
st = re.sub(r'<w:style w:type="table"[^>]*w:styleId="Table".*?</w:style>', "", st, flags=re.S)
st = st.replace("</w:styles>", tbl_style + "</w:styles>")
(work / "word/styles.xml").write_text(st)

# full-width tables (pandoc writes autofit widths); keep header row repeating
doc = (work / "word/document.xml").read_text()
doc = re.sub(r'<w:tblW w:type="pct" w:w="\d+" ?/>', '<w:tblW w:type="pct" w:w="5000" />', doc)
doc = doc.replace("<w:tblHeader />", '<w:tblHeader /><w:cantSplit />')
doc = re.sub(r"(<w:tblPr>(?:(?!</w:tblPr>).)*?<w:tblW [^>]*/>)((?:(?!</w:tblPr>).)*?)(<w:jc w:val=\"\w+\" />)", r"\1\3\2", doc, flags=re.S)
doc = re.sub(r'<w:pStyle w:val="Compact" />(?=(?:(?!</w:pPr>).)*<w:numPr>)', '<w:pStyle w:val="ListBody" />', doc)
def keep_table(m):
    t = m.group(0)
    rows = re.findall(r"<w:tr>.*?</w:tr>|<w:tr .*?</w:tr>", t, re.S)
    if len(rows) > 12:
        return t
    for r in rows[:-1]:
        t = t.replace(r, r.replace('<w:pStyle w:val="Compact" />', '<w:pStyle w:val="Compact" /><w:keepNext />'), 1)
    return t
doc = re.sub(r"<w:tbl>.*?</w:tbl>", keep_table, doc, flags=re.S)
# paragraph properties in schema order (Word is strict about it)
PPR_ORDER = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
             "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
             "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
             "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange").split()
def order_ppr(m):
    kids = [(k.group(1) or k.group(2), k.group(0)) for k in re.finditer(r"<w:(\w+)\b[^>]*/>|<w:(\w+)\b[^>]*>.*?</w:\2>", m.group(1), re.S)]
    if "".join(x for _, x in kids) != m.group(1).strip():
        return m.group(0)
    kids.sort(key=lambda kv: PPR_ORDER.index(kv[0]) if kv[0] in PPR_ORDER else len(PPR_ORDER))
    return "<w:pPr>" + "".join(x for _, x in kids) + "</w:pPr>"
doc = re.sub(r"<w:pPr>(.*?)</w:pPr>", order_ppr, doc, flags=re.S)
(work / "word/document.xml").write_text(doc)
# package hygiene: the reference document's unused image, image defaults, a settings element Word rejects
(work / "word/media/image1.png").unlink(missing_ok=True)
ct = (work / "[Content_Types].xml").read_text()
for ext, typ in (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg")):
    if f'Extension="{ext}"' not in ct:
        ct = ct.replace('<Default Extension="xml"', f'<Default Extension="{ext}" ContentType="{typ}" /><Default Extension="xml"', 1)
(work / "[Content_Types].xml").write_text(ct)
sx = re.sub(r"<w:doNotTrackMoves ?/>", "", (work / "word/settings.xml").read_text())
SET_ORDER = ("zoom embedSystemFonts proofState stylePaneFormatFilter defaultTabStop drawingGridHorizontalSpacing "
             "drawingGridVerticalSpacing displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery "
             "characterSpacingControl savePreviewPicture footnotePr endnotePr compat rsids mathPr themeFontLang "
             "clrSchemeMapping decimalSymbol listSeparator").split()
a = sx.index(">", sx.index("<w:settings")) + 1; b = sx.rindex("</w:settings>")
kids = [(k.group(1) or k.group(2), k.group(0)) for k in re.finditer(r"<(\w+:\w+)\b[^>]*/>|<(\w+:\w+)\b[^>]*>.*?</\2>", sx[a:b], re.S)]
if all(n.split(":")[1] in SET_ORDER for n, _ in kids):
    kids.sort(key=lambda kv: SET_ORDER.index(kv[0].split(":")[1]))
    sx = sx[:a] + "".join(x for _, x in kids) + sx[b:]
(work / "word/settings.xml").write_text(sx)
# numbering ids are 8 hex digits; math delimiter properties in schema order
nb = (work / "word/numbering.xml").read_text()
(work / "word/numbering.xml").write_text(re.sub(r'(<w:nsid w:val=")([0-9A-Fa-f]{1,7})(")', lambda k: k.group(1) + k.group(2).zfill(8) + k.group(3), nb))
doc = (work / "word/document.xml").read_text()
doc = re.sub(r'(<m:endChr m:val="[^"]*" />)(<m:sepChr m:val="[^"]*" />)', r"\2\1", doc)
(work / "word/document.xml").write_text(doc)

out = OUT / "Rakshak_EL_Report.docx"
if out.exists(): out.unlink()
subprocess.run(f"cd {work} && zip -qXrD {out} .", shell=True, check=True)
print("built", out, "figs", len(figs), "tables", len(tabs), "refs", len(order))
