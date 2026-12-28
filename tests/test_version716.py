"""Test Version 7.16: Vollbild (Vergrößern/Verkleinern) für Kalender und Urlaubskalender – gleiche Ansicht, nur größer, man kann weiter klicken und Termine anlegen.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900, forDef='ohne')
        await chef.evaluate("calMonth=new Date(2027,0,1); selDay='2027-01-12'; render()"); await chef.wait_for_timeout(250)
        check(await chef.locator('.cal-head #fsBtn').count() == 1, "Kalender: Vergrößern-Knopf in der Ecke des Kalenders")
        normal = await chef.evaluate("document.querySelector('.day').getBoundingClientRect().height")
        # Knopf liegt am rechten Rand der Kalender-Kopfzeile
        pos = await chef.evaluate("(()=>{const f=document.getElementById('fsBtn').getBoundingClientRect(),c=document.querySelector('.cal-head').getBoundingClientRect();return [Math.round(c.right-f.right), Math.round(f.top-c.top)]})()")
        check(pos[0] <= 4, f"Knopf steht ganz rechts oben im Kalender {pos}")
        # ---- Vollbild
        await chef.click('#fsBtn'); await chef.wait_for_timeout(300)
        r = await chef.evaluate("(()=>{const w=document.querySelector('.cal-wrap').getBoundingClientRect();return [w.left,w.top,Math.round(w.width),Math.round(w.height),innerWidth,innerHeight]})()")
        check(await chef.locator('.cal-wrap.cfull').count() == 1 and r[2] >= r[4] - 2 and r[3] >= r[5] - 2, f"Vollbild füllt den Bildschirm {r}")
        big = await chef.evaluate("document.querySelector('.day').getBoundingClientRect().height")
        check(big > normal * 1.4, f"Tage sind deutlich größer ({round(normal)} → {round(big)} px)")
        check(await chef.locator('.cfull .cal .day').count() >= 28 and await chef.locator('.cfull .wd').count() >= 7, "Gleiche Monatsansicht mit Wochentagen und Tagen")
        check(await chef.locator('.cfull #dayCard').is_visible(), "Tagesansicht (Termine des gewählten Tags) bleibt daneben sichtbar")
        check('Januar 2027' in await chef.inner_text('.cfull .cal-head h2'), "Man sieht weiter, welcher Monat es ist")
        check(await chef.evaluate("getComputedStyle(document.body).overflow") == 'hidden', "Seite dahinter scrollt nicht")
        # klicken: Tag wählen
        await chef.click(".cfull .day:has(.num:text-is('20'))"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("selDay") == '2027-01-20' and '20.01.2027' in await chef.inner_text('#dayCard'), "Tag anklicken wählt ihn (Tagesansicht wechselt)")
        # Termin anlegen per Doppelklick
        await chef.dblclick(".cfull .day:has(.num:text-is('21'))"); await chef.wait_for_timeout(300)
        check(await chef.locator('#evTitle').count() == 1 and await chef.input_value('#evDate') == '2027-01-21', "Doppelklick im Vollbild legt Termin an (Datum 21.01.2027)")
        await chef.fill('#evTitle', 'Vollbild-Termin'); await chef.click('#dlgF >> text=Speichern'); await chef.wait_for_timeout(600)
        check(await chef.locator(".cfull .day .chip:has-text('Vollbild-Termin')").count() == 1 and await chef.locator('.cal-wrap.cfull').count() == 1, "Termin erscheint im Vollbild, Vollbild bleibt offen")
        # Termine bearbeiten über Tagesansicht
        await chef.click(".cfull .day:has(.num:text-is('21'))"); await chef.wait_for_timeout(250)
        await chef.click('#dayCard >> text=Bearbeiten'); await chef.wait_for_timeout(250)
        check(await chef.input_value('#evTitle') == 'Vollbild-Termin', "Termin im Vollbild bearbeiten geht")
        await chef.click('#dlgF >> text=Abbrechen'); await chef.wait_for_timeout(200)
        # mehr Termine pro Tag sichtbar
        await chef.evaluate("mutate(d=>{for(let i=1;i<=6;i++)d.events.push({id:'ev_x'+i,title:'Viel '+i,date:'2027-01-26',allDay:true,createdAt:Date.now(),updatedAt:Date.now(),color:'blau'})})"); await chef.wait_for_timeout(500)
        nfull = await chef.locator(".cfull .day:has(.num:text-is('26')) .chip").count()
        await chef.screenshot(path='screenshot_v716_kalender_gross.png')
        # ---- verkleinern
        await chef.click('#fsBtn'); await chef.wait_for_timeout(300)
        check(await chef.locator('.cal-wrap.cfull').count() == 0 and await chef.locator('.tcol').is_visible(), "Verkleinern: wieder normale Ansicht mit Aufgaben-Spalte")
        nsmall = await chef.locator(".day:has(.num:text-is('26')) .chip").count()
        check(nfull > nsmall, f"Im Vollbild passen mehr Termine pro Tag ({nsmall} → {nfull})")
        check(await chef.evaluate("getComputedStyle(document.body).overflow") != 'hidden', "Seite scrollt wieder")
        # Esc
        await chef.click('#fsBtn'); await chef.wait_for_timeout(200); await chef.keyboard.press('Escape'); await chef.wait_for_timeout(250)
        check(await chef.locator('.cal-wrap.cfull').count() == 0, "Esc verkleinert wieder")
        # Listenansicht + Wechsel des Reiters setzt zurück
        await chef.click('#fsBtn'); await chef.click("text=Nächste 30 Tage"); await chef.wait_for_timeout(250)
        check(await chef.locator('.cfull #fsBtn').count() == 1, "Auch die Liste „Nächste 30 Tage“ hat den Knopf und bleibt im Vollbild")
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200); await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(250)
        check(await chef.locator('.cal-wrap.cfull').count() == 0 and await chef.evaluate("document.body.classList.contains('fs')") is False, "Reiterwechsel beendet das Vollbild")
        await chef.evaluate("calMode='month'; render()")

        # ---- Urlaubskalender
        await chef.evaluate("mutate(d=>{d.areas=d.areas||{};d.areas.people=[{name:'Anna Beispiel',short:'AB'},{name:'Bert Muster',short:'BM'}]})"); await chef.wait_for_timeout(400)
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(250)
        check(await chef.locator('.vhead #fsBtn').count() == 1 and await chef.locator('.vmon').count() == 2, "Urlaubskalender: Knopf da, normal 2 Monate")
        vn = await chef.evaluate("document.querySelector('.vday').getBoundingClientRect().height")
        await chef.click('#fsBtn'); await chef.wait_for_timeout(300)
        r = await chef.evaluate("(()=>{const w=document.querySelector('.vac-page').getBoundingClientRect();return [Math.round(w.width),Math.round(w.height),innerWidth,innerHeight]})()")
        check(await chef.locator('.vac-page.vfull').count() == 1 and r[0] >= r[2] - 2 and r[1] >= r[3] - 2, f"Urlaubskalender-Vollbild füllt den Bildschirm {r}")
        check(await chef.locator('.vnsel button').count() == 3, "Auswahl 2 / 3 / 4 Monate im Vollbild")
        await chef.click(".vnsel button:has-text('3 Monate')"); await chef.wait_for_timeout(250)
        check(await chef.locator('.vmon').count() == 3 and await chef.locator('.vac-page.vfull').count() == 1, "3 Monate gleichzeitig")
        await chef.click(".vnsel button:has-text('4 Monate')"); await chef.wait_for_timeout(250)
        check(await chef.locator('.vmon').count() == 4, "4 Monate gleichzeitig")
        lbl = await chef.inner_text('#vacLbl'); check(' – ' in lbl, f"Beschriftung zeigt den Zeitraum '{lbl}'")
        await chef.click('.vnav button:has-text("›")'); await chef.wait_for_timeout(200)
        check(await chef.inner_text('#vacLbl') != lbl, "Vor-Pfeil geht im Vollbild")
        await chef.click('.vday >> nth=10', position={'x': 6, 'y': 6}); await chef.wait_for_timeout(250)
        check(await chef.evaluate("vacSel") != '', "Tag im Urlaubskalender-Vollbild anklicken geht")
        await chef.click('#vacNewBtn'); await chef.wait_for_timeout(250)
        check(await chef.locator('#vWho').count() == 1, "Neuer Antrag lässt sich im Vollbild anlegen")
        await chef.click('#dlgF >> text=Abbrechen'); await chef.wait_for_timeout(200)
        vb = await chef.evaluate("document.querySelector('.vday').getBoundingClientRect().height")
        check(vb >= vn, f"Tage nicht kleiner als normal ({round(vn)} → {round(vb)})")
        await chef.screenshot(path='screenshot_v716_urlaub_gross.png')
        await chef.click('#fsBtn'); await chef.wait_for_timeout(250)
        check(await chef.locator('.vac-page.vfull').count() == 0 and await chef.locator('.vmon').count() == 2, "Verkleinern: wieder 2 Monate normal")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
