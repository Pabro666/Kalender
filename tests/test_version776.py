"""Version 7.76 – Mausrad über dem Arbeitsplaner scrollt die Seite weiter (vorher blockierte overscroll-behavior:contain).
Aufbau aus test_version752: Version 7.52 – Chefkalender neu geordnet (Schritt 1): neue Reihenfolge links (ohne Werkzeuge), Arbeitsplaner mit Zeile
„Da gesamt“ statt V-PTA/N-PTA/V-Apo/N-Apo, Chefkalender ohne große Urlaubs-/Krank-Anzeige (nur Besetzung V/N), Reiter
Kalender/Termine/Infos, Leiste „📌 Anstehende Termine“ (Chefkalender und Arbeitsplaner, abhaken, bearbeiten, einklappen),
Rechner umgezogen (Urlaubsanspruch → Überstunden & Urlaube, Notdienst-Vergütung → Notdienstplaner), Soll-Reiter weg.
Ein PC: Chef-Büro (localhost). Nur erfundene Namen."""
import asyncio, json, os, sys, time, urllib.request
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

FS = 'http://localhost:8765/fs/'
DATA = 'Chef-Kalender__chef-kalender-daten.json'
SHOT = os.path.join(HERE, '..', 'screenshot_v776_{}.png')

def fs_get(name):
    try:
        with urllib.request.urlopen(FS + urllib.request.quote(name)) as r: return r.read().decode('utf-8') or None
    except Exception: return None

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
    return fr[0] if fr else None

async def wait_frame(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = cframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

async def until(pg, js, ms=10000, arg=None):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await (pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)): return True
        except Exception: pass
        await pg.wait_for_timeout(250)
    return False

STORE = "(await import('./js/core/store.js'))"
ENGINE = "(await import('./js/core/engine.js'))"
EVIL = 'Ida <img src=x onerror="window.__x=1">'

async def go(f, pg, hash_, ms=700):
    await f.evaluate(f"location.hash = {json.dumps(hash_)}"); await pg.wait_for_timeout(ms)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1600, 'height': 1000})
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.76")

        # Ein Arbeitstag (Mo–Fr, kein Feiertag) in der Zukunft, im selben Monat wie möglich
        W = await chef.evaluate("(() => { const o = []; for (let i = 1; o.length < 10 && i < 90; i++) { const d = isoFromDnum(dnum(today()) + i); if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); } return o; })()")
        D1 = W[0]
        await chef.evaluate("""async () => { await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Bert Apo', short: 'BA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'},
            {name: 'Karl Pka', short: 'KP', grp: 'pka'}, {name: 'Tom Pta', short: 'TP', grp: 'pta'}, {name: 'Zoe Azubi', short: 'ZA', grp: 'sonst'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          const mn = {}, mr = {}; for (let i = 0; i < 6; i++) { mn[i] = [5, 4]; mr[i] = { pta: [3, 2], apo: [1, 1] }; }
          x.vac.min = { sommer: mn, winter: mn }; x.vac.minR = { sommer: mr, winter: mr };
          x.vac.people = {'Anna Apo': {sched: all}, 'Bert Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Karl Pka': {sched: all}, 'Tom Pta': {sched: all}, 'Zoe Azubi': {sched: all}};
        }); }""")
        await sync(chef)

        # ---------- Chefkalender anlegen (Passwort 4711) und verbinden ----------
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.staff = [];
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await chef.click('#tabChef')
        f = await wait_frame(chef, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal')
        check(f is not None, "Chefkalender entsperrt")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.settings.sharedOn = true; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 6)()")
        check(ok, "Verbunden: sechs Mitarbeiter aus 👥")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")

        # ================= Mausrad über dem Planer =================
        await go(f, chef, f'#/planer?m={D1[:7]}', 1200)
        fe = await chef.query_selector('iframe#chefFrame'); bb = await fe.bounding_box()
        check(await f.evaluate("getComputedStyle(document.querySelector('.pl-wrap')).overscrollBehaviorY") == 'auto', "Planer gibt das Mausrad nach oben/unten an die Seite weiter")
        check(await f.evaluate("getComputedStyle(document.querySelector('.pl-wrap')).overscrollBehaviorX") == 'contain', "Seitliches Wischen bleibt im Planer (keine Zurück-Geste)")
        async def wheel_on_planer(dy=300):
            r = await f.evaluate("(() => { const r = document.querySelector('.pl-wrap').getBoundingClientRect(); return [r.left + 300, r.top + Math.min(150, r.height / 2)]; })()")
            await chef.mouse.move(bb['x'] + r[0], bb['y'] + r[1]); await chef.wait_for_timeout(250)
            await chef.mouse.wheel(0, dy); await chef.wait_for_timeout(700)
            return await f.evaluate("[document.scrollingElement.scrollTop, document.querySelector('.pl-wrap').scrollTop]")
        # Der Testbrowser verschluckt den allerersten Mausrad-Schritt (auch außerhalb des Planers) – einmal aufwärmen
        await chef.mouse.move(bb['x'] + 800, bb['y'] + 80); await chef.wait_for_timeout(300); await chef.mouse.wheel(0, 50); await chef.wait_for_timeout(700)
        await f.evaluate("(() => { const d = document.createElement('div'); d.id = 'tSpacer'; d.style.height = '700px'; document.querySelector('.pl-wrap').after(d); })()")   # Seite sicher höher als das Fenster
        # 1) Raster passt ganz ins Fenster → die Seite rollt
        await f.evaluate("document.scrollingElement.scrollTop = 0")
        mx = await f.evaluate("document.scrollingElement.scrollHeight - document.scrollingElement.clientHeight")
        check(mx > 20, f"Seite ist höher als das Fenster ({mx} px zum Scrollen)")
        st = await wheel_on_planer(300)
        check(st[0] > 0, f"Mausrad auf dem Planer: Seite rollt nach unten {st}")
        st = await wheel_on_planer(-300)
        check(st[0] == 0, f"… und wieder nach oben {st}")
        # 2) Raster höher als sein Platz → erst der Planer, an seinem Ende die Seite
        await f.evaluate("document.querySelector('.pl-wrap').style.maxHeight = '160px'")
        await chef.wait_for_timeout(300)
        inner = await f.evaluate("(() => { const w = document.querySelector('.pl-wrap'); return w.scrollHeight - w.clientHeight; })()")
        check(inner > 20, f"Planer hat eigenen Bildlauf ({inner} px)")
        await f.evaluate("document.scrollingElement.scrollTop = 0")
        st = await wheel_on_planer(60)
        check(st[1] > 0 and st[0] == 0, f"Erst rollt der Planer selbst {st}")
        for _ in range(6):
            st = await wheel_on_planer(300)
        check(st[1] >= inner - 2 and st[0] > 200, f"Am Ende des Planers rollt die Seite weiter {st}")
        await f.evaluate("(() => { document.querySelector('.pl-wrap').style.maxHeight = ''; document.getElementById('tSpacer').remove(); document.scrollingElement.scrollTop = 0; })()"); await chef.wait_for_timeout(400)
        # Strg + Mausrad zoomt weiter
        z0 = await f.evaluate("document.querySelector('.pl-zoom-val')?.textContent || ''")
        r = await f.evaluate("(() => { const r = document.querySelector('.pl-wrap').getBoundingClientRect(); return [r.left + 300, r.top + 60]; })()")
        await chef.mouse.move(bb['x'] + r[0], bb['y'] + r[1]); await chef.keyboard.down('Control'); await chef.mouse.wheel(0, -100); await chef.keyboard.up('Control'); await chef.wait_for_timeout(600)
        z1 = await f.evaluate("document.querySelector('.pl-zoom-val')?.textContent || ''")
        check(z0 != z1, f"Strg + Mausrad zoomt weiter ({z0} → {z1})")
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Nach oben und unten scrollen' in g, "Anleitung erklärt das Scrollen im Planer")
        await chef.screenshot(path=SHOT.format('planer'))
        check(not ferrs and not errs, f"Keine JavaScript-Fehler {ferrs[:3]} {errs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')
asyncio.run(main())
