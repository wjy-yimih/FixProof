"""Optional Chromium smoke test for a file or the deployed GitHub Pages site."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://wjy-yimih.github.io/FixProof/"


def check(page, url, width, preview):
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
    page.on("request", lambda request: requests.append(request.url.split("#")[0]))
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    expect(page.locator("h1")).to_contain_text("requests 2.34.0")
    expect(page.locator(".card-top .badge")).to_have_text(["Excluded", "Resolved"])
    expect(page.locator("a.source")).to_have_count(4)
    if preview and width == 1280:
        page.screenshot(path=preview, full_page=True)
    page.locator(".target summary").last.click()
    expect(page.locator(".pins")).to_contain_text("requests")
    expect(page.locator(".target details[open] pre")).to_contain_text("--no-build")
    page.locator(".target [data-copy]").last.click()
    expect(page.locator(".target [data-copy]").last).to_contain_text("Copied")
    assert "requests==2.34.0" in page.evaluate("navigator.clipboard.readText()")
    for key in ("repair", "yanked", "trace"):
        page.locator(f'nav a[href="#{key}"]').click()
        expect(page.locator("nav [aria-current]")).to_have_attribute("href", "#" + key)
        if key == "repair":
            expect(page.locator(".plus")).to_contain_text("urllib3<1.27")
            expect(page.locator(".recheck .badge")).to_have_text(["Resolved", "Resolved"])
            with page.expect_download() as export:
                page.locator("[data-download]").click()
            value = json.loads(export.value.path().read_text(encoding="utf8"))
            assert value["plan"]["state"] == "VERIFIED"
        if key == "yanked":
            expect(page.locator("h1")).to_contain_text("was yanked")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator(".actions [data-run]").click()
        expect(page.locator("#builder")).to_be_visible()
        if key == "repair":
            expect(page.locator("#generated")).to_contain_text("/examples/requirements.txt")
        page.locator("#target").fill("requests; echo invalid")
        expect(page.locator("#generated pre")).to_have_count(0)
        page.locator("#target").fill("httpx==0.28.1")
        page.locator("#file").select_option("none")
        page.locator("#limit").fill("anyio<5")
        page.locator("#platform").select_option("macos")
        expect(page.locator("#generated")).to_contain_text("httpx==0.28.1 anyio<5")
        expect(page.locator("#generated")).to_contain_text("macos")
        page.locator("#file").select_option("local")
        expect(page.locator("#generated")).to_contain_text("-r requirements.txt --patch")
        assert page.locator("#builder").evaluate("d => d.scrollWidth <= d.clientWidth")
        page.keyboard.press("Escape")
        page.locator("#language").click()
        expect(page.locator("html")).to_have_attribute("lang", "zh-CN")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#language").click()
        expect(page.locator("html")).to_have_attribute("lang", "en")
    assert not errors, errors
    assert set(requests) == {url}, "Unexpected network requests from the report"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Optional installed Chromium channel, e.g. msedge")
    parser.add_argument("--published", action="store_true", help="Test the public Pages deployment")
    parser.add_argument("--preview", help="Optional output PNG at desktop width")
    args = parser.parse_args()
    url = SITE if args.published else (ROOT / "docs" / "index.html").as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True)
        for width in [1280, 768, 393, 320]:
            page = browser.new_page(
                viewport={"width": width, "height": 900},
                reduced_motion="reduce",
                permissions=["clipboard-read", "clipboard-write"],
            )
            check(page, url, width, args.preview)
            page.close()
            print("Viewer passed at", width, "px")
        browser.close()


if __name__ == "__main__":
    main()
