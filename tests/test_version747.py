"""Version 7.47 – EIN Einstellungsmenü für Personal- und Chefkalender mit dem Hauptpunkt „👔 Chef“ (Unterpunkte, Reiter),
Mindestbesetzung/Arbeitszeiten/Ferien nicht mehr unter 🏖️ Urlaubsplanung, Seiten des Chefkalenders eingebettet,
⚙️ im Chefkalender öffnet dasselbe Menü, Chefkalender-Texte in der Sie-Form.
Zwei PCs: Chef-Büro (localhost) und HV (pc3.localhost). Nur erfundene Namen."""
import asyncio, glob, json, os, re, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

STORE = "(await import('./js/core/store.js'))"


def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
    return fr[0] if fr else None


def eframe(pg):
    fr = [f for f in pg.frames if 'embed=1' in f.url]
    return fr[0] if fr else None


async def wait_sel(pg, getf, sel, ms=12000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = getf(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None


async def until(pg, js, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await pg.wait_for_timeout(250)
    return False


async def until_f(pg, getf, js, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = getf(pg)
        try:
            if f and await f.evaluate(js): return True
        except Exception: pass
        await pg.wait_for_timeout(250)
    return False


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)
        await chef.set_viewport_size({'width': 1400, 'height': 900})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.48', "Version 7.47")

        await chef.evaluate("""async () => { await mutate(x => { x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}]; }); }""")
        # Chefkalender mit Passwort anlegen (erfundene Daten)
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.settings.ownerName = 'Testchef';
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'a', savedAt: new Date().toISOString() }) });
        }""")

        # ================= 1. Aufbau der Liste links =================
        await chef.evaluate("openSettings('setup')"); await chef.wait_for_timeout(300)
        g = await chef.evaluate("[...document.querySelectorAll('.set-nav .setg')].map(e => e.textContent)")
        check(g == ['Dieser PC', 'Melden & Töne', 'Reiter einrichten', '👔 Chef · Personal', '👔 Chef · Planung', '👔 Chef · Chefkalender & Schutz', 'Daten & Hilfe'], f"Gruppen mit Hauptpunkt 👔 Chef {g}")
        secs = await chef.evaluate("[...document.querySelectorAll('.set-nav button[data-sec]:not(.subn)')].map(b => b.dataset.sec)")
        want = ['team', 'work', 'min', 'ferien', 'vacrules', 'c_notdienst', 'c_apotheken', 'c_kuerzel', 'chefcal', 'c_aussehen', 'c_daten', 'pin']
        check(all(k in secs for k in want) and secs.index('team') < secs.index('work') < secs.index('min') < secs.index('ferien') < secs.index('chefcal') < secs.index('pin'), f"Alle Chef-Unterpunkte in der richtigen Reihenfolge {secs}")
        check(await chef.locator('.set-nav button[data-sec=min]').inner_text() and 'Mindestbesetzung' in await chef.locator('.set-nav button[data-sec=min]').inner_text(), "Mindestbesetzung steht unter 👔 Chef")
        # 🏖️ Urlaubsplanung: nur noch Hinweis + Knöpfe zu den neuen Stellen
        await chef.evaluate("goSec('vac')"); await chef.wait_for_timeout(300)
        t = await chef.inner_text('#setBody')
        check(await chef.locator('#setBody .vmintab').count() == 0 and await chef.locator('#setBody .vperson').count() == 0 and await chef.locator('#vfName').count() == 0, "Unter 🏖️ Urlaubsplanung stehen keine Mindestbesetzung, Arbeitszeiten und Ferien mehr")
        check(await chef.locator('#vacMoved [data-go=work]').count() == 1 and await chef.locator('#vacMoved [data-go=min]').count() == 1 and await chef.locator('#vacMoved [data-go=ferien]').count() == 1 and 'Jetzt unter „Chef“' in t, "Hinweis „Jetzt unter Chef“ mit Knöpfen dorthin")
        await chef.click('#vacMoved [data-go=min]'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'min' and await chef.locator('.vmintab[data-season=winter]').count() == 1 and await chef.locator('.vmintab[data-season=sommer]').count() == 1 and await chef.locator('#vspAddR').count() == 1, "📊 Mindestbesetzung: Sommer/Winter-Tabellen und besondere Zeiträume")
        await chef.evaluate("goSec('work')"); await chef.wait_for_timeout(300)
        check(await chef.locator('.vperson').count() == 2 and 'Urlaubstage' in await chef.inner_text('#setBody'), "🕐 Arbeitszeiten & Urlaubstage: je Mitarbeiter Wochenplan und Urlaubstage")
        await chef.evaluate("goSec('ferien')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#vfName').count() == 1 and await chef.locator('#chefSubs button').count() == 2, "🏫 Ferien & Feiertage: Reiter „Schulferien“ und „Feiertage & Brauchtum“, Schulferien zuerst")
        # Mindestbesetzung eintragen geht weiter (gleiche Felder)
        await chef.evaluate("goSec('min')"); await chef.wait_for_timeout(300)
        row = chef.locator(".vmintab[data-season=winter] tbody tr").nth(0)
        await row.locator("input.vnum").nth(0).fill("3"); await row.locator("input.vnum").nth(0).dispatch_event('change'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("VC().min.winter[0][0]") == 3, "Mindestbesetzung wird wie bisher gespeichert")
        # HV: keine Chef-Punkte zum Einstellen
        await sync(hv); await hv.evaluate("openSettings('setup')"); await hv.wait_for_timeout(300)
        hs = await hv.evaluate("[...document.querySelectorAll('.set-nav button[data-sec]:not(.subn)')].map(b => b.dataset.sec)")
        check(not any(k in hs for k in ['work', 'min', 'ferien', 'vacrules', 'c_kuerzel', 'c_aussehen', 'chefcal', 'vac']) and 'team' in hs and 'pin' in hs, f"HV: Chef-Punkte unsichtbar, 👥 und 🔒 nur zum Ansehen {hs}")
        await hv.evaluate("openSettings('min')"); await hv.wait_for_timeout(300)
        check(await hv.locator('.vnum').count() == 0, "HV: Mindestbesetzung auch direkt aufgerufen nicht einstellbar")

        # ================= 2. ⚙️ im Chefkalender öffnet dasselbe Menü =================
        await chef.click('#tabChef'); await chef.wait_for_timeout(1500)
        f = await wait_sel(chef, cframe, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_sel(chef, cframe, '.topbar .back-personal', 15000)
        check(f is not None, "Chefkalender entsperrt")
        await f.evaluate("location.hash = '#/einstellungen'"); await chef.wait_for_timeout(1500)
        r = await chef.evaluate("[view, setSec, setSubTab.chefcal, !!document.getElementById('chefBackBar'), document.body.classList.contains('chefv')]")
        check(r == ['settings', 'chefcal', 'main', True, False], f"⚙️ im Chefkalender → gemeinsames Menü, 👔 Chefkalender, „← Zurück zum Chefkalender“ {r}")
        check(await f.evaluate("location.hash") != '#/einstellungen', "Chefkalender bleibt auf seiner vorigen Seite (keine eigene Einstellungsseite mehr)")
        tabs = await chef.evaluate("[...document.querySelectorAll('#chefSubs button')].map(b => b.dataset.sub)")
        check(tabs == ['main', 'c:sicherheit', 'c:gemeinsam'], f"👔 Chefkalender: Reiter Ein/Aus, Passwort & Sicherheit, Verbindung {tabs}")
        check('Chefkalender eingeschaltet' in await chef.inner_text('#setBody'), "Reiter „Ein/Aus“: Schalter des Personalkalenders")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v747_chefcal.png'))
        await f.evaluate("location.hash = '#/einstellungen?tab=kuerzel'"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        r = await chef.evaluate("[view, setSec, setSubTab.c_kuerzel]")
        check(r == ['settings', 'c_kuerzel', 'c:kuerzel'] and e is not None, f"⚙️ → Kürzel öffnet 👔 Chef → 🎨 Kürzel & Markierungen {r}")
        et = await e.inner_text('main')
        check('Kürzel für den Planer' in et and 'Sie' in et and ' du ' not in et, "Eingebettete Seite zeigt die Kürzel (Sie-Form)")
        vis = await e.evaluate("['.set-subnav', '.set-section-head', '.set-mobile-nav', '.topbar', '.skip-link'].map(s => { const x = document.querySelector(s); return !!x && x.offsetParent !== null; })")
        check(vis == [False] * 5, f"Eingebettet: keine eigene Navigation, keine Kopfzeile {vis}")
        hgt = await chef.evaluate("(() => { const f = document.getElementById('chefEmb'), r = f.getBoundingClientRect(); return [r.height >= 420, r.top + r.height <= innerHeight + 2]; })()")
        check(hgt == [True, True], f"Eingebettete Seite füllt den sichtbaren Platz {hgt}")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v747_kuerzel.png'))

        # ================= 3. Reiter, Neuzeichnen, Speichern =================
        await chef.evaluate("goSec('c_aussehen')"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        tabs = await chef.evaluate("[...document.querySelectorAll('#chefSubs button')].map(b => b.textContent)")
        check(len(tabs) == 3 and 'Legende' in tabs[2], f"🖌️ Aussehen: drei Reiter {tabs}")
        await chef.click('#chefSubs button[data-sub="c:legende"]'); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        check('Legende' in await e.inner_text('main') and await chef.locator('#chefSubs button.active').get_attribute('data-sub') == 'c:legende', "Reiter „Legende“ zeigt die Legende")
        await e.evaluate("window.__keep = 747")
        await chef.evaluate("render()"); await chef.evaluate("reload(true)"); await chef.wait_for_timeout(1200)
        check(await eframe(chef).evaluate("window.__keep") == 747, "Neuzeichnen (Abgleich alle 10 s) lädt die eingebettete Seite nicht neu")
        q = await chef.evaluate("setFind('legende').slice(0, 3).map(x => x.k)")
        check('c_aussehen' in q, f"Suche findet Punkte des Chefkalenders über ihre Reiter {q}")
        # Speichern in der eingebetteten Seite → Chefkalender sieht es
        await chef.evaluate("goSec('vacrules')"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main input', 15000)
        inp = e.locator("label:has-text('Name des Chefs') input, .field:has-text('Name des Chefs') input").first
        await inp.fill('Dr. Erfunden'); await inp.dispatch_event('change'); await chef.wait_for_timeout(200)
        ok = await until_f(chef, cframe, f"(async () => {STORE}.get().settings.ownerName === 'Dr. Erfunden')()", 8000)
        check(ok, "📏 Regeln: Änderung gilt sofort im geöffneten Chefkalender")
        # Ausstehendes wird beim Verlassen gespeichert
        e = eframe(chef)
        await e.evaluate(f"(async () => {STORE}.update(d => {{ d.settings.ownerName = 'Dr. Sofort'; }}, 'Test'))()")
        await chef.evaluate("goSec('team')"); await chef.wait_for_timeout(100)
        ok = await until_f(chef, cframe, f"(async () => {STORE}.get().settings.ownerName === 'Dr. Sofort')()", 8000)
        check(ok and eframe(chef) is None, "Beim Wechsel auf einen anderen Punkt wird vorher gespeichert")
        # Link aus der eingebetteten Seite in den Chefkalender
        await chef.evaluate("goSec('c_apotheken')"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        check('Apotheken' in await e.inner_text('main'), "🏥 Apotheken & Filialen")
        await e.evaluate("location.hash = '#/einstellungen?tab=markierungen'"); await chef.wait_for_timeout(800)
        r = await chef.evaluate("[setSec, setSubTab.c_kuerzel]")
        check(r == ['c_kuerzel', 'c:markierungen'], f"Link auf eine andere Einstellungsseite → passender Punkt im Menü {r}")
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        await e.evaluate("location.hash = '#/planer'"); await chef.wait_for_timeout(1000)
        check(await chef.evaluate("view") == 'chefcal' and '#/planer' in await cframe(chef).evaluate("location.hash"), "Link zum Planer → Chefkalender, Planer")
        await f.evaluate("location.hash = '#/notdienste?tab=stunden'"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("view") == 'chefcal', "Notdienste → Stunden bleibt im Chefkalender")
        await chef.evaluate("openSettings('c_notdienst')"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        check('Notdienst-Typen' in await e.inner_text('main') and await e.locator('.tabs, .tab-bar').count() == 0, "🚑 Notdienst-Arten & Stunden: nur die Einstellungen (ohne Liste/Jahr)")
        await chef.evaluate("goSec('ferien')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#chefSubs button').count() == 2 and await chef.locator('#vfName').count() == 1, "🏫 Ferien & Feiertage: zwei Reiter, Schulferien zuerst")
        await f.evaluate("location.hash = '#/einstellungen?tab=feiertage'"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        r = await chef.evaluate("[setSec, document.querySelector('#chefSubs button.active').dataset.sub]")
        check(r == ['ferien', 'c:feiertage'] and 'Feiertag' in await e.inner_text('main'), f"Feiertage aus dem Chefkalender → 🏫 Ferien & Feiertage, Reiter „Feiertage & Brauchtum“ {r}")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800)
        check(await chef.evaluate("view") == 'chefcal', "„← Zurück zum Chefkalender“")
        # Gemeinsame Einstellungen aus dem Chefkalender → 👔 Chef
        r = await chef.evaluate("(KCHEF.openShared('vac'), [view, setSec])")
        check(r == ['settings', 'work'], f"Alter Sprung „🏖️“ aus dem Chefkalender führt zu 🕐 Arbeitszeiten {r}")

        # ================= 4. gesperrt → Passwort in der eingebetteten Seite =================
        await chef.evaluate("chefDrop(true)"); await chef.wait_for_timeout(800)
        await chef.evaluate("goSec('c_daten')"); await chef.wait_for_timeout(300)
        e = await wait_sel(chef, eframe, '#lock-secret', 15000)
        check(e is not None, "Chefkalender gesperrt: eingebettete Seite fragt nach dem Passwort")
        await e.fill('#lock-secret', '4711'); await e.click('.lock-form button[type=submit]')
        e = await wait_sel(chef, eframe, 'main .card, main section', 15000)
        check(e is not None and 'Sicherung' in await e.inner_text('main'), "Nach dem Passwort: 💾 Daten & Sicherung")

        # ================= 5. Chefkalender ausgeschaltet =================
        await chef.evaluate("chefSetOff(true)"); await chef.wait_for_timeout(800)
        await chef.evaluate("goSec('ferien')"); await chef.wait_for_timeout(300)
        secs = await chef.evaluate("[...document.querySelectorAll('.set-nav button[data-sec]:not(.subn)')].map(b => b.dataset.sec)")
        check(not any(k.startswith('c_') for k in secs) and 'vacrules' not in secs and 'min' in secs and 'chefcal' in secs, f"Ausgeschaltet: nur die Punkte des Personalkalenders bleiben {secs}")
        check(await chef.locator('#chefSubs').count() == 0 and await chef.locator('#vfName').count() == 1 and eframe(chef) is None, "Ferien ohne Reiter, keine eingebettete Seite")
        await chef.evaluate("goSec('chefcal')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#chefSubs').count() == 0 and 'Chefkalender eingeschaltet' in await chef.inner_text('#setBody'), "👔 Chefkalender: nur der Schalter zum Wiedereinschalten")
        await chef.evaluate("chefSetOff(false)"); await chef.wait_for_timeout(600)

        # ================= 6. Sie-Form im Chefkalender =================
        bad = []
        pat = re.compile(r"\b(du|Du|dein|Dein|deine|Deine|deinen|deinem|deiner|dich|kannst|musst|hast|bist|willst|siehst|brauchst|trägst|wählst|klickst)\b")
        strpat = re.compile(r"'(?:[^'\\\n]|\\.)*'|`[^`]*`")
        for fn in glob.glob(os.path.join(HERE, '..', 'chef', 'js', '**', '*.js'), recursive=True):
            for i, line in enumerate(open(fn, encoding='utf-8')):
                if line.lstrip().startswith('//'): continue
                for s in strpat.findall(line):
                    if ' ' in s.strip("'`").strip() and not s.strip("'`").startswith('mk ') and pat.search(s): bad.append(f"{os.path.basename(fn)}:{i + 1}: {s[:60]}")
        check(not bad, f"Chefkalender-Texte überall in der Sie-Form {bad[:5]}")

        # ================= 7. Anleitung =================
        gt = await chef.evaluate("GUIDE().find(t => t.k === 'settings').s.map(s => s[0] + ' ' + s[1]).join(' ')")
        check('👔 Chef – ein Einstellungsmenü' in gt and 'Mindestbesetzung' in gt and 'Aussehen' in gt and 'Zurück zum Chefkalender' in gt, "Anleitung: Abschnitt „👔 Chef – ein Einstellungsmenü …“")
        vt = await chef.evaluate("GUIDE().find(t => t.k === 'vac').s.map(s => s[1]).join(' ')")
        check('⚙️ → 🏖️ Urlaubsplanung → <b>👥 Mindestbesetzung' not in vt and '👔 Chef → 📊 Mindestbesetzung' in vt, "Anleitung (Urlaub): Mindestbesetzung unter 👔 Chef")
        ct = await chef.evaluate("GUIDE().find(t => t.k === 'chefcal').s.map(s => s[0]).join('|')")
        check('⚙️ Einstellungen des Chefkalenders' in ct, "Anleitung (Chefkalender): ⚙️ öffnet dasselbe Menü")
        r = await chef.evaluate("guideSearch('mindestbesetzung verschoben').hits.map(h => h.title || h[0] || '').join('|')")
        check('Chef' in r, f"Suche „mindestbesetzung verschoben“ findet den neuen Abschnitt {r[:120]}")
        r = await chef.evaluate("(() => { const keys = SET_SECS.map(s => s[0]), out = []; GUIDE().forEach(t => t.s.forEach(s => { [...s[1].matchAll(/openSettings\\('([a-z_]+)'\\)/g)].forEach(m => { if (!keys.includes(m[1]) && !m[1].startsWith('nc_')) out.push(m[1]); }); })); return out; })()")
        check(r == [], f"Alle Einstellungs-Sprünge der Anleitung gültig {r}")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
