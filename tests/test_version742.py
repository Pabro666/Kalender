"""Version 7.42 – 👔 Chefkalender im Kalender Apotheke (nur Chef-Büro), Daten auf X: (ab 7.44 unverschlüsselt, Kalender mit Passwort).
Zwei Chef-PCs (localhost, 127.0.0.1) und eine HV (pc3.localhost). Nur erfundene Namen."""
import asyncio, json, os, re, sys, tempfile, time, urllib.request
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE, FAKE

FS = 'http://localhost:8765/fs/'
DATA = 'Chef-Kalender__chef-kalender-daten.json'

def fs_get(name):
    try:
        with urllib.request.urlopen(FS + urllib.request.quote(name)) as r: return r.read().decode('utf-8') or None   # fehlende Datei = leer
    except Exception: return None

def fs_list(prefix):
    with urllib.request.urlopen(FS + '?list=' + urllib.request.quote(prefix)) as r: return json.loads(r.read())

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url]
    return fr[0] if fr else None

async def wait_frame(pg, sel, ms=8000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = cframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

STORE = "(await import('./js/core/store.js'))"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        chef2 = await open_pc(b, 'http://127.0.0.1:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        ferrs = []
        for pg in (chef, chef2):
            pg.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)

        # ================= 1. Reiter nur im Chef-Büro =================
        check(await chef.locator('#tabChef').is_visible(), "Chef-Büro: Reiter „👔 Chefkalender“ sichtbar")
        check(not await hv.locator('#tabChef').is_visible(), "HV: kein Reiter Chefkalender")
        check(await hv.evaluate("SET_SECS.filter(setVis).every(x => x[0] !== 'chefcal') && !NCV().some(c => c.k === 'chefcal')"), "HV: keine Einstellung und keine Benachrichtigungs-Seite Chefkalender")
        check(await hv.evaluate("KCHEF.dir() === null"), "HV: der Chefkalender bekommt keinen Ordner")
        check(not await chef.evaluate("!!document.getElementById('chefFrame')"), "Chefkalender wird erst beim ersten Öffnen geladen")
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
        await chef.click('#tabChef')
        f = await wait_frame(chef, '#ob-opt-json')
        check(f is not None, "Erstes Öffnen: Auswahl „Sicherung laden / Excel / Demo / Leer“")
        r = await chef.evaluate("[document.body.classList.contains('chefv'), getComputedStyle(document.getElementById('hdr')).display, getComputedStyle(document.getElementById('chefWrap')).display, view]")
        check(r == [True, 'none', 'block', 'chefcal'], f"Ganze Ansicht wechselt (Kopfzeile weg, Chefkalender füllt das Fenster) {r}")
        check(await f.evaluate("!!window.parent.KCHEF && window.parent.KCHEF.dir() !== null"), "Chefkalender bekommt den Ordner X: vom Hauptprogramm")

        # ================= 2. Alte Sicherung übernehmen =================
        BDAY = await chef.evaluate("today().slice(5)")
        old = {'app': 'chef-kalender', 'exportedAt': '2026-01-01T00:00:00Z', 'state': {
            'schemaVersion': 1, 'settings': {'year': 2026, 'state': 'NW'},
            'staff': [{'id': 'st_a1', 'name': 'Erika Testfrau', 'short': 'ET', 'roleId': 'pta', 'birthday': '1980-' + BDAY, 'active': True},
                      {'id': 'st_a2', 'name': 'Bodo Beispiel', 'short': 'BB', 'roleId': 'apo', 'active': True}],
            'events': [{'id': 'ev_old1', 'date': '2026-03-03', 'title': 'Steuerberater Altdaten', 'category': 'apotheke', 'repeat': 'none'}]}}
        tmp = os.path.join(tempfile.mkdtemp(), 'chef-sicherung-alt.json'); open(tmp, 'w').write(json.dumps(old))
        await f.set_input_files('#ob-json', tmp); await chef.wait_for_timeout(600)
        f = await wait_frame(chef, '.lock-wide')
        check(f is not None, "Nach dem Laden: Passwort festlegen")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v742_passwort.png'))
        check(fs_get(DATA) is None, "Vor dem Passwort wird NICHTS gespeichert")
        txt = await f.inner_text('.lock-wide')
        check('mindestens 4 Zeichen' in txt and 'einmal nach dem Start' in txt, "Hinweis: Länge selbst bestimmen (mind. 4), nur einmal nach dem Start")
        pws = f.locator('.lock-wide input[type=password]')
        await pws.nth(0).fill('12'); await pws.nth(1).fill('12'); await f.click('.lock-wide button[type=submit]'); await chef.wait_for_timeout(200)
        check('mindestens 4' in await f.inner_text('.lock-error'), "Zu kurzes Passwort (2 Zeichen) wird abgelehnt")
        await pws.nth(0).fill('4711'); await pws.nth(1).fill('4712'); await f.click('.lock-wide button[type=submit]'); await chef.wait_for_timeout(200)
        check('stimmen nicht' in await f.inner_text('.lock-error'), "Unterschiedliche Wiederholung wird abgelehnt")
        await pws.nth(1).fill('4711'); await f.click('.lock-wide button[type=submit]')
        ok = False
        for _ in range(60):
            await chef.wait_for_timeout(250)
            if await f.locator('.set-recovery').count(): ok = True; break
        check(ok, "4-stelliges Passwort angenommen → Wiederherstellungscode erscheint")
        code = (await f.inner_text('.set-recovery-code')).strip()
        check(bool(re.match(r'^[A-Z0-9]{5}(-[A-Z0-9]{5}){3}$', code)), f"Code im Format XXXXX-XXXXX-XXXXX-XXXXX ({code})")
        await f.click('.set-recovery input[type=checkbox]'); await f.click('.set-recovery button:has-text("Fertig")'); await chef.wait_for_timeout(800)
        check(await f.locator('.topbar .back-personal').count() == 1, "Chefkalender offen, oben „← Personalkalender“")
        await chef.wait_for_timeout(400); await chef.screenshot(path=os.path.join(HERE, 'screenshot_v742_chefkalender.png'))
        raw = fs_get(DATA) or ''
        check('"plain":1' in raw.replace(' ', '') and '"wraps"' in raw and 'Erika' in raw and '"vault"' not in raw, "Datei auf X: ab 7.44 unverschlüsselt (nur das Programm hat ein Passwort)")
        check(any(n.startswith('chef-sicherung-') for n in fs_list('Chef-Kalender__Sicherungen__')), "Tagessicherung in Chef-Kalender/Sicherungen angelegt")
        n = await f.evaluate(f"(async () => {STORE}.get().staff.map(s => s.name))()")
        check(n == ['Erika Testfrau', 'Bodo Beispiel'], f"Mitarbeiter aus der alten Sicherung übernommen {n}")
        mf = json.loads(fs_get('aufgaben-kalender-daten.json') or '{}')
        check('Erika' not in json.dumps(mf), "In der gemeinsamen Datendatei steht nichts aus dem Chefkalender")

        # ================= 3. Zurück zum Personalkalender =================
        await f.click('.topbar .back-personal'); await chef.wait_for_timeout(300)
        r = await chef.evaluate("[view, document.body.classList.contains('chefv'), getComputedStyle(document.getElementById('hdr')).display !== 'none']")
        check(r == ['memo', False, True], f"„← Personalkalender“ führt zurück dorthin, wo man vorher war (Memos) {r}")
        check(await chef.evaluate("!!document.getElementById('chefFrame')"), "Chefkalender bleibt im Hintergrund offen (kein neues Passwort)")
        await chef.click('#tabChef'); await chef.wait_for_timeout(300)
        f = cframe(chef)
        check(await f.locator('.topbar').count() == 1 and await f.locator('.lock-card').count() == 0, "Wieder hinein: ohne Passwort")

        # ================= 4. Ändern → gespeichert =================
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_t1', date: '2026-05-05', title: 'Bankgespräch Geheimtermin', category: 'apotheke', repeat: 'none' }}); }}, 'Test'); await s.flushPending(); }})()")
        raw = fs_get(DATA) or ''
        check('Geheimtermin' in raw and '"saveId"' in raw, "Neuer Termin gespeichert (ab 7.44 unverschlüsselt)")

        # ================= 5. Neustart in derselben Sitzung (z. B. stilles Update) → kein Passwort =================
        await chef.reload(); await chef.wait_for_timeout(400)
        await chef.evaluate(FAKE); await chef.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await chef.wait_for_timeout(600)
        await chef.evaluate("window.__plays=[]; const _p=playSound; playSound=(k,t,f)=>{window.__plays.push([k,t||null]); _p(k,t,f);}; 0")
        check(await chef.evaluate("!!document.getElementById('chefFrame')"), "Nach Neuladen: schon entsperrter Chefkalender lädt im Hintergrund (für Erinnerungen)")
        await chef.evaluate("setView('chefcal')")
        f = await wait_frame(chef, '.topbar .back-personal')
        check(f is not None, "Nach Neuladen in derselben Sitzung: kein Passwort nötig")

        # ================= 6. Zweiter Chef-PC: Passwort einmal, gleichzeitig arbeiten =================
        await sync(chef2)
        await chef2.click('#tabChef')
        f2 = await wait_frame(chef2, '#lock-secret')
        check(f2 is not None, "Zweiter Chef-PC: fragt das Passwort")
        await f2.fill('#lock-secret', '0000'); await f2.click('.lock-form button[type=submit]')
        ok = False
        for _ in range(40):
            await chef2.wait_for_timeout(250)
            if 'falsch' in (await f2.inner_text('.lock-card')): ok = True; break
        check(ok, "Falsches Passwort: „Das Passwort ist falsch.“")
        await f2.fill('#lock-secret', '4711'); await f2.click('.lock-form button[type=submit]')
        f2 = await wait_frame(chef2, '.topbar .back-personal', 15000)
        check(f2 is not None, "Richtiges Passwort: Chefkalender offen")
        n = await f2.evaluate(f"(async () => {STORE}.get().events.map(e => e.title).sort())()")
        check('Bankgespräch Geheimtermin' in n, f"Zweiter PC sieht den Termin des ersten {n}")
        f = cframe(chef)
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_p1', date: '2026-06-01', title: 'Termin von PC eins', repeat: 'none' }}); }}); }})()")
        await f2.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_p2', date: '2026-06-02', title: 'Termin von PC zwei', repeat: 'none' }}); }}); }})()")
        await f.evaluate(f"(async () => {STORE}.flushPending())()"); await f2.evaluate(f"(async () => {STORE}.flushPending())()")
        await f.evaluate(f"(async () => {STORE}.poll())()"); await f2.evaluate(f"(async () => {STORE}.poll())()")
        a = await f.evaluate(f"(async () => {STORE}.get().events.map(e => e.id).sort())()")
        b2 = await f2.evaluate(f"(async () => {STORE}.get().events.map(e => e.id).sort())()")
        check('ev_p1' in a and 'ev_p2' in a and a == b2, f"Gleichzeitig an zwei Chef-PCs eingetragen: beide Termine überall da {a} {b2}")

        # ================= 7. Erinnerungen (nur hier, nie in der Datei) =================
        hm, day, hour = await chef.evaluate("(() => { const d = new Date(Date.now() + 600000); return [String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'), isoDate(d), new Date().getHours()]; })()")
        await chef.evaluate("lsSet('firedChef', '{}'); notes = notes.filter(n => n.cat !== 'chefcal'); window.__notifs = []; window.__plays = []; 0")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_rem', date: '{day}', time: '{hm}', title: 'Wichtig: Notar <img src=x onerror=window.__x=1>', repeat: 'none' }}); }}); await s.flushPending(); }})()")
        await chef.wait_for_timeout(800); await chef.evaluate("checkReminders()"); await chef.wait_for_timeout(300)
        ns = await chef.evaluate("notes.filter(n => n.cat === 'chefcal').map(n => [n.title, n.text, !!n.priv, !!n.imp])")
        check(any('Notar' in x[0] and 'Min.' in x[1] and x[2] and x[3] for x in ns), f"Termin in 10 Min.: Erinnerung (wichtig, nur an diesem PC) {ns}")
        if hour >= 8: check(any('Erika Testfrau' in x[0] for x in ns), f"Geburtstag heute: Meldung {ns}")
        check(await chef.evaluate("!window.__x && !document.querySelector('#toasts img')"), "Kein eingeschleuster Code im Hinweisfenster")
        check(await chef.evaluate("window.__plays.length > 0 && window.__notifs.some(n => /Notar/.test(n.title))"), "Ton und Windows-Meldung")
        await chef.evaluate("inboxFlush()"); await chef.wait_for_timeout(600)
        mf = fs_get('aufgaben-kalender-daten.json') or ''
        check('Notar' not in mf and 'Erika' not in mf, "Erinnerungen stehen NICHT in der gemeinsamen Datei auf X:")
        check('Notar' not in (await chef.evaluate("localStorage.getItem('la_notes:chef') || lsGet('notes:chef') || ''")), "… und nicht im Browser-Speicher")
        await chef.evaluate("window.__notifs = []; checkReminders()"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("!window.__notifs.length"), "Erinnerung kommt nur einmal")
        r = await chef.evaluate("NCV().some(c => c.k === 'chefcal') && !!document.querySelector('#toasts .toast')")
        check(r, "Bereich 👔 Chefkalender in den Benachrichtigungen (Chef-Büro)")
        await chef.evaluate("openSettings('nc_chefcal')"); await chef.wait_for_timeout(300)
        t = await chef.inner_text('#setBody')
        check('Termine im Chefkalender' in t and 'Geburtstage im Chefkalender' in t, "Benachrichtigungs-Seite mit beiden Arten")
        await chef.evaluate("openSettings('tone')"); await chef.wait_for_timeout(200)
        check('Chefkalender' in await chef.inner_text('#setBody'), "Eigener Ton für den Chefkalender")
        await hv.evaluate("openSettings('tone')"); await hv.wait_for_timeout(200)
        check('Chefkalender' not in await hv.inner_text('#setBody'), "HV: kein Ton „Chefkalender“")

        # ================= 8. Ausschalten (für alle Chef-PCs) =================
        await chef.evaluate("openSettings('chefcal')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#chefCard').is_visible() and not await chef.locator('#chefWarn').count(), "⚙️ → 👔 Chefkalender: eingeschaltet, ohne ❗")
        await chef.click('#chefCard label.switch'); await chef.wait_for_timeout(1200)
        check(await chef.evaluate("data.settings.chefCal.off === true"), "Ausgeschaltet (gemeinsame Einstellung)")
        check(not await chef.locator('#tabChef').is_visible() and not await chef.evaluate("!!document.getElementById('chefFrame')"), "Reiter weg, Chefkalender geschlossen")
        check(await chef.locator('#chefWarn').count() == 1 and '❗ ausgeschaltet' in await chef.inner_text('#chefCard'), "In den Einstellungen mit ❗ markiert")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v742_aus.png'))
        check(not await chef.evaluate("NCV().some(c => c.k === 'chefcal')") and not await chef.evaluate("notes.some(n => n.cat === 'chefcal')"), "Keine Benachrichtigungen mehr aus dem Chefkalender")
        await chef.evaluate("setView('chefcal')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view") == 'cal', "Ausgeschaltet: Chefkalender lässt sich nicht öffnen")
        await sync(chef2); await chef2.wait_for_timeout(1500)
        check(not await chef2.locator('#tabChef').is_visible() and not await chef2.evaluate("!!document.getElementById('chefFrame')"), "Zweiter Chef-PC: Reiter auch weg")
        check(await chef2.evaluate("view") != 'chefcal', "Zweiter Chef-PC: zurück im Personalkalender")
        await chef.evaluate("openSettings('chefcal')"); await chef.wait_for_timeout(200)
        await chef.click('#chefCard label.switch'); await chef.wait_for_timeout(1200)
        check(await chef.locator('#tabChef').is_visible() and not await chef.locator('#chefWarn').count(), "Wieder eingeschaltet: Reiter da, ❗ weg")
        await chef.click('#chefOpenBtn')
        f = await wait_frame(chef, '#lock-secret')
        check(f is not None, "Nach dem Ausschalten war er gesperrt → Passwort nötig")
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal', 15000)
        n = await f.evaluate(f"(async () => {STORE}.get().events.length)()") if f else 0
        check(n >= 4, f"Daten nach dem Aus-/Einschalten unverändert da ({n} Termine)")

        # ================= 9. Sperren und Arbeitsplatz-Wechsel =================
        await f.click('.lock-now'); await chef.wait_for_timeout(800)
        check(await f.locator('#lock-secret').count() == 1, "🔒 sperrt sofort")
        check(not await f.evaluate("(async () => !!(await import('./js/core/store.js')).get())()"), "Gesperrt: keine Daten mehr im Speicher")
        await chef.reload(); await chef.wait_for_timeout(300)
        await chef.evaluate(FAKE); await chef.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await chef.wait_for_timeout(500)
        await chef.evaluate("setView('chefcal')")
        f = await wait_frame(chef, '#lock-secret')
        check(f is not None, "Nach 🔒 hilft auch Neuladen nicht – Passwort nötig")
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal', 15000)
        await chef.evaluate("switchRole('hv')"); await chef.wait_for_timeout(1500)
        check(not await chef.evaluate("!!document.getElementById('chefFrame')") and not await chef.locator('#tabChef').is_visible(), "Wechsel zur HV: Chefkalender zu, Reiter weg")
        await chef.evaluate("switchRole('chef')"); await chef.wait_for_timeout(1200)
        await chef.evaluate("setView('chefcal')")
        f = await wait_frame(chef, '#lock-secret')
        check(f is not None, "Zurück ins Chef-Büro: Passwort wieder nötig")

        # ================= 10. Stilles Update wartet =================
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal', 15000)
        await chef.evaluate("lastAct = 0; chefAct = 0"); await f.click('.topbar'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("updateBusy()"), "Maus im Chefkalender → stilles Update wartet")

        # ================= 11. Wiederherstellungscode =================
        await f.click('.lock-now'); await chef.wait_for_timeout(600)
        await f.click('.lock-link'); await chef.wait_for_timeout(200)
        await f.fill('#lock-secret', code); await f.click('.lock-form button[type=submit]')
        ok = False
        for _ in range(60):
            await chef.wait_for_timeout(250)
            if 'Neues Passwort festlegen' in await f.inner_text('.lock-card'): ok = True; break
        check(ok, "Mit dem Wiederherstellungscode entsperrt → neues Passwort festlegen")
        pw = f.locator('.lock-card input[type=password]')
        await pw.nth(0).fill('neu12'); await pw.nth(1).fill('neu12'); await f.click('.lock-card button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal', 15000)
        check(f is not None, "Neues Passwort (5 Zeichen) gespeichert")
        await sync(chef2); await chef2.wait_for_timeout(500)
        await chef2.click('#tabChef')
        f2 = await wait_frame(chef2, '#lock-secret')
        await f2.fill('#lock-secret', '4711'); await f2.click('.lock-form button[type=submit]'); await chef2.wait_for_timeout(2500)
        check('falsch' in await f2.inner_text('.lock-card'), "Altes Passwort gilt am zweiten Chef-PC nicht mehr")
        await f2.fill('#lock-secret', 'neu12'); await f2.click('.lock-form button[type=submit]')
        f2 = await wait_frame(chef2, '.topbar .back-personal', 15000)
        check(f2 is not None, "Neues Passwort gilt auch am zweiten Chef-PC")

        # ================= 12. Einstellungen im Chefkalender =================
        # ab 7.47: ⚙️-Seiten des Chefkalenders stehen im EINEN Einstellungsmenü (eingebettete Seite)
        emb = lambda: [x for x in chef.frames if 'embed=1' in x.url]
        await f.evaluate("location.hash = '#/einstellungen?tab=sicherheit'"); await chef.wait_for_timeout(2500)
        check(await chef.evaluate("[view, setSec, setSubTab.c_sicher]") == ['settings', 'c_sicher', 'c:sicherheit'] and len(emb()) == 1, "⚙️ im Chefkalender öffnet das gemeinsame Einstellungsmenü (👔 Chef → Passwort & Sicherheit)")
        t = await emb()[0].inner_text('main')
        check('X:' in t and 'Schutz ausschalten' not in t and 'Automatische Sperre' not in t, "Passwort & Sicherheit: kein Ausschalten, keine automatische Sperre")
        await chef.evaluate("goSec('c_daten')"); await chef.wait_for_timeout(2500)
        t = await emb()[0].inner_text('main')
        check('Chef-Kalender' in t and 'Alle Daten löschen' not in t and 'Datenordner wählen' not in t, "Daten & Sicherung: Speicherort X:, kein Löschen/Ordner wählen")

        # ================= 13. Anleitung, Notfall-Kopie =================
        g = await chef.evaluate("GUIDE().find(t => t.k === 'chefcal')")
        check(g and len(g['s']) >= 6, "Anleitung: eigenes Thema „👔 Chefkalender“")
        gt = ' '.join(s[1] for s in g['s'])
        check('Personalkalender' in gt and 'mindestens 4 Zeichen' in gt and '❗' in gt and 'einmal nach dem Start' in gt and 'Wawi\\Chef-Kalender' in gt, "Anleitung erklärt Zurück, Passwort, Ausschalten mit ❗, Speicherort")
        await chef.evaluate("openGuide('chefcal')"); await chef.wait_for_timeout(200)
        check(await chef.locator('#gBody .gsec').count() >= 6, "Anleitung zeigt das Thema")
        r = await chef.evaluate("(() => { const keys = SET_SECS.map(s => s[0]), out = []; GUIDE().forEach(t => t.s.forEach(s => { [...s[1].matchAll(/openSettings\\('([a-z]+)'\\)/g)].forEach(m => { if (!keys.includes(m[1])) out.push(m[1]); }); [...s[1].matchAll(/guideOpen\\('([a-z]+)'\\)/g)].forEach(m => { if (!GUIDE().some(x => x.k === m[1])) out.push(m[1]); }); })); return out; })()")
        check(r == [], f"Alle Verweise der Anleitung gültig {r}")
        sf = await hv.evaluate("(async () => { const r = await fetch('chef/index.html'); return [r.ok, (await r.text()).includes('manifest')]; })()")
        check(sf == [True, False], f"chef/index.html ohne eigenes Manifest {sf}")
        pg = await (await b.new_context()).new_page()
        await pg.goto('http://localhost:8765/chef/index.html'); await pg.wait_for_timeout(800)
        check('Kalender Apotheke' in await pg.inner_text('body'), "Direkt aufgerufen: Hinweis „im Kalender Apotheke öffnen“")

        check(not errs, f"Keine Fehler im Hauptprogramm {errs}")
        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
