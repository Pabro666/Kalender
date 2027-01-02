"""Test Version 7.25: Anmelden im Reiter Memos (Name, Kürzel, Bild) und „⭐ Meine Memos“ – je Mitarbeiter gemerkte Memos
in einer einklappbaren Seitenleiste. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

PEOPLE = "[{name:'Anna Beispiel', short:'AB', grp:'apo'}, {name:'Bert Muster', short:'BM', grp:'pta'}, {name:'Cleo Probe', short:'CP', grp:'pta'}, {name:'Dora Test', short:'DT', grp:'pka'}]"
T = datetime.date.today()
MEMOS = json.dumps([
    {'id': 'm1', 'file': 'a.docx', 'title': 'Kassenabschluss neu', 'date': T.isoformat(), 'prev': [{'h': 1, 't': 'Kassenabschluss'}, {'t': 'Ab sofort …'}]},
    {'id': 'm2', 'file': 'b.docx', 'title': 'Kühlschrank-Kontrolle', 'date': (T - datetime.timedelta(days=3)).isoformat(), 'perm': True},
    {'id': 'm3', 'file': 'c.docx', 'title': 'Altes Memo <img src=x onerror="window.__xss=1">', 'date': (T - datetime.timedelta(days=400)).isoformat()},
])

async def favs(pg):
    return await pg.evaluate("(data.memos && data.memos.fav) || {}")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.30")
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.memos = {{ items: {MEMOS} }}; }})"); await chef.wait_for_timeout(400)
        await chef.evaluate("lsSet('memoSideClosed', null); setView('memo')"); await chef.wait_for_timeout(300)

        # ---------- Anmelden ----------
        check(await chef.locator("#memLoginBtn").count() == 1 and await chef.locator("#memWho").count() == 0, "Ohne Anmeldung: Knopf „👤 Anmelden · ⭐ Meine Memos“ oben")
        names = await chef.locator("#mSide .mpbtn b").all_inner_texts()
        check(sorted(names) == ['Anna Beispiel', 'Bert Muster', 'Cleo Probe', 'Dora Test'], f"Seitenleiste zeigt alle Mitarbeiter zur Anmeldung {names}")
        check(await chef.locator("#mSide .mpbtn:has-text('Cleo Probe') small").inner_text() == 'CP' and await chef.locator("#mSide .mpbtn:has-text('Cleo Probe') .pini, #mSide .mpbtn:has-text('Cleo Probe') .pimg").count() == 1, "Mit Kürzel und Bild (bzw. Anfangsbuchstaben)")
        await chef.screenshot(path='screenshot_v725_anmelden.png')
        grps = await chef.locator("#mSide h3.vpg").all_inner_texts()
        check(len(grps) == 3, f"Nach Berufsgruppen geordnet {grps}")
        check(await chef.locator("#memCur .mcard").count() == 1 and await chef.locator("#memPerm .mcard").count() == 1, "Memo-Seite sonst unverändert (aktuelle + dauerhafte Memos)")

        # Merken ohne Anmeldung → erst Namen wählen, dann automatisch gemerkt
        await chef.click("#memCur .mcard[data-id=m1] .mfav"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("document.getElementById('dlg').open"), "Klick auf ☆ öffnet das Memo nicht")
        check('Namen antippen' in await chef.inner_text("#mSide") and await favs(chef) == {}, "Ohne Anmeldung: Bitte um Namen, noch nichts gespeichert")
        await chef.click("#mSide .mpbtn:has-text('Cleo Probe')"); await chef.wait_for_timeout(500)
        f = await favs(chef)
        check(list(f.keys()) == ['Cleo Probe'] and list(f['Cleo Probe'].keys()) == ['m1'], f"Nach dem Anmelden ist das Memo für Cleo gemerkt {f}")
        check('Cleo Probe' in await chef.inner_text("#memWho") and await chef.locator("#memMine .mfrow").count() == 1, "Name oben, Memo in „⭐ Meine Memos“")
        check(await chef.locator("#memCur .mcard[data-id=m1] .mfav.on").count() == 1, "Stern an der Karte ist gefüllt")

        # im geöffneten Memo merken
        await chef.click("#memPerm .mcard[data-id=m2] .mtitle"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("document.getElementById('dlg').open") and 'Für mich merken' in await chef.inner_text("#memTop .mfavb"), "Geöffnetes Memo: Knopf „☆ Für mich merken“")
        check(await chef.locator("#memTop .kzb.me").inner_text() == 'CP', "Eigenes Kürzel ist hervorgehoben")
        await chef.click("#memTop .mfavb"); await chef.wait_for_timeout(500)
        check('Gemerkt' in await chef.inner_text("#memTop .mfavb") and set((await favs(chef))['Cleo Probe'].keys()) == {'m1', 'm2'}, "Im geöffneten Memo gemerkt")
        await chef.evaluate("closeDlg()"); await chef.wait_for_timeout(200)
        order = await chef.locator("#memMine .mfrow").evaluate_all("l => l.map(x => x.dataset.id)")
        check(order == ['m2', 'm1'], f"Zuletzt Gemerktes steht oben {order}")

        # archiviertes Memo merken (Archiv-Liste)
        await chef.click("#memArch summary"); await chef.wait_for_timeout(200)
        await chef.click("#memArch .mrow[data-id=m3] .mfav"); await chef.wait_for_timeout(500)
        txt = await chef.inner_text("#memMine")
        check(await chef.locator("#memMine .mfrow").count() == 3 and 'im Archiv' in txt and not await chef.evaluate("document.getElementById('dlg').open"), "Auch archivierte Memos lassen sich merken (mit Hinweis „im Archiv“)")
        check(not await chef.evaluate("window.__xss || 0") and '<img' in txt, "Überschrift wird sicher als Text angezeigt")
        # Öffnen aus der Seitenleiste
        await chef.click("#memMine .mfrow[data-id=m1]"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.getElementById('dlg').open && document.getElementById('memTop').dataset.id") == 'm1', "Klick in „Meine Memos“ öffnet das Memo")
        await chef.evaluate("closeDlg()"); await chef.wait_for_timeout(200)
        # Entfernen
        await chef.click("#memMine .mfrow[data-id=m3] .mfx"); await chef.wait_for_timeout(500)
        check(set((await favs(chef))['Cleo Probe'].keys()) == {'m1', 'm2'} and await chef.evaluate("MM().items.length") == 3, "✕ entfernt nur aus „Meine Memos“, das Memo selbst bleibt")

        # Wechseln: andere Person sieht nur ihre eigenen
        await chef.click("#memWho button"); await chef.wait_for_timeout(300)
        check(await chef.locator("#mSide .mpbtn").count() == 4 and await chef.locator("#memMine .mfrow").count() == 0, "„Wechseln“ zeigt wieder die Namen")
        await chef.click("#mSide .mpbtn:has-text('Dora Test')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#memMine .mfrow").count() == 0 and 'Noch nichts gemerkt' in await chef.inner_text("#memMine") and await chef.locator(".mcard .mfav.on").count() == 0, "Dora sieht keine Memos von Cleo")
        await chef.click("#memCur .mcard[data-id=m1] .mfav"); await chef.wait_for_timeout(500)
        f = await favs(chef)
        check(set(f.keys()) == {'Cleo Probe', 'Dora Test'} and list(f['Dora Test'].keys()) == ['m1'], "Dora merkt sich eigenes Memo, Cleos bleiben")

        # Einklappen
        await chef.click("#msTog"); await chef.wait_for_timeout(300)
        check(await chef.locator("#msMini").count() == 1 and '1' in await chef.inner_text("#msMini .tcn") and 'Dora Test' in await chef.inner_text("#msMini"), "Eingeklappt: Streifen mit Zahl und Namen")
        w1 = await chef.evaluate("document.querySelector('.mmain').getBoundingClientRect().width")
        await chef.click("#msMini"); await chef.wait_for_timeout(300)
        w2 = await chef.evaluate("document.querySelector('.mmain').getBoundingClientRect().width")
        check(await chef.locator("#memMine").count() == 1 and w1 > w2 + 200, f"Ausklappen; eingeklappt sind die Memos breiter ({w1:.0f} > {w2:.0f})")

        # Reiter verlassen → abgemeldet
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200); await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("memoUser") == '' and await chef.locator("#mSide .mpbtn").count() == 4, "Nach Verlassen des Reiters wieder abgemeldet (nächste Person)")

        # Anderer PC sieht Cleos gemerkte Memos
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        await sync(wawi); await wawi.evaluate("lsSet('memoSideClosed', null); setView('memo')"); await wawi.wait_for_timeout(300)
        await wawi.click("#memPick .mlbtn:has-text('Cleo Probe')"); await wawi.wait_for_timeout(300)   # ab 7.72: Mitarbeiter-PC meldet sich vorher an (Pflicht)
        ids = await wawi.locator("#memMine .mfrow").evaluate_all("l => l.map(x => x.dataset.id)")
        check(ids == ['m2', 'm1'], f"Mitarbeiter-PC: Cleo sieht ihre gemerkten Memos auch hier {ids}")
        await wawi.click("#memMine .mfrow[data-id=m2] .mfx"); await wawi.wait_for_timeout(500)
        await sync(chef)
        check(list((await favs(chef))['Cleo Probe'].keys()) == ['m1'], "Änderung am Mitarbeiter-PC kommt beim Chef-Büro an")

        # Umbenennen nimmt die gemerkten Memos mit
        i = await chef.evaluate("A().people.findIndex(p => p.name === 'Cleo Probe')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Cleo Neu')"); await chef.wait_for_timeout(500)
        f = await favs(chef)
        check('Cleo Probe' not in f and list(f['Cleo Neu'].keys()) == ['m1'], f"Umbenennen unter 👥 nimmt „Meine Memos“ mit {f}")

        # Gelöschtes Memo verschwindet aus der Liste
        await chef.evaluate("mutate(d => { d.memos.items = d.memos.items.filter(x => x.id !== 'm1'); })"); await chef.wait_for_timeout(400)
        await chef.evaluate("setView('memo'); memoLogin('Cleo Neu')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#memMine .mfrow").count() == 0, "Gelöschtes Memo steht nicht mehr in „Meine Memos“")
        await chef.evaluate("memoLogin('Dora Test')"); await chef.wait_for_timeout(200)

        # Stilles Update behält die Anmeldung
        check('memoUser' in await chef.evaluate("doUpdate.toString()"), "Stilles Update merkt sich die Anmeldung")
        await chef.evaluate("ssSet('updState', JSON.stringify({ view: 'memo', calMode: 'month', vacUser: '', memoUser: 'Dora Test' }))")
        await chef.evaluate("setView('cal'); entered = false; enterApp()"); await chef.wait_for_timeout(600)   # wie der Neustart nach dem Update
        check(await chef.evaluate("view") == 'memo' and await chef.evaluate("memoUser") == 'Dora Test' and 'Dora Test' in await chef.inner_text("#memWho"), "Nach dem stillen Update: wieder Memos, Dora noch angemeldet")
        # schmales Fenster
        await chef.set_viewport_size({'width': 900, 'height': 900}); await chef.wait_for_timeout(300)
        r = await chef.evaluate("[document.documentElement.scrollWidth, innerWidth, Math.round(document.getElementById('mSide').getBoundingClientRect().top), Math.round(document.querySelector('.mmain').getBoundingClientRect().bottom)]")
        check(r[0] <= r[1] and r[2] >= r[3] - 1, f"Schmales Fenster: Seitenleiste unter den Memos, nichts ragt heraus {r}")
        await chef.set_viewport_size({'width': 1400, 'height': 900}); await chef.evaluate("memoLogin('Cleo Neu'); memoFavToggle('m2')"); await chef.wait_for_timeout(500)
        await chef.evaluate("scrollTo(0, 0)"); await chef.screenshot(path='screenshot_v725_memos.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
