"""Test Version 7.18: Urlaubsplanung fragt zuerst „Wer sind Sie?“ (Gruppen Apotheker/PTA/PKA/Sonstige), eigene Meldungen je Person zum Abhaken,
Bilder für Arbeitsplätze und Mitarbeiter (nur Chef-Büro stellt sie ein). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, base64, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE
from test_version74 import sync

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==')

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        png = os.path.join(HERE, 'bild_test.png'); open(png, 'wb').write(PNG)
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=1000)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.18', "Version 7.18")
        await chef.evaluate("mutate(d=>{d.areas=d.areas||{};d.areas.people=[{name:'Anna Beispiel',short:'AB',grp:'apo'},{name:'Bert Muster',short:'BM',grp:'pta'},{name:'Cleo Probe',short:'CP',grp:'pka'},{name:'Dora Test',short:'DT'}]})"); await chef.wait_for_timeout(500)
        # ---- Einstellungen nur Chef: Bilder
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(300)
        check(await chef.locator("text=Bilder für die Arbeitsplätze").count() >= 1 and await chef.locator("select[onchange^='arPersonGrp']").count() == 4, "Chef-Büro: Bilder und Gruppe in den Einstellungen")
        async with chef.expect_file_chooser() as fc: await chef.click("button[onclick=\"roleImgSet('wawi')\"]")
        await (await fc.value).set_files(png); await chef.wait_for_timeout(700)
        check(await chef.evaluate("imgOk(data.settings.roleImg.wawi)"), "Bild für Warenwirtschaft gespeichert (klein, als JPEG)")
        async with chef.expect_file_chooser() as fc: await chef.click("button[onclick='arPersonImg(0)']")
        await (await fc.value).set_files(png); await chef.wait_for_timeout(700)
        check(await chef.evaluate("imgOk(A().people[0].img)") and await chef.evaluate("A().people[0].img.length") < 20000, "Bild für Anna gespeichert")
        await chef.select_option("select[onchange^='arPersonGrp'] >> nth=3", 'sonst'); await chef.wait_for_timeout(300)
        wawi_sets = await wawi.evaluate("openSettings('areas'); document.body.innerText.includes('Bilder für die Arbeitsplätze')"); await wawi.wait_for_timeout(200)
        check(not wawi_sets, "Mitarbeiter-PC: keine Bild-Einstellungen")
        await sync(wawi); await wawi.wait_for_timeout(500)
        check(await wawi.locator('#roleIc img').count() == 1, "Arbeitsplatz-Bild erscheint oben neben dem Arbeitsplatz")
        # ---- Chef braucht keine Abfrage
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#vPick').count() == 0 and await chef.locator('.vmon').count() == 2, "Chef-Büro: Urlaubsplanung ohne Namensabfrage")
        # ---- Mitarbeiter: Abfrage
        await wawi.evaluate("setView('vac')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#vPick').count() == 1 and await wawi.locator('.vmon').count() == 0, "Mitarbeiter-PC: zuerst „Wer sind Sie?“, noch kein Kalender")
        heads = await wawi.evaluate("[...document.querySelectorAll('#vPick .vpg')].map(e => e.textContent)")
        check(heads == ['Apotheker', 'PTA', 'PKA', 'Sonstige'], f"Gruppen Apotheker/PTA/PKA/Sonstige {heads}")
        check(await wawi.locator("#vPick .vpbtn[data-n='Anna Beispiel'] img.pimg").count() == 1 and await wawi.locator("#vPick .vpbtn[data-n='Bert Muster'] .pini").count() == 1, "Bild bzw. Anfangsbuchstaben am Namen")
        check(await wawi.locator("#vPick img.pimg").count() >= 2, "Arbeitsplatz-Bild auch in der Abfrage")
        await wawi.click("#vPick .vpbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#vPick').count() == 0 and await wawi.locator('.vmon').count() == 2 and 'Bert Muster' in await wawi.inner_text('.vwho'), "Nach der Wahl: Kalender mit Namen oben")
        # Anna beantragt, Chef entscheidet
        await wawi.evaluate("vacLogout()"); await wawi.click("#vPick .vpbtn[data-n='Anna Beispiel']"); await wawi.wait_for_timeout(250)
        await wawi.click('#vacNewBtn'); await wawi.wait_for_timeout(250)
        check(await wawi.locator("#vWho .kzb.on").inner_text() == 'Anna Beispiel', "Neuer Antrag: Anna ist schon gewählt")
        d1 = await wawi.evaluate("(()=>{let d=new Date();d.setDate(d.getDate()+40);while(d.getDay()!==1)d.setDate(d.getDate()+1);return d.toISOString().slice(0,10)})()")
        await wawi.fill('#vVon', d1); await wawi.fill('#vBis', d1); await wawi.wait_for_timeout(200)
        await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(500)
        await sync(chef); await chef.wait_for_timeout(300)
        rid = await chef.evaluate("VC().reqs.find(r => r.who === 'Anna Beispiel').id")
        await chef.evaluate(f"vacOpen('{rid}')"); await chef.wait_for_timeout(300)
        await chef.click("#dlgF >> text=Genehmigen") if await chef.locator("#dlgF >> text=Genehmigen").count() else await chef.evaluate(f"vacDecide('{rid}','ok')")
        await chef.wait_for_timeout(600)
        if await chef.evaluate("document.getElementById('dlg').open"): await chef.evaluate("closeDlg()")
        await sync(wawi); await wawi.wait_for_timeout(500)
        nn = await wawi.evaluate("notes.filter(n => n.cat === 'vac').map(n => [n.title, n.text])")
        check(nn and all('Anna' not in json.dumps(x) for x in nn), f"Meldung für Mitarbeiter nennt keinen Namen {nn}")
        # Bert angemeldet: keine Meldung für ihn, Anna schon
        await wawi.evaluate("vacLogout()"); await wawi.click("#vPick .vpbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(250)
        check(await wawi.locator('#vsMine .vrow').count() == 0, "Bert sieht keine fremden Meldungen")
        tab = await wawi.inner_text('#cntVac')
        await wawi.evaluate("vacLogout()"); await wawi.click("#vPick .vpbtn[data-n='Anna Beispiel']"); await wawi.wait_for_timeout(250)
        check(await wawi.locator('#vsMine .vrow').count() == 1 and 'Genehmigt' in await wawi.inner_text('#vsMine'), "Anna sieht ihre Meldung „Genehmigt“")
        check((await wawi.inner_text('#cntVac')).strip() == '1', "Zahl am Reiter zeigt die offene Meldung")
        await wawi.click("#vsMine >> text=Gelesen"); await wawi.wait_for_timeout(500)
        check(await wawi.locator('#vsMine .vrow').count() == 0, "Abgehakt: Meldung weg")
        await wawi.evaluate("vacLogout()"); await wawi.click("#vPick .vpbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(250)
        # Neue Entscheidung für Anna nach Zurücknehmen → wieder offen
        await chef.evaluate(f"vacMut(v => {{ const x = vacRaw(v, '{rid}'); x.ackAt = 0; }})")
        check(await wawi.evaluate("view") == 'vac', "bleibt in der Urlaubsplanung")
        # Verlassen und zurückkommen → wieder Abfrage
        await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(200); await wawi.evaluate("setView('vac')"); await wawi.wait_for_timeout(250)
        check(await wawi.locator('#vPick').count() == 1, "Beim erneuten Öffnen wird wieder gefragt")
        await wawi.screenshot(path='screenshot_v718_abfrage.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        os.remove(png); await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
