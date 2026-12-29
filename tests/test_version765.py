"""Version 7.65 – Planer: Terminname (steht statt des Kürzels in der Zelle, z. B. „bwl“), Eintrage-Fenster mit Schnellauswahl
Urlaub · Krank · Fortbildung · Frei · Urlaubsanfrage (½ V / ½ N), „Fehlt“ nur noch Vormittag/Nachmittag/Ganzer Tag;
Notizen aus dem Excel-Einlesen werden einmalig Terminnamen; Urlaubsanfrage aus dem Chefkalender = offener Antrag im Urlaubskalender
(dort entscheiden, der Planer passt sich an); Fahrer und Sonstige einklappbar, Warnung „Fahrt nicht ersetzt“; Ereignisse anklicken;
Sprung in den Planer markiert den Tag (und die Zelle) bis zum nächsten Klick. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v765_{}.png')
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
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.66', "Version 7.65 (jetzt 7.66)")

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
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt765', savedAt: new Date().toISOString() }) });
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
            await f.select_option('.topbar select[aria-label="Jahr"]', D1[:4]); await pg.wait_for_timeout(900)
        await until(fe, "document.querySelectorAll('tr.srow').length >= 5")
        async def cell(name, iso):
            c = await f.evaluate(CELL, [name, iso])
            return f.locator(f'tr.srow[data-s="{c["s"]}"] td.c').nth(c['i'])
        t3 = await (await cell('Anna Apo', D3)).inner_text()
        check(t3.strip() == 'bwl', f"Im Planer steht „bwl“ statt „-“ ({t3!r})")

        # ================= 2. Eintrage-Fenster: Terminname oben, Schnellauswahl, Fehlt klein =================
        await (await cell('Pia Pta', D1)).dblclick(); await pg.wait_for_timeout(400)
        check(await f.locator('.cd-modal').count() == 1, "Klick auf ein Feld öffnet das Eintrage-Fenster")
        order = await f.evaluate("[...document.querySelector('.cd-modal div.cd').children].map(e => e.className).slice(0, 4)")
        check(order[1].startswith('cd-sec cd-tbox') and 'cd-quickpick' in order[2], f"Ganz oben (unter dem Namen): „Terminname (optional)“, dann die Schnellauswahl {order}")
        lbl = await f.evaluate("document.querySelector('.cd-tbox label').textContent")
        check(lbl.startswith('Terminname') and '(optional' in lbl, f"Feld heißt „Terminname (optional …)“ ({lbl})")
        q = await f.evaluate("[...document.querySelectorAll('.cd-qc')].map(b => b.dataset.code)")
        check(q == ['u', 'k', 's', 'f', '?'], f"Schnellauswahl: Urlaub, Krank, Fortbildung, Frei, Urlaubsanfrage {q}")
        hq = await f.evaluate("[...document.querySelectorAll('.cd-qh')].map(b => b.dataset.code)")
        check(hq == ['uv', 'un', 'kv', 'kn', 'sv', 'sn', 'fv', 'fn'], f"Halbe Tage über „½ V“ / „½ N“ {hq}")
        modes = await f.evaluate("[...document.querySelectorAll('.cd-modes .cd-opt')].map(b => b.dataset.v)")
        check(modes == ['plan', 'work', 'away', 'other'], f"„Was ist an diesem Tag?“: Wie geplant / Arbeitet / Fehlt / weitere {modes}")
        h0 = await f.evaluate("document.querySelector('.cd-modal').offsetHeight")
        await f.click('.cd-modes [data-v=work]'); await pg.wait_for_timeout(150)
        hw = await f.evaluate("document.querySelector('.cd-modal').offsetHeight")
        await f.click('.cd-modes [data-v=away]'); await pg.wait_for_timeout(150)
        ha = await f.evaluate("document.querySelector('.cd-modal').offsetHeight")
        parts = await f.evaluate("[...document.querySelectorAll('.cd-parts .cd-opt')].map(b => b.textContent)")
        check(parts == ['Vormittag', 'Nachmittag', 'Ganzer Tag'] and await f.locator('.cd-reasons').count() == 0, f"„Fehlt“: nur Vormittag / Nachmittag / Ganzer Tag {parts}")
        check(abs(ha - hw) <= 30, f"„Fehlt“ macht das Fenster nur wenig größer, wie „Arbeitet“ ({h0} → Arbeitet {hw} → Fehlt {ha} px)")
        await pg.screenshot(path=SHOT.format('fenster'))
        await f.fill('.cd-modal input.cd-title', 'bwl')
        await f.click('.cd-parts [data-v=full]')
        await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        e = await ent('Pia Pta', D1)
        check((e or {}).get('code') == '-' and e.get('title') == 'bwl' and not e.get('note'), f"Gespeichert: Fehlt (ganzer Tag) mit Terminname „bwl“, Notiz bleibt leer {e}")
        c1 = await cell('Pia Pta', D1)
        check((await c1.inner_text()).strip() == 'bwl' and 'Terminname: bwl' in (await c1.get_attribute('title')), "Im Planer steht „bwl“ (voller Text auch im Hinweis)")
        # Notiz bleibt ein eigenes Feld
        await c1.dblclick(); await pg.wait_for_timeout(400)
        v = await f.evaluate("[document.querySelector('.cd-modal input.cd-title').value, !!document.querySelector('.cd-modal textarea.cd-note'), document.querySelector('.cd-modes [aria-pressed=true]')?.dataset.v]")
        check(v == ['bwl', True, 'away'], f"Wieder geöffnet: Terminname steht im Feld, Notiz gibt es weiter, „Fehlt“ ist gewählt {v}")
        await f.fill('.cd-modal textarea.cd-note', 'Berufsschule Block')
        await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        e = await ent('Pia Pta', D1)
        check(e.get('note') == 'Berufsschule Block' and e.get('title') == 'bwl', f"Notiz und Terminname getrennt gespeichert {e}")
        # Schnellauswahl halber Tag mit Terminname
        await (await cell('Pia Pta', D2)).dblclick(); await pg.wait_for_timeout(400)
        await f.fill('.cd-modal input.cd-title', 'Arzt')
        await f.click('.cd-qh[data-code=kv]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        e = await ent('Pia Pta', D2)
        check(await f.locator('.cd-modal').count() == 0 and (e or {}).get('code') == 'kv' and e.get('title') == 'Arzt', f"„½ V“ bei Krank: ein Klick trägt Krank vormittags ein (mit Terminname) und schließt {e}")
        await (await cell('Pia Pta', D3)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code=s]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        check((await ent('Pia Pta', D3) or {}).get('code') == 's', "Schnellauswahl „Fortbildung“ (ganzer Tag)")
        await (await cell('Pia Pta', D4)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qh[data-code=fn]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(600)
        check((await ent('Pia Pta', D4) or {}).get('code') == 'fn', "Schnellauswahl „Frei“ ½ N")
        await (await cell('Pia Pta', D3)).dblclick(); await pg.wait_for_timeout(400)
        pr = await f.evaluate("[document.querySelector('.cd-qc[data-code=s]').getAttribute('aria-pressed'), document.querySelector('.cd-info').textContent]")
        check(pr[0] == 'true' and 'Schule / Fortbildung' in pr[1], f"Vorhandener Eintrag: Knopf in der Schnellauswahl ist gedrückt {pr}")
        await f.click('.cd-modal .modal-actions .btn:has-text("Abbrechen")'); await pg.wait_for_timeout(300)

        # ================= 3. Urlaubsanfrage aus dem Chefkalender → Urlaubskalender =================
        for d in (D5, D6):
            await (await cell('Pia Pta', d)).dblclick(); await pg.wait_for_timeout(400)
            await f.click('.cd-qc[data-code="?"]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(500)
        check((await ent('Pia Pta', D6) or {}).get('code') == '?', "Im Planer „?“ (Urlaubsanfrage) eingetragen")
        ok = await until(lambda js: pg.evaluate(js), f"VC().reqs.some(r => r.chefReq && r.who === 'Pia Pta' && r.from === '{D5}' && r.to === '{D6}' && !r.decidedAt)", 9000)
        check(ok, "Im Urlaubskalender steht ein offener Antrag (aus dem Chefkalender)")
        rid = await pg.evaluate(f"VC().reqs.find(r => r.chefReq && r.from === '{D5}').id")
        st = await pg.evaluate(f"[vacStatus(VC().reqs.find(r => r.id === '{rid}')), vacUnderN ? 1 : 0]")
        check(st[0] == 'neu', f"Status „neu“ – wartet auf Entscheidung ({st})")
        await pg.evaluate(f"setView('vac'); vacOpen('{rid}')"); await pg.wait_for_timeout(400)
        dl = await pg.evaluate("[!!document.querySelector('#dlg .vchefreq'), [...document.querySelectorAll('#vDays input[data-d]')].map(b => b.dataset.d)]")
        check(dl[0] and dl[1] == [D5, D6], f"Entscheiden im Urlaubskalender wie bei jedem Antrag (Hinweis „aus dem Chefkalender“) {dl}")
        await pg.screenshot(path=SHOT.format('anfrage'))
        await pg.uncheck(f'#vDays input[data-d="{D6}"]')
        await pg.click('#dlg button:has-text("✓ Genehmigen")'); await pg.wait_for_timeout(900)
        r = await pg.evaluate(f"(() => {{ const r = VC().reqs.find(x => x.id === '{rid}'); return r ? [!!r.fromChef, !!r.chefReq, r.ok, r.no, vacStatus(r)] : null; }})()")
        check(r == [False, False, [D5], [D6], 'teils'], f"Entschieden: normaler Antrag, {D5} genehmigt, {D6} abgelehnt {r}")
        if await pg.locator('#dlg[open]').count(): await pg.evaluate("closeDlg()")
        e5, e6 = await ent('Pia Pta', D5), await ent('Pia Pta', D6)
        check((e5 or {}).get('code') != '?' and (e6 or {}).get('code') != '?', f"Im Planer sind die „?“ weg {e5} {e6}")
        await pg.evaluate("setView('chefcal')"); await pg.wait_for_timeout(600)
        ok = await until(fe, f"(() => {{ const c = {json.dumps(CELL)}; return true; }})()")
        ok = await until(fe, f"(async () => {{ const E = await import('./js/core/engine.js'); const s = {STORE}.get(); return (E.entryFor(s, {json.dumps(ID['Pia Pta'])}, '{D5}') || {{}}).code === 'u' && !(E.entryFor(s, {json.dumps(ID['Pia Pta'])}, '{D6}') || {{}}).code; }})()", 9000)
        check(ok, "Planer passt sich an: genehmigter Tag = Urlaub (aus dem Urlaubskalender), abgelehnter Tag = Wochenplan")
        await pg.wait_for_timeout(2500)
        n = await pg.evaluate(f"VC().reqs.filter(r => r.who === 'Pia Pta' && r.from <= '{D6}' && r.to >= '{D5}').length")
        check(n == 1, f"Nichts doppelt im Urlaubskalender ({n} Antrag)")
        # Ablehnen ganz und Löschen
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(600)
        await (await cell('Pia Pta', D9)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code="?"]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(500)
        ok = await until(lambda js: pg.evaluate(js), f"VC().reqs.some(r => r.chefReq && r.from === '{D9}')", 9000)
        rid2 = await pg.evaluate(f"VC().reqs.find(r => r.chefReq && r.from === '{D9}').id")
        await pg.evaluate(f"setView('vac'); vacOpen('{rid2}')"); await pg.wait_for_timeout(400)
        await pg.click('#dlg button:has-text("✕ Ablehnen")'); await pg.wait_for_timeout(900)
        if await pg.locator('#dlg[open]').count(): await pg.evaluate("closeDlg()")
        r = await pg.evaluate(f"(() => {{ const r = VC().reqs.find(x => x.id === '{rid2}'); return r ? [!!r.fromChef, vacStatus(r)] : null; }})()")
        check(ok and r == [False, 'no'] and (await ent('Pia Pta', D9) or {}).get('code') != '?', f"Abgelehnt: bleibt als abgelehnter Antrag, im Planer ist das „?“ weg {r}")
        # Mitarbeiter kann eine Anfrage aus dem Chefkalender nicht zurückziehen
        await pg.evaluate("setView('chefcal')"); await pg.wait_for_timeout(500)
        await (await cell('Pia Pta', D10)).dblclick(); await pg.wait_for_timeout(400)
        await f.click('.cd-qc[data-code="?"]'); await f.click('.cd-modal .cd-save'); await pg.wait_for_timeout(500)
        await until(lambda js: pg.evaluate(js), f"VC().reqs.some(r => r.chefReq && r.from === '{D10}')", 9000)
        rid3 = await pg.evaluate(f"VC().reqs.find(r => r.chefReq && r.from === '{D10}').id")
        wd = await pg.evaluate(f"(() => {{ const r0 = role; role = 'hv'; vacUser = 'Pia Pta'; try {{ vacOpen('{rid3}'); return [...document.querySelectorAll('#dlg .dlgb button, #dlg button')].some(b => b.textContent.includes('zurückziehen')); }} finally {{ role = r0; vacUser = ''; closeDlg(); }} }})()")
        check(not wd, "Mitarbeiter-PC: Anfrage aus dem Chefkalender lässt sich nicht zurückziehen")
        await pg.evaluate(f"setView('vac'); vacDelete('{rid3}')"); await pg.wait_for_timeout(300)
        await pg.click('#dlg button:has-text("Ja, löschen")'); await pg.wait_for_timeout(900)
        await pg.evaluate("setView('chefcal')"); await pg.wait_for_timeout(2500)
        gone = await pg.evaluate(f"!VC().reqs.some(r => r.from === '{D10}' && r.who === 'Pia Pta')")
        check(gone and (await ent('Pia Pta', D10) or {}).get('code') != '?', "Löschen im Urlaubskalender entfernt auch das „?“ im Planer (und kommt nicht wieder)")

        # ================= 4. Fahrer und Sonstige einklappen, Fahrt nicht ersetzt =================
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await pg.wait_for_timeout(700)
        tg = await f.evaluate("[...document.querySelectorAll('tr.grp .grp-tog')].map(b => b.dataset.role)")
        check(sorted(tg) == ['fahrer', 'sonst'], f"Pfeil zum Einklappen bei Fahrer und Sonstige {tg}")
        iF = int(D7[8:]) - 1
        await f.evaluate(f"""(async () => {{ {STORE}.update(d => {{ d.entries[{json.dumps(ID['Fritz Fahrer'])}] = {{ '{D7}': {{ code: 'u' }}, '{D8}': {{ code: 'uv' }} }}; }}, 'Test'); }})()""")
        await pg.wait_for_timeout(700)
        gap = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role=fahrer] td.drv-gap')].map(t => [+t.dataset.i, t.dataset.gap])")
        check([iF, 'vm nm'] in gap and [int(D8[8:]) - 1, 'vm'] in gap, f"Fahrer im Urlaub, niemand springt ein: rote Warnung am Tag (ganzer Tag bzw. nur Vormittag) {gap}")
        tip = await f.evaluate(f"document.querySelector('tr.grp[data-role=fahrer] td.drv-gap[data-i=\"{iF}\"]').title")
        check('nicht ersetzt' in tip and 'FF' in tip, f"Hinweis nennt, wer fehlt ({tip.splitlines()[0]})")
        await f.click(f'tr.grp[data-role=fahrer] td.drv-gap[data-i="{iF}"]'); await pg.wait_for_timeout(300)
        check(await f.locator('.pl-drv-pop').count() == 1 and 'Fritz Fahrer' in await f.locator('.pl-drv-pop').inner_text(), "Klick auf die Warnung: Liste, wer fehlt und was zu tun ist")
        await pg.screenshot(path=SHOT.format('fahrer'))
        await pg.keyboard.press('Escape')
        await f.click('tr.grp[data-role=fahrer] .grp-tog'); await pg.wait_for_timeout(300)
        fo = await f.evaluate("[[...document.querySelectorAll('tr.srow[data-role=fahrer]')].every(t => t.classList.contains('fold') && getComputedStyle(t).display === 'none'), document.querySelectorAll('tr.grp[data-role=fahrer] td.drv-gap').length, JSON.parse(localStorage.getItem('kalchef_pl_fold'))]")
        check(fo[0] and fo[1] >= 2 and fo[2] == ['fahrer'], f"Eingeklappt: Fahrer-Zeilen weg, Warnung bleibt sichtbar, gemerkt {fo}")
        await f.click('tr.grp[data-role=sonst] .grp-tog'); await pg.wait_for_timeout(300)
        await f.evaluate("location.reload()"); f = await wait_fr(pg, 'tr.srow', 12000); fe = lambda js: f.evaluate(js)
        await pg.wait_for_timeout(500)
        fo = await f.evaluate("[document.querySelectorAll('tr.srow.fold').length, document.querySelectorAll('tr.srow[data-role=fahrer], tr.srow[data-role=sonst]').length]")
        check(fo[0] == fo[1] == 3, f"Nach dem Neuladen bleiben Fahrer und Sonstige eingeklappt {fo}")
        await pg.screenshot(path=SHOT.format('eingeklappt'))
        await f.evaluate(f"""(async () => {{ {STORE}.update(d => {{ d.entries[{json.dumps(ID['Gerd Fahrer'])}] = {{ '{D7}': {{ code: 't' }} }}; }}, 'Test'); }})()""")
        await pg.wait_for_timeout(700)
        gap = await f.evaluate("[...document.querySelectorAll('tr.grp[data-role=fahrer] td.drv-gap')].map(t => +t.dataset.i)")
        check(iF not in gap, f"Springt ein anderer Fahrer ein (Arbeitet), ist die Warnung weg {gap}")
        await f.click('tr.grp[data-role=fahrer] .grp-tog'); await pg.wait_for_timeout(300)
        check(await f.locator('tr.srow[data-role=fahrer].fold').count() == 0, "Pfeil noch einmal: wieder aufgeklappt")

        # ================= 5. Ereignisse anklicken =================
        await f.evaluate(f"""(async () => {{ {STORE}.update(d => {{ d.events.push({{ id: 'ev765', date: '{D2}', time: '09:30', endTime: '10:00', title: 'Steuerbüro Termin', category: 'apotheke', note: '' }}); }}, 'Test'); }})()""")
        await pg.wait_for_timeout(700)
        i2 = int(D2[8:]) - 1
        await f.locator('tr.r-ev td.eh').nth(i2).click(); await pg.wait_for_timeout(300)
        pop = f.locator('.pl-ev-pop')
        txt = await pop.inner_text() if await pop.count() else ''
        check('Termine' in txt and 'Steuerbüro Termin' in txt and '09:30' in txt and 'Punkte in der Zeile' in txt, f"Klick auf „Ereignisse“: Liste der Ereignisse mit Erklärung der Punkte ({txt[:80]!r})")
        await pg.screenshot(path=SHOT.format('ereignisse'))
        await f.click('.pl-ev-pop .pl-evopen'); await pg.wait_for_timeout(400)
        check(await f.locator('.modal input[name=title]').count() >= 1 or await f.locator('.modal').count() >= 1, "Termin in der Liste anklicken öffnet ihn")
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        if await f.locator('.modal-backdrop').count(): await f.click('.modal .btn:has-text("Abbrechen")')

        # ================= 6. Sprung in den Planer: Tag + Zelle markiert, bis zum nächsten Klick =================
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}&d={D3}&fs={ID['Pia Pta']}'"); await pg.wait_for_timeout(900)
        j = await f.evaluate(f"[document.querySelectorAll('tr.srow td.c.jc').length, document.querySelectorAll('tr.srow').length, document.querySelector('tr.r-date td.dh.jc')?.textContent, (() => {{ const x = document.querySelector('td.c.jx'); return x ? x.closest('tr').querySelector('.pn-t').textContent : ''; }})(), location.hash.includes('d=')]")
        check(j[0] == j[1] and j[2] == str(int(D3[8:])) and j[3] == 'Pia Pta' and not j[4], f"Sprung: ganzer Tag markiert wie eine angeklickte Spalte, Zielzelle zusätzlich {j}")
        await pg.screenshot(path=SHOT.format('sprung'))
        await pg.wait_for_timeout(400)
        await f.evaluate("document.querySelector('.planner-view').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
        await pg.wait_for_timeout(300)
        check(await f.locator('.jc, .jx').count() == 0, "Klick woanders: Markierung verschwindet")
        await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}&d={D4}'"); await pg.wait_for_timeout(900)
        j = await f.evaluate("[document.querySelectorAll('tr.srow td.c.jc').length > 0, document.querySelectorAll('td.c.jx').length]")
        check(j == [True, 0], f"Sprung zu einem Tag (ohne Person): nur der Tag ist markiert {j}")
        await f.evaluate("document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))"); await pg.wait_for_timeout(300)
        # Links aus anderen Seiten tragen den Tag mit
        await f.evaluate("location.hash = '#/uebersicht'"); await pg.wait_for_timeout(800)
        hrefs = await f.evaluate("[...document.querySelectorAll('a[href^=\"#/planer\"]')].map(a => a.getAttribute('href')).filter(h => h.includes('&d='))")
        check(len(hrefs) >= 1, f"Übersicht: „Im Planer →“ springt zum genauen Tag ({hrefs[:2]})")

        # ================= 7. Anleitung =================
        g = await pg.evaluate("JSON.stringify(GUIDE())")
        for w in ['Terminname', 'Schnellauswahl', 'Urlaubsanfrage aus dem Chefkalender', 'Fahrt nicht ersetzt', 'einklappen', 'Ereignisse im Planer', 'Sprung in den Planer']:
            check(w in g, f"Anleitung erklärt „{w}“")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print('FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
