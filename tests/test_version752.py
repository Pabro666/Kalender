"""Version 7.52 – Chefkalender neu geordnet (Schritt 1): neue Reihenfolge links (ohne Werkzeuge), Arbeitsplaner mit Zeile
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
SHOT = os.path.join(HERE, '..', 'screenshot_v752_{}.png')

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
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.75', "Version 7.52")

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

        # ================= 1. Reihenfolge links =================
        nav = await f.evaluate("[...document.querySelectorAll('nav.sidebar a')].map(a => a.getAttribute('href') + '|' + a.textContent.trim())")
        want = ['#/uebersicht', '#/planer', '#/kalender', '#/konten', '#/besetzung', '#/notdienste', '#/anweisungen', '#/einstellungen']   # ab 7.54 ohne Geburtstage/Mitarbeiter, ab 7.63 mit Arbeitsanweisungen
        check([x.split('|')[0] for x in nav] == want, f"Reihenfolge links wie gewünscht {[x.split('|')[0] for x in nav]}")
        labels = [x.split('|')[1] for x in nav]
        for w in ['Übersicht', 'Arbeitsplaner', 'Chefkalender', 'Überstunden & Urlaube', 'Besetzungsschnellübersicht', 'Notdienstplaner', 'Einstellungen']:
            check(any(w in l for l in labels), f"Menüpunkt „{w}“ vorhanden")
        check(not any('Werkzeuge' in l for l in labels), "Werkzeuge gibt es nicht mehr")
        await go(f, chef, '#/werkzeuge')
        check(await f.evaluate("!!document.querySelector('main') && !document.querySelector('.tools-grid')"), "Alter Link #/werkzeuge zeigt keine Werkzeug-Seite mehr")
        lab_ok = await f.evaluate("(() => { const a = [...document.querySelectorAll('nav.sidebar a')]; return a.every(x => x.scrollWidth <= x.clientWidth + 2); })()")
        check(lab_ok, "Menünamen passen in die Leiste (nichts abgeschnitten)")

        # ================= 2. Arbeitsplaner: Da gesamt, keine PTA/Apo-Zeilen =================
        # D1: Anna Apo und Bert Apo fehlen (Urlaub) → Apotheker fehlen, gesamt trotzdem genug? Soll vm=5: Pia, Karl, Tom = 3 → unter
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{
          x.entries[{json.dumps(ID['Anna Apo'])}] = {{ '{D1}': {{ code: 'u' }} }};
          x.entries[{json.dumps(ID['Bert Apo'])}] = {{ '{D1}': {{ code: 'un' }} }};
        }}, 'T'); await s.flushPending(); }})()""")
        await go(f, chef, f'#/planer?m={D1[:7]}', 900)
        # Der Planer zeigt das oben gewählte Jahr – liegt D1 schon im nächsten Jahr (Test am 30./31.12.), Jahr oben umstellen
        if await f.evaluate(f"(() => {{ const s = document.querySelector('select[aria-label=Jahr]'); if (!s || s.value === '{D1[:4]}') return false; s.value = '{D1[:4]}'; s.dispatchEvent(new Event('change')); return true; }})()"):
            await chef.wait_for_timeout(900); await go(f, chef, f'#/planer?m={D1[:7]}', 900)
        rows = await f.evaluate("[...document.querySelectorAll('.pl-table tfoot tr.bs')].map(r => r.dataset.m)")
        check(rows == ['vm', 'nm', 'da'], f"Besetzung: nur Vormittag, Nachmittag und „Da gesamt“ {rows}")
        heads = await f.evaluate("[...document.querySelectorAll('.pl-table tfoot th.bs-name')].map(x => x.textContent)")
        check(heads == ['Vormittag', 'Nachmittag', 'Da gesamt'], f"Zeilennamen {heads}")
        idx = int(D1[8:]) - 1
        cell = await f.evaluate(f"(() => {{ const t = document.querySelector('.pl-table tfoot tr.bs[data-m=da] td.bc[data-i=\"{idx}\"]'); return t ? [t.textContent, t.title] : null; }})()")
        exp = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; const sd = E.staffingDay(s, '{D1}', 'all'); const ids = new Set([...sd.present.vm, ...sd.present.nm].filter(st => E.getRole(s, st.roleId)?.inTotal).map(st => st.id)); return ids.size; }})()")
        check(cell and cell[0] == str(exp) and exp == 4, f"„Da gesamt“ zählt die Anwesenden ohne Azubi/Sonstige ({cell and cell[0]} / erwartet {exp}: Pia, Karl, Tom, Bert vormittags)")
        check(cell and 'Vormittag 4' in cell[1] and 'Nachmittag 3' in cell[1], f"Hinweistext nennt Vormittag/Nachmittag {cell and cell[1][:90]}")
        vm = await f.evaluate(f"(() => {{ const t = document.querySelector('.pl-table tfoot tr.bs[data-m=nm] td.bc[data-i=\"{idx}\"]'); return t ? [t.className, t.title] : null; }})()")
        check(vm and 'status-under' in vm[0] and 'Apotheker' in vm[1], f"Nachmittag rot, wenn der Apotheker fehlt – Hinweis nennt Apotheker {vm and vm[0]}")
        # Gesamt reicht, aber Apo fehlt → trotzdem rot
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.targets = x.targets || {{}}; }}, 'T'); await s.flushPending(); }})()""")
        stat = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; const m = E.staffingDay(s, '{D1}', 'all').metrics; return [m.nm.ist, m.nm.soll, m.nApo.ist, m.nApo.soll]; }})()")
        check(stat[2] == 0, f"(Probe) Nachmittag: kein Apotheker da {stat}")
        # Planer: Leiste Anstehende Termine
        check(await f.locator('.pl-split .upc').count() == 1, "Arbeitsplaner: rechts die Leiste „📌 Anstehende Termine“")
        await chef.screenshot(path=SHOT.format('planer'))

        # ================= 3. Chefkalender: keine Abwesenheits-Chips, Besetzung V/N =================
        await go(f, chef, f'#/kalender?view=month&d={D1}', 900)
        check(await f.locator('.cal-abs').count() == 0, "Kalender (Monat): keine Urlaubs-/Krank-Chips mehr")
        filt = await f.evaluate("[...document.querySelectorAll('.cal-filter span')].map(x => x.textContent)")
        check('Abwesenheiten' not in filt, f"Filter „Abwesenheiten“ ist weg {filt}")
        shift = await f.evaluate(f"[...document.querySelectorAll('.cal-shift .metric')].map(x => x.textContent).slice(0, 4)")
        check(any(x.startswith('VM') for x in shift) and any(x.startswith('NM') for x in shift), f"Vormittags-/Nachmittags-Besetzung bleibt sichtbar {shift}")
        for v in ['week', 'agenda', 'year']:
            await go(f, chef, f'#/kalender?view={v}&d={D1}', 700)
            n = await f.locator('.cal-abs, .k-abs').count()
            check(n == 0, f"Ansicht {v}: keine Abwesenheits-Anzeige ({n})")
        await go(f, chef, f'#/kalender?view=week&d={D1}', 700)
        check(await f.locator('.cal-whalf .metric').count() > 0, "Woche: Besetzung Vormittag/Nachmittag mit Personen bleibt")
        await go(f, chef, f'#/kalender?aus=abs&view=month&d={D1}', 700)
        check(await f.locator('.cal-abs').count() == 0 and await f.locator('.cal-day').count() > 27, "Alter Link mit „aus=abs“ geht weiter")

        # ================= 4. Reiter Kalender / Termine / Infos & Notizen =================
        await go(f, chef, f'#/kalender?view=month&d={D1}', 700)
        tabs = await f.evaluate("[...document.querySelectorAll('.cal-pagetabs .tab')].map(x => x.textContent)")
        check(tabs == ['📆 Kalender', '📌 Termine', '📝 Infos & Notizen'], f"Reiter im Chefkalender {tabs}")
        await f.click('.cal-pagetabs .tab[data-tab=termine]'); await chef.wait_for_timeout(600)
        check(await f.evaluate("location.hash.includes('tab=termine') && !!document.querySelector('.ev-toolbar') && !!document.querySelector('.upc')"), "Reiter Termine: Liste mit Suche und rechts die Leiste")
        await f.click('.cal-pagetabs .tab[data-tab=infos]'); await chef.wait_for_timeout(600)
        check(await f.evaluate("location.hash.includes('tab=infos')"), "Reiter Infos & Notizen")
        await go(f, chef, '#/termine?tab=termine', 800)
        check(await f.evaluate("location.hash.startsWith('#/kalender') && location.hash.includes('tab=termine')"), "Alter Link #/termine?tab=termine → Chefkalender, Reiter Termine")
        await go(f, chef, '#/termine?tab=infos', 800)
        check(await f.evaluate("location.hash.startsWith('#/kalender') && location.hash.includes('tab=infos')"), "Alter Link Infos → Chefkalender, Reiter Infos")
        await go(f, chef, '#/termine', 1500)
        # ab 7.54: die Geburtstage stehen unter ⚙️ → 👥 (eingebettet)
        ef = next((x for x in chef.frames if 'embed=1' in x.url and '#/termine' in x.url), None)
        ok = False
        if ef:
            try: ok = await ef.evaluate("document.querySelector('h1')?.textContent === 'Geburtstage' && !document.querySelector('main .tabs')")
            except Exception: ok = False
        check(await chef.evaluate("view === 'settings' && setSec === 'team'") and ok, "Geburtstage: eigene Seite ohne Termine-/Infos-/Ferien-Reiter (jetzt unter ⚙️ → 👥)")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800); f = cframe(chef)

        # ================= 5. Leiste „Anstehende Termine“ =================
        T = await f.evaluate("(async () => (await import('./js/core/dates.js')).today())()")
        add = lambda n: f"(await import('./js/core/dates.js')).addDays('{T}', {n})"
        await f.evaluate(f"""(async () => {{ const s = {STORE}, D = await import('./js/core/dates.js'); s.update(x => {{
          x.events = [
            {{ id: 'e1', title: 'Lieferant Besprechung', date: '{T}', time: '10:00', category: 'apotheke', repeat: 'none' }},
            {{ id: 'e2', title: 'Teamsitzung', date: D.addDays('{T}', -14), time: '08:30', category: 'team', repeat: 'weekly' }},
            {{ id: 'e3', title: {json.dumps(EVIL)}, date: D.addDays('{T}', 3), category: 'privat', private: true, repeat: 'none' }},
            {{ id: 'e4', title: 'Zu weit weg', date: D.addDays('{T}', 45), category: 'apotheke', repeat: 'none' }},
            {{ id: 'e5', title: 'Vergessen', date: D.addDays('{T}', -2), category: 'apotheke', repeat: 'none' }},
          ];
        }}, 'T'); await s.flushPending(); }})()""")
        await go(f, chef, f'#/kalender?view=month', 900)
        rows = await f.evaluate("[...document.querySelectorAll('.upc .upc-group .upc-row')].map(r => r.dataset.ev + '|' + r.dataset.d)")
        check(any(r.startswith('e1|') for r in rows), f"Heutiger Termin steht in der Leiste {rows[:6]}")
        check(sum(1 for r in rows if r.startswith('e2|')) >= 4, f"Serie: jedes Vorkommen der nächsten 30 Tage einzeln ({sum(1 for r in rows if r.startswith('e2|'))})")
        check(not any(r.startswith('e4|') for r in rows), "Termin in 45 Tagen steht (noch) nicht in der Leiste")
        check(any(r.startswith('e5|') for r in rows) and await f.locator('.upc-late .upc-row[data-ev=e5]').count() == 1, "Vergangener, nicht abgehakter Termin: „⚠️ Noch nicht abgehakt“")
        check(await f.evaluate("window.__x === undefined && [...document.querySelectorAll('.upc-title')].some(x => x.textContent.includes('<img'))"), "HTML-Schutz: Titel wird als Text gezeigt")
        groups = await f.evaluate("[...document.querySelectorAll('.upc-group h3')].map(x => x.textContent)")
        check(groups[0].startswith('⚠️') and 'Heute' in groups, f"Gruppen {groups}")
        await chef.screenshot(path=SHOT.format('kalender'))
        await f.locator('.upc-row[data-ev=e5] .upc-check').click(); await chef.wait_for_timeout(700)
        ok = await until(f, f"(async () => !!{STORE}.get().events.find(e => e.id === 'e5').done)()")
        check(ok, "Abhaken speichert ev.done")
        check(await f.locator('.upc-group .upc-row[data-ev=e5]').count() == 0 and await f.locator('.upc-done .upc-row[data-ev=e5]').count() == 1, "Abgehakt → unter „✓ Abgehakt“")
        # Serie: nur ein Tag abgehakt
        first = await f.evaluate("document.querySelector('.upc-group .upc-row[data-ev=e2]').dataset.d")
        await f.locator(f'.upc-group .upc-row[data-ev=e2][data-d="{first}"] .upc-check').click(); await chef.wait_for_timeout(700)
        n2 = await f.evaluate("document.querySelectorAll('.upc-group .upc-row[data-ev=e2]').length")
        check(n2 == sum(1 for r in rows if r.startswith('e2|')) - 1, f"Serie: nur dieser eine Tag abgehakt ({n2})")
        await f.locator('.upc-done summary').click(); await chef.wait_for_timeout(200)
        await f.locator('.upc-done .upc-row[data-ev=e5] .upc-check').click(); await chef.wait_for_timeout(700)
        ok = await until(f, f"(async () => !{STORE}.get().events.find(e => e.id === 'e5').done)()")
        check(ok and await f.locator('.upc-group .upc-row[data-ev=e5]').count() == 1, "Haken zurücknehmen")
        raw = json.loads(fs_get(DATA) or '{}')
        ev2 = [e for e in raw.get('state', {}).get('events', []) if e['id'] == 'e2'][0]
        check(ev2.get('done') and first in ev2['done'], "Haken steht in der Chefkalender-Datei")
        # Bearbeiten
        await f.locator('.upc-row[data-ev=e1] .upc-edit').click(); await chef.wait_for_timeout(500)
        check(await f.evaluate("[...document.querySelectorAll('.modal input')].some(i => i.value === 'Lieferant Besprechung')"), "✎ öffnet den Termin zum Bearbeiten")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)
        await f.locator('.upc-add').click(); await chef.wait_for_timeout(400)
        check(await f.locator('.modal').count() >= 1, "＋ Termin öffnet ein neues Termin-Fenster")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)
        # Einklappen, gemerkt, auch im Planer
        await f.locator('.upc-close').click(); await chef.wait_for_timeout(500)
        check(await f.locator('.upc-mini').count() == 1 and await f.locator('.cal-split.upc-closed').count() == 1, "Leiste eingeklappt (schmaler Streifen mit Zahl)")
        await go(f, chef, f'#/planer', 800)
        check(await f.locator('.upc-mini').count() == 1, "Eingeklappt gilt auch im Arbeitsplaner")
        await f.locator('.upc-open').click(); await chef.wait_for_timeout(500)
        check(await f.locator('.upc .upc-head').count() == 1, "Wieder aufgeklappt")

        # ================= 6. Besetzungsschnellübersicht: kein Soll-Reiter =================
        await go(f, chef, '#/besetzung', 800)
        tabs = await f.evaluate("[...document.querySelectorAll('main .tabs .tab')].map(x => x.textContent)")
        check(not any('Soll' in t for t in tabs) and len(tabs) == 2, f"Kein Reiter „Soll-Besetzung“ mehr {tabs}")
        check(await f.evaluate("document.querySelector('h1').textContent") == 'Besetzungsschnellübersicht', "Überschrift Besetzungsschnellübersicht")
        check(await f.locator('.sf-minbtn').count() == 1, "Knopf „📊 Mindestbesetzung einstellen“")
        await f.locator('.sf-minbtn').click(); await chef.wait_for_timeout(1200)
        check(await chef.evaluate("view === 'settings' && setSec === 'min'"), "Knopf öffnet ⚙️ → 📊 Mindestbesetzung")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800)
        f = cframe(chef)

        # ================= 7. Rechner umgezogen =================
        await go(f, chef, '#/notdienste?tab=verguetung', 900)
        check(await f.evaluate("[...document.querySelectorAll('main .tabs .tab')].some(t => t.textContent === 'Notdienst-Vergütung') && !!document.querySelector('.dut-body .tools-duty-result, .dut-body section')"), "Notdienstplaner: Reiter „Notdienst-Vergütung“ mit dem Rechner")
        check(await f.evaluate("document.querySelector('h1').textContent.startsWith('Notdienstplaner')"), "Überschrift Notdienstplaner")
        await go(f, chef, '#/konten?tab=urlaub', 900)
        check(await f.evaluate("document.querySelector('h1').textContent.startsWith('Überstunden & Urlaube')"), "Überschrift Überstunden & Urlaube")
        check(await f.evaluate("!!document.querySelector('details.acc-calc') && !document.querySelector('details.acc-calc').open"), "Urlaubsanspruch-Rechner zugeklappt vorhanden")
        await f.locator('details.acc-calc > summary').click(); await chef.wait_for_timeout(300)
        check(await f.evaluate("!!document.querySelector('details.acc-calc .tools-big')"), "Rechner rechnet (Ergebnis sichtbar)")

        # ================= 8. Anleitung im Personalkalender =================
        await chef.click('.topbar .back-personal') if False else None
        g = await chef.evaluate("JSON.stringify(GUIDE().find(t => t.k === 'chefcal'))")
        for w in ['Anstehende Termine', 'Da gesamt', 'Besetzungsschnellübersicht', 'Notdienst-Vergütung', 'Urlaubsanspruch-Rechner', 'Arbeitsplaner']:
            check(w in g, f"Anleitung erwähnt „{w}“")
        check(g.count('Werkzeuge') == 1 and 'gibt es nicht mehr' in g, "Anleitung: keine veralteten Werkzeuge")

        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        check(not errs, f"Keine Fehler {errs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
