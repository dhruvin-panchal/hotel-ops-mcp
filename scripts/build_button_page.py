"""Build hotel-ops-button.html: a page with the one-click choiceADVANTAGE export as a bookmark button.

    python scripts/build_button_page.py
"""

import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def bookmarklet() -> str:
    src = (HERE / "choice-advantage-export.js").read_text(encoding="utf-8")
    src = re.sub(r"/\*.*?\*/", "", src, count=1, flags=re.S)
    lines = [ln.strip() for ln in src.splitlines()]
    src = "\n".join(ln for ln in lines if ln and not ln.startswith("//"))
    from urllib.parse import quote
    return "javascript:" + quote(src, safe="")


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Install the Hotel Ops button</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:48px auto;padding:0 20px;color:#1f2937}}
h1{{font-size:24px;margin-bottom:4px}} .sub{{color:#6b7280;margin-top:0}}
.btn{{display:inline-block;margin:20px 0;padding:12px 20px;background:#b45309;color:#fff;border-radius:8px;
text-decoration:none;font-weight:600;cursor:grab}}
ol li{{margin:8px 0}} code{{background:#f3f4f6;padding:1px 5px;border-radius:4px}}
.note{{background:#fef3c7;padding:12px 16px;border-radius:8px;font-size:14px}}
</style></head><body>
<h1>&#x1F6CE;&#xFE0F; Hotel Ops button</h1>
<p class="sub">One click in choiceADVANTAGE saves today's three reports for your AI assistant.</p>
<a class="btn" href="{href}">&#x1F6CE;&#xFE0F; Pull Hotel Ops reports</a>
<h2>Install (once)</h2>
<ol>
<li>Press <code>Ctrl</code>+<code>Shift</code>+<code>B</code> to show Chrome's bookmarks bar.</li>
<li><b>Drag the orange button above</b> onto the bookmarks bar.</li>
<li>In Chrome settings &rarr; Downloads, turn off <i>Ask where to save each file before downloading</i>.</li>
</ol>
<h2>Use (every morning)</h2>
<ol>
<li>Sign in to choiceADVANTAGE as usual.</li>
<li>Click <b>Pull Hotel Ops reports</b> in the bookmarks bar.</li>
<li>Wait about 20 seconds for three &#x2705; in the corner. The first time, Chrome may ask to
<b>allow multiple downloads</b>: click Allow.</li>
</ol>
<p>The files are saved to Downloads as <code>hotel-ops-in-house.csv</code>, <code>hotel-ops-future.csv</code> and
<code>hotel-ops-stats-mtd.csv</code>. With <code>[import] from = "~/Downloads"</code> in <code>hotel-ops.toml</code>,
hotel-ops-mcp moves them into your reports folder automatically.</p>
<p class="note">The button only talks to choiceADVANTAGE. Your reports stay on this computer.</p>
</body></html>
"""

if __name__ == "__main__":
    out = HERE / "hotel-ops-button.html"
    out.write_text(PAGE.format(href=html.escape(bookmarklet(), quote=True)), encoding="utf-8")
    print("wrote", out)
