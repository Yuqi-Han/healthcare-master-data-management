from playwright.sync_api import sync_playwright
import sys, os, csv
from pipeline import SITE

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_BIN") or None)
    t = b.new_page()
    t.set_default_timeout(4500)
    errors = []
    t.on("pageerror", lambda err: errors.append(str(err)))
    t.goto((SITE / "index.html").as_uri())
    for w in [1440, 390]:
        t.set_viewport_size({"width": w, "height": 1020})
        for i in range(16):
            t.locator("nav button").nth(i).click()
            assert t.locator("article").count() and not errors, (i, errors)
            assert t.evaluate("document.body.scrollWidth<=innerWidth"), (w, i)
            if i == 0 and w == 1440 and "--capture" in sys.argv:
                t.screenshot(path="overview.png")
            if i == 4:
                t.select_option("#filter", "Review")
                with t.expect_download() as info:
                    t.click("#export")
                with info.value.path().open() as f:
                    assert len(list(csv.DictReader(f))) == 337
                t.locator("td button").first.click()
                assert t.locator("dialog").is_visible()
                t.keyboard.press("Escape")
            if i == 6:
                t.fill("#range", "100")
                assert "0 true links" in t.inner_text("#preview")
            if i == 7:
                t.get_by_text("Same person", exact=True).click()
                assert "synthetic truth" in t.inner_text("#answer")
            if i == 8:
                assert "Field choices" in t.inner_text("#net")
            if i == 12:
                for k, msg in [("Merge", "Incorrect join"), ("Unmerge", "restored")]:
                    t.get_by_role("button", name=k, exact=True).click()
                    assert msg in t.inner_text("#play")
    links = t.locator("a[download]")
    assert links.count() == 18
    for a in links.all():
        with t.expect_download() as info:
            a.click()
        d = info.value
        assert d.path().read_bytes() == (SITE / d.suggested_filename).read_bytes()
    assert not errors, errors
    b.close()
