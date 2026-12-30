"""Version 7.66 – Planer: Fenster nur per Doppelklick, Schnellauswahl wählt nur aus (Speichern nötig), gespeicherte Felder leuchten grün auf; Buchstaben-Tippen bleibt. Nur erfundene Namen.
Vorlage: Version 7.65 – Planer: Terminname (steht statt des Kürzels in der Zelle, z. B. „bwl“), Eintrage-Fenster mit Schnellauswahl
Urlaub · Krank · Fortbildung · Frei · Urlaubsanfrage (½ V / ½ N), „Fehlt“ nur noch Vormittag/Nachmittag/Ganzer Tag;
Notizen aus dem Excel-Einlesen werden einmalig Terminnamen; Urlaubsanfrage aus dem Chefkalender = offener Antrag im Urlaubskalender
(dort entscheiden, der Planer passt sich an); Fahrer und Sonstige einklappbar, Warnung „Fahrt nicht ersetzt“; Ereignisse anklicken;
Sprung in den Planer markiert den Tag (und die Zelle) bis zum nächsten Klick. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v766_{}.png')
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

async def until(ev, js, ms=8000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await ev(js): return True
        except Exception: pass
        await asyncio.sleep(0.25)
    return False

CELL = """([name, iso]) => { const tr = [...document.querySelectorAll('tr.srow')].find(t => (t.querySelector('th .pn-t') || {}).textContent === name);
  if (!tr) return null; const d = +iso.slice(8); return { s: tr.dataset.s, i: d - 1 }; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await pg.set_viewport_size({'width': 1600, 'height': 1000})
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.66")

        # Arbeitstage (Mo–Fr, kein Feiertag) im selben Monat, ab morgen
        W = await pg.evaluate("""(() => { for (let k = 1; k < 160; k++) { const o = [], m0 = isoFromDnum(dnum(today()) + k).slice(0, 7);
            for (let i = k; i < k + 40; i++) { const d = isoFromDnum(dnum(today()) + i); if (d.slice(0, 7) !== m0) break; if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); }
            if (o.length >= 14) return o; } })()""")
        D1, D2, D3, D4, D5, D6, D7, D8, D9, D10 = W[:10]
        await pg.evaluate("""async () => { await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'},
            {name: 'Fritz Fahrer', short: 'FF', grp: 'fahrer'}, {name: 'Gerd Fahrer', short: 'GF', grp: 'fahrer'}, {name: 'Sina Sonst', short: 'SS', grp: 'sonst'}];
          x.vac ||= {}; const all = {}, none = {}; for (let i = 0; i < 6; i++) { all[i] = i < 5 ? [1, 1] : [0, 0]; none[i] = [0, 0]; }
          x.vac.people = {'Anna Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Fritz Fahrer': {sched: all}, 'Gerd Fahrer': {sched: none}, 'Sina Sonst': {sched: all}};
          x.vac.reqs = []; x.vac.chg = [];
        }); }""")
        # Chefkalender: verbunden; zwei alte Einträge aus dem Excel-Einlesen („Fehlt“ + Notiz) ohne Terminnamen
        await pg.evaluate("""async ([D3, D4]) => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js'), SH = await import('/chef/js/core/shared.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.settings.sharedOn = true; s.staff = [];
          const a = SH.sharedStaffId('Anna Apo');
          s.entries = { [a]: { [D3]: { code: '-', note: 'bwl' }, [D4]: { code: '-', note: 'Arzttermin am Morgen' } } };
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt766', savedAt: new Date().toISOString() }) });
        }""", [D3, D4])
        await pg.evaluate("localStorage.removeItem('kalchef_pl_fold')")
        await pg.click('#tabChef')
        f = await wait_fr(pg, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(pg, '.topbar .back-personal')
        fe = lambda js: f.evaluate(js)
        ok = await until(fe, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 5)()")
        check(ok, "Verbunden: fünf Mitarbeiter aus 👥 im Chefkalender")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        async def ent(name, iso):
            return await f.evaluate(f"(async () => ({STORE}.get().entries[{json.dumps(ID[name])}] || {{}})['{iso}'] || null)()")

        # ================= 1. Notizen aus dem Excel-Einlesen werden einmalig Terminnamen =================
        ok = await until(fe, f"(async () => !!{STORE}.get().settings.titleFix765)()")
        e3, e4 = await ent('Anna Apo', D3), await ent('Anna Apo', D4)
        check(ok and (e3 or {}).get('title') == 'bwl' and (e3 or {}).get('note') == 'bwl', f"„Fehlt“ + Notiz „bwl“ aus der Excel: jetzt Terminname „bwl“, Notiz bleibt {e3}")
        check('title' not in (e4 or {}), f"Eine selbst geschriebene Notiz wird kein Terminname {e4}")
        M = "(await import('./js/core/model.js'))"
        r = await f.evaluate(f"""(async () => {{ const m = {M}; const s = {{ settings: {{}}, entries: {{ a: {{ x: {{ code: '-', note: 'abc / Rest' }}, y: {{ code: 'u', note: 'bwl' }} }} }} }};
          const n1 = m.importTitleFix(s), n2 = m.importTitleFix(s); return [n1, n2, s.entries.a.x.title || '', s.entries.a.y.title || '']; }})()""")
        check(r == [1, 0, 'abc', ''], f"Umwandlung nur einmal, nur bei „Fehlt“ {r}")

        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(700)
        if await f.evaluate("document.querySelector('.topbar select[aria-label=\"Jahr\"]').value") != D1[:4]:
            await f.select_option('.topbar select[aria-label="Jahr"]', D1[:4]); await pg.wait_for_timeout(2500)   # ab 7.68: nach dem Jahreswechsel zeichnet der Planer noch einmal neu – sonst trifft der Klick das alte Feld
        await until(fe, "document.querySelectorAll('tr.srow').length >= 5")
        async def cell(name, iso):
            c = await f.evaluate(CELL, [name, iso])
            return f.locator(f'tr.srow[data-s="{c["s"]}"] td.c').nth(c['i'])
        t3 = await (await cell('Anna Apo', D3)).inner_text()
        check(t3.strip() == 'bwl', f"Im Planer steht „bwl“ statt „-“ ({t3!r})")

        # ================= 1. Einfacher Klick markiert nur, Doppelklick öffnet =================
        c1 = await cell('Pia Pta', D1)
        await c1.click(); await pg.wait_for_timeout(500)
        check(await f.locator('.cd-modal').count() == 0 and 'sel' in (await c1.get_attribute('class')), "Ein Klick markiert das Feld nur – kein Fenster")
        await c1.dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 1, "Doppelklick öffnet das Fenster „Eintrag bearbeiten“")
        # Schnellauswahl wählt nur aus
        await f.click('.cd-qc[data-code=k]'); await pg.wait_for_timeout(300)
        v = await f.evaluate("[!!document.querySelector('.cd-modal'), document.querySelector('.cd-qc[data-code=k]').getAttribute('aria-pressed'), document.querySelector('.cd-info').textContent, document.querySelector('.cd-save').classList.contains('cd-save-hint')]")
        check(v[0] and v[1] == 'true' and 'Speichern' in v[2] and v[3], f"„Krank“ anklicken: Fenster bleibt offen, Knopf gedrückt, Hinweis „… Speichern“ {v}")
        check(await ent('Pia Pta', D1) is None, "… und noch nichts eingetragen")
        await f.click('.cd-qh[data-code=kv]'); await pg.wait_for_timeout(200)
        pr = await f.evaluate("[...document.querySelectorAll('.cd-qc[aria-pressed=true], .cd-qh[aria-pressed=true]')].map(b => b.dataset.code)")
        check(pr == ['kv'], f"Anderer Knopf: nur dieser ist gedrückt {pr}")
        await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(400)
        check(await ent('Pia Pta', D1) is None, "Abbrechen: nichts eingetragen")
        await c1.dblclick(); await pg.wait_for_timeout(400)
        await f.fill('.cd-modal input.cd-title', 'Arzt')
        await f.click('.cd-qc[data-code=k]'); await pg.wait_for_timeout(200)
        await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(150)
        e = await ent('Pia Pta', D1)
        check((e or {}).get('code') == 'k' and e.get('title') == 'Arzt', f"Erst „💾 Speichern“ trägt ein (mit Terminname) {e}")
        c1 = await cell('Pia Pta', D1)
        fl = await c1.evaluate("e => [e.classList.contains('pl-saved'), getComputedStyle(e).animationName]")
        check(fl == [True, 'plSavedR'], f"Gespeichertes Feld leuchtet grün auf {fl}")
        await pg.screenshot(path=SHOT.format('aufleuchten'))
        await pg.wait_for_timeout(1800)
        check(await f.locator('td.pl-saved').count() == 0, "… und ist nach etwa 1,5 Sekunden wieder normal")
        # Esc
        await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code=u]'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 0 and await ent('Pia Pta', D2) is None, "Esc nach einer Auswahl: nichts eingetragen")

        # ================= 2. Buchstaben-Tippen bleibt =================
        c3 = await cell('Pia Pta', D3)
        await c3.click(); await pg.wait_for_timeout(200)
        await pg.keyboard.press('u'); await pg.wait_for_timeout(900)
        check((await ent('Pia Pta', D3) or {}).get('code') == 'u' and await f.locator('.cd-modal').count() == 0, "Feld anklicken + „u“ tippen: Urlaub sofort eingetragen (wie bisher)")
        check(await f.locator('td.pl-saved').count() == 1, "… und leuchtet grün auf")
        await pg.wait_for_timeout(1700)
        # Ziehen: markiert nur; Buchstabe in alle, Doppelklick öffnet für alle
        a, z = await cell('Anna Apo', D4), await cell('Pia Pta', D5)
        ba, bz = await a.bounding_box(), await z.bounding_box()
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 0 and await f.locator('td.c.sel').count() == 4, "Ziehen markiert 4 Felder, ohne Fenster")
        await (await cell('Anna Apo', D5)).dblclick(); await pg.wait_for_timeout(400)
        t = await f.locator('.cd-head').inner_text()
        check('4 Felder' in t, f"Doppelklick in die Markierung: Fenster für alle 4 ({t.strip()[:30]})")
        await f.click('.cd-qc[data-code=f]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        r = [(await ent(n, d) or {}).get('code') for n in ('Anna Apo', 'Pia Pta') for d in (D4, D5)]
        check(r == ['f'] * 4, f"Speichern trägt „Frei“ in alle 4 ein {r}")
        check(await f.locator('td.pl-saved').count() == 4, "Alle 4 leuchten grün auf")
        await pg.wait_for_timeout(1700)
        a, z = await cell('Anna Apo', D6), await cell('Pia Pta', D7)
        ba, bz = await a.bounding_box(), await z.bounding_box()
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(300)
        await pg.keyboard.press('s'); await pg.wait_for_timeout(1000)
        r = [(await ent(n, d) or {}).get('code') for n in ('Anna Apo', 'Pia Pta') for d in (D6, D7)]
        check(r == ['s'] * 4, f"Markierung + Buchstabe „s“: in alle 4 eingetragen {r}")
        # Doppelklick daneben: nur dieses Feld
        await (await cell('Pia Pta', D9)).dblclick(); await pg.wait_for_timeout(400)
        t = await f.locator('.cd-head').inner_text()
        check('Pia Pta' in t and 'Felder' not in t, f"Doppelklick außerhalb der Markierung: Fenster nur für dieses Feld ({t.strip()[:30]})")
        await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(300)
        # Enter öffnet
        await (await cell('Pia Pta', D9)).click(); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 1, "Enter öffnet das Fenster")
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)

        # ================= 3. Anleitung =================
        g = await pg.evaluate("JSON.stringify(GUIDE())")
        for w in ['Doppelklick auf ein Feld', 'Eingetragen wird immer erst mit', 'grün']:
            check(w in g, f"Anleitung erklärt „{w}“")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print('FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
