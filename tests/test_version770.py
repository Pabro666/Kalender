"""Test Version 7.70: Name des Reiters „💊 Apothekenaufgaben“ änderbar (⚙️ → 💊, nur Chef-Büro, gilt für alle PCs). Erst tests/testserver.py starten (frisch)."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.70 in index.html und version.json")
        check((await chef.inner_text("#tabApo")).startswith('💊 Apothekenaufgaben'), "Ab Werk heißt der Reiter „💊 Apothekenaufgaben“")
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#apoNameIn").count() == 1 and await chef.input_value("#apoNameIn") == 'Apothekenaufgaben', "⚙️ → 💊: Feld „Name des Reiters“ im Chef-Büro")
        await chef.fill("#apoNameIn", 'Apotheken-Pflichten'); await chef.press("#apoNameIn", 'Enter'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.settings.apoName") == 'Apotheken-Pflichten', "Name gespeichert (gemeinsam)")
        check((await chef.inner_text("#tabApo")).startswith('💊 Apotheken-Pflichten'), "Reiter heißt sofort neu, 💊 bleibt davor")
        check('Apotheken-Pflichten' in await chef.inner_text(".sechd"), "Kopf der Einstellungsseite zeigt den neuen Namen")
        await sync(wawi); await wawi.wait_for_timeout(300)
        check((await wawi.inner_text("#tabApo")).startswith('💊 Apotheken-Pflichten'), "Anderer PC zeigt den neuen Namen")
        await wawi.evaluate("setView('apo')"); await wawi.wait_for_timeout(250)
        check('💊 Apotheken-Pflichten' in await wawi.inner_text(".ar-top h2"), "Überschrift im Reiter mit neuem Namen")
        await wawi.evaluate("openSettings('apo')"); await wawi.wait_for_timeout(250)
        check(await wawi.locator("#apoNameIn").count() == 0, "Mitarbeiter-PC kann den Namen nicht ändern")
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(250)
        await chef.fill("#apoNameIn", ''); await chef.press("#apoNameIn", 'Enter'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.settings.apoName === undefined") and (await chef.inner_text("#tabApo")).startswith('💊 Apothekenaufgaben'), "Feld leeren = wieder „Apothekenaufgaben“")
        await chef.evaluate("mutate(d => { d.settings.apoName = '<b>X</b>'; })"); await chef.wait_for_timeout(300)
        check(await chef.locator("#tabApo b").count() == 0, "Name wird als Text angezeigt (kein HTML)")
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Reiter umbenennen' in g, "Anleitung erklärt das Umbenennen")
        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
