"""Version 7.54 – Chefkalender Schritt 3: Mitarbeiter nur noch unter ⚙️ → 👔 Chef · Personal → 👥.
Menüpunkte „Mitarbeiter“ und „Geburtstage“ im Chefkalender weg; alte Links leiten um; Reiter „👔 Nur für den Chef“
(Geburtstag, Notizen …) und „🎂 Weitere Geburtstage“ eingebettet; Verweise (Kennungen, Planer, Konten, Umbenennen) bleiben.
Zwei PCs: Chef-Büro, HV. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v754_{}.png')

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
        await chef.set_viewport_size({'width': 1600, 'height': 1000})
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.74', "Version 7.54")

        await chef.evaluate("""async () => { await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Karl Pka', short: 'KP', grp: 'pka'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all, days: 30}, 'Pia Pta': {sched: all, days: 28}, 'Karl Pka': {sched: all, days: 25}};
        }); }""")
        await sync(chef)
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.staff = [];
          s.birthdays = [{ id: 'bd1', name: 'Tante Erna', date: '--03-14', kind: 'privat' }];
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await chef.click('#tabChef')
        f = await wait_frame(chef, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal')
        check(f is not None, "Chefkalender entsperrt")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.settings.sharedOn = true; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 3)()")
        check(ok, "Verbunden: drei Mitarbeiter aus 👥")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        PIA = ID['Pia Pta']
        # Bestehende Daten: Planer-Eintrag, Überstunden-Buchung, Geburtstag/Notiz – müssen den Umzug unverändert überstehen
        T = await f.evaluate("(async () => (await import('./js/core/dates.js')).today())()")
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{
          x.entries ||= {{}}; x.entries[{json.dumps(PIA)}] = {{ '{T}': {{ code: 'u' }} }};
          x.overtimeExtra ||= []; x.overtimeExtra.push({{ id: 'ox1', staffId: {json.dumps(PIA)}, date: '{T}', kind: 'korrektur', hours: 2, note: 'Test' }});
          const st = x.staff.find(y => y.id === {json.dumps(PIA)}); st.notes = 'Alte Notiz'; st.wishes = 'Tulpen';
        }}, 'T'); await s.flushPending(); }})()""")

        # ================= 1. Menü links ohne Mitarbeiter/Geburtstage =================
        nav = await f.evaluate("[...document.querySelectorAll('nav.sidebar a')].map(a => a.getAttribute('href'))")
        check(nav == ['#/uebersicht', '#/planer', '#/kalender', '#/konten', '#/besetzung', '#/notdienste', '#/anweisungen', '#/einstellungen'], f"Menü ohne Mitarbeiter und Geburtstage {nav}")
        labels = await f.evaluate("document.querySelector('nav.sidebar').textContent")
        check('Mitarbeiter' not in labels and 'Geburtstage' not in labels, "Kein Menüpunkt „Mitarbeiter“/„Geburtstage“")

        # ================= 2. Alte Links leiten nach ⚙️ → 👥 =================
        await go(f, chef, '#/personal', 1500)
        check(await chef.evaluate("view === 'settings' && setSec === 'team' && setSubTab.team === 'main' && !document.getElementById('chefEmb')"), "#/personal → ⚙️ → 👥 (gemeinsame Liste)")
        check(await chef.locator('#chefBackBtn').count() == 1, "Leiste „Zurück zum Chefkalender“")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800); f = cframe(chef)
        check(await f.evaluate("!location.hash.startsWith('#/personal')"), "Chefkalender steht nicht auf der alten Seite")
        await go(f, chef, '#/termine', 1500)
        e = await wait_e(chef, 'h1')
        check(await chef.evaluate("view === 'settings' && setSec === 'team' && (document.getElementById('chefEmb')?.dataset.k || '').startsWith('team|c:termine')"), "#/termine → ⚙️ → 👥 → 🎂 Weitere Geburtstage")
        check(e is not None and await e.evaluate("document.querySelector('h1')?.textContent === 'Geburtstage'"), "Eingebettete Geburtstage-Seite")
        check(e is not None and 'Tante Erna' in await e.evaluate("document.body.textContent"), "Weitere Geburtstage erhalten (Tante Erna)")
        check(e is not None and await e.evaluate("!document.querySelector('nav.sidebar')"), "Eingebettet ohne eigenes Menü")
        subs = await chef.evaluate("[...document.querySelectorAll('#chefSubs button')].map(x => x.dataset.sub)")
        check(subs == ['main', 'c:personal', 'c:termine?tab=geburtstage'], f"Drei Reiter unter 👥 {subs}")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800); f = cframe(chef)

        # ================= 3. Name im Arbeitsplaner → Person unter ⚙️ → 👥 =================
        await go(f, chef, '#/planer', 1200)
        await f.locator('th.pn', has_text='Pia').first.locator('.pn-open').click(); await chef.wait_for_timeout(1800)
        e = await wait_e(chef, '.staff-detail-title h1')
        check(await chef.evaluate("view === 'settings' && setSec === 'team' && setSubTab.team === 'c:personal'"), "Klick auf den Namen im Planer → ⚙️ → 👥 → 👔 Nur für den Chef")
        check(e is not None and await e.evaluate("document.querySelector('.staff-detail-title h1').textContent") == 'Pia Pta', "Die richtige Person ist offen")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800); f = cframe(chef)

        # ================= 4. Liste unter 👥: Knopf „👔 Nur für den Chef ›“ =================
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(600)
        await chef.click('#chefSubs button[data-sub=main]'); await chef.wait_for_timeout(600)
        check(await chef.locator('#chefSubs button.active[data-sub=main]').count() == 1 and await chef.locator('#chefEmb').count() == 0, "Reiter „👥 Mitarbeiter & Arbeitsplätze“")
        check(await chef.locator('.tmchef').count() == 3, "Jede Person hat „👔 Nur für den Chef ›“")
        await chef.locator('.tmchef[data-name="Pia Pta"]').click(); await chef.wait_for_timeout(1500)
        e = await wait_e(chef, '.staff-detail-title h1')
        check(e is not None and await e.evaluate("document.querySelector('.staff-detail-title h1').textContent") == 'Pia Pta', "Knopf öffnet die Chef-Angaben der Person")
        check(e is not None and await e.evaluate(f"location.hash === '#/personal?id=' + encodeURIComponent({json.dumps(PIA)})"), "Adresse auf die feste Kennung umgestellt")
        check(await e.evaluate("document.querySelector('[data-fk=notes]').value") == 'Alte Notiz' and await e.evaluate("document.querySelector('[data-fk=wishes]').value") == 'Tulpen', "Bisherige Notiz und Wünsche sind da")
        check(await e.evaluate("document.querySelector('[data-fk=name]').disabled"), "Name nur unter 👥 änderbar (gesperrt)")
        await chef.screenshot(path=SHOT.format('chefdaten'))
        # Geburtstag und Notiz ändern, speichern
        await e.fill('[data-fk=bd]', '1990-05-17'); await e.dispatch_event('[data-fk=bd]', 'change')
        await e.fill('[data-fk=notes]', 'Neue Notiz <b>x</b>')
        await e.click('.staff-detail-head .btn-primary'); await chef.wait_for_timeout(1200)
        ok = await until(f, f"(async () => {{ await {STORE}.poll?.(); const st = {STORE}.get().staff.find(x => x.id === {json.dumps(PIA)}); return st.birthday === '1990-05-17' && st.notes === 'Neue Notiz <b>x</b>'; }})()", 8000)
        check(ok, "Gespeichert: Geburtstag und Notiz im Chefkalender")
        st = await f.evaluate(f"(async () => {{ const s = {STORE}.get(); return {{ ids: s.staff.filter(x => x.shared).map(x => x.id).sort(), e: s.entries[{json.dumps(PIA)}]?.['{T}']?.code, ox: s.overtimeExtra.some(x => x.id === 'ox1' && x.staffId === {json.dumps(PIA)}) }}; }})()")
        check(st['ids'] == sorted(ID.values()) and st['e'] == 'u' and st['ox'], f"Verweise erhalten: Kennungen, Planer, Überstunden {st}")
        bd = await f.evaluate(f"(async () => {{ const E = {ENGINE}; return E.dayInfo ? E.dayInfo({STORE}.get(), '2027-05-17').birthdays.map(b => b.name) : null; }})()")
        check(bd is None or 'Pia Pta' in bd, f"Geburtstag erscheint im Chefkalender {bd}")
        main_txt = await chef.evaluate("JSON.stringify(data)")
        check('Neue Notiz' not in main_txt and '1990-05-17' not in main_txt, "Notiz/Geburtstag stehen NICHT in der gemeinsamen Datei (nur Chefkalender)")
        check(await chef.evaluate("window.__x") is None, "Kein eingeschleuster Code")

        # Zurück zur Liste im eingebetteten Reiter, dann „Neuer Mitarbeiter (gemeinsame Liste)“
        await e.click('.staff-detail-head .btn-ghost'); await chef.wait_for_timeout(800)
        check(await e.evaluate("location.hash === '#/personal' && !!document.querySelector('.shared-open')"), "Eingebettet: Liste aller Mitarbeiter")
        await e.click('.shared-open'); await chef.wait_for_timeout(1000)
        check(await chef.evaluate("setSec === 'team' && setSubTab.team === 'main' && !!document.getElementById('arNewName')"), "„Neuer Mitarbeiter“ führt zur gemeinsamen Liste")

        # ================= 5. Neuer Mitarbeiter unter 👥 → sofort im Chefkalender =================
        await chef.fill('#arNewName', 'Lea Neu'); await chef.fill('#arNewShort', 'LN'); await chef.select_option('#arNewGrp', 'pta')
        await chef.click('button:has-text("Hinzufügen")'); await chef.wait_for_timeout(1500)
        ok = await until(f, f"(async () => {STORE}.get().staff.some(x => x.shared === 'Lea Neu'))()", 8000)
        check(ok, "Neuer Mitarbeiter erscheint im Chefkalender")
        check(await chef.locator('.tmchef[data-name="Lea Neu"]').count() == 1, "… mit Knopf „👔 Nur für den Chef ›“")
        # Umbenennen in 👥 → Chefkalender-Angaben bleiben bei der Person
        i = await chef.evaluate("A().people.findIndex(p => p.name === 'Pia Pta')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Pia Neuname')"); await chef.wait_for_timeout(1500)
        ok = await until(f, f"(async () => {{ const st = {STORE}.get().staff.find(x => x.id === {json.dumps(PIA)}); return st && st.shared === 'Pia Neuname' && st.notes === 'Neue Notiz <b>x</b>' && st.birthday === '1990-05-17'; }})()", 8000)
        check(ok, "Umbenannt in 👥: gleiche Person im Chefkalender, Geburtstag und Notiz bleiben")
        check(await chef.evaluate("!!(VC().people || {})['Pia Neuname'] && VC().people['Pia Neuname'].days === 28"), "Umbenannt: Urlaubstage im Personalkalender mitgenommen")

        # ================= 6. Link „Stammdaten bearbeiten“ (Überstunden & Urlaube) =================
        await chef.click('#chefBackBtn') if await chef.locator('#chefBackBtn').count() else await chef.click('#tabChef')
        await chef.wait_for_timeout(800); f = cframe(chef)
        await go(f, chef, f'#/konten?id={PIA}', 1000)
        await f.click('a[href^="#/personal?id="]'); await chef.wait_for_timeout(1800)
        e = await wait_e(chef, '.staff-detail-title h1')
        check(e is not None and await chef.evaluate("setSec === 'team' && setSubTab.team === 'c:personal'"), "„Stammdaten bearbeiten“ → ⚙️ → 👥 → 👔")
        await chef.evaluate("chefSubGo('team', 'c:termine?tab=geburtstage')"); await chef.wait_for_timeout(1500)
        e = await wait_e(chef, 'h1')
        check(e is not None and 'Pia Neuname' in await e.evaluate("document.body.textContent"), "Geburtstag der Mitarbeiterin steht auch bei den Geburtstagen")
        await chef.screenshot(path=SHOT.format('geburtstage'))

        # ================= 7. Anleitung, Hilfe =================
        g = await chef.evaluate("JSON.stringify(GUIDE().find(t => t.k === 'chefcal'))")
        check('nur noch unter ⚙️ → 👥' in g and 'Weitere Geburtstage' in g and 'Nur für den Chef' in g, "Anleitung: neuer Abschnitt zum Umzug")
        check('<b>🎂 Geburtstage</b>, <b>👥 Mitarbeiter</b>' not in g, "Anleitung: alte Menüpunkte nicht mehr aufgezählt")
        check(await chef.evaluate("SEC_HELP.team.includes('Nur für den Chef')"), "Hilfe zu 👥 erklärt die Chef-Reiter")

        # ================= 8. HV sieht nichts davon =================
        hv = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs)
        await hv.evaluate("openSettings('team')"); await hv.wait_for_timeout(800)
        check(await hv.locator('.tmchef').count() == 0 and await hv.locator('#chefSubs, #chefEmb').count() == 0, "HV: kein „👔 Nur für den Chef“, keine Reiter")
        check('Neue Notiz' not in await hv.evaluate("document.body.innerHTML"), "HV: keine Notiz sichtbar")

        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        check(not errs, f"Keine Fehler {errs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
