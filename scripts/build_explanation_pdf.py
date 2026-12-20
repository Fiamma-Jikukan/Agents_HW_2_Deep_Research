"""Render docs/explanation.md to an A4 right-to-left PDF (with the Mermaid diagram) and print its page count.

Uses headless Microsoft Edge through Playwright, and loads Mermaid from a CDN (needs internet). No API calls.

    uv run --no-project --with playwright --with markdown python scripts/build_explanation_pdf.py docs/explanation.md docs/explanation.pdf 10
"""
import asyncio
import re
import sys
import tempfile
from pathlib import Path
import markdown
from playwright.async_api import async_playwright

src, out, font_pt = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "10"
text = src.read_text(encoding="utf-8")
# Python-Markdown nests lists only at 4 spaces; the file uses 2-3 (GitHub style).
text = re.sub(r"^ {2,3}(?=\S)", "    ", text, flags=re.M)
# Mermaid block -> <div class="mermaid">
text = re.sub(r"```mermaid\n(.*?)```", lambda m: f'<div class="mermaid" dir="ltr">\n{m.group(1)}</div>', text, flags=re.S)
body = markdown.markdown(text, extensions=["tables", "fenced_code", "md_in_html"])
html = f"""<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<style>
@page {{ size: A4; margin: 1.4cm 1.5cm; }}
body {{ font-family: Arial, 'Segoe UI', sans-serif; font-size: {font_pt}pt; line-height: 1.38; color: #111; }}
h1 {{ font-size: 15pt; margin: 0 0 4pt; }}
h2 {{ font-size: 12pt; margin: 9pt 0 3pt; border-bottom: 1px solid #bbb; padding-bottom: 1pt; }}
h3 {{ font-size: 10.5pt; margin: 7pt 0 2pt; }}
p {{ margin: 3pt 0; }} ul, ol {{ margin: 2pt 0; padding-inline-start: 16pt; }} li {{ margin: 1pt 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 4pt 0; font-size: {float(font_pt)-1}pt; }}
tr {{ page-break-inside: avoid; }}
th, td {{ unicode-bidi: plaintext; border: 1px solid #999; padding: 2pt 4pt; vertical-align: top; }}
th {{ background: #eee; }}
code {{ font-family: Consolas, monospace; font-size: {float(font_pt)-1}pt; direction: ltr; unicode-bidi: embed; }}
.mermaid {{ text-align: center; margin: 4pt 0; }}
.mermaid svg {{ max-height: 9cm; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
</head><body>{body}
<script>mermaid.initialize({{startOnLoad:false, theme:'neutral', themeVariables:{{fontSize:'15px'}}, flowchart:{{htmlLabels:true, nodeSpacing:25, rankSpacing:30}}}});
mermaid.run().then(()=>{{document.body.dataset.ready='1'}});</script></body></html>"""
html_path = Path(tempfile.gettempdir()) / "explanation_pdf_build.html"
html_path.write_text(html, encoding="utf-8")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="msedge")
        page = await b.new_page()
        await page.goto(html_path.resolve().as_uri())
        await page.wait_for_selector("body[data-ready='1']", timeout=30000)
        await page.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True)
        await b.close()
asyncio.run(main())
data = out.read_bytes()
print("pages:", len(re.findall(rb"/Type\s*/Page[^s]", data)))
