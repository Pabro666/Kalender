"""Version 7.58 – Chefkalender-Arbeitsplaner: ganzer Monat ohne seitliches Scrollen (die Breitengrenze der Übersicht
blieb an anderen Seiten hängen), Zoom (− / + / ↔ Ganzer Monat, Strg + Mausrad), Klicken und Eintragen auch gezoomt.
Nur erfundene Namen (Demo-Daten)."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v758_{}.png')
STORE = "(await import('./js/core/store.js'))"

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
    return fr[0] if fr else None

async def wait_fr(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = cframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

GEO = """(() => { const w = document.querySelector('.pl-wrap'), u = document.querySelector('.pl-split > :last-child').getBoundingClientRect(), r = w.getBoundingClientRect();
  return { z: +w.dataset.zoom, scroll: w.scrollWidth > w.clientWidth + 2, right: r.right, upcLeft: u.left, mainW: document.querySelector('.main').getBoundingClientRect().width, win: innerWidth,
    label: document.querySelector('.pl-zoom-val').textContent, fit: document.querySelector('.pl-zoom-fit').getAttribute('aria-pressed') }; })()"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1900, 'height': 1000})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.66', "Version 7.58")
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), Dm = await import('/chef/js/core/demo.js');
          const s = Dm.demoState(2026); s.settings.onboarded = true;
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await chef.click('#tabChef')
        f = await wait_fr(chef, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(chef, '.topbar .back-personal')
        # erst Übersicht, dann Planer (vorher blieb die Breite der Übersicht hängen)
        await f.evaluate("location.hash = '#/uebersicht'"); await chef.wait_for_timeout(700)
        await f.evaluate("location.hash = '#/planer?m=2026-03'"); await chef.wait_for_timeout(1200)
        g = await f.evaluate(GEO)
        check(g['mainW'] > 1600, f"Planer nutzt die ganze Fensterbreite nach der Übersicht ({g['mainW']} px)")
        check(not g['scroll'], f"1900 px: ganzer Monat ohne seitliches Scrollen {g}")
        check(g['fit'] == 'true' and g['label'].endswith('%'), "Ab Werk „↔ Ganzer Monat“")
        check(g['upcLeft'] > g['right'], "Anstehende Termine rechts neben dem Planer")
        check(g['upcLeft'] > g['win'] - 330, f"… ganz rechts am Rand ({g['upcLeft']} von {g['win']})")
        await chef.screenshot(path=SHOT.format('1900'))
        for w in (1400, 1280):
            await chef.set_viewport_size({'width': w, 'height': 1000}); await chef.wait_for_timeout(700)
            g = await f.evaluate(GEO)
            check(not g['scroll'] and g['z'] < 1, f"{w} px: Monat passt (Zoom {g['z']})")
        await chef.screenshot(path=SHOT.format('1280'))
        await chef.set_viewport_size({'width': 1600, 'height': 1000}); await chef.wait_for_timeout(700)
        z0 = (await f.evaluate(GEO))['z']
        # Größer
        await f.click('.pl-zoom-in'); await chef.wait_for_timeout(300)
        g = await f.evaluate(GEO)
        check(g['z'] > z0 and g['fit'] == 'false', f"+ macht größer ({z0} → {g['z']})")
        for _ in range(6):
            if (await f.evaluate(GEO))['z'] >= 1.5: break
            await f.click('.pl-zoom-in'); await chef.wait_for_timeout(150)
        g = await f.evaluate(GEO)
        check(g['z'] >= 1.3 and g['scroll'] and g['label'] == str(round(g['z'] * 100)) + ' %', f"Stark vergrößert: seitlich scrollbar, Anzeige {g['label']}")
        # Klick auf eine Zelle im Zoom trifft genau diese Zelle; Kürzel per Taste
        td = f.locator('tr.srow[data-s="1"] td.c').nth(9)
        await td.scroll_into_view_if_needed(); await td.click(); await chef.wait_for_timeout(300)
        same = await f.evaluate("(() => { const a = document.querySelector('td.c.kf'), b = document.querySelectorAll('tr.srow[data-s=\"1\"] td.c')[9]; return a === b; })()")
        check(same, "Gezoomt: Klick markiert genau die angeklickte Zelle")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(200)
        # gemerkt nach Neuzeichnen
        await f.evaluate("location.hash = '#/kalender'"); await chef.wait_for_timeout(600)
        await f.evaluate("location.hash = '#/planer?m=2026-03'"); await chef.wait_for_timeout(1000)
        check((await f.evaluate(GEO))['z'] == g['z'], "Zoom bleibt gemerkt")
        # Strg + Mausrad
        await f.locator('.pl-wrap').hover()
        await chef.keyboard.down('Control'); await chef.mouse.wheel(0, 200); await chef.keyboard.up('Control'); await chef.wait_for_timeout(300)
        check((await f.evaluate(GEO))['z'] < g['z'], "Strg + Mausrad nach unten: kleiner")
        await chef.screenshot(path=SHOT.format('zoom'))
        # zurück auf ganzen Monat
        await f.click('.pl-zoom-fit'); await chef.wait_for_timeout(300)
        g = await f.evaluate(GEO)
        check(g['fit'] == 'true' and not g['scroll'], "↔ Ganzer Monat: wieder alles sichtbar")
        # kleinste/größte Stufe
        for _ in range(12): await f.click('.pl-zoom-out')
        check((await f.evaluate(GEO))['z'] == 0.55, "Kleinste Stufe 55 %")
        for _ in range(14): await f.click('.pl-zoom-in')
        check((await f.evaluate(GEO))['z'] == 2, "Größte Stufe 200 %")
        await f.click('.pl-zoom-fit')
        # Quartal: ganzer Monat gilt nur im Monat → 100 %
        await f.evaluate("location.hash = '#/planer?m=2026-03&mode=quarter'"); await chef.wait_for_timeout(1200)
        check((await f.evaluate(GEO))['z'] == 1, "Quartal: 100 %")
        check(not errs, f"Keine JS-Fehler {errs[:3]}")
        await b.close()

asyncio.run(main())
print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')
