"""Version 7.60 – Arbeitsplaner: Eintrage-Fenster (Arbeitet / Fehlt ganz-V-N mit Grund, Über-/Minusstunden, Notiz, Markierung, Speichern),
Mehrfachauswahl „Aufräumen“; Import-Kürzel → „Fehlt“ + Notiz (mit Sicherung); Fahrer als Berufsgruppe (oben, verschiebbar, zählt nicht);
Abweichungen vom Wochenplan (außerplanmäßig / fehlt ohne Grund) im Urlaubskalender; Resturlaub in der Mail strikt aus dem Chefkalender.
Nur erfundene Namen."""
import asyncio, json, os, sys, time, urllib.request
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v760_{}.png')
STORE = "(await import('./js/core/store.js'))"

def fs_list(pre):
    with urllib.request.urlopen('http://localhost:8765/fs/?list=' + urllib.request.quote(pre)) as r: return json.loads(r.read().decode())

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

CELL = """([name, iso]) => { const tr = [...document.querySelectorAll('tr.srow')].find(t => (t.querySelector('th') || {}).textContent.includes(name));
  if (!tr) return null; const d = +iso.slice(8); return { s: tr.dataset.s, i: d - 1 }; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await pg.set_viewport_size({'width': 1600, 'height': 1000})
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.68', "Version 7.60")

        # Arbeitstage im selben Monat (Mo–Fr, kein Feiertag), ab morgen
        W = await pg.evaluate("""(() => { for (let k = 1; k < 120; k++) { const o = [], m0 = isoFromDnum(dnum(today()) + k).slice(0, 7);
            for (let i = k; i < k + 40; i++) { const d = isoFromDnum(dnum(today()) + i); if (d.slice(0, 7) !== m0) break; if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); }
            if (o.length >= 8) return o; } })()""")
        D1, D2, D3, D5, D6 = W[0], W[1], W[2], W[4], W[5]
        await pg.evaluate("""(async a => { const [D5, D6] = a; await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo', mail: 'anna@example.org'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Fritz Fahrer', short: 'FF', grp: 'fahrer'}];
          x.vac ||= {}; const all = {}, vm = {}; for (let i = 0; i < 6; i++) { all[i] = [1, 1]; vm[i] = i < 5 ? [1, 0] : [0, 0]; }
          x.vac.people = {'Anna Apo': {sched: all}, 'Pia Pta': {sched: vm}, 'Fritz Fahrer': {sched: vm}};
          const n = Date.now();
          x.vac.reqs = [{id: 'vm1', who: 'Anna Apo', short: 'AA', kind: 'urlaub', from: D5, to: D6, prio: 'normal', seenAt: n, decidedAt: n, ok: [D5, D6], no: [], createdAt: n}];
        }); })""", [D5, D6])

        # Chefkalender: leer, verbunden, mit einem alten Import-Kürzel „bwl“ (wie bis 7.59 vom Excel-Einlesen angelegt)
        await pg.evaluate("""async (D3) => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js'), SH = await import('/chef/js/core/shared.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.settings.sharedOn = true; s.staff = [];
          s.codes.push({ id: 'bwl', label: 'Import: bwl', group: 'Sonstiges', absent: 'full', color: '#fde68a', text: '#1f2937', system: false });
          s.entries = { [SH.sharedStaffId('Anna Apo')]: { [D3]: { code: 'bwl', hours: -1 } } };
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""", D3)
        await pg.click('#tabChef')
        f = await wait_fr(pg, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(pg, '.topbar .back-personal')
        fe = lambda js: f.evaluate(js)
        ok = await until(fe, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 3)()")
        check(ok, "Verbunden: drei Mitarbeiter aus 👥 im Chefkalender")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")

        # ================= 1. Import-Kürzel → „Fehlt“ + Notiz, mit Sicherung =================
        ok = await until(fe, f"(async () => !{STORE}.get().codes.some(c => c.id === 'bwl'))()")
        check(ok, "Import-Kürzel „bwl“ ist aus der Kürzel-Liste verschwunden")
        e = await f.evaluate(f"(async () => {STORE}.get().entries[{json.dumps(ID['Anna Apo'])}]['{D3}'])()")
        await until(fe, f"(async () => !!{STORE}.get().settings.titleFix765)()")   # ab 7.65: die Notiz wird einmalig auch Terminname
        e = await f.evaluate(f"(async () => {STORE}.get().entries[{json.dumps(ID['Anna Apo'])}]['{D3}'])()")
        check(e == {'code': '-', 'note': 'bwl', 'hours': -1, 'title': 'bwl'}, f"Tag mit „bwl“ steht jetzt als „Fehlt“ mit Notiz „bwl“ (Stunden bleiben) {e}")
        bk = [n for n in fs_list('Chef-Kalender__') if 'vor-umwandlung' in n]
        check(len(bk) == 1, f"Vorher wurde eine Sicherung angelegt {bk}")
        await f.evaluate(f"(async () => {STORE}.flushPending())()"); await pg.wait_for_timeout(500)
        raw = json.loads(urllib.request.urlopen('http://localhost:8765/fs/Chef-Kalender__chef-kalender-daten.json').read().decode())
        check(not any(c['id'] == 'bwl' for c in raw['state']['codes']), "… und ist so in der Datei gespeichert")
        src = open(os.path.join(HERE, '..', 'chef', 'js', 'core', 'xlsx-import.js'), encoding='utf-8').read()
        check('label: `Import: ${code}`' not in src, "Excel-Einlesen legt keine neuen Import-Kürzel mehr an")

        # ================= 2. Fahrer =================
        r = await f.evaluate(f"(async () => {STORE}.get().staff.find(x => x.shared === 'Fritz Fahrer').roleId)()")
        check(r == 'fahrer', f"Berufsgruppe „Fahrer“ → Rolle Fahrer/Bote im Chefkalender ({r})")
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(700)
        yr = await f.evaluate("document.querySelector('.topbar select[aria-label=\"Jahr\"]').value")
        if yr != D1[:4]:
            await f.select_option('.topbar select[aria-label="Jahr"]', D1[:4]); await pg.wait_for_timeout(900)
        grps = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role]')].map(t => t.dataset.role).filter(Boolean)")
        check(grps[:3] == ['fahrer', 'apo', 'pta'], f"Fahrer stehen im Planer ab Werk ganz oben {grps}")
        await f.click('tr.grp[data-role=fahrer] .grp-dn'); await pg.wait_for_timeout(500)
        grps = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role]')].map(t => t.dataset.role).filter(Boolean)")
        check(grps[:3] == ['apo', 'fahrer', 'pta'], f"▼ verschiebt die Gruppe eine Stelle nach unten {grps}")
        await f.click('tr.grp[data-role=fahrer] .grp-dn'); await pg.wait_for_timeout(500)
        grps = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role]')].map(t => t.dataset.role).filter(Boolean)")
        po = await f.evaluate(f"(async () => {STORE}.get().settings.plOrder)()")
        check(grps[-1] == 'fahrer' and isinstance(po, list), f"… z. B. ganz nach unten (unter die anderen), gespeichert {grps}")
        await f.click('tr.grp[data-role=fahrer] .grp-up'); await f.click('tr.grp[data-role=fahrer] .grp-up'); await pg.wait_for_timeout(600)
        grps = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role]')].map(t => t.dataset.role).filter(Boolean)")
        check(grps[0] == 'fahrer', f"▲ wieder nach oben {grps}")
        st = await pg.evaluate(f"(() => {{ const s = vacStaff('{D1}'); return [s.who.find(w => w.name === 'Fritz Fahrer').cnt, s.pres[0]]; }})()")
        check(st == [False, 2], f"Fahrer zählt im Urlaubskalender nicht zur Besetzung {st}")

        async def cell(name, iso):
            c = await f.evaluate(CELL, [name, iso])
            return f.locator(f'tr.srow[data-s="{c["s"]}"] td.c').nth(c['i'])
        async def ent(name, iso):
            return await f.evaluate(f"(async () => ({STORE}.get().entries[{json.dumps(ID[name])}] || {{}})['{iso}'] || null)()")

        # ================= 3. Eintrage-Fenster =================
        td = await cell('Pia Pta', D1)
        await td.dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 1, "Klick auf ein Feld öffnet das Fenster „✏️ Eintrag bearbeiten“")
        head = await f.locator('.cd-head').inner_text()
        check('Pia Pta' in head and 'Plan: v' in head, f"Kopf: Person, Tag, Plan ({head.strip()})")
        check(await f.locator('.cd-modes [data-v=plan]').get_attribute('aria-pressed') == 'true', "Ab Werk „Wie geplant“")
        btns = await f.evaluate("[...document.querySelectorAll('.cd-modal .modal-actions .btn')].map(b => b.textContent.trim())")
        check(btns[-1] == '💾 Speichern', f"Speichern-Knopf unten rechts {btns}")
        await f.click('.cd-modes [data-v=work]'); await f.click('.cd-works [data-v=full]')
        info = await f.locator('.cd-info').inner_text()
        check('Außerplanmäßig' in info and 'Nachmittag' in info, f"Hinweis: arbeitet außerplanmäßig nachmittags ({info.strip()[:70]})")
        check(await f.locator('.cd-plus').get_attribute('aria-pressed') == 'true', "„+ Überstunden“ ist vorgewählt")
        await f.fill('.cd-hours', '4,5h')
        check('4 h 30 min' in await f.locator('.cd-msg').inner_text(), "Stunden werden gelesen (4,5h = 4 h 30 min)")
        await pg.screenshot(path=SHOT.format('fenster'))
        await f.click('.cd-save'); await pg.wait_for_timeout(500)
        check(await f.locator('.cd-modal').count() == 0, "Speichern schließt das Fenster")
        e = await ent('Pia Pta', D1)
        check(e == {'code': 't', 'hours': 4.5}, f"Gespeichert: ganzer Tag + 4,5 Überstunden {e}")

        # Anna: Krank ganzer Tag
        td = await cell('Anna Apo', D1); await td.dblclick(); await pg.wait_for_timeout(300)
        await f.click('.cd-qc[data-code=k]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(400)   # ab 7.65: Krank über die Schnellauswahl
        check((await ent('Anna Apo', D1)) == {'code': 'k'}, "Fehlt – Krank (ganzer Tag) gespeichert")
        # Anna D2: fehlt nur vormittags, Notiz „bwl“, Minusstunden vorgewählt
        td = await cell('Anna Apo', D2); await td.dblclick(); await pg.wait_for_timeout(300)
        await f.click('.cd-modes [data-v=away]'); await f.click('.cd-parts [data-v=vm]')
        check(await f.locator('.cd-minus').get_attribute('aria-pressed') == 'true', "Bei „Fehlt“ ist „− Minusstunden“ vorgewählt")
        await f.fill('.cd-hours', '2'); await f.fill('.cd-note', 'bwl'); await f.click('.cd-mark[data-mark]:not(.cd-nomark)')
        await f.click('.cd-save'); await pg.wait_for_timeout(400)
        e = await ent('Anna Apo', D2)
        check(e and e.get('code') == '-v' and e.get('note') == 'bwl' and e.get('hours') == -2 and e.get('mark'), f"Fehlt nur V, Notiz „bwl“, −2 h, Markierung {e}")
        txt = await (await cell('Anna Apo', D2)).inner_text()
        check('-v' in txt, f"Feld zeigt „-v“ ({txt.strip()})")
        # Abbrechen / Esc speichern nichts
        td = await cell('Anna Apo', D3); await td.dblclick(); await pg.wait_for_timeout(300)
        await f.click('.cd-modes [data-v=work]'); await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(300)
        td = await cell('Pia Pta', D3); await td.dblclick(); await pg.wait_for_timeout(300)
        await f.click('.cd-modes [data-v=away]'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        check(await f.locator('.cd-modal').count() == 0 and (await ent('Pia Pta', D3)) is None and (await ent('Anna Apo', D3)) == {'code': '-', 'note': 'bwl', 'hours': -1, 'title': 'bwl'}, "Abbrechen und Esc speichern nichts")
        # Tastatur: Ziffer öffnet das Fenster mit Stundenfeld
        td = await cell('Pia Pta', D3); await td.dblclick(); await pg.wait_for_timeout(300)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
        await pg.keyboard.press('2'); await pg.wait_for_timeout(400)
        foc = await f.evaluate("document.activeElement && document.activeElement.classList.contains('cd-hours') && document.activeElement.value")
        check(foc == '2', f"Ziffer öffnet das Fenster mit dem Stundenfeld ({foc})")
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        check((await ent('Pia Pta', D3)) == {'hours': 2}, "Enter im Stundenfeld speichert (+2 h, Plan bleibt)")
        # Undo
        await f.evaluate(f"(async () => {STORE}.undo())()"); await pg.wait_for_timeout(300)
        check((await ent('Pia Pta', D3)) is None, "Rückgängig geht")

        # ================= 4. Mehrfachauswahl: Aufräumen =================
        a, z = await cell('Anna Apo', D1), await cell('Pia Pta', D2)
        ba, bz = await a.bounding_box(), await z.bounding_box()
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 0 and await f.locator('td.c.sel').count() == 4, "Ziehen markiert nur (ab 7.66 kein Fenster ohne Doppelklick)")
        await z.dblclick(); await pg.wait_for_timeout(400)   # Doppelklick in die Markierung öffnet das Fenster für alle
        t = await f.locator('.cd-head').inner_text()
        check('4 Felder' in t, f"Ziehen: Fenster für 4 Felder ({t.strip()[:50]})")
        check(await f.locator('.cd-clr').count() == 5, "Aufräumen: Markierungen / Stunden / Notizen / Terminnamen (ab 7.65) / alles")
        await pg.screenshot(path=SHOT.format('mehrere'))
        await f.click('.cd-clr[data-what=hours]'); await pg.wait_for_timeout(400)
        r = [await ent('Pia Pta', D1), await ent('Anna Apo', D2)]
        check(r[0] == {'code': 't'} and r[1].get('code') == '-v' and 'hours' not in r[1] and r[1].get('note') == 'bwl', f"„Alle Stunden löschen“: nur die Stunden sind weg {r}")
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(400); await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-clr[data-what=mark]'); await pg.wait_for_timeout(400)
        check('mark' not in (await ent('Anna Apo', D2)), "„Alle Markierungen löschen“")
        # Mehrfach: nur geändertes wird übernommen (Notiz für alle, Kürzel bleibt)
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(400); await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modes [data-v=keep]').get_attribute('aria-pressed') == 'true', "Mehrere Felder: ab Werk „Unverändert lassen“")
        await f.fill('.cd-note', 'Inventur'); await f.click('.cd-save'); await pg.wait_for_timeout(400)
        r = [await ent('Pia Pta', D1), await ent('Anna Apo', D1), await ent('Pia Pta', D2)]
        check(r[0] == {'code': 't', 'note': 'Inventur'} and r[1] == {'code': 'k', 'note': 'Inventur'} and r[2] == {'note': 'Inventur'}, f"Nur die Notiz wurde für alle gesetzt {r}")

        # ================= 5. Besetzung im Urlaubskalender =================
        # Notizen wieder weg, Kürzel bleiben
        await pg.mouse.move(ba['x'] + 5, ba['y'] + 5); await pg.mouse.down(); await pg.mouse.move(bz['x'] + 5, bz['y'] + 5, steps=6); await pg.mouse.up()
        await pg.wait_for_timeout(400); await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400); await f.click('.cd-clr[data-what=note]'); await pg.wait_for_timeout(600)
        ok = await until(pg.evaluate, f"(() => {{ const m = data.vac.chefDay || {{}}; return (m['Pia Pta'] || {{}})['{D1}'] === 'w11' && (m['Anna Apo'] || {{}})['{D1}'] === 'a11' && (m['Anna Apo'] || {{}})['{D2}'] === 'a10' && (m['Anna Apo'] || {{}})['{D3}'] === 'a11'; }})()")
        check(ok, "Abweichungen kommen im Urlaubskalender an (Pia außerplanmäßig, Anna fehlt ganz / nur V)")
        raw = await pg.evaluate("JSON.stringify(data.vac.chefDay)")
        check('k' not in raw.replace('"', '').split(':')[0] and 'Krank' not in raw and 'bwl' not in raw, f"… ohne Grund (kein Krank, keine Notiz) {raw[:120]}")
        s1 = await pg.evaluate(f"(() => {{ const s = vacStaff('{D1}'); return {{ pres: s.pres, extra: s.extra.map(w => w.name + w.extra.join('')), coff: s.coff.map(w => w.name) }}; }})()")
        check(s1 == {'pres': [1, 1], 'extra': ['Pia Pta01'], 'coff': ['Anna Apo']}, f"Besetzung {D1}: Pia zusätzlich nachmittags, Anna nicht da {s1}")
        s2 = await pg.evaluate(f"vacStaff('{D2}').pres")
        check(s2 == [1, 1], f"{D2}: Anna fehlt nur vormittags {s2}")
        await f.click('.topbar .back-personal'); await pg.wait_for_timeout(500)
        await pg.evaluate(f"(() => {{ setView('vac'); vacMonth = new Date({int(D1[:4])}, {int(D1[5:7]) - 1}, 1); vacSel = '{D1}'; render(); }})()")
        await pg.wait_for_timeout(500)
        chip = await pg.evaluate(f"(() => {{ const d = document.querySelector('.vday[data-d=\"{D1}\"]'); return d ? [...d.querySelectorAll('.vch')].map(c => c.className + '|' + c.textContent + '|' + c.title) : null; }})()")
        check(chip and any('k-xtra' in c and '➕ Pia Pta (N)' in c for c in chip), f"Im Kalendertag steht „➕ Pia Pta (N)“ {chip}")
        check(chip and any('k-coff' in c and 'Anna Apo' in c and 'Krank' not in c for c in chip), "… und Anna als „nicht da“ ohne Grund")
        panel = await pg.locator('.vpanel').inner_text()
        check('Außerplanmäßig da' in panel and 'laut 👔 Chefkalender' in panel and 'Krank' not in panel, "Tagesansicht: „➕ Außerplanmäßig da“ und „nicht da – laut Chefkalender“ (ohne „Krank“)")
        await pg.click('#vpWho'); await pg.wait_for_timeout(300)
        who = await pg.locator('#dlg').inner_text()
        check('außerplanmäßig' in who and 'laut 👔 Chefkalender nicht da' in who, "„Wer ist da?“ zeigt außerplanmäßig und „laut Chefkalender nicht da“")
        await pg.screenshot(path=SHOT.format('urlaubskalender'))
        await pg.keyboard.press('Escape')
        # Chefkalender aus → gilt nicht mehr
        await pg.evaluate("data.settings.chefCal = { off: true }")
        check(await pg.evaluate(f"vacStaff('{D1}').pres") == [2, 1], "Chefkalender ausgeschaltet → Abweichungen gelten nicht")
        await pg.evaluate("delete data.settings.chefCal")

        # ================= 6. Resturlaub in der Mail strikt aus dem Chefkalender =================
        R = await pg.evaluate(f"(() => {{ const a = chefApiGet(); return a && a.vacRest('Anna Apo', [{int(D5[:4])}]); }})()")
        y = D5[:4]
        check(R and R[y]['used'] >= 2, f"Chefkalender kennt die genehmigten Tage aus dem Urlaubskalender {R}")
        m = await pg.evaluate("(() => { const r = VC().reqs.find(x => x.id === 'vm1'); const m = vacMailText(r); return [m.body, m.restInfo]; })()")
        def de(n): return str(round(n * 100) / 100).rstrip('0').rstrip('.').replace('.', ',') if isinstance(n, float) else str(n)
        exp = f"Urlaubstage {y}: {de(R[y]['used'])} von {de(R[y]['av'])} genommen bzw. eingeplant – es bleiben noch {de(R[y]['rest'])} Urlaubstage."
        check(m[1] == 'chef' and exp in m[0] and 'Urlaubskonto des Chef-Büros' in m[0], f"Mail nennt genau den Rest aus dem Chefkalender ({exp})")
        # Chefkalender gesperrt → keine Zahl
        await pg.evaluate("chefFrame.contentWindow.chefApi.lock()"); await pg.wait_for_timeout(600)
        m = await pg.evaluate("(() => { const r = VC().reqs.find(x => x.id === 'vm1'); const m = vacMailText(r); return [m.body, m.restInfo]; })()")
        check(m[1] == 'none' and 'Urlaubstage' not in m[0], "Chefkalender gesperrt → keine (womöglich falsche) Zahl in der Mail")

        # ================= 7. Anleitung =================
        g = await pg.evaluate("GUIDE().find(t => t.k === 'chefcal').s.map(x => x[0])")
        for t in ['✏️ Arbeitsplaner: Eintrag bearbeiten (Fenster)', '🔁 Import-Kürzel wurden zu „Fehlt“ mit Notiz', '🚚 Fahrer im Arbeitsplaner', '🤝 Planer und Urlaubskalender zeigen dieselbe Besetzung', '📧 Resturlaub in der E-Mail']:
            check(t in g, f"Anleitung: „{t}“")
        check('Fahrer' in await pg.evaluate("AR_GRPS.map(g => g[1]).join(',')"), "Berufsgruppe „Fahrer“ unter ⚙️ → 👥")

        bad = [e for e in errs if 'favicon' not in e]
        check(not bad, f"Keine JS-Fehler {bad[:3]}")
        await b.close()
    print('alles OK' if not check.failed else 'ES GAB FEHLER')

asyncio.run(main())
