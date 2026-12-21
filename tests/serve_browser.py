"""Optional UI smoke test. Run python -m unittest discover -s tests -p serve_browser.py
with Playwright and Chromium installed.
"""

import shutil
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright

from countercurrent.serve import make_server


class BrowserTests(unittest.TestCase):
    def test_workspace(self):
        with make_server(0) as server, sync_playwright() as playwright:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
                page = browser.new_page(viewport={"width": 375, "height": 812})
                page.set_default_timeout(30000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}")
                self.check_panels(page)
                self.check_tools(page)
                self.assertFalse(errors)
                browser.close()
            finally:
                server.shutdown()

    def check_panels(self, page):
        page.click('[data-panel="review-log"]')
        page.wait_for_selector("#review-log .battles")
        self.assertEqual(page.locator("#review-log li").count(), 20)
        page.set_input_files("#review-log input", {"name": "log.txt", "mimeType": "text/plain",
                                                   "buffer": b"W: Altaria\nL: Melmetal\n"})
        page.click("#review-log button[type=submit]")
        page.wait_for_selector('#review-log .status:text-is("log.txt")')
        self.assertEqual(page.locator("#review-log li").count(), 2)
        self.assertIn("Melmetal", page.locator("#review-log li").first.inner_text())
        page.click("#review-log .reload")
        page.wait_for_selector('#review-log .status:text-is("Local battle records")')
        self.assertEqual(page.locator("#review-log li").count(), 20)
        page.click('[data-panel="sync-status"]')
        page.wait_for_selector('#sync-status .status:text-is("Local check complete.")')
        self.assertTrue(page.inner_text("#sync-status .results"))
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        page.click('[data-panel="recommend"]')

    def check_tools(self, page):
        page.click('#recommend button[value="holiday"]')
        self.assertEqual(page.input_value("#recommend select"), "holiday")
        page.select_option("#recommend select", "master-mega")
        self.assertEqual(page.locator('#recommend [aria-pressed="true"]').count(), 0)
        page.click('#recommend button[value="great"]')
        scans = b"""Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max
1,Azumarill,184,1499,196,0,15,15,45.5,45.5
2,Talonflame,663,1480,135,0,15,15,25.5,25.5
3,Clodsire,980,1496,213,0,15,15,30,30
"""
        page.set_input_files("[name=csv]", {"name": "test.csv", "mimeType": "text/csv", "buffer": scans})
        page.click("#recommend button[type=submit]")
        page.wait_for_selector("#recommend .exports", timeout=90000)
        with page.expect_download() as event:
            page.locator("#recommend .exports a").first.click()
        content = event.value.path().read_text(encoding="utf-8")
        for name in ("Azumarill", "Talonflame", "Clodsire"):
            self.assertIn(name, content)
        self.assertNotIn("scan_index", content)

        page.click('[data-panel="iv"]')
        page.select_option("#iv [name=league]", "custom")
        self.assertTrue(page.is_visible("#custom-cap"))
        page.click('#iv button[value="ultra"]')
        self.assertFalse(page.is_visible("#custom-cap"))
        page.click("#iv button[type=submit]")
        page.wait_for_selector("#iv .comparison")
        self.assertEqual(page.locator(".comparison article").count(), 2)
        self.assertIn("2500 CP cap", page.inner_text("#iv .results"))
        self.assertIn("unfloored HP", page.inner_text(".comparison"))
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

        page.set_viewport_size({"width": 1280, "height": 900})
        page.click('[data-panel="matchup"]')
        page.click('#matchup button[value="master"]')
        page.click("#example")
        self.assertEqual(page.get_attribute('#matchup button[value="great"]', "aria-pressed"), "true")
        page.locator("#teams [name=ivs]").first.fill("0/15/15")
        page.locator("#teams [name=level]").first.fill("20")
        page.click("#matchup button[type=submit]")
        for index, extension, lead in [(0, ".md", "**Lead** Quagsire"), (3, ".txt", "Lead · Feraligatr")]:
            with page.expect_download() as event:
                page.locator("#matchup .exports a").nth(index).click()
            download = event.value
            self.assertTrue(download.suggested_filename.endswith(extension))
            content = download.path().read_text(encoding="utf-8")
            self.assertIn(lead, content)
            if index == 0:
                self.assertIn("0/15/15 · Level 20", content)
            else:
                self.assertNotIn("Quagsire", content)
            self.assertIn("Third", content)
            self.assertIn(" / ", content)
