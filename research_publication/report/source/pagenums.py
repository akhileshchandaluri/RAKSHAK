"""Read the rendered PDF and write pages.json (printed page = PDF page - 1)."""
import json, re, subprocess, zipfile, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
pdf = HERE / "out/Rakshak_EL_Report.pdf"
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
pages = {i: norm(subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), str(pdf), "-"], capture_output=True, text=True).stdout) for i in range(1, n + 1)}
doc = zipfile.ZipFile(HERE / "out/Rakshak_EL_Report.docx").read("word/document.xml").decode()
entries = []
for p in re.findall(r'<w:p><w:pPr><w:pStyle w:val="TOCLine"/>.*?</w:p>', doc):
    entries.append(re.search(r'<w:t xml:space="preserve">(.*?)</w:t>', p).group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
body_start = next(i for i in range(1, n + 1) if pages[i].startswith(norm("Rakshak: Pausing Appliances Instead of Feeders 1. Introduction")))
out, missing = {}, []
for e in entries:
    m = re.match(r"(Fig\.|Table) (\d+): ", e)
    key = (("f:" if m.group(1) == "Fig." else "t:") + m.group(2)) if m else "h:" + e
    probe = norm(e)[:45]
    hit = next((i for i in range(body_start, n + 1) if probe in pages[i]), None)
    if hit is None:
        missing.append(e); continue
    out[key] = str(hit - 1)
(HERE / "pages.json").write_text(json.dumps(out, indent=1))
print(len(entries), "entries,", len(out), "found; missing:", missing)
