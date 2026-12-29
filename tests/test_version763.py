"""Version 7.63 – 📘 Arbeitsanweisungen Chef (Ordner wie im Explorer, Hochladen, Schreiben, Anzeigen), Checkliste in Chef-Terminen mit
Verweis auf eine Anweisung (Abhaken je Vorkommen), Wiederholung „erster/letzter Werktag im Monat“, Erinnerung je Chef-Termin und
Voreinstellung unter 🔔 → 👔, Zurück-Knopf der Einstellungen bleibt im Menü. Nur erfundene Namen und Texte."""
import asyncio, json, os, sys, time, base64
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v763_{}.png')
STORE = "(await import('./js/core/store.js'))"
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP8z8DAwMDAxMDAwMDAAAANHQEDasKb6QAAAABJRU5ErkJggg==')
PDF = b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n'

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

async def until(ev, js, ms=8000, arg=None):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await (ev(js) if arg is None else ev(js, arg)): return True
        except Exception: pass
        await asyncio.sleep(0.25)
    return False

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await pg.set_viewport_size({'width': 1500, 'height': 1000})
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.65', "Version 7.63")

        # ================= 1. Zurück-Knopf bleibt im Einstellungsmenü =================
        lab = lambda: pg.evaluate("[document.getElementById('setBackBtn').textContent.trim(), setSec, view]")
        await pg.evaluate("setView('memo')"); await pg.evaluate("openSettings('pin')"); await pg.wait_for_timeout(300)
        l = await lab()
        check(l[1] == 'pin' and 'Sicherheit' in l[0], f"Direkt geöffneter Bereich: Zurück führt zum Thema {l}")
        await pg.click('#setBackBtn'); await pg.wait_for_timeout(250); l = await lab()
        check(l[1] == 'th_secu' and l[2] == 'settings' and 'Übersicht' in l[0], f"… dann zum Thema, Knopf nennt die Übersicht {l}")
        await pg.click('#setBackBtn'); await pg.wait_for_timeout(250); l = await lab()
        check(l[1] == 'home' and l[2] == 'settings' and 'schließen' in l[0], f"… dann zur Übersicht, Knopf heißt „✕ Einstellungen schließen“ {l}")
        tip = await pg.get_attribute('#setBackBtn', 'title')
        check('Memos' in (tip or ''), f"Hinweistext nennt den Reiter, zu dem es zurückgeht ({tip})")
        await pg.click('#setBackBtn'); await pg.wait_for_timeout(250)
        check(await pg.evaluate("view") == 'memo', "Erst auf der Übersicht schließt der Knopf die Einstellungen (zurück zu Memos)")

        # ================= Chefkalender vorbereiten =================
        await pg.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.staff = [];
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await pg.click('#tabChef')
        f = await wait_fr(pg, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(pg, '.topbar .back-personal')
        fe = lambda js, a=None: f.evaluate(js) if a is None else f.evaluate(js, a)
        nav = await f.evaluate("[...document.querySelectorAll('nav a .nav-label')].map(x => x.textContent)")
        check('Arbeitsanweisungen Chef' in nav and nav.index('Arbeitsanweisungen Chef') == nav.index('Einstellungen') - 1, f"Menü: „Arbeitsanweisungen Chef“ direkt über den Einstellungen {nav[-3:]}")

        # ================= 2. Arbeitsanweisungen: Ordner =================
        await f.evaluate("location.hash = '#/anweisungen'"); await pg.wait_for_timeout(500)
        check(await f.locator('h1', has_text='Arbeitsanweisungen Chef').count() == 1, "Seite „📘 Arbeitsanweisungen Chef“ öffnet sich")
        check(await f.locator('.ia-empty').count() == 1, "Leer: Hinweis „Dieser Ordner ist leer“")
        async def new_folder(name):
            await f.click('.ia-newf'); await pg.wait_for_timeout(250)
            await f.fill('.ia-name-in', name); await f.click('.modal .btn-primary'); await pg.wait_for_timeout(350)
        await new_folder('Monatsende')
        await new_folder('Monatsanfang')
        rows = await f.evaluate("[...document.querySelectorAll('.ia-folder .ia-title')].map(x => x.textContent)")
        check(rows == ['Monatsanfang', 'Monatsende'], f"Zwei Ordner angelegt, nach Namen sortiert {rows}")
        await f.click('.ia-newf'); await pg.wait_for_timeout(250)
        await f.fill('.ia-name-in', 'monatsende'); await f.click('.modal .btn-primary'); await pg.wait_for_timeout(250)
        err = await f.evaluate("document.querySelector('.ia-err')?.textContent || ''")
        check('gibt es hier schon' in err, f"Doppelter Ordnername wird abgelehnt ({err})")
        await f.click('.modal .btn-ghost'); await pg.wait_for_timeout(250)
        FID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().instr.folders.map(x => [x.name, x.id])))()")
        # Unterordner, umbenennen, verschieben
        await f.click(f'.ia-folder[data-f="{FID["Monatsende"]}"]'); await pg.wait_for_timeout(300)
        await new_folder('Lohn')
        crumb = await f.evaluate("[...document.querySelectorAll('.ia-cb')].map(x => x.textContent)")
        check(crumb == ['📘 Arbeitsanweisungen', 'Monatsende'], f"Weg oben (wie im Explorer) {crumb}")
        FID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().instr.folders.map(x => [x.name, x.id])))()")
        await f.click(f'.ia-folder[data-f="{FID["Lohn"]}"] .ia-ren'); await pg.wait_for_timeout(250)
        await f.fill('.ia-name-in', 'Gehälter'); await f.click('.modal .btn-primary'); await pg.wait_for_timeout(350)
        check(await f.evaluate(f"(async () => {STORE}.get().instr.folders.find(x => x.id === '{FID['Lohn']}').name)()") == 'Gehälter', "Ordner umbenannt")
        await f.click(f'.ia-folder[data-f="{FID["Lohn"]}"] .ia-mv'); await pg.wait_for_timeout(250)
        opts = await f.evaluate("[...document.querySelectorAll('.ia-move-sel option')].map(o => o.value)")
        check(FID['Lohn'] not in opts, "Verschieben: der Ordner selbst steht nicht als Ziel zur Wahl")
        await f.select_option('.ia-move-sel', FID['Monatsanfang']); await f.click('.modal .btn-primary'); await pg.wait_for_timeout(350)
        check(await f.evaluate(f"(async () => {STORE}.get().instr.folders.find(x => x.id === '{FID['Lohn']}').parent)()") == FID['Monatsanfang'], "Ordner verschoben (in „Monatsanfang“)")
        await f.evaluate(f"(async () => {STORE}.undo())()"); await pg.wait_for_timeout(300)
        check(await f.evaluate(f"(async () => {STORE}.get().instr.folders.find(x => x.id === '{FID['Lohn']}').parent)()") == FID['Monatsende'], "Rückgängig holt ihn zurück")

        # ================= 3. Hochladen (PDF, Bild, falsche Datei) =================
        up = await f.evaluate("""async ([pdf, png]) => {
          const H = (await import('./js/core/store.js')).hostApi(); const u = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
          const IN = await import('./js/core/instr.js');
          return await IN.upload(new URLSearchParams(location.hash.split('?')[1] || '').get('f') || '', [new File([u(pdf)], 'Kasse prüfen.pdf'), new File([u(png)], 'Bild Ablage.png'), new File(['Hallo'], 'notiz.txt')]);
        }""", [base64.b64encode(PDF).decode(), base64.b64encode(PNG).decode()])
        await pg.wait_for_timeout(400)
        bad = await pg.evaluate("document.getElementById('dlg').open && document.getElementById('dlgB').textContent")
        check(len(up) == 2 and bad and 'notiz.txt' in bad, f"Hochladen: PDF und Bild übernommen, Textdatei abgelehnt mit Hinweis ({len(up)})")
        await pg.evaluate("closeDlg()")
        docs = await f.evaluate(f"(async () => {STORE}.get().instr.docs.map(d => [d.title, d.ext, d.folder, d.made, d.file]))()")
        check(sorted(d[1] for d in docs) == ['pdf', 'png'] and all(d[2] == FID['Monatsende'] and d[3] == 'upload' for d in docs), f"Angaben im Chefkalender: Art, Ordner, „hochgeladen“ {docs}")
        files = await pg.evaluate("(async () => await (await fetch('/fs/?list=' + encodeURIComponent('Chef-Kalender__Arbeitsanweisungen__'))).json())()")
        check(set(d[4] for d in docs) <= set(files), f"Dateien liegen auf X: in Chef-Kalender\\Arbeitsanweisungen {files}")
        ids = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().instr.docs.map(d => [d.ext, d.id])))()")
        await pg.wait_for_timeout(200)
        await f.click(f'.ia-doc[data-d="{ids["pdf"]}"]'); await pg.wait_for_timeout(700)
        v = await pg.evaluate("[document.getElementById('dlg').open, !!document.querySelector('#memDoc iframe.instr-pdf'), document.querySelector('#instrTop .instr-path')?.textContent || '']")
        check(v[0] and v[1] and 'Monatsende' in v[2], f"PDF öffnet sich im Programm, mit Ordner-Weg {v}")
        await pg.evaluate("closeDlg()")
        await f.click(f'.ia-doc[data-d="{ids["png"]}"]'); await pg.wait_for_timeout(600)
        check(await pg.evaluate("!!document.querySelector('#memDoc img.instr-img')"), "Bild öffnet sich im Programm")
        check(await pg.locator('#dlgF button', has_text='Inhalt bearbeiten').count() == 0, "Hochgeladene Datei: kein „Inhalt bearbeiten“")
        await pg.evaluate("closeDlg()")

        # ================= 4. Selbst schreiben (echte Word-Datei) =================
        await f.click('.ia-write'); await pg.wait_for_timeout(600)
        st = await pg.evaluate("[document.getElementById('dlg').open, document.getElementById('dlg').classList.contains('medit'), (document.getElementById('medEd')||{}).innerText || '']")
        check(st[0] and st[1] and 'Schritt für Schritt' in st[2], f"Schreib-Fenster mit Vorlage „Arbeitsanweisung“ {st[:2]}")
        await pg.fill('#medTitle', 'Gehälter an den Steuerberater')
        await pg.evaluate("document.getElementById('medEd').innerHTML = '<h2>Wofür?</h2><p>Monatsende: Stunden und Abwesenheiten an das Steuerbüro senden.</p><ol><li>Liste aus dem Planer ausdrucken</li><li>Per Mail an das Steuerbüro</li></ol>'")
        await pg.click('#dlgF button.gold'); await pg.wait_for_timeout(900)
        ok = await until(fe, f"(async () => {STORE}.get().instr.docs.some(d => d.made === 'editor'))()")
        check(ok and not await pg.evaluate("document.getElementById('dlg').open"), "Gespeichert, Fenster zu")
        W = await f.evaluate(f"(async () => {STORE}.get().instr.docs.find(d => d.made === 'editor'))()")
        check(W['ext'] == 'docx' and W['folder'] == FID['Monatsende'] and W['title'] == 'Gehälter an den Steuerberater', f"Neue Anweisung im aktuellen Ordner, als .docx {W['file']}")
        head = await pg.evaluate("async n => { const r = await fetch('/fs/Chef-Kalender__Arbeitsanweisungen__' + n); const u = new Uint8Array(await r.arrayBuffer()); return String.fromCharCode(u[0], u[1]); }", W['file'])
        check(head == 'PK', "Datei ist eine echte Word-Datei (ZIP/.docx)")
        await f.click(f'.ia-doc[data-d="{W["id"]}"]'); await pg.wait_for_timeout(900)
        txt = await pg.evaluate("document.getElementById('memDoc').innerText")
        check('Steuerbüro' in txt, "Geöffnet: Inhalt wie geschrieben")
        await pg.screenshot(path=SHOT.format('anzeige'))
        await pg.locator('#dlgF button', has_text='Inhalt bearbeiten').click(); await pg.wait_for_timeout(900)
        ed = await pg.evaluate("document.getElementById('medEd').innerText")
        check('Steuerbüro' in ed, "„✍️ Inhalt bearbeiten“ lädt den gespeicherten Text")
        await pg.evaluate("document.getElementById('medEd').insertAdjacentHTML('beforeend', '<p>Neu: Frist ist der 3. Werktag.</p>')")
        await pg.click('#dlgF button.gold'); await pg.wait_for_timeout(900)
        W2 = await f.evaluate(f"(async () => {STORE}.get().instr.docs.find(d => d.id === '{W['id']}'))()")
        check(W2['file'] == W['file'] and W2['updatedAt'] != W['updatedAt'], "Geändert wird dieselbe Datei (alle Verweise sehen den neuen Stand)")

        # ================= 5. Suche, Explorer-Ansicht =================
        await f.evaluate("location.hash = '#/anweisungen'"); await pg.wait_for_timeout(400)
        await f.fill('.ia-q', 'steuerber'); await pg.wait_for_timeout(700)
        hits = await f.evaluate("[...document.querySelectorAll('.ia-doc .ia-title')].map(x => x.textContent)")
        check(len(hits) == 1 and 'Gehälter' in hits[0] and 'Monatsende' in hits[0], f"Suche findet die Anweisung samt Ordner {hits}")
        await f.fill('.ia-q', ''); await pg.wait_for_timeout(600)
        tree = await f.evaluate("[...document.querySelectorAll('.ia-tree .ia-tname')].map(x => x.textContent)")
        check(tree[:3] == ['Alle Arbeitsanweisungen', 'Monatsanfang', 'Monatsende'], f"Ordner-Baum links {tree}")
        await f.click(f'.ia-folder[data-f="{FID["Monatsende"]}"]'); await pg.wait_for_timeout(400)
        await pg.screenshot(path=SHOT.format('ordner'))

        # ================= 6. Termin mit Checkliste und Verweis =================
        T = await pg.evaluate("today()")
        await f.evaluate("location.hash = '#/kalender'"); await pg.wait_for_timeout(500)
        await f.evaluate("""async () => { (await import('./js/views/calendar.js')).openEventDialog({ store: (await import('./js/core/store.js')), state: (await import('./js/core/store.js')).get() }, null, {}); }""")
        await pg.wait_for_timeout(400)
        check(await f.locator('.modal .evx').count() == 1, "Termin-Fenster: Bereich „✅ Checkliste“ und „🔔 Erinnerung“")
        await f.fill('.modal [name=title]', 'Ende des Monats')
        await f.select_option('.modal [name=repeat]', 'lastWork')
        for i, (t, d) in enumerate([('Steuerberater über Gehälter informieren', W['id']), ('Rechnungen schreiben', ''), ('Kasse zählen', ids['pdf'])]):
            await f.click('.modal .evx-add'); await pg.wait_for_timeout(100)
            await f.locator('.modal .evx-text').nth(i).fill(t)
            if d: await f.locator('.modal .evx-instr').nth(i).select_option(d)
        await f.select_option('.modal .evx-rem1', '1440')
        await f.select_option('.modal .evx-rem2', '0')
        await f.locator('.modal .evx-row').nth(1).locator('button[title="Nach unten"]').click()
        await f.click('.modal .btn-primary'); await pg.wait_for_timeout(500)
        E = await f.evaluate(f"(async () => {STORE}.get().events.find(e => e.title === 'Ende des Monats'))()")
        check(E and [c['text'] for c in E['checklist']] == ['Steuerberater über Gehälter informieren', 'Kasse zählen', 'Rechnungen schreiben'], f"Checkliste gespeichert, Reihenfolge änderbar {E and [c['text'] for c in E['checklist']]}")
        check(E['checklist'][0]['instr'] == W['id'] and E['checklist'][2]['instr'] == '', "Verweis auf die Anweisung (keine Kopie)")
        check(E['remind'] == 1440 and E['remind2'] == 0 and E['repeat'] == 'lastWork', f"Erinnerung 1 Tag vorher + genau, Wiederholung letzter Werktag {E['remind'], E['remind2'], E['repeat']}")
        # Werktage berechnen
        occ = await f.evaluate("""async () => { const EV = await import('./js/views/events.js'), S = (await import('./js/core/store.js')).get();
          const e = { date: '2027-01-01', repeat: 'lastWork' }, f = { date: '2027-01-01', repeat: 'firstWork' }, out = [], o2 = []; let p = '2027-01-01';
          for (let i = 0; i < 6; i++) { const a = EV.nextOccurrence(e, p, S); out.push(a); p = a.slice(0, 8) + '28'; p = a; p = new Date(Date.parse(a) + 864e5 * 2).toISOString().slice(0, 10); }
          p = '2027-01-01'; for (let i = 0; i < 6; i++) { const a = EV.nextOccurrence(f, p, S); o2.push(a); p = new Date(Date.parse(a) + 864e5 * 2).toISOString().slice(0, 10); }
          const E = await import('./js/core/engine.js'); return [out, o2, E.eventOccursOn(e, '2027-04-30', S), E.eventOccursOn(e, '2027-04-29', S), E.eventOccursOn(f, '2027-01-04', S)]; }""")
        check(occ[0] == ['2027-01-29', '2027-02-26', '2027-03-31', '2027-04-30', '2027-05-31', '2027-06-30'], f"Letzter Werktag (ohne Wochenende) {occ[0]}")
        check(occ[1] == ['2027-01-04', '2027-02-01', '2027-03-01', '2027-04-01', '2027-05-03', '2027-06-01'], f"Erster Werktag (1.1. Feiertag, 1.5. Samstag/3.5.) {occ[1]}")
        check(occ[2] and not occ[3] and occ[4], "Auch im Kalender an genau diesen Tagen")
        # heute als Vorkommen (für das Abhaken): einmaliger Termin mit Checkliste heute
        await f.evaluate(f"""(async () => {{ const S = (await import('./js/core/store.js')); S.update(s => {{ s.events.push({{ id: 'evck', title: 'Anfang Monat Test', date: '{T}', endDate: '', time: '', endTime: '', category: 'apotheke', repeat: 'none', repeatUntil: '', staffId: '', pharmacyId: '', note: '', private: false,
          checklist: [{{ id: 'c1', text: 'Punkt eins', instr: '{W['id']}' }}, {{ id: 'c2', text: 'Punkt zwei', instr: '' }}] }}); }}, 'Test'); }})()""")
        await pg.wait_for_timeout(500)
        row = f.locator('.upc-cl[data-ev="evck"]')
        check(await row.count() == 1 and await row.locator('.upc-ci').count() == 2, "Leiste „Anstehende Termine“: Stichpunkte zum Abhaken")
        await row.locator('.upc-cidoc').click(); await pg.wait_for_timeout(900)
        dv = await pg.evaluate("[document.getElementById('dlg').open, document.getElementById('memDoc').innerText, document.querySelector('#instrTop .instr-used')?.textContent || '']")
        check(dv[0] and 'Frist ist der 3. Werktag' in dv[1], "„📘 Wie geht das?“ öffnet die Anweisung im neuesten Stand")
        check('Ende des Monats' in dv[2] and 'Anfang Monat Test' in dv[2], f"Anweisung zeigt, welche Termine auf sie verweisen ({dv[2]})")
        await pg.screenshot(path=SHOT.format('verweis'))
        await pg.evaluate("closeDlg()")
        await row.locator('.upc-cib').nth(0).click(); await pg.wait_for_timeout(400)
        ck = await f.evaluate(f"(async () => {{ const e = {STORE}.get().events.find(x => x.id === 'evck'); return [Object.keys((e.checks || {{}})['{T}'] || {{}}), !!(e.done && e.done['{T}'])]; }})()")
        check(ck == [['c1'], False], f"Ein Punkt abgehakt (je Tag gespeichert), Termin noch offen {ck}")
        await f.locator('.upc-cl[data-ev="evck"] .upc-cib').nth(1).click(); await pg.wait_for_timeout(400)
        ck = await f.evaluate(f"(async () => {{ const e = {STORE}.get().events.find(x => x.id === 'evck'); return [Object.keys((e.checks || {{}})['{T}'] || {{}}).sort(), !!(e.done && e.done['{T}'])]; }})()")
        check(ck == [['c1', 'c2'], True], f"Alle Punkte erledigt → Termin für diesen Tag automatisch abgehakt {ck}")
        await f.evaluate(f"(async () => {STORE}.undo())()"); await f.evaluate(f"(async () => {STORE}.undo())()"); await pg.wait_for_timeout(300)

        # Löschen einer Anweisung → Stichpunkt bleibt, Verweis weg; Rückgängig
        await f.evaluate("location.hash = '#/anweisungen?f=" + FID['Monatsende'] + "'"); await pg.wait_for_timeout(500)
        await f.click(f'.ia-doc[data-d="{W["id"]}"] .ia-del'); await pg.wait_for_timeout(300)
        msg = await f.evaluate("document.querySelector('.modal').textContent")
        check('Verknüpft mit' in msg and 'Ende des Monats' in msg, "Löschen warnt: Anweisung ist mit Terminen verknüpft")
        await f.click('.modal .btn-danger'); await pg.wait_for_timeout(400)
        E = await f.evaluate(f"(async () => {STORE}.get().events.find(e => e.title === 'Ende des Monats'))()")
        check(E['checklist'][0]['instr'] == '' and E['checklist'][0]['text'].startswith('Steuerberater'), "Nach dem Löschen: Stichpunkt bleibt, ohne Verweis")
        check(W['file'] in await pg.evaluate("(async () => await (await fetch('/fs/?list=' + encodeURIComponent('Chef-Kalender__Arbeitsanweisungen__'))).json())()"), "Datei bleibt noch liegen (Rückgängig möglich)")
        await f.evaluate(f"(async () => {STORE}.undo())()"); await pg.wait_for_timeout(300)
        E = await f.evaluate(f"(async () => {STORE}.get().events.find(e => e.title === 'Ende des Monats'))()")
        check(E['checklist'][0]['instr'] == W['id'], "Rückgängig: Anweisung und Verweis wieder da")
        # Ordner mit Inhalt löschen
        await f.evaluate("location.hash = '#/anweisungen'"); await pg.wait_for_timeout(500)
        await f.click(f'.ia-folder[data-f="{FID["Monatsanfang"]}"] .ia-del'); await pg.wait_for_timeout(300)
        await f.click('.modal .btn-danger'); await pg.wait_for_timeout(300)
        check(await f.evaluate(f"(async () => {STORE}.get().instr.folders.length)()") == 2, "Leerer Ordner gelöscht")
        await f.click(f'.ia-folder[data-f="{FID["Monatsende"]}"] .ia-del'); await pg.wait_for_timeout(300)
        msg = await f.evaluate("document.querySelector('.modal').textContent")
        check('3 Anweisungen' in msg and '1 Unterordner' in msg, f"Ordner mit Inhalt: Rückfrage nennt die Anzahl ({msg[:80]})")
        await f.click('.modal .btn-ghost'); await pg.wait_for_timeout(300)

        # ================= 7. Erinnerungen =================
        await f.evaluate("location.hash = '#/kalender'"); await pg.wait_for_timeout(300)
        TM = await pg.evaluate("(() => { const d = new Date(Date.now() + 40 * 60000); return [isoDate(d), pad(d.getHours()) + ':' + pad(d.getMinutes())]; })()")
        TM2 = await pg.evaluate("(() => { const d = new Date(Date.now() + 10 * 60000); return [isoDate(d), pad(d.getHours()) + ':' + pad(d.getMinutes())]; })()")
        await f.evaluate(f"""(async () => {{ const S = (await import('./js/core/store.js')); S.update(s => {{
          const b = {{ endDate: '', endTime: '', category: 'apotheke', repeat: 'none', repeatUntil: '', staffId: '', pharmacyId: '', note: '', private: false }};
          s.events = s.events.filter(e => e.id !== 'evck');
          s.events.push({{ ...b, id: 'r1', title: 'Erinnerung Standard', date: '{TM2[0]}', time: '{TM2[1]}' }});
          s.events.push({{ ...b, id: 'r2', title: 'Erinnerung eine Stunde', date: '{TM[0]}', time: '{TM[1]}', remind: 60 }});
          s.events.push({{ ...b, id: 'r3', title: 'Erinnerung aus', date: '{TM2[0]}', time: '{TM2[1]}', remind: -1 }});
          s.events.push({{ ...b, id: 'r4', title: 'Erinnerung Standard spät', date: '{TM[0]}', time: '{TM[1]}' }});
          s.events.push({{ ...b, id: 'r5', title: 'Erinnerung abgehakt', date: '{TM2[0]}', time: '{TM2[1]}', done: {{ '{TM2[0]}': 'x' }} }});
          s.events.push({{ ...b, id: 'r6', title: 'Checkliste morgen', date: new Date(Date.now() + 864e5).toISOString().slice(0, 10), time: '', remind: 1440, checklist: [{{ id: 'a', text: 'A' }}, {{ id: 'b', text: 'B' }}] }});
        }}, 'Test'); }})()""")
        await pg.evaluate("mutate(d => { if (d.settings) delete d.settings.chefRem; })")
        check(await pg.evaluate("JSON.stringify(chefRemCfg())") == '{"lead":15,"dayAt":"08:00"}', "Ab Werk: 15 Minuten vorher, ganztägig 8:00")
        await pg.evaluate("window.__notifs = []; notes = notes.filter(n => n.cat !== 'chefcal'); lsSet('firedChef', '{}')")
        ok = await until(pg.evaluate, "notes.filter(n => n.cat === 'chefcal').length >= 3", 6000)
        await pg.evaluate("chefRemind()")
        got = await pg.evaluate("notes.filter(n => n.cat === 'chefcal').map(n => n.title + ' | ' + n.text)")
        g = ' || '.join(got)
        check('Erinnerung Standard' in g and 'Erinnerung Standard spät' not in g, f"Voreinstellung 15 Min.: Termin in 10 Min. meldet sich, in 40 Min. noch nicht")
        check('Erinnerung eine Stunde' in g, "Eigene Erinnerung „1 Stunde vorher“ meldet sich schon jetzt")
        check('Erinnerung aus' not in g and 'Erinnerung abgehakt' not in g, "„Keine Erinnerung“ und abgehakte Termine melden sich nicht")
        check('Checkliste morgen' in g and 'Morgen' in g and '2 von 2 Punkten offen' in g, f"„1 Tag vorher“ bei ganztägigem Termin, mit offenen Checklisten-Punkten {got}")
        n0 = len(got); await pg.evaluate("chefRemind()")
        check(await pg.evaluate("notes.filter(n => n.cat === 'chefcal').length") == n0, "Jede Erinnerung nur einmal")
        check(await pg.evaluate("!JSON.stringify(data).includes('Erinnerung Standard')"), "Chef-Erinnerungen stehen nie in der gemeinsamen Datei")
        # Voreinstellung ändern
        await pg.evaluate("KCHEF.back()"); await pg.wait_for_timeout(300)
        await pg.evaluate("openSettings('nc_chefcal')"); await pg.wait_for_timeout(400)
        check(await pg.locator('#chefRemCard').count() == 1 and await pg.locator('#ncFine select[id$="chefcalRep"], #ncFine select').count() > 0, "🔔 → 👔: Karte „⏰ Wann erinnern?“")
        rep = await pg.evaluate("NCATS.find(c => c.k === 'chefcal').rep === true && !!document.querySelector('[onchange*=\"chefcalRep\"], select[data-pref=\"chefcalRep\"], #p_chefcalRep')")
        check(rep, "… und „🔁 Erinnerung wiederholen“ (Nachklingeln) für den Chefkalender")
        await pg.select_option('#chefRemLead', '60'); await pg.wait_for_timeout(500)
        await pg.fill('#chefRemDay', '07:30'); await pg.dispatch_event('#chefRemDay', 'change'); await pg.wait_for_timeout(500)
        cfg = await pg.evaluate("chefRemCfg()")
        check(cfg == {'lead': 60, 'dayAt': '07:30'}, f"Voreinstellung gespeichert (für alle Chef-PCs) {cfg}")
        await pg.evaluate("chefRemind()")
        g = ' || '.join(await pg.evaluate("notes.filter(n => n.cat === 'chefcal').map(n => n.title)"))
        check('Erinnerung Standard spät' in g, "Neue Voreinstellung 1 Std.: jetzt meldet sich auch der Termin in 40 Min.")
        await pg.screenshot(path=SHOT.format('erinnerung'))

        # ================= 8. Personalkalender: Werktag-Termin geteilt =================
        await pg.evaluate("setView('chefcal')"); await pg.wait_for_timeout(400)
        await f.evaluate(f"""(async () => {{ const S = (await import('./js/core/store.js')); S.update(s => {{ const e = s.events.find(x => x.title === 'Ende des Monats'); e.toMain = true; e.mainFor = []; e.date = '{T}'; }}, 'Test'); }})()""")
        ok = await until(pg.evaluate, "data.events.filter(e => e.chefId && e.title === 'Ende des Monats').length >= 3", 8000)
        sh = await pg.evaluate("data.events.filter(e => e.chefId && e.title === 'Ende des Monats').map(e => [e.date, !!e.rec])")
        wk = await f.evaluate("""async () => { const EV = await import('./js/views/events.js'), S = (await import('./js/core/store.js')).get(); return EV.nextOccurrence({date: '2000-01-01', repeat: 'lastWork'}, new Date().toISOString().slice(0, 10), S); }""")
        check(ok and all(not r for d, r in sh) and any(d == wk for d, r in sh), f"Im Personalkalender: jedes Vorkommen einzeln am letzten Werktag ({len(sh)}, nächstes {wk})")

        # Chef-Sitzung nicht im Mitarbeiter-PC: Arbeitsanweisungen nur bei chefVis
        hidden = await pg.evaluate("(async () => { const r = role; role = 'wawi'; let e = ''; try { await instrRead('x_1.pdf'); } catch(x) { e = x.message; } role = r; return e; })()")
        check('Chef-Büro' in hidden, "Andere Arbeitsplätze kommen nicht an die Dateien")

        # Anleitung
        gd = await pg.evaluate("JSON.stringify(GUIDE())")
        check('Arbeitsanweisungen Chef' in gd and 'letzten Werktag' in gd and 'Checkliste' in gd and 'Einstellungen schließen' in gd, "Anleitung beschreibt Arbeitsanweisungen, Checkliste, Werktag, Erinnerungen und den Zurück-Knopf")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print('FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
