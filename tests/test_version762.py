"""Version 7.62 – Geschwindigkeit (Urlaubsdaten werden nicht bei jedem Aufruf neu aufbereitet), Zurück-Pfeil in den Einstellungen
geht genau einen Schritt zurück, Planer: Fadenkreuz (Zeile + Spalte markieren), Urlaub aus dem Urlaubskalender im Planer ändern/löschen
mit Rückfrage, „ul“ zählt in der Mail nicht als Urlaubstag, Eintrage-Fenster verschiebbar + Schnellwahl Urlaub/Krank,
↶ Rückgängig / ↷ Wiederholen im Planer, Notdienst-Spalte in der Farbe des Apothekers (Farbe je Apotheker einstellbar).
Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v762_{}.png')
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
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.67', "Version 7.62")

        # ================= 1. Zurück-Pfeil in den Einstellungen: genau ein Schritt =================
        lab = lambda: pg.evaluate("[document.getElementById('setBackBtn').textContent.trim(), setSec]")
        await pg.evaluate("setView('areas')"); await pg.evaluate("openSettings('home')"); await pg.wait_for_timeout(300)
        l0 = await lab()
        await pg.click('.settile[data-th="secu"]'); await pg.wait_for_timeout(250)
        await pg.click('.setsec[data-go="rights"]'); await pg.wait_for_timeout(250)
        await pg.evaluate("goSec('pin')"); await pg.wait_for_timeout(250)
        l1 = await lab()
        check(l1[1] == 'pin' and 'Zurück zu' in l1[0] and 'Berechtigungen' in l1[0], f"Zurück-Knopf nennt den vorigen Schritt {l1}")
        steps = []
        for _ in range(4):
            await pg.click('#setBackBtn'); await pg.wait_for_timeout(250)
            v = await pg.evaluate("view")
            steps.append(v if v != 'settings' else (await lab())[1])
        check(steps == ['rights', 'th_secu', 'home', 'areas'], f"Jeder Klick geht genau einen Schritt zurück, zuletzt in den Reiter davor {steps}")
        check('schließen' in l0[0], f"Auf der Übersicht: „✕ Einstellungen schließen“ (ab 7.63) {l0}")
        await pg.evaluate("setView('cal')")

        # Arbeitstage ab morgen (Mo–Fr, kein Feiertag), alle im selben Monat
        W = await pg.evaluate("""(() => { for (let k = 1; k < 160; k++) { const o = [], m0 = isoFromDnum(dnum(today()) + k).slice(0, 7);
            for (let i = k; i < k + 40; i++) { const d = isoFromDnum(dnum(today()) + i); if (d.slice(0, 7) !== m0) break; if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); }
            if (o.length >= 12) return o; } })()""")
        D1, D2, D3, D5, D6, D7, D8, D10 = W[0], W[1], W[2], W[4], W[5], W[6], W[7], W[9]
        Y = int(D1[:4])
        await pg.evaluate("""(async a => { const [D2, D3, D5, D6, D7, D8] = a; await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo', mail: 'anna@example.org'}, {name: 'Bea Apo', short: 'BA', grp: 'apo'},
            {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Max Masse', short: 'MM', grp: 'pta'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = i < 5 ? [1, 1] : [0, 0];
          x.vac.people = {'Anna Apo': {sched: all}, 'Bea Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Max Masse': {sched: all}};
          const n = Date.now(), dec = (id, who, from, to, ok) => ({id, who, short: '', kind: 'urlaub', from, to, prio: 'normal', seenAt: n, decidedAt: n, ok, no: [], createdAt: n});
          x.vac.chg = [];
          x.vac.reqs = [dec('vm1', 'Anna Apo', D5, D6, [D5, D6]), dec('vm2', 'Bea Apo', D2, D3, [D2, D3]), dec('vm3', 'Anna Apo', D7, D8, [D7, D8])];
          // viele Anträge (Geschwindigkeit): 300 einzelne Tage über zwei Jahre
          for (let i = 0; i < 300; i++) { const d = isoFromDnum(dnum(today()) - 300 + i * 2); if (wdIdx(d) < 5) x.vac.reqs.push(dec('vx' + i, 'Max Masse', d, d, [d])); }
        }); })""", [D2, D3, D5, D6, D7, D8])
        same = await pg.evaluate("VC() === VC()")
        check(same, "Urlaubsdaten werden zwischengespeichert (nicht bei jedem Aufruf neu aufbereitet)")
        t = await pg.evaluate("(() => { const t = performance.now(); for (let i = 0; i < 2000; i++) VC(); return performance.now() - t; })()")
        check(t < 50, f"2000 Aufrufe dauern nur {round(t, 1)} ms")

        # Chefkalender: leer, verbunden; Notdienst am D1 mit Anna Apo
        await pg.evaluate("""async (D1) => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js'), SH = await import('/chef/js/core/shared.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.settings.sharedOn = true; s.staff = [];
          s.duties = [{ id: 'nd1', date: D1, pharmacyId: s.pharmacies[0].id, typeId: '', hours: null, apoId: SH.sharedStaffId('Anna Apo'), ptaId: '', driverId: '', note: '' }];
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""", D1)
        await pg.click('#tabChef')
        f = await wait_fr(pg, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(pg, '.topbar .back-personal')
        fe = lambda js: f.evaluate(js)
        ok = await until(fe, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 4)()")
        check(ok, "Verbunden: vier Mitarbeiter aus 👥 im Chefkalender")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(700)
        if await f.evaluate("document.querySelector('.topbar select[aria-label=\"Jahr\"]').value") != D1[:4]:
            await f.select_option('.topbar select[aria-label="Jahr"]', D1[:4]); await pg.wait_for_timeout(900)
        await until(fe, "document.querySelectorAll('td.shv').length >= 6")
        ms = await f.evaluate("+document.querySelector('.pl-wrap').dataset.renderMs")
        check(ms < 2000, f"Planer zeichnet schnell ({ms} ms, mit über 200 Urlaubsanträgen)")

        async def cell(name, iso):
            c = await f.evaluate(CELL, [name, iso])
            return f.locator(f'tr.srow[data-s="{c["s"]}"] td.c').nth(c['i'])
        async def ent(name, iso):
            return await f.evaluate(f"(async () => ({STORE}.get().entries[{json.dumps(ID[name])}] || {{}})['{iso}'] || null)()")
        req = lambda rid: pg.evaluate("id => { const r = VC().reqs.find(x => x.id === id); return r ? r.ok : null; }", rid)
        di = int(D2[8:]) - 1

        # ================= 2. Fadenkreuz =================
        row = f.locator('tr.srow', has=f.locator('.pn-t', has_text='Pia Pta')).locator('th.pn')
        check(await row.locator('.pn-open').count() == 1, "Neben dem Namen steht 👤 (Mitarbeiter-Daten öffnen)")
        await row.click(position={'x': 20, 'y': 8}); await pg.wait_for_timeout(200)
        x = await f.evaluate("[...document.querySelectorAll('tr.srow.xr .pn-t')].map(e => e.textContent)")
        check(x == ['Pia Pta'], f"Klick auf den Namen markiert die ganze Zeile {x}")
        check(cframe(pg) and '#/planer' in (await f.evaluate("location.hash")), "… und bleibt im Planer (öffnet nicht die Mitarbeiter-Daten)")
        await f.locator('tr.r-date td.dh').nth(di).click(); await pg.wait_for_timeout(200)
        c = await f.evaluate(f"[document.querySelectorAll('.pl-table .xc').length, document.querySelectorAll('tr.srow td.c.xc').length, document.querySelectorAll('tr.srow').length, !!document.querySelector('tr.srow.xr td.xx'), document.querySelector('tr.r-date td.dh.xc')?.textContent]")
        check(c[1] == c[2] and c[0] > c[2] and c[3] and c[4].startswith(str(int(D2[8:]))), f"Klick auf das Datum markiert die ganze Spalte, Kreuzung hervorgehoben {c}")
        await pg.screenshot(path=SHOT.format('fadenkreuz'))
        await f.locator('tr.r-wd td').nth(di).click(); await pg.wait_for_timeout(200)
        check(await f.locator('.pl-table .xc').count() == 0 and await f.locator('tr.srow.xr').count() == 1, "Noch einmal auf den Tag klicken: Spalte wieder aus, Zeile bleibt")
        await f.locator('tr.srow', has=f.locator('.pn-t', has_text='Bea Apo')).locator('th.pn').click(position={'x': 20, 'y': 8}); await pg.wait_for_timeout(200)
        x = await f.evaluate("[...document.querySelectorAll('tr.srow.xr .pn-t')].map(e => e.textContent)")
        check(x == ['Bea Apo'], f"Anderen Namen anklicken: die Markierung wechselt {x}")
        await f.locator('tr.srow', has=f.locator('.pn-t', has_text='Bea Apo')).locator('th.pn').click(position={'x': 20, 'y': 8}); await pg.wait_for_timeout(200)
        check(await f.locator('tr.srow.xr').count() == 0, "Denselben Namen noch einmal: Markierung aus")

        # ================= 3. Notdienst deutlich, Farbe je Apotheker =================
        i1 = int(D1[8:]) - 1
        nd = await f.evaluate(f"(() => {{ const d = document.querySelectorAll('tr.r-date td.dh')[{i1}]; return [d.classList.contains('ndc'), d.style.getPropertyValue('--ndc'), document.querySelectorAll('tr.srow td.c.ndc').length, document.querySelectorAll('tr.srow').length]; }})()")
        check(nd[0] and nd[1] and nd[2] == nd[3], f"Notdienst-Tag: ganze Spalte in der Farbe des Apothekers {nd}")
        anna = await cell('Anna Apo', D1)
        check('nda' in (await anna.get_attribute('class')), "Die Zelle des Notdienst-Apothekers ist zusätzlich ganz in seiner Farbe")
        bg = await anna.evaluate("e => getComputedStyle(e).backgroundColor")
        await pg.screenshot(path=SHOT.format('notdienst'))
        await f.evaluate("location.hash = '#/notdienste?tab=stunden'"); await pg.wait_for_timeout(900)
        rowc = f.locator(f'.dut-col-row[data-id="{ID["Anna Apo"]}"]')
        check(await rowc.count() == 1, "⚙️ Notdienst-Arten: Karte „🎨 Farben im Planer“ mit den Apothekern")
        await rowc.locator('.dut-col-sw[title="#16a34a"]').click(); await pg.wait_for_timeout(500)
        dc = await f.evaluate(f"(async () => {STORE}.get().settings.dutyColors)()")
        check(dc == {ID['Anna Apo']: '#16a34a'}, f"Farbe gespeichert {dc}")
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(900)
        col = await f.evaluate(f"document.querySelectorAll('tr.r-date td.dh')[{i1}].style.getPropertyValue('--ndc')")
        check(col == '#16a34a', f"Planer benutzt die neue Farbe ({col})")

        # ================= 4. ↶ Rückgängig / ↷ Wiederholen =================
        ub = f.locator('.pl-undo-b')
        check(await ub.count() == 1 and await f.locator('.pl-redo-b').count() == 1, "Knöpfe ↶ Rückgängig und ↷ Wiederholen im Planer")
        check('Notdienst-Farbe' in (await ub.get_attribute('title')), f"Hinweis nennt, was rückgängig gemacht wird ({await ub.get_attribute('title')})")
        await ub.click(); await pg.wait_for_timeout(600)
        dc = await f.evaluate(f"(async () => {STORE}.get().settings.dutyColors || {{}})()")
        check(dc == {}, f"↶ macht die letzte Änderung rückgängig {dc}")
        await f.locator('.pl-redo-b').click(); await pg.wait_for_timeout(600)
        dc = await f.evaluate(f"(async () => {STORE}.get().settings.dutyColors || {{}})()")
        check(dc == {ID['Anna Apo']: '#16a34a'}, f"↷ stellt sie wieder her {dc}")

        # ================= 5. Eintrage-Fenster: verschiebbar, Schnellwahl =================
        await (await cell('Pia Pta', D1)).dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 1, "Klick auf ein Feld öffnet das Eintrage-Fenster")
        q = await f.evaluate("[...document.querySelectorAll('.cd-qc')].map(b => b.dataset.code)")
        check(q[:2] == ['u', 'k'], f"Schnellwahl 🏖️ Urlaub und 🤒 Krank oben im Fenster {q}")
        hb = await f.locator('.cd-modal .modal-head h2').bounding_box()
        fb = await pg.evaluate("(() => { const r = document.getElementById('chefFrame').getBoundingClientRect(); return [r.left, r.top]; })()")
        x0, y0 = fb[0] + hb['x'] + 20, fb[1] + hb['y'] + 8
        await pg.mouse.move(x0, y0); await pg.mouse.down(); await pg.mouse.move(x0 - 150, y0 + 60, steps=8); await pg.mouse.up(); await pg.wait_for_timeout(200)
        pos = await f.evaluate("document.querySelector('.cd-modal').dataset.pos")
        check(pos == '-150,60', f"Fenster lässt sich an der oberen Leiste verschieben ({pos})")
        await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(300)
        await (await cell('Pia Pta', D1)).dblclick(); await pg.wait_for_timeout(400)
        pos = await f.evaluate("document.querySelector('.cd-modal').dataset.pos")
        check(pos == '-150,60', f"… und öffnet beim nächsten Mal an derselben Stelle ({pos})")
        await f.click('.cd-qc[data-code=u]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(500)
        check(await f.locator('.cd-modal').count() == 0 and (await ent('Pia Pta', D1) or {}).get('code') == 'u', "Schnellwahl „Urlaub“: ein Klick trägt ein und schließt")

        # ================= 6. Urlaub aus dem Urlaubskalender im Planer ändern =================
        await (await cell('Anna Apo', D5)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code=k]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(400)
        ask = f.locator('.vac-ask')
        check(await ask.count() == 1, "Änderung an Urlaub aus dem Urlaubskalender: Rückfrage „Auch im Urlaubskalender ändern?“")
        btns = await f.evaluate("[...document.querySelectorAll('.modal-actions .btn')].map(b => b.textContent.trim())")
        check(btns == ['Abbrechen', 'Nur im Planer', 'Ja, auch im Urlaubskalender'], f"Knöpfe {btns}")
        await pg.screenshot(path=SHOT.format('rueckfrage'))
        await f.click('.modal-actions .btn:has-text("Ja, auch im Urlaubskalender")'); await pg.wait_for_timeout(800)
        ok = await until(lambda js: pg.evaluate(js), f"(() => {{ const r = VC().reqs.find(x => x.id === 'vm1'); return r && r.ok.join() === '{D6}'; }})()")
        check(ok, f"Im Urlaubskalender ist nur dieser Tag aus dem Antrag genommen, der andere bleibt genehmigt ({await req('vm1')})")
        check((await ent('Anna Apo', D5) or {}).get('code') == 'k', "Im Planer steht jetzt „k“")
        chg = await pg.evaluate("VC().chg.map(c => [c.who, c.days.join(), c.del])")
        check(chg == [['Anna Apo', D5, False]], f"Meldung für den Mitarbeiter gespeichert {chg}")
        mine = await pg.evaluate("(() => { const r0 = role; role = 'hv'; vacUser = 'Anna Apo'; try { return [vacChgMine().length, vacMsgCount(), vacMineHtml().includes('vom Chef-Büro geändert')]; } finally { role = r0; vacUser = ''; } })()")
        check(mine[0] == 1 and mine[1] >= 1 and mine[2], f"Anna sieht unter „📬 Meine Meldungen“, dass ihr Urlaub geändert wurde {mine}")
        # „Nur im Planer“
        await until(fe, "true", 2500)
        await (await cell('Anna Apo', D6)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code=k]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(400)
        await f.click('.modal-actions .btn:has-text("Nur im Planer")'); await pg.wait_for_timeout(700)
        check(await req('vm1') == [D6] and (await ent('Anna Apo', D6) or {}).get('code') == 'k', "„Nur im Planer“: Urlaubskalender bleibt, im Planer steht das eigene Kürzel")
        # Löschen mit Entf: Abbrechen, dann Ja
        await (await cell('Bea Apo', D2)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(300)
        await f.press('.pl-wrap', 'Delete'); await pg.wait_for_timeout(400)
        btns = await f.evaluate("[...document.querySelectorAll('.modal-actions .btn')].map(b => b.textContent.trim())")
        check(btns == ['Abbrechen', 'Ja, im Urlaubskalender löschen'], f"Löschen (Entf) fragt nach {btns}")
        await f.click('.modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(500)
        check(await req('vm2') == [D2, D3], "Abbrechen ändert nichts")
        await f.press('.pl-wrap', 'Delete'); await pg.wait_for_timeout(400)
        await f.click('.modal-actions .btn:has-text("Ja, im Urlaubskalender löschen")'); await pg.wait_for_timeout(800)
        ok = await until(lambda js: pg.evaluate(js), f"(() => {{ const r = VC().reqs.find(x => x.id === 'vm2'); return r && r.ok.join() === '{D3}'; }})()")
        check(ok, f"„Ja“: der Tag ist aus dem Antrag gelöscht ({await req('vm2')})")
        ok = await until(fe, f"(() => {{ const c = {json.dumps(await f.evaluate(CELL, ['Bea Apo', D2]))}; const td = document.querySelector(`tr.srow[data-s=\"${{c.s}}\"]`).cells[c.i + 1]; return !td.classList.contains('shv'); }})()")
        check(ok, "… und verschwindet im Planer")
        await (await cell('Bea Apo', D3)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-modal .modal-actions .btn:has-text("Eintrag löschen")'); await pg.wait_for_timeout(400)
        await f.click('.modal-actions .btn:has-text("Ja, im Urlaubskalender löschen")'); await pg.wait_for_timeout(800)
        ok = await until(lambda js: pg.evaluate(js), "!VC().reqs.some(x => x.id === 'vm2')")
        check(ok, "Letzter Tag gelöscht (🗑 Eintrag löschen): der Antrag ist ganz weg")
        chg = await pg.evaluate("VC().chg.filter(c => c.who === 'Bea Apo').map(c => c.del)")
        check(chg == [False, True], f"Bea bekommt zwei Meldungen (zuletzt „ganz herausgenommen“) {chg}")

        # ================= 7. „ul“ (Urlaub ohne Berechnung) in der Mail =================
        await f.evaluate(f"(async () => {STORE}.update(d => {{ d.entries ||= {{}}; (d.entries[{json.dumps(ID['Anna Apo'])}] ||= {{}})['{D7}'] = {{ code: 'ul' }}; (d.entries[{json.dumps(ID['Anna Apo'])}])['{D10}'] = {{ code: 'ul' }}; }}, 'ul'))()")
        await pg.wait_for_timeout(600)
        m = await pg.evaluate("vacMailText(VC().reqs.find(x => x.id === 'vm3')).body")
        check('Urlaub ohne Berechnung (zählt nicht als Urlaubstag)' in m and '(1 Tag)' in m and '(2 Tage)' not in m, f"Mail: ul-Tag steht extra und zählt nicht als Urlaubstag ({m.splitlines()[4:6]})")
        ok = await until(lambda js: pg.evaluate(js), f"VC().reqs.some(r => r.fromChef && r.who === 'Anna Apo' && r.ok.includes('{D10}') && r.unpaid)", 10000)
        check(ok, "„ul“ aus dem Planer kommt im Urlaubskalender als „ohne Berechnung“ an")
        w = await pg.evaluate(f"(() => {{ const r = VC().reqs.find(r => r.fromChef && r.ok.includes('{D10}')); return [vacW(r), vacDaysTxt(r, 1)]; }})()")
        check(w == [0, '1 Tag ohne Berechnung'], f"… zählt dort nicht als Urlaubstag {w}")

        # ================= 8. Anleitung =================
        g = await pg.evaluate("GUIDE().flatMap(t => t.s.map(x => x[0]))")
        need = ['🎯 Zeile und Spalte markieren (Fadenkreuz)', '↶ Rückgängig und ↷ Wiederholen', '✏️ Urlaub im Planer ändern – auch im Urlaubskalender?', '🚑 Notdienst im Arbeitsplaner (Farbe je Apotheker)', '🏖️ Urlaub ohne Berechnung („ul“) in der E-Mail']
        check(all(n in g for n in need), f"Anleitung: neue Abschnitte {[n for n in need if n not in g]}")
        gt = await pg.evaluate("JSON.stringify(GUIDE())")
        check('genau einen Schritt' in gt and 'Schnellauswahl' in gt and 'vom Chef-Büro geändert' in gt, "Anleitung: Zurück-Knopf, Schnellwahl und Meldung beim Mitarbeiter erklärt")

        check(not [e for e in errs if 'favicon' not in e], f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()

asyncio.run(main())
