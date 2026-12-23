"""Test Version 7.21: Updates ganz still (kein Hinweis, keine „Neu in Version …“-Fenster, Neuladen nur in einem ruhigen Moment, gleiche Seite danach),
Termine und Urlaubsanträge zeigen, wann und von welchem Arbeitsplatz sie erstellt wurden. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync, FAKE
from test_version711 import newreq, PEOPLE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.36', "Version 7.30")
        # ================= Updates still =================
        for pg in (wawi, hv):
            await pg.evaluate("lsSet('welcome711', null); lsSet('welcome79', null); entered = false; enterApp()"); await pg.wait_for_timeout(600)
            check(await pg.evaluate("!document.getElementById('dlg').open") and await pg.evaluate("lsGet('welcome711') === '1' && lsGet('welcome79') === '1'"), "Bestehender PC: kein Fenster „Neu in Version …“")
        await wawi.route('**/version.json*', lambda r: r.fulfill(status=200, content_type='application/json', body='{ "version": "9.9" }'))
        await wawi.evaluate("setView('memo'); notes = []; saveNotes(); document.getElementById('toasts').innerHTML = ''; window.__notifs = []; window.__plays = []"); await wawi.wait_for_timeout(200)
        await wawi.evaluate("checkUpdate()"); await wawi.wait_for_timeout(600)
        st = await wawi.evaluate("[updatePending, document.querySelectorAll('.toast').length, notes.length, window.__notifs.length, window.__plays.length, document.getElementById('dlg').open]")
        check(st == [True, 0, 0, 0, 0, False], f"Neue Version erkannt – kein Hinweisfenster, keine Meldung, kein Ton, kein Fenster {st}")
        await wawi.evaluate("lastAct = Date.now(); doUpdate()"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("typeof updatePending !== 'undefined' && updatePending && view === 'memo'"), "Jemand arbeitet gerade am PC: kein Neuladen")
        await wawi.evaluate("setView('cal')"); await wawi.fill('#wTitle', 'Halb getippt'); await wawi.evaluate("document.activeElement.blur(); lastAct = 0; doUpdate()"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("typeof updatePending !== 'undefined' && updatePending"), "Angefangene Eingabe: kein Neuladen")
        await wawi.fill('#wTitle', ''); await wawi.evaluate("document.activeElement.blur(); setView('memo'); document.getElementById('dlg').showModal(); lastAct = 0; doUpdate()"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("typeof updatePending !== 'undefined' && updatePending"), "Offenes Fenster: kein Neuladen")
        await wawi.evaluate("closeDlg(); calFull = true; lastAct = 0; doUpdate()"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("typeof updatePending !== 'undefined' && updatePending"), "Vollbild: kein Neuladen")
        await wawi.evaluate("calFull = false; setView('memo')"); await wawi.wait_for_timeout(200)
        await wawi.unroute('**/version.json*')
        async with wawi.expect_navigation():
            await wawi.evaluate("lastAct = 0; doUpdate()")
        await wawi.wait_for_timeout(500)
        await wawi.evaluate(FAKE); await wawi.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await wawi.wait_for_timeout(600)
        st = await wawi.evaluate("[view, role, document.getElementById('dlg').open, document.querySelectorAll('.toast').length, notes.filter(n => /Version/.test(n.title)).length]")
        check(st == ['memo', 'wawi', False, 0, 0], f"Ruhiger Moment: still neu geladen, danach dieselbe Seite, kein Hinweis {st}")
        # Von Hand: „Aktualisieren“ → „Nach Updates suchen“ lädt sofort
        await wawi.route('**/version.json*', lambda r: r.fulfill(status=200, content_type='application/json', body='{ "version": "9.9" }'))
        async with wawi.expect_navigation(timeout=8000):
            await wawi.evaluate("manualUpdate()")
        check(True, "Von Hand nach Updates suchen: lädt sofort (ohne 2 Minuten zu warten)")
        await wawi.unroute('**/version.json*'); await wawi.wait_for_timeout(400)
        await wawi.evaluate(FAKE); await wawi.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await wawi.wait_for_timeout(600)
        await wawi.evaluate("lsSet('ntOpen','1'); setView('cal')")
        # ================= Termine: erstellt wann und von wo =================
        await chef.evaluate("setView('cal'); selDay = today(); render()")
        await chef.click("text=+ Termin eintragen"); await chef.fill("#evTitle", "Lieferantenbesuch"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        e = await chef.evaluate("data.events.find(x => x.title === 'Lieferantenbesuch')")
        check(e['createdByRole'] == 'chef' and e['createdAt'] > 0, "Termin speichert den Arbeitsplatz (createdByRole)")
        now = datetime.datetime.now()
        txt = await chef.inner_text("#dayCard .ev:has-text('Lieferantenbesuch') .evmade")
        check('Erstellt am ' + now.strftime('%d.%m.%Y') in txt and 'vom Arbeitsplatz Chef-Büro' in txt and 'Uhr' in txt, f"Tagesansicht: „Erstellt am … Uhr vom Arbeitsplatz Chef-Büro“ ({txt})")
        tip = await chef.get_attribute(".chip:has-text('Lieferantenbesuch')", 'title')
        check(tip and 'Erstellt am' in tip and 'Chef-Büro' in tip, f"Kalender-Feld: Hinweistext beim Darüberfahren ({tip})")
        # HV mit PC-Namen legt an, WaWi ändert
        await hv.evaluate("lsSet('pcName', 'Kasse 2'); setView('cal'); selDay = today(); render()")
        await hv.click("text=+ Termin eintragen"); await hv.fill("#evTitle", "Botendienst <b>fett</b>"); await hv.click("#dlgF >> text=Speichern"); await hv.wait_for_timeout(500)
        await chef.evaluate("mutate(d => { const x = d.events.find(x => x.title.startsWith('Botendienst')); x.createdAt -= 3600000; })"); await chef.wait_for_timeout(300)
        await sync(wawi); await wawi.evaluate("selDay = today(); render()")
        await wawi.click("#dayCard .ev:has-text('Botendienst') button:has-text('Bearbeiten')"); await wawi.fill("#evTitle", "Botendienst <b>fett</b> neu"); await wawi.click("#dlgF >> text=Speichern"); await wawi.wait_for_timeout(500)
        await sync(chef); await chef.evaluate("selDay = today(); render()")
        txt = await chef.inner_text("#dayCard .ev:has-text('Botendienst') .evmade")
        check('vom Arbeitsplatz HV (PC „Kasse 2“)' in txt and 'Zuletzt geändert am' in txt and 'vom Arbeitsplatz Warenwirtschaft' in txt, f"Anderer PC: Arbeitsplatz + PC-Name, „Zuletzt geändert … Warenwirtschaft“ ({txt})")
        check(await chef.locator("#dayCard .ev b:text-is('fett')").count() == 0, "HTML im Titel wird nicht ausgeführt")
        # Alter Termin (vor 7.21, ohne createdByRole)
        await chef.evaluate("mutate(d => { d.events.push({id:'old1', title:'Alter Termin', date: today(), allDay: true, color:'blau', remind:-1, exdates:[], createdBy:'Warenwirtschaft', createdAt: Date.now() - 86400000, updatedAt: Date.now()}); d.events.push({id:'old2', title:'Ganz alter Termin', date: today(), allDay: true, color:'blau', remind:-1, exdates:[], updatedAt: Date.now()}); })"); await chef.wait_for_timeout(400)
        t1 = await chef.inner_text("#dayCard .ev:has-text('Alter Termin') .evmade"); t2 = await chef.inner_text("#dayCard .ev:has-text('Ganz alter Termin') .evmade")
        check('vom Arbeitsplatz Warenwirtschaft' in t1 and 'älteren Programmstand' in t2, f"Ältere Termine: Arbeitsplatz aus dem Namen bzw. ehrlicher Hinweis ({t1} | {t2})")
        # ================= Urlaubsanträge =================
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; }})"); await chef.wait_for_timeout(300)
        mon = (datetime.date.today() + datetime.timedelta(days=(7 - datetime.date.today().weekday()) + 14)).isoformat()
        await sync(hv); await newreq(hv, 'Anna Beispiel', mon, mon)
        r = await hv.evaluate("data.vac.reqs[0]")
        check(r['createdByRole'] == 'hv', "Antrag speichert den Arbeitsplatz")
        await sync(chef); await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(300)
        row = await chef.inner_text(f".vrow[data-id='{r['id']}'] .vmade")
        check('Erstellt am' in row and 'vom Arbeitsplatz HV (PC „Kasse 2“)' in row, f"Chef-Liste zeigt, wann und von wo ({row})")
        await chef.click(f".vrow[data-id='{r['id']}']"); await chef.wait_for_timeout(300)
        dl = await chef.inner_text("#dlgB .vmade")
        check('Uhr' in dl and 'vom Arbeitsplatz HV' in dl, f"Antrags-Fenster: Datum, Uhrzeit, Arbeitsplatz ({dl})")
        await chef.click("#dlgF >> text=Schließen") if await chef.locator("#dlgF >> text=Schließen").count() else await chef.evaluate("closeDlg()")
        tip = await chef.get_attribute(f".vday[data-d='{mon}'] .vch", 'title')
        check(tip and 'vom Arbeitsplatz HV' in tip, f"Urlaubskalender: Hinweistext am Namen ({tip})")
        await sync(wawi); await wawi.evaluate("setView('vac'); vacUser = 'Bert Muster'; render()"); await wawi.wait_for_timeout(300)
        await wawi.evaluate("document.querySelectorAll('details.vdrop').forEach(d => d.open = true)")   # ab 7.28: Listen zugeklappt
        if await wawi.locator(f".vrow[data-id='{r['id']}']").count():
            check('vom Arbeitsplatz HV' in await wawi.inner_text(f".vrow[data-id='{r['id']}'] .vmade"), "Auch andere Arbeitsplätze sehen, von wo der Antrag kam")
        await chef.set_viewport_size({'width': 1280, 'height': 900}); await chef.evaluate("setView('cal'); selDay = today(); render()"); await chef.wait_for_timeout(300)
        await chef.evaluate("document.getElementById('dayCard').scrollIntoView()"); await chef.screenshot(path='screenshot_v721_termin.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
