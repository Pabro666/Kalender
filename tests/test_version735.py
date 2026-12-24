"""Test Version 7.35: Arbeitsbereiche – „⚠️ Nicht erledigt“ (verpasste Zeiträume nachträglich abhaken), Tageswechsel ohne Neuladen.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

ITEMS = """arMut(a => {
  const old = Date.now() - 90 * 864e5;
  a.people = [{ name: 'Anna Beispiel', short: 'AB' }, { name: 'Bert Muster', short: 'BM' }];
  a.items = [
    { id: 'tK', title: 'Testaufgabe Kühlschrank', short: 'Temperaturen notieren', freq: 'daily', days: [0,1,2,3,4,5], assign: 'person', person: 'Anna Beispiel', order: 1, createdAt: old },
    { id: 'tB', title: 'Testaufgabe Blumen', freq: 'daily', days: [0,1,2,3,4,5], assign: 'person', person: 'Bert Muster', order: 2, createdAt: old },
    { id: 'tX', title: '<b>Fett</b> & Co', freq: 'daily', days: [0,1,2,3,4,5], assign: 'none', order: 3, createdAt: old },
    { id: 'tN', title: 'Ganz neu angelegt', freq: 'daily', days: [0,1,2,3,4,5], assign: 'none', order: 4, createdAt: Date.now() },
    { id: 'tW', title: 'Testaufgabe Lager', freq: 'weekly', assign: 'none', order: 5, createdAt: old },
    { id: 'tO', title: 'Pausiert', freq: 'daily', off: true, assign: 'none', order: 6, createdAt: old },
    { id: 'tQ', title: 'Bei Bedarf', freq: 'need', assign: 'none', order: 7, createdAt: old } ];
})"""

async def missN(pg):
    return await pg.evaluate("arMissed(lsGet('arWho') || '').length")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.40', "Version 7.37 in index.html und version.json")
        await chef.evaluate(ITEMS); await chef.wait_for_timeout(400)
        await chef.evaluate("arDayTick()"); await chef.wait_for_timeout(500)
        ref = await chef.evaluate("arRef()")
        check(await chef.evaluate("arMissFrom()") == ref, f"Beginn der Zählung wird beim ersten Mal auf heute gesetzt ({ref})")
        await chef.evaluate("setView('areas')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#arMissBtn').count() == 0, "Direkt nach dem Update: kein Knopf (alte Tage zählen nicht)")
        # Beginn 10 Tage zurück
        start = (datetime.date.fromisoformat(ref) - datetime.timedelta(days=10)).isoformat()
        await chef.evaluate(f"arMut(a => {{ a.missFrom = '{start}'; }})"); await chef.wait_for_timeout(400)
        days = [(datetime.date.fromisoformat(start) + datetime.timedelta(days=i)).isoformat() for i in range(10)]
        open_days = [d for d in days if not await chef.evaluate(f"arClosedDay('{d}')")]
        closed = [d for d in days if d not in open_days]
        mon = datetime.date.fromisoformat(ref) - datetime.timedelta(days=datetime.date.fromisoformat(ref).weekday())
        weeks = []; w = mon - datetime.timedelta(days=7)
        while w.isoformat() >= start: weeks.append(w); w -= datetime.timedelta(days=7)
        exp = 3 * len(open_days) + len(weeks)
        n = await missN(chef)
        check(n == exp, f"Zählt verpasste Tage (ohne Sonntag/Feiertag {closed}) und Wochen: {n} = 3 × {len(open_days)} + {len(weeks)}")
        keys = await chef.evaluate("arMissed('').map(m => m.it.id + '|' + m.p.key)")
        check(not any(k.startswith('tN|') or k.startswith('tO|') or k.startswith('tQ|') for k in keys), "Neu angelegte, pausierte und „bei Bedarf“-Aufgaben zählen nicht")
        check(not any(k.endswith('D' + d) for k in keys for d in closed), "Sonntage und Feiertage zählen nicht")
        check(not any(k.endswith('D' + ref) for k in keys), "Heute zählt nicht (steht unter „Noch offen“)")
        # Schon abgehakter Tag fällt weg
        d1 = open_days[-1]
        await chef.evaluate(f"arMut(a => {{ a.done['tK|D{d1}'] = {{ by: 'AB', at: Date.now(), pc: 'x' }}; }})"); await chef.wait_for_timeout(400)
        check(await missN(chef) == exp - 1, "Rechtzeitig Abgehaktes zählt nicht")
        exp -= 1
        btn = await chef.inner_text('#arMissBtn')
        check('Nicht erledigt' in btn and await chef.inner_text('#arMissBtn .armn') == str(exp), f"Knopf neben Noch offen / Erledigt / Alle mit Zahl: „{btn}“")
        order = await chef.evaluate("[...document.querySelectorAll('.sub button')].map(b => b.textContent.trim().split(' ')[0])")
        check(order[-1] == '⚠️' and len(order) == 4, f"Reihenfolge der Knöpfe {order}")
        await sync(wawi); await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(300)
        check(await missN(wawi) == exp and await wawi.locator('#arMissBtn').count() == 1, "Anderer Arbeitsplatz sieht dasselbe")
        # Ansicht öffnen
        await chef.click('#arMissBtn'); await chef.wait_for_timeout(300)
        check(await chef.locator('#arMiss').count() == 1 and await chef.locator('#ars_daily').count() == 0, "Klick zeigt die Liste „Nicht erledigt“")
        rows = await chef.locator('#arMiss .armiss').count(); heads = await chef.locator('#arMiss .armg').count()
        check(rows == exp and heads == len(open_days) + len(weeks), f"Nach Tag/Woche gruppiert ({rows} Zeilen, {heads} Überschriften)")
        first = await chef.inner_text('#arMiss .armg >> nth=0')
        check(datetime.date.fromisoformat(open_days[-1]).strftime('%d.%m.') in first or 'KW' in first, f"Neueste zuerst: „{first}“")
        t = await chef.inner_text('#arMiss')
        check('Anna Beispiel' in t and 'Bert Muster' in t, "Zeigt, wer zuständig war")
        check('<b>Fett</b> & Co' in t and await chef.locator('#arMiss .adt b').count() == 0, "HTML-Schutz")
        # einzeln nachträglich abhaken
        k0 = await chef.get_attribute('#arMiss .armiss >> nth=0', 'data-miss')
        await chef.click('#arMiss .armiss >> nth=0 >> .ckbtn'); await chef.wait_for_timeout(500)
        dn = await chef.evaluate(f"A().done['{k0}']")
        check(dn and dn['late'] == 1 and dn['by'] == '' and await missN(chef) == exp - 1, f"Einzeln nachträglich abgehakt, ohne Kürzel ({k0})")
        check(await chef.locator(f'#arMiss [data-miss="{k0}"]').count() == 0 and str(exp - 1) in await chef.inner_text('#arMissBtn'), "… ist aus der Liste weg, Zahl sinkt")
        check(await chef.locator('#dlg[open]').count() == 0, "Keine Kürzel-Abfrage")
        exp -= 1
        await chef.evaluate("document.querySelector('#arHist').open = true")
        check('nachträglich' in await chef.inner_text('#arHist'), "Verlauf: „nachträglich“")
        # Nur eine Person: Alle abhaken betrifft nur deren Aufgaben
        await chef.evaluate("lsSet('arWho', 'Bert Muster'); render()"); await chef.wait_for_timeout(300)
        nb = await missN(chef)
        check(nb == len(open_days) - (1 if k0.startswith('tB|') else 0) and str(nb) in await chef.inner_text('#arMissBtn'), f"Filter „Nur Bert Muster“: nur seine ({nb})")
        await chef.click('#arMissAll'); await chef.wait_for_timeout(200)
        check('alle ' + str(nb) in await chef.inner_text('#dlgB') and 'Bert Muster' in await chef.inner_text('#dlgB'), "Rückfrage nennt Anzahl und Person")
        await chef.click("#dlgF button:has-text('Abbrechen')"); await chef.wait_for_timeout(300)
        check(await missN(chef) == nb, "Abbrechen ändert nichts")
        await chef.click('#arMissAll'); await chef.click("#dlgF button:has-text('Ja, alle abhaken')"); await chef.wait_for_timeout(600)
        check(await missN(chef) == 0 and await chef.locator('#arMissBtn').count() == 0 and await chef.evaluate("arFilter") == 'offen', "Alle von Bert abgehakt: Knopf weg, zurück zu „Noch offen“")
        await chef.evaluate("lsSet('arWho', null); render()"); await chef.wait_for_timeout(300)
        exp -= nb
        check(await missN(chef) == exp, f"Andere bleiben offen ({exp})")
        # Am anderen PC alle abhaken
        await sync(wawi); await wawi.wait_for_timeout(200)
        await wawi.click('#arMissBtn'); await wawi.wait_for_timeout(200)
        await wawi.click('#arMissAll'); await wawi.click("#dlgF button:has-text('Ja, alle abhaken')"); await wawi.wait_for_timeout(600)
        check(await missN(wawi) == 0 and await wawi.locator('#ars_daily').count() == 1, "Warenwirtschaft darf alle abhaken – danach normale Ansicht")
        await sync(chef)
        check(await chef.locator('#arMissBtn').count() == 0, "Chef-Büro: Knopf ebenfalls weg")
        lates = await chef.evaluate("Object.values(A().done).filter(x => x.late).length")
        check(lates == 1 + nb + exp, f"Alle mit „nachträglich“ gespeichert ({lates})")
        # Tageswechsel ohne Neuladen
        await chef.evaluate("setView('areas')"); await chef.wait_for_timeout(200)
        lbl0 = await chef.inner_text('.ar-top .kwr')
        await chef.evaluate("window.__oldRef = arRef; arRef = ts => isoFromDnum(dnum(__oldRef(ts)) + 1); arDayTick()"); await chef.wait_for_timeout(300)
        nxt = (datetime.date.fromisoformat(ref) + datetime.timedelta(days=1)).strftime('%d.%m.%Y')
        lbl1 = await chef.inner_text('.ar-top .kwr')
        check(nxt in lbl1 and lbl1 != lbl0, f"Neuer Arbeitstag: Seite springt von selbst um ({lbl0} → {lbl1})")
        if not await chef.evaluate(f"arClosedDay('{ref}')"):
            check(await chef.locator('#arMissBtn').count() == 1, "Gestern nicht Abgehaktes erscheint dann unter „Nicht erledigt“")
        await chef.evaluate("arRef = __oldRef; arDayTick()"); await chef.wait_for_timeout(300)
        # Anleitung
        await chef.evaluate("openGuide('areas')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('Nicht erledigt – verpasste Aufgaben nachholen' in g and 'Wann beginnt ein neuer Tag?' in g and '8 Uhr' in g, "Anleitung: zwei neue Abschnitte")
        await chef.fill('#guideQ', 'nicht erledigt nachträglich'); await chef.wait_for_timeout(400)
        check('verpasste Aufgaben' in await chef.inner_text('#gBody'), "Anleitung: Suche findet ihn")
        check(not errs, f"Keine JS-Fehler {errs}")
        print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')
        await b.close()

if __name__ == "__main__": asyncio.run(main())
