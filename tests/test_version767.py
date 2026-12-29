"""Version 7.67 – Monatsnotiz wie in Word (fett, Farbe, Textmarker, Listen), Verweise Planer ↔ Monatsnotiz, Monatsnotiz im Chefkalender als Karte, großer Monatsname im Planer. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v767_{}.png')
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
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.67', "Version 7.67")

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
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt767', savedAt: new Date().toISOString() }) });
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


        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(700)
        if await f.evaluate("document.querySelector('.topbar select[aria-label=\"Jahr\"]').value") != D1[:4]:
            await f.select_option('.topbar select[aria-label="Jahr"]', D1[:4]); await pg.wait_for_timeout(900)
        await until(fe, "document.querySelectorAll('tr.srow').length >= 5")
        async def cell(name, iso):
            c = await f.evaluate(CELL, [name, iso])
            return f.locator(f'tr.srow[data-s="{c["s"]}"] td.c').nth(c['i'])
        YM = D1[:7]
        MON = await pg.evaluate(f"['Januar','Februar','März','April','Mai','Juni','Juli','August','September','Oktober','November','Dezember'][{int(YM[5:])} - 1]")

        # ================= 1. Großer Monatsname =================
        bm = await f.evaluate("(() => { const t = document.querySelector('.pl-bigmon .pl-title'); const cs = getComputedStyle(t); return [t.textContent, parseFloat(cs.fontSize), document.querySelectorAll('.pl-bigmon .pl-bm-b').length]; })()")
        check(MON in bm[0] and bm[1] >= 28 and bm[2] == 2, f"Großer Monatsname über der Tabelle mit ‹ › {bm}")
        await f.click('.pl-bigmon .pl-bm-b >> nth=1'); await pg.wait_for_timeout(700)
        t2 = await f.evaluate("document.querySelector('.pl-bigmon .pl-title').textContent")
        check(t2 != bm[0], f"› blättert einen Monat weiter ({t2})")
        await f.click('.pl-bigmon .pl-bm-b >> nth=0'); await pg.wait_for_timeout(700)
        check(await f.evaluate("document.querySelector('.pl-bigmon .pl-title').textContent") == bm[0], "‹ zurück")

        # ================= 2. Formatieren wie in Word =================
        ed = f.locator('.pl-note .mn-ed')
        check(await ed.count() == 1 and await f.locator('.pl-note .mn-bar .mn-bold').count() == 1, "Monatsnotiz mit Werkzeugleiste (Fett …)")
        await ed.click(); await pg.keyboard.type('Inventur ')
        await f.click('.pl-note .mn-bold'); await pg.keyboard.type('wichtig')
        await f.click('.pl-note .mn-bold'); await pg.keyboard.type(' und ')
        await f.click('.pl-note .mn-sw.mn-fg[data-c="#dc2626"]'); await pg.keyboard.type('rot')
        await f.click('.pl-note .mn-sw.mn-fg[data-c="#111827"]'); await pg.keyboard.type(' ')
        await f.click('.pl-note .mn-sw.mn-hl[data-c="#fef08a"]'); await pg.keyboard.type('markiert')
        await f.click('.pl-note .mn-sw.mn-hl[data-c=""]')
        await pg.keyboard.press('Enter'); await f.click('.pl-note .mn-ul'); await pg.keyboard.type('Punkt eins')
        await f.click('.pl-bigmon .pl-title'); await pg.wait_for_timeout(700)   # Feld verlassen = speichern
        st = await f.evaluate(f"(async () => {{ const s = {STORE}.get(); return [s.monthNotes['{YM}'] || '', (s.monthNotesRich || {{}})['{YM}'] || null]; }})()")
        html = (st[1] or {}).get('html', '')
        check('Inventur wichtig und rot markiert' in st[0] and 'Punkt eins' in st[0], f"Reiner Text weiter in monthNotes (für ältere Stände/Druck) {st[0]!r}")
        check(st[1] and st[1]['text'] == st[0], "Formatierte Fassung in monthNotesRich, passt zum Text")
        check(('font-weight' in html or '<b>' in html) and 'wichtig' in html, f"Fett gespeichert {html[:300]}")
        check('color' in html and ('220, 38, 38' in html or 'dc2626' in html), "Rote Schrift gespeichert")
        check('background-color' in html and ('254, 240, 138' in html or 'fef08a' in html), "Textmarker gelb gespeichert")
        check('<ul>' in html and '<li>' in html, "Aufzählung gespeichert")
        check('Punkt eins' in html and 'background-color' not in html.split('Punkt eins')[0].split('<li>')[-1], "„✕ Kein Textmarker“ beendet den Marker beim Weiterschreiben")
        # Säubern: nichts Gefährliches
        M = "(await import('./js/ui/month-note.js'))"
        z = await f.evaluate(f"""(async () => {M}.sanitize('<img src=x onerror=alert(1)><script>x()</script><b onclick="y()">F</b><a href="javascript:1">L</a><a class="mn-ref" data-d="bad">R</a><span style="color:red;position:fixed">S</span>'))()""")
        check('onerror' not in z and '<script' not in z and 'onclick' not in z and 'javascript' not in z and 'position' not in z and '<img' not in z and 'mn-ref' not in z and '<b>F</b>' in z, f"Säubern lässt nur Erlaubtes durch {z}")

        # ================= 3. Verweis Planer → Monatsnotiz =================
        await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal .cd-ref').count() == 1, "Fenster hat „📝 In Monatsnotiz verweisen“")
        await f.click('.cd-modal .cd-ref'); await pg.wait_for_timeout(900)
        refs = await f.evaluate("[...document.querySelectorAll('.pl-note a.mn-ref')].map(a => [a.dataset.d, a.dataset.s || '', a.textContent])")
        check(len(refs) == 1 and refs[0][0] == D2 and refs[0][1] == ID['Pia Pta'] and 'Pia Pta' in refs[0][2], f"Verweis in der Notiz: Tag + Person {refs}")
        foc = await f.evaluate("document.activeElement?.classList.contains('mn-ed')")
        check(foc, "Cursor steht danach in der Notiz (Text dahinter schreiben)")
        await pg.keyboard.type('Zahnarzt ab 10 Uhr')
        await f.click('.pl-bigmon .pl-title'); await pg.wait_for_timeout(700)
        t = await f.evaluate(f"(async () => {STORE}.get().monthNotes['{YM}'])()")
        check('Pia Pta Zahnarzt ab 10 Uhr' in t, f"Text hinter dem Verweis gespeichert {t!r}")
        check(await (await cell('Pia Pta', D2)).locator('.mnr').count() == 1, "Im Planer steht 📝 am Feld")
        # ganzer Tag über die Zeile „Info“
        i4 = int(D4[8:]) - 1
        await f.locator(f'td.nh[data-i="{i4}"]').click(); await pg.wait_for_timeout(400)
        await f.click('.dn-ref'); await pg.wait_for_timeout(900)
        refs = await f.evaluate("[...document.querySelectorAll('.pl-note a.mn-ref')].map(a => [a.dataset.d, a.dataset.s || ''])")
        check([D4, ''] in refs, f"Verweis auf den ganzen Tag über die Zeile „Info“ {refs}")
        check(await f.evaluate(f"document.querySelector('tr.r-date').cells[{i4 + 1}].querySelectorAll('.mnr').length") == 1, "📝 am Datum")
        await f.click('.pl-bigmon .pl-title'); await pg.wait_for_timeout(500)
        # nochmal derselbe Verweis: kein Doppelter
        await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-modal .cd-ref'); await pg.wait_for_timeout(700)
        check(await f.locator('.pl-note a.mn-ref').count() == 2, "Gleichen Verweis nicht doppelt einfügen")

        # ================= 4. Sprung: 📝 → Notiz, 📍 → Planer =================
        await f.evaluate("window.scrollTo(0, 0)")
        await pg.wait_for_timeout(2600); await (await cell('Pia Pta', D2)).locator('.mnr').click(); await pg.wait_for_timeout(500)
        fl = await f.evaluate(f"[...document.querySelectorAll('.pl-note a.mn-ref.mn-flash')].map(a => a.dataset.d)")
        check(fl == [D2], f"Klick auf 📝 hebt den Verweis in der Monatsnotiz hervor {fl}")
        await f.locator(f'.pl-note a.mn-ref[data-d="{D2}"]').click(); await pg.wait_for_timeout(900)
        j = await f.evaluate("[!!document.querySelector('td.jx'), document.querySelector('td.jx')?.closest('tr')?.querySelector('.pn-t')?.textContent, document.querySelectorAll('td.jc').length > 3]")
        check(j[0] and j[1] == 'Pia Pta' and j[2], f"Klick auf 📍 springt in den Planer und markiert Tag und Feld {j}")
        await pg.screenshot(path=SHOT.format('planer'))
        pr = await f.evaluate("[...document.querySelectorAll('.pl-note .mn-bar [aria-pressed=true]')].length")
        check(pr == 0, f"Außerhalb der Notiz ist kein Format-Knopf gedrückt ({pr})")

        # ================= 5. Chefkalender zeigt dieselbe Notiz =================
        await f.evaluate(f"location.hash = '#/kalender?view=month&d={D1}'"); await pg.wait_for_timeout(900)
        c = await f.evaluate("(() => { const c = document.querySelector('section.cal-mn'); return c ? [c.querySelector('h2').textContent, c.querySelectorAll('a.mn-ref').length, !!c.querySelector('.mn-ed b, .mn-ed [style*=\"font-weight\"]')] : null; })()")
        check(c and MON in c[0] and c[1] == 2 and c[2], f"Chefkalender (Monat): große Karte mit derselben Notiz, formatiert {c}")
        await pg.screenshot(path=SHOT.format('chefkalender'))
        await f.locator('section.cal-mn .mn-ed').click(); await pg.keyboard.press('Control+End'); await pg.keyboard.type(' Ergänzt im Kalender')
        await f.click('.cal-title'); await pg.wait_for_timeout(700)
        t = await f.evaluate(f"(async () => {STORE}.get().monthNotes['{YM}'])()")
        check(t.endswith('Ergänzt im Kalender'), f"Im Chefkalender bearbeitbar {t[-40:]!r}")
        await f.locator(f'section.cal-mn a.mn-ref[data-d="{D4}"]').click(); await pg.wait_for_timeout(1200)
        h_ = await f.evaluate("[location.hash, document.querySelectorAll('td.jc').length > 3]")
        check(h_[0].startswith('#/planer') and h_[1], f"📍 im Chefkalender springt in den Planer {h_}")
        # Woche: zum Aufklappen
        await f.evaluate(f"location.hash = '#/kalender?view=week&d={D1}'"); await pg.wait_for_timeout(900)
        d = f.locator('details.cal-mn-fold')
        check(await d.count() == 1 and 'Inventur' in await d.inner_text(), "Woche: Monatsnotiz zum Aufklappen")
        await d.locator('summary').click(); await pg.wait_for_timeout(300)
        check(await d.locator('.mn-ed a.mn-ref').count() == 2, "… aufgeklappt mit Verweisen")
        # leerer Monat
        nx = await pg.evaluate(f"isoFromDnum(dnum('{YM}-01') + 40).slice(0, 7)")
        await f.evaluate(f"location.hash = '#/kalender?view=month&d={nx}-05'"); await pg.wait_for_timeout(900)
        check(await f.locator('.cal-mn-empty .cal-mn-new').count() == 1, "Leerer Monat: „＋ Monatsnotiz schreiben“")
        await f.click('.cal-mn-new'); await pg.wait_for_timeout(500)
        check(await f.locator('section.cal-mn .mn-ed').count() == 1 and await f.evaluate("document.activeElement?.classList.contains('mn-ed')"), "… öffnet die Karte zum Schreiben")
        await f.click('.cal-title'); await pg.wait_for_timeout(300)

        # ================= 6. Rückwärtskompatibel =================
        await f.evaluate(f"""(async () => {STORE}.update(d => {{ d.monthNotes['{nx}'] = 'Alter Text\\nZeile 2'; }}, 'x'))()"""); await pg.wait_for_timeout(600)
        z = await f.evaluate(f"""(async () => {M}.noteHtml({STORE}.get(), '{nx}'))()""")
        check(z == '<p>Alter Text</p><p>Zeile 2</p>', f"Reiner Text (ältere Stände) wird als Absätze gezeigt {z}")
        await f.evaluate(f"""(async () => {STORE}.update(d => {{ d.monthNotes['{YM}'] = 'Von älterem Programm geändert'; }}, 'x'))()"""); await pg.wait_for_timeout(600)
        z = await f.evaluate(f"""(async () => {M}.noteHtml({STORE}.get(), '{YM}'))()""")
        check(z == '<p>Von älterem Programm geändert</p>', f"Ändert ein älterer Stand den Text, gilt der Text {z}")

        # ================= 7. Anleitung =================
        g = await pg.evaluate("JSON.stringify(GUIDE())")
        for w in ['Monatsnotiz', 'In Monatsnotiz verweisen', 'Textmarker', 'großer Schrift']:
            check(w in g, f"Anleitung erklärt „{w}“")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print('FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
