"""Version 7.56 – Arbeitsbereiche: 🧭 Zuständigkeiten (Tag + Monate, Vertretung aus Urlaubsplanung und Chefkalender ohne Grund),
Bereiche „Nur Zuständigkeit“ (ohne Abhaken), Einteilen per Ziehen (Bereiche → Gruppen, Personen → Gruppe/Monat).
Zwei PCs: Chef-Büro, HV. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v756_{}.png')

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


def eframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' in f.url]
    return fr[0] if fr else None

async def wait_e(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = eframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None



async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1500, 'height': 1000})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.57', "Version 7.56")
        T = await chef.evaluate("arRef()")
        CM = int(T[5:7]) - 1
        await chef.evaluate("""async (cm) => { await mutate(x => {
          x.areas = { people: [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Tom Pka', short: 'TP', grp: 'pka'}],
            groups: ['A', 'B'], rotCycle: 12,
            rot: { A: Array.from({length: 12}, (_, i) => i === cm ? 'Anna Apo' : 'Pia Pta'), B: Array.from({length: 12}, () => 'Tom Pka') },
            items: [
              {id: 'a1', title: 'Kühlschrank prüfen', freq: 'weekly', assign: 'group', group: 'A', days: [], order: 1},
              {id: 'a2', title: 'Rezeptur', freq: 'need', resp: true, assign: 'group', group: 'A', days: [], order: 2},
              {id: 'a3', title: 'Schicker bearbeiten', freq: 'need', resp: true, assign: 'person', person: 'Tom Pka', days: [], order: 3},
              {id: 'a4', title: 'Kasse zählen', freq: 'daily', assign: 'group', group: 'B', days: [0,1,2,3,4,5], order: 4},
              {id: 'a5', title: 'Ordner sortieren', freq: 'monthly', assign: 'none', days: [], order: 5} ] };
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Tom Pka': {sched: all}}; x.vac.reqs = [];
        }); }""", CM)
        await sync(chef)

        # ================= 1. Abhak-Liste ohne „Nur Zuständigkeit“ =================
        await chef.click('#tabAreas'); await chef.wait_for_timeout(500)
        check(await chef.locator('#arModes button').count() == 2 and await chef.locator('#arModes button.active[data-m=""]').count() == 1, "Oben: ✅ Aufgaben abhaken | 🧭 Zuständigkeiten")
        t = await chef.inner_text('#app')
        check('Kühlschrank prüfen' in t and 'Rezeptur' not in t and 'Schicker bearbeiten' not in t, "Bereiche „Nur Zuständigkeit“ stehen nicht in der Abhak-Liste")
        check(await chef.evaluate("arRows().every(r => !r.it.resp) && arDueCount() >= 0"), "arRows ohne Zuständigkeiten")

        # ================= 2. Zuständigkeiten heute =================
        await chef.click('#arModes button[data-m=resp]'); await chef.wait_for_timeout(400)
        check(await chef.locator('#rspDay').count() == 1 and await chef.locator('#rspMon').count() == 1, "Übersicht Tag + Monate")
        anna = await chef.inner_text('.rsp-p[data-n="Anna Apo"]'); tom = await chef.inner_text('.rsp-p[data-n="Tom Pka"]')
        check('Kühlschrank prüfen' in anna and 'Rezeptur' in anna and 'Kasse zählen' not in anna, f"Anna: Gruppe A ({anna!r})")
        check('Schicker bearbeiten' in tom and 'Kasse zählen' in tom, "Tom: feste Person + Gruppe B")
        check(await chef.locator('.rsp-p[data-n="Anna Apo"] .rsp-it.r').count() == 1, "Zuständigkeit markiert (🧭)")
        check('Ordner sortieren' in await chef.evaluate("document.querySelector('#rspNone').textContent"), "Ohne feste Zuständigkeit")
        await chef.screenshot(path=SHOT.format('heute'))
        # Monate
        mt = await chef.evaluate("[...document.querySelectorAll('.rsp-grow[data-g=\"A\"] td')].map(td => td.innerText.trim())")
        check(mt[1] == 'Anna Apo' and mt[2] == 'Pia Pta' and len(mt) == 4, f"Monate: Gruppe A diesen Monat Anna, nächsten Pia {mt}")
        check('Kühlschrank prüfen' in await chef.evaluate("document.querySelector('.rsp-grow[data-g=\"A\"] .rsp-gl').textContent"), "„Welche Bereiche?“ bei der Gruppe")
        await chef.select_option('#rspN', '6'); await chef.wait_for_timeout(300)
        check(await chef.locator('.rsp-tab tr:first-child th').count() == 7, "6 Monate")
        # Tag wechseln
        await chef.click('#rspNext'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("arRespDay") != '' and await chef.locator('#rspToday').count() == 1, "Tag weiter, „Heute“-Knopf")
        await chef.click('#rspToday'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("arRespDay") == '', "Zurück zu heute")
        # Person filtern
        await chef.select_option('#arWhoSel', 'Pia Pta'); await chef.wait_for_timeout(400)
        mine = await chef.inner_text('#rspMine')
        check(await chef.locator('.rsp-p').count() == 0 or await chef.locator('.rsp-p[data-n="Pia Pta"]').count() == await chef.locator('.rsp-p').count(), "Filter: nur Pia")
        check('Kühlschrank prüfen' in mine and 'Rezeptur' in mine, "Meine Bereiche: nächster Monat Gruppe A")
        check(await chef.locator('.rsp-n.me').count() >= 1, "Eigener Name gold")
        await chef.select_option('#arWhoSel', ''); await chef.wait_for_timeout(300)

        # ================= 3. Vertretung aus der Urlaubsplanung (ohne Grund) =================
        await chef.evaluate("""async (t) => { await mutate(x => { x.vac.reqs.push({id: 'v1', who: 'Anna Apo', short: 'AA', kind: 'urlaub', from: t, to: t, ok: [t], no: [], decidedAt: Date.now(), createdAt: Date.now(), note: 'Geheimgrund'}); }); }""", T)
        await sync(chef); await chef.wait_for_timeout(600)
        check(await until(chef, "(() => { render(); return !!document.querySelector('.rsp-p[data-n=\"Pia Pta\"]'); })()"), "Pia erscheint")
        pia = await chef.inner_text('.rsp-p[data-n="Pia Pta"]')
        check('Kühlschrank prüfen' in pia and 'vertritt Anna Apo' in pia, f"Genehmigter Urlaub → Pia vertritt ({pia!r})")
        check(await chef.locator('.rsp-p[data-n="Anna Apo"]').count() == 0 and 'Anna Apo' in await chef.inner_text('#rspAway'), "Anna: nicht da")
        dt = await chef.inner_text('.rsp-grid') + await chef.inner_text('#rspAway')
        check('Urlaub' not in dt and 'Geheimgrund' not in dt, "Kein Grund sichtbar")
        await chef.evaluate("arModeGo('')"); await chef.wait_for_timeout(300)
        check('Vertretung für Anna Apo' in await chef.inner_text('#app'), "Auch die Abhak-Liste nennt die Vertretung")
        # halber Tag zählt als da
        await chef.evaluate("""async () => { await mutate(x => { const r = x.vac.reqs.find(r => r.id === 'v1'); r.half = 'v'; }); }""")
        await sync(chef); await chef.evaluate("arModeGo('resp')"); await chef.wait_for_timeout(300)
        check('Rezeptur' in await chef.inner_text('.rsp-p[data-n="Anna Apo"]'), "Halber Urlaubstag: Anna bleibt zuständig")
        await chef.evaluate("async () => { await mutate(x => { x.vac.reqs = []; }); }"); await sync(chef)

        # ================= 4. Fehltage aus dem Chefkalender =================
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
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.settings.sharedOn = true; }}, 'T'); await s.flushPending(); }})()")
        check(await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 3)()"), "Chefkalender verbunden")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        X = await chef.evaluate("isoFromDnum(dnum(arRef()) + 3)"); X2 = await chef.evaluate("isoFromDnum(dnum(arRef()) + 4)"); X3 = await chef.evaluate("isoFromDnum(dnum(arRef()) + 6)")
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.entries ||= {{}};
          x.entries[{json.dumps(ID['Tom Pka'])}] = {{ '{X}': {{ code: 'k' }}, '{X2}': {{ code: 'k' }}, '{X3}': {{ code: 'uv' }} }};
          x.entries[{json.dumps(ID['Pia Pta'])}] = {{ '{X}': {{ code: 'v' }} }}; }}, 'T'); await s.flushPending(); }})()""")
        ok = await until(chef, f"(() => {{ const l = arChefAbsList(); return l.length === 1 && l[0].name === 'Tom Pka' && l[0].from === '{X}' && l[0].to === '{X2}'; }})()", 20000)
        check(ok, f"Ganze Fehltage aus dem Chefkalender als ein Zeitraum (halber Tag und Dienst nicht) {await chef.evaluate('JSON.stringify(arChefAbsList())')}")
        raw = await chef.evaluate("(async () => await (await fetch('/fs/aufgaben-kalender-daten.json')).text())()")
        ac = json.loads(raw)['areas']['absChef']
        check(all(set(x.keys()) == {'id', 'name', 'from', 'to'} for x in ac) and 'krank' not in json.dumps(ac).lower(), "In der Datei nur Name und Zeitraum – kein Grund")
        await f.click('.topbar .back-personal'); await chef.wait_for_timeout(500)
        await chef.click('#tabAreas'); await chef.wait_for_timeout(300)
        await chef.evaluate(f"arModeGo('resp'); arRespDayGo('{X}')"); await chef.wait_for_timeout(400)
        kas = await chef.inner_text('.rsp-grid')
        check('Schicker bearbeiten' in await chef.inner_text('#rspOpen'), "Feste Person fehlt → „Vertretung offen“")
        check('Kasse zählen' in await chef.inner_text('#rspOpen'), "Gruppe B: Tom hat jeden Monat Gruppe B → keine Vertretung möglich, steht unter „Vertretung offen“")
        await chef.screenshot(path=SHOT.format('vertretung'))
        # Chefkalender aus → Fehltage gelten nicht
        await chef.evaluate("async () => { await mutate(d => { d.settings.chefCal = { off: true, at: Date.now(), by: 'T' }; }); }"); await sync(chef)
        check(await chef.evaluate("arChefAbsList().length") == 0, "Chefkalender aus: Fehltage zählen nicht")
        await chef.evaluate("async () => { await mutate(d => { d.settings.chefCal = { off: false, at: Date.now(), by: 'T' }; }); }"); await sync(chef)

        # ================= 5. Einteilen per Ziehen =================
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(600)
        check(await chef.locator('#arDnd .dnd-col').count() == 3, "🧲 Spalten: Gruppe A, Gruppe B, Ohne Gruppe")
        await chef.locator('#arDnd .dnd-it[data-id="a5"]').drag_to(chef.locator('#arDnd .dnd-col[data-g="A"]')); await chef.wait_for_timeout(900)
        r = await chef.evaluate("[arItem('a5').assign, arItem('a5').group]")
        check(r == ['group', 'A'], f"Ziehen: „Ordner sortieren“ → Gruppe A {r}")
        await chef.locator('#arDnd .dnd-it[data-id="a5"]').drag_to(chef.locator('#arDnd .dnd-col[data-g=""]')); await chef.wait_for_timeout(900)
        check(await chef.evaluate("arItem('a5').assign") == 'none', "Ziehen nach „Ohne Gruppe“")
        # ohne Maus: anklicken, dann Ziel
        await chef.click('#arDnd .dnd-it[data-id="a5"]'); await chef.wait_for_timeout(300)
        check(await chef.locator('#arDnd .dnd-it.picked[data-id="a5"]').count() == 1, "Anklicken markiert gold")
        await chef.click('#arDnd .dnd-col[data-g="B"] .dnd-h'); await chef.wait_for_timeout(900)
        check(await chef.evaluate("[arItem('a5').assign, arItem('a5').group].join()") == 'group,B', "Anklicken + Ziel anklicken → Gruppe B")
        # Personen auf Monat × Gruppe
        await chef.locator(f'.rot-dnd td.dnd-cell[data-gi="1"][data-r="{CM}"]').scroll_into_view_if_needed(); await chef.wait_for_timeout(300)
        await chef.locator('#arDndPpl .dnd-p[data-n="Anna Apo"]').drag_to(chef.locator(f'.rot-dnd td.dnd-cell[data-gi="1"][data-r="{CM}"]'), target_position={'x': 3, 'y': 3}); await chef.wait_for_timeout(900)
        check(await chef.evaluate(f"A().rot.B[{CM}]") == 'Anna Apo', "Person auf Gruppe B / diesen Monat gezogen")
        check(await chef.evaluate(f"document.querySelector('.rot-dnd td.dnd-cell[data-gi=\"1\"][data-r=\"{CM}\"] select').value") == 'Anna Apo', "Auswahlliste zeigt die Person")
        await chef.locator(f'.rot-dnd td.dnd-cell[data-gi="1"][data-r="{CM}"]').scroll_into_view_if_needed(); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.querySelector('#arDndPpl').getBoundingClientRect().top >= 0"), "Personen-Leiste bleibt beim Scrollen sichtbar")
        await chef.locator('#arDndPpl .dnd-p.clr').drag_to(chef.locator(f'.rot-dnd td.dnd-cell[data-gi="1"][data-r="{CM}"]')); await chef.wait_for_timeout(900)
        check(await chef.evaluate(f"A().rot.B[{CM}] || ''") == '', "„✕ leeren“")
        th = await chef.inner_text('.rot-dnd tr:first-child')
        check('Kühlschrank prüfen' in th and 'Kasse zählen' in th, "Unter jeder Gruppe: welche Bereiche")
        await chef.screenshot(path=SHOT.format('ziehen'), full_page=True)
        # Zuständigkeit im Bearbeiten-Fenster
        await chef.evaluate("arEdit()"); await chef.wait_for_timeout(300)
        await chef.fill('#arT', 'Botendienst planen'); await chef.select_option('#arF', 'resp'); await chef.wait_for_timeout(100)
        check(await chef.is_visible('#arRespHint') and not await chef.is_visible('#arDlBox'), "„Nur Zuständigkeit“: Hinweis, keine Deadline")
        await chef.select_option('#arA', 'person'); await chef.fill('#arP', 'Pia Pta')
        await chef.click('#dlgF button:has-text("Speichern")'); await chef.wait_for_timeout(900)
        it = await chef.evaluate("JSON.parse(JSON.stringify(A().items.find(i => i.title === 'Botendienst planen')))")
        check(it['resp'] is True and it['freq'] == 'need', "Gespeichert als Zuständigkeit (bei Bedarf + resp)")
        check('Nur Zuständigkeit' in await chef.inner_text('#app'), "Eigener Abschnitt unter ⚙️ → 🧹")
        check(await chef.evaluate("arItemHash({title: 'x'}) === JSON.stringify(AR_HKEYS.map(k => k === 'title' ? 'x' : null))"), "Kennung alter Aufgaben unverändert")

        # ================= 6. Mitarbeiter-PC =================
        hv = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs)
        await hv.click('#tabAreas'); await hv.wait_for_timeout(400)
        await hv.click('#arModes button[data-m=resp]'); await hv.wait_for_timeout(400)
        check('Botendienst planen' in await hv.inner_text('.rsp-p[data-n="Pia Pta"]'), "HV sieht die Zuständigkeiten")
        await hv.evaluate(f"arRespDayGo('{X}')"); await hv.wait_for_timeout(300)
        check('Tom Pka' in await hv.inner_text('#rspAway') and 'krank' not in (await hv.inner_text('#rspDay')).lower().replace('(krank, urlaub)', ''), "HV: Tom „nicht da“ ohne Grund")
        await hv.evaluate("openSettings('areas')"); await hv.wait_for_timeout(400)
        check(await hv.locator('#arDnd').count() == 0, "HV: kein Ziehen in den Einstellungen")
        await hv.click('#tabAreas'); await hv.wait_for_timeout(300)
        check(await hv.locator('#arModes button.active[data-m=""]').count() == 1, "Reiterwechsel: wieder „Aufgaben abhaken“")

        # ================= 7. Umbenennen, Säubern, Anleitung =================
        i = await chef.evaluate("A().people.findIndex(p => p.name === 'Tom Pka')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Tom Neu')"); await chef.wait_for_timeout(1200)
        check(await chef.evaluate("(data.areas.absChef || []).every(x => x.name === 'Tom Neu')"), "Umbenennen nimmt die Fehltage mit")
        await chef.evaluate("""async () => { await mutate(d => { d.areas.absChef.push(null, {id: 'q<', name: 'X', from: 'kaputt', to: '2026-01-01'}, {id: 'q2', name: '__proto__', from: '2026-01-01', to: '2026-01-02'}); }); }""")
        await sync(chef)
        check(await chef.evaluate("data.areas.absChef.every(x => x && apoIso(x.from) && x.name !== '__proto__' && !x.id.includes('<'))"), "Kaputte Fehltage aussortiert")
        g = await chef.evaluate("JSON.stringify(GUIDE().find(t => t.k === 'areas'))")
        check('Zuständigkeiten – wer ist wofür verantwortlich' in g and 'Einteilen per Ziehen' in g and 'nicht abgehakt werden' in g and 'Seit Version 7.56' in g, "Anleitung: neue Abschnitte")
        check(await chef.evaluate("window.__x") is None and await hv.evaluate("window.__x") is None, "Kein eingeschleuster Code")
        check(not errs, f"Keine Fehler {errs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
