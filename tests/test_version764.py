"""Version 7.64 – Beispieldaten des Chefkalenders: „Petra Muster“ heißt jetzt „Lena Linde“ (erfundener Name, Wunsch des Nutzers). Nur erfundene Namen."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.70', "Version 7.64")
        r = await pg.evaluate("""async () => { const D = await import('/chef/js/core/demo.js'); const s = D.demoState(2027);
          return [s.staff.map(x => x.name), s.staff.map(x => x.short)]; }""")
        names, shorts = r
        check('Lena Linde' in names and not any('Petra' in n or 'Muster' in n for n in names), f"Beispiel-Mitarbeiterin heißt „Lena Linde“ ({len(names)} Personen)")
        check(len(set(shorts)) == len(shorts), "Alle Kürzel im Beispiel verschieden")
        src = open(os.path.join(HERE, '..', 'chef', 'js', 'core', 'demo.js'), encoding='utf-8').read()
        check('Petra' not in src, "Der alte Name steht nirgends mehr in den Beispieldaten")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print('FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
