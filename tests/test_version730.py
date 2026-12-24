"""Test Version 7.30: Programm heißt „Kalender Apotheke“ (früher „Kalender Büro Wawi“); der Datenordner X:\\Kalender Büro Wawi bleibt.
Erst tests/testserver.py frisch starten."""
import asyncio, os, json, re
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE

async def main():
    root = os.path.join(HERE, '..')
    man = json.load(open(os.path.join(root, 'manifest.json')))
    check(man['name'] == man['short_name'] == 'Kalender Apotheke', "Manifest: App-Name „Kalender Apotheke“")
    src = open(os.path.join(root, 'index.html')).read()
    rest = [m for m in re.findall(r'.{0,40}Kalender Büro Wawi.{0,3}', src) if 'X:\\\\Kalender Büro Wawi' not in m and 'früher „Kalender Büro Wawi“' not in m and 'bis Version 7.29 „Kalender Büro Wawi“' not in m and 'noch „Kalender Büro Wawi“' not in m and 'Kalender Büro Wawi\\\\' not in m]   # ab 7.42: Pfad X:\\Kalender Büro Wawi\\Chef-Kalender
    check(not rest, f"Alter Name nur noch beim Datenordner und als „früher“ {rest}")
    check(src.count('X:\\\\Kalender Büro Wawi') >= 5, "Datenordner X:\\Kalender Büro Wawi unverändert")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(root, 'version.json')))['version'] == '7.42', "Version 7.37 in index.html und version.json")
        await pg.evaluate("updateBadge && updateBadge()") if await pg.evaluate("typeof updateBadge === 'function'") else None
        check('Kalender Apotheke' in await pg.title(), f"Fenster-/Tab-Titel: {await pg.title()}")
        g = await pg.evaluate("GUIDE().find(x => x.k === 'start').s[0][1]")
        check('Kalender Apotheke' in g and 'Kalender Büro Wawi' in g, "Anleitung nennt neuen und alten Namen")
        await pg.evaluate("openGuide()"); await pg.fill('#guideQ', 'büro wawi'); await pg.wait_for_timeout(400)
        check('Wofür ist das Programm?' in await pg.inner_text('#gBody'), "Suche nach dem alten Namen findet den Hinweis")
        await pg.evaluate("setView('settings'); goSec('setup')"); await pg.wait_for_timeout(300)
        check('Kalender Apotheke' in await pg.inner_text('#app'), "Installation und Initialisierung nennt den neuen Namen")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
