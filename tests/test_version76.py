"""Test Version 7.6: Ton-Hauptschalter. Bis 7.5 konnte beim Umzug der PC-Einstellungen ein ausgeschalteter Ton EINES PCs
für den ganzen Arbeitsplatz gelten. Geprüft: einmalige Reparatur, Umzug übernimmt kein „aus“ der Hauptschalter mehr,
Probe bei ausgeschaltetem Ton fragt nach und schaltet ein, Hinweis mit Knopf „Ton jetzt einschalten“.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.6', "Version 7.6 in index.html und version.json")

        # --- Zustand wie beim Nutzer: Ton der Warenwirtschaft in der Datei aus (aus dem Umzug von 7.5), Reparatur noch nicht gelaufen
        await chef.evaluate("mutate(d => { d.settings.np = { wawi: { sound: 'aus', chWin: 'aus', vol: 'sehrlaut' }, hv: { chPopup: 'aus' } }; delete d.settings.npFix76; })"); await chef.wait_for_timeout(400)
        await sync(wawi)
        check(await wawi.evaluate("pref('sound')") == 'aus', "Ausgangslage: Ton der Warenwirtschaft aus")
        await wawi.evaluate("entered=false; enterApp()"); await wawi.wait_for_timeout(700)
        await wawi.evaluate("if (document.getElementById('dlg').open) closeDlg()")
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        np = raw['settings']['np']
        check(raw['settings'].get('npFix76') == 1 and 'sound' not in np['wawi'] and 'chWin' not in np['wawi'] and 'chPopup' not in np['hv'], f"Reparatur: Hauptschalter wieder an {np}")
        check(np['wawi'].get('vol') == 'sehrlaut', "Reparatur lässt andere Einstellungen (Lautstärke) in Ruhe")
        check(await wawi.evaluate("[pref('sound'), pref('chWin')]") == ['an', 'an'], "Warenwirtschaft: Ton und Windows-Meldung wieder an")
        # Reparatur nur einmal: danach bewusst ausgeschaltet bleibt aus
        await wawi.evaluate("setPref('sound', 'aus')"); await wawi.wait_for_timeout(400)
        await wawi.evaluate("entered=false; enterApp()"); await wawi.wait_for_timeout(600)
        await wawi.evaluate("if (document.getElementById('dlg').open) closeDlg()")
        check(await wawi.evaluate("pref('sound')") == 'aus', "Reparatur läuft nur einmal (bewusst ausgeschaltet bleibt aus)")

        # --- Hinweis mit Knopf in den Bereichs-Einstellungen
        await wawi.evaluate("openSettings('nc_tasks')"); await wawi.wait_for_timeout(300)
        check('Ton jetzt einschalten' in await wawi.inner_text("#setBody"), "Bereich Aufgaben: Hinweis 'Ton ausgeschaltet' mit Knopf")
        await wawi.click("text=🔊 Ton jetzt einschalten"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("pref('sound')") == 'an' and 'Ton jetzt einschalten' not in await wawi.inner_text("#setBody"), "Knopf schaltet den Ton ein, Hinweis verschwindet")

        # --- Probe bei ausgeschaltetem Ton: Frage statt Stille
        await wawi.evaluate("setPref('sound', 'aus')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await wawi.evaluate("catTest('tasks')"); await wawi.wait_for_timeout(300)
        check('Ton ist ausgeschaltet' in await wawi.evaluate("document.getElementById('dlgH').textContent"), "Probe bei Ton aus: Hinweis 'Der Ton ist ausgeschaltet'")
        await wawi.click("#dlgF >> text=🔊 Ton einschalten"); await wawi.wait_for_timeout(400)
        plays = await wawi.evaluate("window.__plays")
        check(await wawi.evaluate("pref('sound')") == 'an' and len(plays) >= 1, f"… Ton eingeschaltet und Probe klingt {plays}")
        await wawi.evaluate("setPref('sound', 'aus')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await wawi.evaluate("testNotify()"); await wawi.wait_for_timeout(300)
        await wawi.click("#dlgF >> text=Nein, ohne Ton testen"); await wawi.wait_for_timeout(300)
        r = await wawi.evaluate("[pref('sound'), document.getElementById('dlg').open, document.querySelectorAll('#toasts .toast').length > 0, isOn('sound')]")
        check(r == ['aus', False, True, False], f"'Ohne Ton testen': Probe-Fenster erscheint, Ton bleibt aus {r}")
        await wawi.evaluate("setPref('sound', 'an')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await wawi.evaluate("testNotify()"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("window.__plays.length") >= 1 and not await wawi.evaluate("document.getElementById('dlg').open"), "Ton an: Probe klingt sofort, keine Frage")

        # --- Umzug: ein „aus“ eines einzelnen PCs wird nicht mehr für den ganzen Arbeitsplatz übernommen
        await wawi.evaluate("mutate(d => { delete d.settings.np.wawi; })"); await wawi.wait_for_timeout(300)
        await wawi.evaluate("lsSet('npMig', null); lsSet('sound', 'aus'); lsSet('chPopup', 'aus'); lsSet('tonAufgabe', 'glocke'); npMigrate()"); await wawi.wait_for_timeout(600)
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        o = raw['settings']['np'].get('wawi', {})
        check('sound' not in o and 'chPopup' not in o and o.get('tonAufgabe') == 'glocke', f"Umzug: Ton-/Fenster-'aus' eines PCs wird nicht übernommen, andere Einstellungen schon {o}")
        check(await wawi.evaluate("[lsGet('sound'), pref('sound')]") == [None, 'an'], "… und der PC selbst hat danach wieder Ton")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS: ' + ('FEHLER gefunden' if check.failed else 'alles OK'))

asyncio.run(main())
