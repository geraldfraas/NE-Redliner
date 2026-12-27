#!/usr/bin/env python3
"""Build index.html, the copy of app.html to put on a web server.

app.html is written for the claude.ai artifact viewer, which wraps every page in
a small shell (doctype, UTF-8 declaration, phone viewport, a CSS reset). On a
plain web server that shell is missing, so this script adds the same one, and:

  * writes every non-ASCII character as an escape (\\uXXXX inside the script,
    &#N; in the page text), so the file reads correctly whatever text encoding
    the server announces;
  * stamps the version, "<commit> . <date>" of the last change to app.html,
    into APP_VERSION (shown in the page footer; app.html itself says 'dev');
  * drops the claude.ai-only viewport meta line.

Usage (from anywhere):
    python3 tools/make_index.py            write index.html next to app.html
    python3 tools/make_index.py --check    exit 1 if index.html is out of date

Upload index.html to the server. It is one self-contained file: no other files,
no server-side software. Its only outside request is Google Tag Manager (the Ko-fi button is a plain link).
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "app.html", ROOT / "index.html"

# The same reset the claude.ai viewer applies, so the page looks the same in both places.
GTM_HEAD = """<!-- Google Tag Manager -->
<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
})(window,document,'script','dataLayer','GTM-58H94WWH');</script>
<!-- End Google Tag Manager -->
"""
GTM_BODY = """<!-- Google Tag Manager (noscript) -->
<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-58H94WWH"
height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>
<!-- End Google Tag Manager (noscript) -->
"""

# Contact link and Ko-fi button, added to index.html only (like GTM), right after the page footer.
FOOT_ACTIONS = """<!-- Contact and Ko-fi -->
<style>.toolkit-actions{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:12px;padding:4px 2px 12px}.toolkit-actions a.contact{display:inline-block;background:var(--panel,#fff);color:var(--fg,#1a2230);border:1px solid var(--line,#d5d9e0);border-radius:8px;padding:7px 14px;font-size:14px;line-height:20px;text-decoration:none}.toolkit-actions a.contact:hover{border-color:var(--accent,#1f4e8c)}@media print{.toolkit-actions{display:none}}</style>
<div class="toolkit-actions">
<a class="contact" href="mailto:developer@cameronstoolkit.com?subject=NERedliner">Contact</a>
<a class="contact" href="https://ko-fi.com/K7R42CSOQA" target="_blank" rel="noopener noreferrer">Appropriate Some Funds</a>
</div>
"""

RESET = (
    ":root{color-scheme:light;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);"
    "padding-bottom:env(safe-area-inset-bottom,0px)}"
    "html{scroll-padding-top:env(safe-area-inset-top,0px)}"
    "body{margin:0;padding:0;font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}"
    "img{max-width:100%}[hidden]:not([hidden=until-found i]){display:none!important}"
)


def git(*args):
    try:
        r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    except OSError:
        return None


def version():
    last = git("log", "-1", "--format=%h|%cs", "--", "app.html")
    if not last:
        return "dev"
    h, d = last.split("|")
    edited = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", "app.html"]).returncode != 0
    return f"{h}{'+edited' if edited else ''} · {d}"


def ascii_safe(html):
    """Escape non-ASCII: \\uXXXX inside <script> blocks, &#N; everywhere else."""
    def js(m):
        return "".join(
            c if ord(c) < 128 else "".join("\\u%04x" % u for u in (
                [ord(c)] if ord(c) < 0x10000
                else [0xD800 + ((ord(c) - 0x10000) >> 10), 0xDC00 + ((ord(c) - 0x10000) & 0x3FF)]))
            for c in m.group(0))
    parts = re.split(r"(<script\b[^>]*>.*?</script>)", html, flags=re.S)
    out = []
    for p in parts:
        if p.startswith("<script"):
            out.append(js(re.match(r".*", p, re.S)))
        else:
            out.append("".join(c if ord(c) < 128 else "&#%d;" % ord(c) for c in p))
    return "".join(out)


def build():
    s = SRC.read_text(encoding="utf-8")
    m = re.match(r"\s*(<title>.*?</title>)\s*", s, re.S)
    if not m:
        sys.exit("app.html must start with a <title> element")
    title, body = m.group(1), s[m.end():]
    body = re.sub(r'<meta name="claude:viewport-fit-sides"[^>]*>\s*', "", body)
    foot = '<footer class="foot" id="foot"></footer>'
    if body.count(foot) != 1:
        sys.exit("expected exactly one  " + foot + "  in app.html")
    body = body.replace(foot, foot + "\n" + FOOT_ACTIONS.rstrip(), 1)
    if body.count("const APP_VERSION='dev';") != 1:
        sys.exit("expected exactly one  const APP_VERSION='dev';  in app.html")
    body = body.replace("const APP_VERSION='dev';", "const APP_VERSION=%r;" % version().replace("'", ""), 1)
    page = (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n' + GTM_HEAD +
        '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns%3D%27http%3A//www.w3.org/2000/svg%27%20viewBox%3D%270%200%2064%2064%27%3E%3Cstyle%3Eg%7Bfill%3A%23303030%7D%40media%20%28prefers-color-scheme%3Adark%29%7Bg%7Bfill%3A%23f2f2f2%7D%7D%3C/style%3E%3Cg%20transform%3D%27rotate%2814%2032%2032%29%27%3E%3Ccircle%20cx%3D%2712%27%20cy%3D%2729%27%20r%3D%276.5%27/%3E%3Ccircle%20cx%3D%2724%27%20cy%3D%2714.5%27%20r%3D%277%27/%3E%3Ccircle%20cx%3D%2740%27%20cy%3D%2714.5%27%20r%3D%277%27/%3E%3Ccircle%20cx%3D%2752%27%20cy%3D%2729%27%20r%3D%276.5%27/%3E%3Cpath%20d%3D%27M32%2029c-9%200-17%207-17%2015%200%205.5%203.5%208%207.5%208%203.5%200%205.500-2.500%209.500-2.500s6%202.500%209.500%202.500c4%200%207.500-2.500%207.500-8%200-8-8-15-17-15z%27/%3E%3C/g%3E%3C/svg%3E">\n' +
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="description" content="Open a bill or amendment PDF, edit it with underline and strike-through, '
        'and save a redlined PDF. It runs entirely in your browser; your PDFs are never uploaded.">'
        + title + "<style>" + RESET + "</style></head><body>\n" + GTM_BODY + body.rstrip() +
        "\n<style>\n" + (ROOT / "theme/toolkit.css").read_text(encoding="utf-8") + "</style>\n<script>\n" +
        (ROOT / "theme/toolkit.js").read_text(encoding="utf-8") + "</script>\n</body></html>\n"
    )
    return ascii_safe(page)


if __name__ == "__main__":
    html = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="ascii") != html:
            sys.exit("index.html is out of date: run  python3 tools/make_index.py")
        print("index.html is up to date")
    else:
        OUT.write_text(html, encoding="ascii", newline="\n")
        print(f"wrote {OUT.name}: {len(html):,} bytes, version {version()}")
