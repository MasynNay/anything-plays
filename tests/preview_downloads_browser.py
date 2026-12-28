"""Check public stable and preview downloads with JavaScript off and on."""
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

with sync_playwright() as web:
    browser = web.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
    for width in (320, 390, 577, 768, 921, 1024, 1350):
        page = browser.new_page(viewport={"width": width, "height": 860},
                                reduced_motion="reduce", java_script_enabled=width != 320)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(Path("site/index.html").resolve().as_uri())
        page.locator('a[href="#preview"]').click()
        assert page.url.endswith("#preview")
        for selector, tag in (("#download .download-actions", "v3.3.0"),
                              ("#preview .preview-builds", "v3.3.1-preview.3")):
            links = page.locator(selector + " a")
            hrefs = []
            for item in links.all():
                href = item.get_attribute("href")
                assert href.startswith("https://github.com/MasynNay/anything-plays/releases/download/" + tag + "/")
                box = item.bounding_box()
                assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1, (width, href, box)
                assert box["height"] >= 40 and item.is_visible(), (width, href)
                hrefs.append(href)
            assert len(set(hrefs)) == 4
            assert sorted(Path(h).suffix for h in hrefs) == [".deb", ".dmg", ".dmg", ".exe"]
        assert not errors, errors
        assert page.locator("#download").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), width
        page.locator("#download").screenshot(path=f"layout-{width}.png")
        page.close()
    browser.close()
