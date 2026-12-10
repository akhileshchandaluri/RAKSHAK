"""Fill the RVCE EL cover template: theme, title, students, mentor, running header."""
import re, sys, shutil, os, zipfile

SRC, OUT = sys.argv[1], sys.argv[2]   # unpacked template dir, output unpacked dir
TITLE = "Rakshak: Pausing Appliances Instead of Feeders – Nadir-Predictive Load Relief with an RVCE Campus Twin"
HEADER = "Rakshak: Pausing Appliances Instead of Feeders"
THEME = "SDG 11: Sustainable Cities and Communities"
STUDENTS = [("1RV24CI073", "Naga Venkata Akhilesh Chandaluri", "AIML"),
            ("1RV24CS181", "P Sai Lekhya", "CSE"),
            ("1RV24CS117", "Naga Sathya Kalisetty", "CSE"),
            ("1RV24CD007", "Ananya K R", "CSE (DS)")]
MENTOR = ["Prof. Gowtham Prasad M E", "Assistant Professor, Dept. of Civil Engineering"]

if os.path.exists(OUT): shutil.rmtree(OUT)
shutil.copytree(SRC, OUT)
p = f"{OUT}/word/document.xml"; s = open(p).read()

def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

# placeholders: replace text and drop the red colour on that run
for old, new in [("[Insert SDG Here]", THEME), ("[Insert Project Title Here]", TITLE)]:
    i = s.index(esc(old)); r0 = s.rfind("<w:r>", 0, i); r0b = s.rfind("<w:r ", 0, i); r0 = max(r0, r0b)
    r1 = s.index("</w:r>", i) + 6
    run = s[r0:r1].replace(esc(old), esc(new).replace(" \u2013 ", "</w:t><w:br/><w:t>"))
    run = re.sub(r'<w:color w:val="[^"]+"/>', "", run)
    s = s[:r0] + run + s[r1:]

# students table: the 5 empty rows after the header row
hdr = s.index(">Prog.<"); pos = s.index("</w:tr>", hdr) + 7
rows = []
for _ in range(5):
    a = s.index("<w:tr ", pos); b = s.index("</w:tr>", a) + 7; rows.append((a, b)); pos = b
def fill_row(xml, vals):
    cells = re.findall(r"<w:tc>.*?</w:tc>", xml, re.S); out = xml
    for c, v in zip(cells, vals):
        rpr = '<w:rPr><w:rFonts w:ascii="Bookman Old Style" w:hAnsi="Bookman Old Style" w:cs="Bookman Old Style"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
        nc = c.replace("</w:pPr></w:p>", f"</w:pPr><w:r>{rpr}<w:t xml:space=\"preserve\">{esc(v)}</w:t></w:r></w:p>", 1)
        nc = nc.replace('<w:tcPr><w:tcW w:w="1696" w:type="dxa"/></w:tcPr>', '<w:tcPr><w:tcW w:w="1696" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>').replace('<w:tcPr><w:tcW w:w="1617" w:type="dxa"/></w:tcPr>', '<w:tcPr><w:tcW w:w="1617" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>')
        out = out.replace(c, nc, 1)
    return out
new_rows = [fill_row(s[a:b], [f"{k+1}.", *STUDENTS[k]]) for k, (a, b) in enumerate(rows[:4])]
s = s[:rows[0][0]] + "".join(new_rows) + s[rows[4][1]:]

# mentor: first empty cell of the signature table (row above the labels)
lab = s.index(">Name of the Faculty Mentor<"); tbl = s.rfind("<w:tbl>", 0, lab)
cell = s.index("</w:pPr></w:p>", tbl)
rpr = '<w:rPr><w:rFonts w:ascii="Bookman Old Style" w:hAnsi="Bookman Old Style" w:cs="Bookman Old Style"/><w:b/><w:bCs/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
runs = f'<w:r>{rpr}<w:t>{esc(MENTOR[0])}</w:t></w:r><w:r><w:rPr><w:rFonts w:ascii="Bookman Old Style" w:hAnsi="Bookman Old Style" w:cs="Bookman Old Style"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr><w:br/><w:t>{esc(MENTOR[1])}</w:t></w:r>'
s = s[:cell] + "</w:pPr>" + runs + "</w:p>" + s[cell + len("</w:pPr></w:p>"):]
# centre that paragraph
seg_start = s.rfind("<w:p ", 0, cell)
seg = s[seg_start:cell + 10]
s = s[:seg_start] + seg.replace('<w:jc w:val="both"/>', '<w:jc w:val="center"/>', 1) + s[cell + 10:]
open(p, "w").write(s)

h = f"{OUT}/word/header1.xml"; hs = open(h).read()
hs = hs.replace("Enter your EL topic here", esc(HEADER)); open(h, "w").write(hs)
print("filled")
