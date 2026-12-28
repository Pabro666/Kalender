"""Test Version 7.19: Einstellungen übersichtlich – Gruppen in der Liste links, Kopf je Bereich mit ?, Suche, Abschnitte zuklappen, „Springe zu“,
eigene Seite „👥 Mitarbeiter & Arbeitsplätze“ (nach Berufsgruppe, Umbenennen nimmt Urlaubsdaten mit). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=1000)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.48', "Version 7.30")
        await chef.evaluate("mutate(d=>{d.areas=d.areas||{};d.areas.people=[{name:'Anna',short:'AB',grp:'apo'},{name:'Bert Muster',short:'BM',grp:'pta'},{name:'Cleo Probe',short:'CP'}]; d.vac={reqs:[{id:'v1',who:'Anna',short:'AB',kind:'urlaub',from:'2027-03-01',to:'2027-03-02',createdAt:1,updatedAt:1}],people:{Anna:{days:28}}}})"); await chef.wait_for_timeout(500)
        # ---- Navigation
        await chef.click('#gearBtn'); await chef.wait_for_timeout(300)
        g = await chef.evaluate("[...document.querySelectorAll('.set-nav .setg')].map(e => e.textContent)")
        check(g == ['Dieser PC', 'Melden & Töne', 'Reiter einrichten', '👔 Chef · Personal', '👔 Chef · Planung', '👔 Chef · Chefkalender & Schutz', 'Daten & Hilfe'], f"Liste links in Gruppen (ab 7.47 mit 👔 Chef) {g}")
        secs = await chef.evaluate("[...document.querySelectorAll('.set-nav button[data-sec]:not(.subn)')].map(b => b.dataset.sec)")
        check('team' in secs and secs[0] == 'setup' and len(secs) == 24 and 'chefcal' in secs and 'c_aussehen' in secs and 'min' in secs, f"Alle Bereiche da, neu: Mitarbeiter & Arbeitsplätze {secs}")
        for k in secs:
            await chef.click(f".set-nav button[data-sec={k}]"); await chef.wait_for_timeout(120)
            ok = await chef.locator('#setBody .sechd h2 .q').count() == 1 and len((await chef.inner_text('#setBody .sechd .sd')).strip()) > 10
            await chef.click('#setBody .sechd .q'); await chef.wait_for_timeout(60)
            ok = ok and await chef.locator('#setBody > .help:visible').count() == 1
            check(ok, f"Bereich {k}: Kopf mit Symbol, Beschreibung und ? mit Erklärung")
        # ---- Mitarbeiter & Arbeitsplätze
        await chef.click(".set-nav button[data-sec=team]"); await chef.wait_for_timeout(200)
        hs = await chef.evaluate("[...document.querySelectorAll('#setBody .tmh')].map(e => e.textContent.trim())")
        check(hs[:3] == ['Apotheker (1)', 'PTA (1)', 'Sonstige (1)'], f"Mitarbeiter nach Berufsgruppe {hs}")
        check(await chef.locator('#setBody .tmrole').count() == 4, "Arbeitsplätze mit Bild-Knopf")
        await chef.fill('#arNewName', 'Dora Test'); await chef.fill('#arNewShort', 'DT'); await chef.select_option('#arNewGrp', 'pka'); await chef.click("#setBody >> text=➕ Hinzufügen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("A().people.find(p => p.name === 'Dora Test').grp") == 'pka' and 'PKA (1)' in await chef.inner_text('#setBody'), "Neuer Mitarbeiter mit Berufsgruppe")
        # Umbenennen nimmt Urlaubsdaten mit
        i = await chef.evaluate("A().people.findIndex(p => p.name === 'Anna')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Anna Beispiel')"); await chef.wait_for_timeout(500)
        r = await chef.evaluate("[VC().reqs[0].who, !!VC().people['Anna Beispiel'], !VC().people['Anna']]")
        check(r == ['Anna Beispiel', True, True], f"Umbenennen: Urlaubsanträge und Urlaubstage gehen mit {r}")
        await chef.evaluate(f"arPerson({i}, 'name', 'Bert Muster')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("A().people[%d].name" % i) == 'Anna Beispiel', "Doppelter Name wird abgelehnt")
        await chef.evaluate("closeDlg()")
        # Arbeitsbereiche: keine Mitarbeiter-Tabelle mehr, nur Verweis
        await chef.click(".set-nav button[data-sec=areas]"); await chef.wait_for_timeout(200)
        check(await chef.locator('#arNewName').count() == 0 and await chef.locator("#setBody >> text=Mitarbeiter & Arbeitsplätze öffnen").count() == 1, "Arbeitsbereiche: Mitarbeiter stehen nicht mehr dort, nur ein Verweis")
        await chef.click("#setBody >> text=Mitarbeiter & Arbeitsplätze öffnen"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'team', "Verweis führt zu Mitarbeiter & Arbeitsplätze")
        # ---- Zuklappen + Springe zu
        await chef.click(".set-nav button[data-sec=areas]"); await chef.wait_for_timeout(200)
        n = await chef.locator('#setBody .card[data-fold]').count()
        check(n >= 3 and await chef.locator('#setJump option').count() == n + 1, f"„Springe zu …“ mit allen Abschnitten ({n})")
        await chef.click('#setBody .card[data-fold] >> nth=0 >> .cfold'); await chef.wait_for_timeout(100)
        check(await chef.locator('#setBody .card.folded').count() == 1, "▾ klappt einen Abschnitt zu")
        await chef.click(".set-nav button[data-sec=pin]"); await chef.click(".set-nav button[data-sec=areas]"); await chef.wait_for_timeout(200)
        check(await chef.locator('#setBody .card.folded').count() == 1, "Zugeklappt bleibt gemerkt")
        await chef.click("#secTools >> text=Alle auf"); check(await chef.locator('#setBody .card.folded').count() == 0, "Alle aufklappen")
        await chef.click("#secTools >> text=Alle zu"); check(await chef.locator('#setBody .card.folded').count() == n, "Alle zuklappen")
        await chef.click("#secTools >> text=Alle auf")
        # ---- Suche
        await chef.fill('#setQ', 'windows meldung'); await chef.wait_for_timeout(500)
        res = await chef.locator('#setQRes .setres button').count()
        check(res >= 2, f"Suche findet Einstellungen ({res} Treffer)")
        await chef.fill('#setQ', 'Lautstarke'); await chef.wait_for_timeout(400)
        await chef.fill('#setQ', 'Rote Zahl Taskleiste'); await chef.wait_for_timeout(500)
        t = await chef.inner_text('#setQRes')
        check('Rote Zahl in der Taskleiste' in t, f"Suche: 'Rote Zahl Taskleiste' gefunden")
        await chef.click("#setQRes button:has-text('Rote Zahl in der Taskleiste') >> nth=0"); await chef.wait_for_timeout(700)
        check(await chef.evaluate("setSec") == 'notif' and await chef.locator('.srow.setflash, .setflash').count() == 1, "Klick springt zur Einstellung und hebt sie hervor")
        await chef.fill('#setQ', 'xyzquatsch'); await chef.wait_for_timeout(400)
        check('Nichts gefunden' in await chef.inner_text('#setQRes'), "Suche ohne Treffer: Hinweis")
        await chef.fill('#setQ', 'mitarbeiter bild'); await chef.wait_for_timeout(400)
        check('Mitarbeiter' in await chef.inner_text('#setQRes'), "Suche findet auch die neue Seite")
        await chef.screenshot(path='screenshot_v719_suche.png')
        await chef.fill('#setQ', '')
        await chef.click(".set-nav button[data-sec=team]"); await chef.wait_for_timeout(250); await chef.screenshot(path='screenshot_v719_team.png', full_page=True)
        # ---- Mitarbeiter-PC
        await sync(wawi); await wawi.click('#gearBtn'); await wawi.wait_for_timeout(300)
        check(await wawi.locator('.set-nav button[data-sec=areas] .slock').count() == 1 and await wawi.locator('.set-nav button[data-sec=notif] .slock').count() == 0, "Mitarbeiter-PC: 🔒 bei Bereichen, die das Chef-Büro einrichtet")
        await wawi.click(".set-nav button[data-sec=team]"); await wawi.wait_for_timeout(200)
        check(await wawi.locator('#setBody input, #setBody select[onchange^=arPersonGrp]').count() == 0 and 'Anna Beispiel' in await wawi.inner_text('#setBody') and 'nur das' in await wawi.inner_text('#setBody'), "Mitarbeiter-PC: Liste nur ansehen")
        await wawi.screenshot(path='screenshot_v719_mitarbeiterpc.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
