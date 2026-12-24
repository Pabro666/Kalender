"""Test: drei PCs in einem Kalender, automatische Updates und Start ohne Internet.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os, json
from playwright.async_api import async_playwright

CHROME = os.environ.get('CHROME') or None
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FAKE = """
(()=>{ function fh(path){ return { async getFile(){ const r=await fetch('/fs/'+path); const t=await r.text(); return {lastModified:+r.headers.get('X-Mod'), text:async()=>t}; },
  async createWritable(){ let buf=''; return { async write(x){buf+=x}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:buf}); } }; } }; }
 function dh(prefix){ return { name:'Kalender Büro Wawi', async getFileHandle(n){ return fh(prefix+n); }, async getDirectoryHandle(n){ return dh(prefix+n+'__'); } }; }
 window.__fake = dh(''); })();
"""

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

async def open_pc(b, origin, roleName, errs):
    c = await b.new_context(viewport={'width': 1300, 'height': 900}, locale='de-DE', timezone_id='Europe/Berlin')
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.goto(origin + '/'); await pg.wait_for_timeout(400)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(400)
    if await pg.evaluate("document.getElementById('dlg').open"): await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1'); render()")
    return pg, c

async def main():
    vfile = os.path.join(ROOT, 'version.json')
    orig = open(vfile, encoding='utf-8').read()
    current = json.loads(orig)['version']
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef, _ = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi, _ = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        pc3, c3 = await open_pc(b, 'http://pc3.localhost:8765', 'Warenwirtschaft', errs)

        check(await chef.evaluate("APP_VERSION") == current, f"Programmversion {current} = version.json")
        check(f"Version {current}" in await chef.inner_text("#verLbl"), "Version steht unten im Programm")

        # Drei PCs: Chef legt an, beide anderen sehen es, PC 3 hakt ab, Chef sieht wer
        await chef.fill("#nTitle", "Lieferung prüfen"); await chef.click("text=Aufgabe anlegen"); await chef.wait_for_timeout(400)
        for pg, name in ((wawi, 'WaWi'), (pc3, 'PC 3')):
            await pg.evaluate("reload(true)"); await pg.wait_for_timeout(500)
            check('Neue Aufgabe vom Chef-Büro' in await pg.evaluate("notes.map(n=>n.title)"), f"{name} bekommt die neue Aufgabe gemeldet")
        await pc3.click(".task button:has-text('✓ Erledigt') >> nth=0"); await pc3.fill("#dName", "AB")
        await pc3.click("text=Als erledigt markieren"); await pc3.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await wawi.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        n = await chef.evaluate("notes.filter(n=>n.title==='Aufgabe erledigt ✓').map(n=>n.text)")
        check(len(n) == 1 and 'AB' in n[0], f"Chef sieht: erledigt von AB ({n})")
        check(await wawi.evaluate("data.tasks[0].status") == 'erledigt' and await wawi.evaluate("attentionCount()") == 0, "WaWi-PC sieht die Aufgabe als erledigt, Zahl = 0")
        # PC 3 trägt Termin ein -> Chef und WaWi werden informiert
        await pc3.click(".tab[data-view=cal]"); await pc3.click("text=+ Termin eintragen")
        await pc3.fill("#evTitle", "Botendienst-Besprechung"); await pc3.click("#dlgF >> text=Speichern"); await pc3.wait_for_timeout(500)
        for pg, name in ((chef, 'Chef'), (wawi, 'WaWi')):
            await pg.evaluate("reload(true)"); await pg.wait_for_timeout(500)
            check(any(t.startswith('Neuer Termin') for t in await pg.evaluate("notes.map(n=>n.title)")), f"{name} bekommt den Termin von PC 3 gemeldet")

        # Automatisches Update: neue Version liegt auf dem Server
        try:
            open(vfile, 'w', encoding='utf-8').write('{ "version": "9.9" }')
            await wawi.evaluate("checkUpdate()"); await wawi.wait_for_timeout(500)
            check(await wawi.evaluate("updatePending") is True and 'Programmversion' not in await wawi.evaluate("[...document.querySelectorAll('.toast h4')].map(h=>h.textContent).join() + notes.map(n=>n.title).join()"), "Update erkannt – ohne jeden Hinweis (ab 7.21)")
            await wawi.evaluate("lastAct = 0")   # niemand an Maus/Tastatur
            await wawi.evaluate("document.getElementById('dlg').showModal()")
            await wawi.evaluate("doUpdate()"); await wawi.wait_for_timeout(300)
            check(await wawi.evaluate("updatePending") is True, "Kein Neuladen, solange ein Eingabefenster offen ist")
            async with wawi.expect_navigation():
                await wawi.evaluate("closeDlg(); lastAct = 0; doUpdate()")
            await wawi.wait_for_timeout(500)
            check(await wawi.evaluate("typeof APP_VERSION") == 'string', "Programm lädt nach dem Update neu")
        finally:
            open(vfile, 'w', encoding='utf-8').write(orig)
        await wawi.evaluate("checkUpdate()"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("updatePending") is False, "Gleiche Version: kein Update-Hinweis")

        # Ohne Internet: App startet aus dem Speicher
        await pc3.wait_for_timeout(500)
        await c3.set_offline(True)
        await pc3.reload(); await pc3.wait_for_timeout(500)
        check(await pc3.evaluate("typeof start === 'function'"), "Ohne Internet: Programm startet trotzdem")
        await c3.set_offline(False)

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
