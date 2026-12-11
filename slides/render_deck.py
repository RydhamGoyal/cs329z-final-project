"""Render the deck's slides to PNGs on Modal (no local browser).

Usage: modal run slides/render_deck.py --deck <dir containing project/> --out <dir> [--only id1,id2]

Writes one PNG per slide, named <position>_<slide id>.png, and contact sheets of four slides each.
"""
import json
import pathlib

import modal

FONT_DIR = "/usr/share/fonts/truetype/deckfonts"
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("curl", "fontconfig")
    .pip_install("playwright==1.47.0", "pillow==10.4.0")
    .run_commands(
        "playwright install --with-deps chromium",
        f"mkdir -p {FONT_DIR}",
        f"curl -fsSL -o {FONT_DIR}/SpaceGrotesk.ttf 'https://github.com/google/fonts/raw/main/ofl/spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf'",
        f"curl -fsSL -o {FONT_DIR}/Inter.ttf 'https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz,wght%5D.ttf'",
        f"curl -fsSL -o {FONT_DIR}/JetBrainsMono.ttf 'https://github.com/google/fonts/raw/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf'",
        "fc-cache -f",
    )
)
app = modal.App("deck-render", image=image)

BASE_CSS = """
* { margin: 0 }
body { font: 32px/1.2 sans-serif }
body > section { width: 1920px !important; height: 1080px !important; overflow: hidden !important; box-sizing: border-box !important; position: relative; isolation: isolate }
section[hidden], aside, noscript { display: none !important }
h1 { font-size: 96px; font-weight: 600 }
h2 { font-size: 64px; font-weight: 600 }
h3 { font-size: 44px; font-weight: 600 }
p, li, h1, h2, h3, td, th { overflow-wrap: break-word; text-wrap: pretty }
table { width: 100%; border-collapse: separate; border-spacing: 0; border: solid #0003; border-width: 2px 0 0 2px }
th, td { padding: .35em .6em; text-align: left; border: solid #0003; border-width: 0 2px 2px 0 }
x-shape, x-icon, x-embed { display: block }
x-embed { background: #8884 !important }
body { margin: 0 } .fragment { opacity: 1 !important } section > div { min-height: 0 }
"""


@app.function(timeout=600)
def render(files: dict, order: list) -> dict:
    import io
    from PIL import Image
    from playwright.sync_api import sync_playwright

    sections = "\n".join(files[f"project/slides/{sid}.html"] for sid in order)
    page_html = (f"<!doctype html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style>"
                 f"<link rel='stylesheet' href='/project/deck.css'></head><body>{sections}</body></html>")
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--host-resolver-rules=MAP * ^NOTFOUND"])
        ctx = browser.new_context(java_script_enabled=False, viewport={"width": 1920, "height": 1080})
        page = ctx.new_page()
        state = {"navigated": False}

        # Serve the deck's own files and abort every other request, so the render never touches the network.
        def handle(route):
            req = route.request
            url = req.url
            path = url.split("://", 1)[-1].split("/", 1)[-1]
            path = "/" + path
            if req.is_navigation_request():
                if state["navigated"] or path != "/":
                    return route.abort("aborted")
                state["navigated"] = True
                return route.fulfill(status=200, content_type="text/html", body=page_html)
            if path.startswith("/project/") and path[1:] in files:
                ctype = "text/css" if path.endswith(".css") else "text/plain"
                return route.fulfill(status=200, content_type=ctype, body=files[path[1:]])
            return route.abort("aborted")

        page.route("**/*", handle)
        page.set_default_timeout(60000)
        page.goto("http://deck.local/", wait_until="load")
        page.wait_for_timeout(800)
        for i, sid in enumerate(order):
            out[sid] = page.screenshot(full_page=True, animations="disabled",
                                       clip={"x": 0, "y": i * 1080, "width": 1920, "height": 1080})
        browser.close()
    # contact sheets, 4 per image at half size
    sheets = []
    for i in range(0, len(order), 4):
        chunk = order[i:i + 4]
        sheet = Image.new("RGB", (1920, 1080), "white")
        for j, sid in enumerate(chunk):
            im = Image.open(io.BytesIO(out[sid])).convert("RGB").resize((960, 540))
            sheet.paste(im, ((j % 2) * 960, (j // 2) * 540))
        buf = io.BytesIO()
        sheet.save(buf, "PNG")
        sheets.append(buf.getvalue())
    out["__sheets__"] = sheets
    return out


@app.local_entrypoint()
def main(deck: str, out: str, only: str = ""):
    root = pathlib.Path(deck)
    files = {}
    for f in (root / "project").rglob("*"):
        if f.is_file() and f.suffix in (".css", ".html", ".json"):
            files[str(f.relative_to(root))] = f.read_text()
    order = json.loads(files["project/deck.json"])["order"]
    if only:
        order = [s for s in order if s in only.split(",")]
    result = render.remote(files, order)
    outdir = pathlib.Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    for k, v in result.items():
        if k == "__sheets__":
            for n, b in enumerate(v):
                (outdir / f"sheet_{n + 1}.png").write_bytes(b)
        else:
            (outdir / f"{order.index(k) + 1:02d}_{k}.png").write_bytes(v)
    print("wrote", outdir)
