"""Exercise the published standalone file in desktop and phone layouts."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def exercise(page, width):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(Path("VeloScope.html").resolve().as_uri())
    page.set_default_timeout(5000)
    el = page.locator

    def tab(i):
        el(f'[data-tab="{i}"]').click()
        expect(el(f'[data-tab="{i}"]')).to_have_attribute("aria-current", "page")
        expect(el("#error")).to_be_empty()
        assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
        assert not errors, errors

    def capture(name):
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=f"local/screens/{width}-{name}.png", full_page=True)

    tab(0)
    # Match the portable JS evaluator to all archived Python predictions.
    assert page.evaluate("""() => window.offline.stations.every(s => {
        if (s.risk === null) return true;
        const p = scoreReading(window.offline.models, stationFeatures(s));
        return Math.abs(s.tree - p.tree) < 0.0000051 && Math.abs(s.boost - p.boost) < 0.0000051;
    })""")
    capture("reseau")
    el("#sortCities").select_option("meanRisk")
    el("[data-city]").first.click()
    assert el("#city").input_value()
    el("#city").select_option("")
    el("#search").fill("Karl Marx")
    expect(el("[data-id]")).to_have_count(2)
    el("[data-id]").first.click()
    expect(el(".compare")).to_contain_text("Boosting")
    el("#experiment summary").click()
    el("#stock").fill("0")
    expect(el("#stockValue")).to_have_text("0")
    el("#restore").click()
    expect(el("#simulated")).to_contain_text("Chemin de l’arbre")
    el(".detail a").click()
    page.reload()
    expect(el(".detail")).to_contain_text("Karl Marx")
    el("#back").click()
    expect(el(".detail")).to_have_count(0)
    el("#search").fill("zzz-introuvable")
    expect(el("#export")).to_be_disabled()
    el("#search").fill("")
    el("#layer").select_option("risk")
    el("#algorithm").select_option("boost")
    expect(el("#stats")).to_contain_text("boosting")
    tab(1)
    expect(el("[data-move]")).to_have_count(82)
    capture("plan")
    el("#budget").select_option("25")
    expect(el("[data-move]")).to_have_count(25)
    el("#strategy").select_option("empty")
    expect(el("#trade")).to_contain_text("25 contre 7")
    expect(el("[data-move]")).to_have_count(25)
    el('[data-radius="500"]').click()
    expect(el("#strategy")).to_have_value("empty")
    expect(el("#radius")).to_have_value("500")
    el("[data-move]").first.click()
    expect(el(".focus")).to_have_count(1)
    with page.expect_download() as download:
        el("#export").click()
    assert download.value.suggested_filename == "transferts.csv"
    assert "empty" in download.value.path().read_text(encoding="utf-8")
    tab(2)
    el("#cost").select_option("5")
    el("#apply").click()
    expect(el("#tradeoff")).to_contain_text("fausses alertes")
    capture("modele")
    tab(3)
    el("#measure").select_option("low")
    el("[data-slot]").last.click()
    expect(el("#slot")).to_contain_text("24 décembre")
    capture("historique")
    tab(0)
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width in [1440, 375]:
            page = browser.new_page(viewport={"width": width, "height": 960})
            exercise(page, width)
            page.close()
        browser.close()
