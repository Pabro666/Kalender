"""Test: wiederkehrende Aufgaben mit zwei Arbeitsplätzen.
Erst tests/testserver.py starten, dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os
from playwright.async_api import async_playwright
FAKE = """
(()=>{ function fh(path){ return { async getFile(){ const r=await fetch('/fs/'+path); const t=await r.text(); return {lastModified:+r.headers.get('X-Mod'), text:async()=>t}; },
  async createWritable(){ let buf=''; return { async write(x){buf+=x}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:buf}); } }; } }; }
 function dh(prefix){ return { name:'Aufgaben-Kalender', async getFileHandle(n){ return fh(prefix+n); }, async getDirectoryHandle(n){ return dh(prefix+n+'__'); } }; }
 window.__fake = dh(''); })();
"""

CHROME = os.environ.get('CHROME') or None  # z. B. /opt/pw-browsers/chromium

async def open_pc(b, origin, roleName, errs):
    c = await b.new_context(viewport={'width': 1300, 'height': 900}, locale='de-DE', timezone_id='Europe/Berlin')
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(400)
    if await pg.evaluate("document.getElementById('dlg').open"): await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1'); render()")
    return pg

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

async def set_day(pg, iso):
    await pg.evaluate(f"today = () => '{iso}'")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        # Beide PCs auf Montag, 4.1.2027 stellen
        for pg in (chef, wawi): await set_day(pg, '2027-01-04')

        # Chef: "Retouren" jeden Montag
        await chef.fill("#nTitle", "Retouren an Großhandel")
        await chef.click("#nNew button:has-text('Wiederkehrend'), #wNew button:has-text('Wiederkehrend')")
        check(await chef.input_value("#srTitle") == "Retouren an Großhandel", "Titel wird ins Formular übernommen")
        await chef.fill("#evDate", "2027-01-04"); await chef.dispatch_event("#evDate", "change")
        await chef.select_option("#rType", "week")
        await chef.screenshot(path='screenshot_serie_1.png')
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(400)
        # Chef: "Kühlschrank-Temperatur" jeden Werktag, wichtig
        await chef.click("#nNew button:has-text('Wiederkehrend'), #wNew button:has-text('Wiederkehrend')")
        await chef.fill("#srTitle", "Kühlschrank-Temperatur eintragen"); await chef.select_option("#srPrio", "hoch")
        await chef.select_option("#rType", "workdays")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(400)
        # Chef: monatlich am letzten Freitag, Beginn in der Zukunft
        await chef.click("#nNew button:has-text('Wiederkehrend'), #wNew button:has-text('Wiederkehrend')")
        await chef.fill("#srTitle", "BtM-Bestand prüfen")
        await chef.fill("#evDate", "2027-01-29"); await chef.dispatch_event("#evDate", "change")
        await chef.select_option("#rType", "custom"); await chef.select_option("#rUnit", "month"); await chef.dispatch_event("#rUnit", "change")
        await chef.select_option("#rMonthMode", "last")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(400)
        await chef.screenshot(path='screenshot_serie_2.png', full_page=True)

        d = await chef.evaluate("data")
        check(len(d['taskSeries']) == 3, "3 Serien gespeichert")
        ids = sorted(t['id'].split('_')[1] + ' ' + t['title'] for t in d['tasks'])
        check(len(d['tasks']) == 2, f"Heute (Mo) 2 Aufgaben erzeugt: {ids}")
        btm = [s for s in d['taskSeries'] if s['title'].startswith('BtM')][0]
        check(await chef.evaluate(f"recText(data.taskSeries.find(s=>s.id==='{btm['id']}'))") == 'Jeden Monat am letzten Freitag', "Text 'Jeden Monat am letzten Freitag'")
        check(await chef.evaluate(f"nextOcc(data.taskSeries.find(s=>s.id==='{btm['id']}'),'2027-01-05')") == '2027-01-29', "BtM nächstes Mal 29.01.2027")

        # WaWi bekommt die Aufgaben + Meldung
        await wawi.evaluate("reload(true)"); await wawi.wait_for_timeout(600)
        titles = await wawi.evaluate("notes.map(n=>n.title)")
        check(titles.count('Neue Aufgabe vom Chef-Büro') == 2, f"WaWi gemeldet: {titles}")
        await wawi.screenshot(path='screenshot_serie_3.png', full_page=True)
        # WaWi hakt Retouren ab
        await wawi.click(".task:has-text('Retouren') >> text=✓ Erledigt"); await wawi.fill("#dName", "MK")
        await wawi.click("text=Als erledigt markieren"); await wawi.wait_for_timeout(500)

        # Nächster Tag (Di): beide PCs erzeugen gleichzeitig -> keine Doppelten
        for pg in (chef, wawi): await set_day(pg, '2027-01-05')
        await asyncio.gather(chef.evaluate("ensureSeries()"), wawi.evaluate("ensureSeries()"))
        await chef.wait_for_timeout(800)
        for pg in (chef, wawi): await pg.evaluate("reload(true)")
        await chef.wait_for_timeout(600)
        d = await chef.evaluate("data")
        k = [t for t in d['tasks'] if t['title'].startswith('Kühl')]
        check(len(k) == 2 and len({t['id'] for t in k}) == 2, f"Di: Kühlschrank-Aufgabe genau einmal neu ({len(k)} gesamt)")
        r = [t for t in d['tasks'] if t['title'].startswith('Retouren')]
        check(len(r) == 1 and r[0]['status'] == 'erledigt', "Retouren am Di nicht erneut erzeugt, Montag bleibt erledigt")
        check('Aufgabe erledigt ✓' in await chef.evaluate("notes.map(n=>n.title)"), "Chef bekommt 'Aufgabe erledigt ✓'")

        # PC war über Wochenende aus: von Di direkt auf Mo 11.1. -> Mi,Do,Fr,Mo nachgeholt
        for pg in (chef, wawi): await set_day(pg, '2027-01-11')
        await wawi.evaluate("ensureSeries()"); await wawi.wait_for_timeout(800)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(500)
        d = await chef.evaluate("data")
        kdays = sorted(t['due'] for t in d['tasks'] if t['title'].startswith('Kühl'))
        check(kdays == ['2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-01-11'], f"Werktage nachgeholt: {kdays}")
        check(sum(1 for t in d['tasks'] if t['title'].startswith('Retouren')) == 2, "Retouren am Mo 11.1. neu")
        check('Neue Aufgabe (wiederkehrend)' in await wawi.evaluate("notes.map(n=>n.title)"), "WaWi meldet selbst erzeugte Aufgaben")

        # Bearbeiten: Titel ändert offene Aufgaben mit
        await chef.click(".tab[data-view=cal]"); await chef.wait_for_timeout(200)
        await chef.click(".series:has-text('Kühlschrank') >> text=Bearbeiten")
        check(await chef.input_value("#rType") == 'workdays', "Bearbeiten erkennt 'Jeden Werktag'")
        await chef.fill("#srTitle", "Kühlschrank-Temperatur prüfen und eintragen")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        d = await chef.evaluate("data")
        check(all(t['title'] == 'Kühlschrank-Temperatur prüfen und eintragen' for t in d['tasks'] if t.get('seriesId') and t['status'] != 'erledigt' and t['title'].startswith('Kühl')), "Offene Aufgaben umbenannt")
        check(len(d['tasks']) == 8, f"Beim Bearbeiten keine Doppelten ({len(d['tasks'])})")

        # Kalender zeigt kommende Serien-Termine
        await chef.click(".tab[data-view=cal]"); await chef.evaluate("calMonth=new Date(2027,0,1);selDay='2027-01-29';render()")
        await chef.wait_for_timeout(200)
        check(await chef.locator(".chip.rep:has-text('BtM')").count() == 1, "Kalender zeigt BtM am 29.1.")
        await chef.screenshot(path='screenshot_serie_4.png', full_page=True)

        # Beenden mit Löschen der offenen
        await chef.click(".tab[data-view=cal]"); await chef.wait_for_timeout(200)
        await chef.click(".series:has-text('Retouren') >> text=Beenden")
        await chef.click("#dlgF >> text=Beenden und offene löschen"); await chef.wait_for_timeout(500)
        d = await chef.evaluate("data")
        r = [t for t in d['tasks'] if t['title'].startswith('Retouren')]
        check(len(d['taskSeries']) == 2 and len(r) == 1 and r[0]['status'] == 'erledigt', "Serie beendet, erledigte bleibt, offene gelöscht")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
