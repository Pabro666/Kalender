"""Test Version 7.34: Fenster an der oberen Leiste verschieben, Kalender dahinter sichtbar (kaum abgedunkelt), Monat wechseln bei offenem Fenster.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE

async def box(pg, sel='#dlg'):
    return await pg.locator(sel).bounding_box()

async def drag(pg, dx, dy, sel='#dlgH .dlgt'):
    b = await box(pg, sel); x, y = b['x'] + 30, b['y'] + b['height'] / 2
    await pg.mouse.move(x, y); await pg.mouse.down()
    for i in range(1, 11): await pg.mouse.move(x + dx * i / 10, y + dy * i / 10)
    await pg.mouse.up(); await pg.wait_for_timeout(150)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.34', "Version 7.34 in index.html und version.json")
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(300)
        # --- Neuer Termin: Fenster in der Mitte, Leiste mit „✥ verschieben“
        await chef.evaluate("addEvent(today())"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.getElementById('dlg').open && !document.getElementById('dlg').matches(':modal')"), "Fenster offen (nicht mehr gesperrt-modal)")
        check('✥ verschieben' in await chef.evaluate("getComputedStyle(document.getElementById('dlgH'), '::after').content") and await chef.evaluate("document.getElementById('dlgH').textContent") == 'Neuer Termin' and await chef.evaluate("getComputedStyle(document.getElementById('dlgH')).cursor") == 'move', "Obere Leiste: „✥ verschieben“ und Verschiebe-Mauszeiger")
        sh = await chef.evaluate("getComputedStyle(document.getElementById('dlgShade'))")
        bg = await chef.evaluate("getComputedStyle(document.getElementById('dlgShade')).backgroundColor")
        check(await chef.evaluate("getComputedStyle(document.getElementById('dlgShade')).display") == 'block' and bg.endswith('0.12)'), f"Hintergrund nur leicht abgedunkelt ({bg})")
        b0 = await box(chef)
        check(abs(b0['x'] + b0['width'] / 2 - 700) < 5, f"Startet in der Mitte {b0}")
        await chef.fill('#evTitle', 'Lieferantenbesuch')
        await drag(chef, 380, 120)
        b1 = await box(chef)
        check(abs(b1['x'] - b0['x'] - 380) < 3 and abs(b1['y'] - b0['y'] - 120) < 3, f"Mit gedrückter Maustaste verschoben ({b0['x']:.0f},{b0['y']:.0f} → {b1['x']:.0f},{b1['y']:.0f})")
        check(await chef.input_value('#evTitle') == 'Lieferantenbesuch', "Eingetragenes bleibt beim Verschieben erhalten")
        # Ziehen im Inhalt verschiebt nicht
        await drag(chef, 100, 0, '#dlgB label >> nth=0')
        b2 = await box(chef)
        check(abs(b2['x'] - b1['x']) < 1, "Ziehen im Inhalt verschiebt das Fenster nicht")
        # Ganz aus dem Bild ziehen → Leiste bleibt erreichbar
        await drag(chef, 3000, 3000)
        hb = await box(chef, '#dlgH')
        check(hb['x'] < 1400 - 50 and hb['y'] + 10 < 900 and hb['y'] >= 0, f"Leiste bleibt im Bild ({hb['x']:.0f},{hb['y']:.0f})")
        await drag(chef, -6000, -6000)
        hb = await box(chef, '#dlgH')
        check(hb['x'] + hb['width'] > 50 and hb['y'] >= -1, f"Auch nach links/oben bleibt die Leiste erreichbar ({hb['x']:.0f},{hb['y']:.0f})")
        await drag(chef, 900, 100)
        # Kalender dahinter: Tag anklicken gesperrt, Fenster wackelt
        sel0 = await chef.evaluate("selDay")
        day = chef.locator('.day:not(.other)').nth(3)
        await day.click(force=True); await chef.wait_for_timeout(300)
        check(await chef.evaluate("selDay") == sel0 and await chef.evaluate("document.getElementById('dlg').open"), "Klick auf einen Tag im Hintergrund: gesperrt, Fenster bleibt offen")
        check(await chef.evaluate("document.getElementById('dlg').classList.contains('nudge')"), "Fenster wackelt kurz als Hinweis")
        await chef.locator('.day:not(.other)').nth(5).dblclick(force=True); await chef.wait_for_timeout(300)
        check(await chef.input_value('#evTitle') == 'Lieferantenbesuch', "Doppelklick im Hintergrund öffnet kein neues Fenster")
        # Monat wechseln geht
        m0 = await chef.evaluate("calMonth.getMonth()")
        await chef.click("button[title='Einen Monat vor']"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("calMonth.getMonth()") == (m0 + 1) % 12 and await chef.evaluate("document.getElementById('dlg').open") and await chef.input_value('#evTitle') == 'Lieferantenbesuch', "‹ › wechselt den Monat, Fenster und Eingabe bleiben")
        await chef.click("button[title='Einen Monat zurück']"); await chef.wait_for_timeout(300)
        await chef.click(".cal-head button:has-text('Heute')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("calMonth.getMonth()") == m0 and await chef.evaluate("document.getElementById('dlg').open"), "„Heute“ geht auch")
        await chef.screenshot(path='screenshot_v734_fenster.png')
        # Reiter und Symbolleiste gesperrt
        v0 = await chef.evaluate("view")
        await chef.locator('#tabVac').click(force=True); await chef.wait_for_timeout(300)
        check(await chef.evaluate("view") == v0, "Reiter im Hintergrund gesperrt")
        # Speichern im Fenster funktioniert weiter
        await chef.click("#dlgF button:has-text('Speichern')"); await chef.wait_for_timeout(600)
        check(await chef.evaluate("data.events.some(e => e.title === 'Lieferantenbesuch')") and not await chef.evaluate("document.getElementById('dlg').open"), "Speichern im verschobenen Fenster klappt")
        check(await chef.evaluate("getComputedStyle(document.getElementById('dlgShade')).display") == 'none', "Nach dem Schließen ist der Hintergrund wieder normal")
        await chef.locator('.day:not(.other)').nth(4).click(); await chef.wait_for_timeout(200)
        check(await chef.evaluate("selDay") != sel0, "Nach dem Schließen ist der Kalender wieder bedienbar")
        # Neues Fenster startet in der Mitte
        await chef.evaluate("addEvent(today())"); await chef.wait_for_timeout(300)
        b3 = await box(chef)
        check(abs(b3['x'] - b0['x']) < 3 and abs(b3['y'] - b0['y']) < 30, "Neues Fenster wieder in der Mitte")
        # Esc schließt
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(200)
        check(not await chef.evaluate("document.getElementById('dlg').open"), "Esc schließt das Fenster")
        # Termin anklicken (7.29) – Fenster verschiebbar
        await chef.evaluate("setView('cal'); calMonth = firstOfMonth(new Date()); render()"); await chef.wait_for_timeout(300)
        await chef.locator(".chip:has-text('Lieferantenbesuch')").first.click(); await chef.wait_for_timeout(300)
        t = await chef.inner_text('#dlgH'); bb = await box(chef)
        await drag(chef, -300, 50); ba = await box(chef)
        check('Termin' in t and abs(ba['x'] - bb['x'] + 300) < 3, "Geöffneter Termin lässt sich verschieben")
        await chef.click("#dlgF button:has-text('Schließen')"); await chef.wait_for_timeout(200)
        # Vollbild-Kalender: Fenster liegt darüber und lässt sich verschieben
        await chef.evaluate("toggleCalFull()"); await chef.wait_for_timeout(300)
        await chef.evaluate("addEvent(today())"); await chef.wait_for_timeout(300)
        top = await chef.evaluate("(() => { const r = document.getElementById('dlgH').getBoundingClientRect(); const el = document.elementFromPoint(r.left + 20, r.top + 10); return !!el.closest('#dlg'); })()")
        await drag(chef, 200, 0)
        m1 = await chef.evaluate("calMonth.getMonth()")
        await chef.click("button[title='Einen Monat vor']"); await chef.wait_for_timeout(300)
        check(top and await chef.evaluate("calMonth.getMonth()") == (m1 + 1) % 12 and await chef.evaluate("document.getElementById('dlg').open"), "Vollbild: Fenster obenauf, verschiebbar, Monat wechselbar")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(200)
        check(await chef.evaluate("calFull"), "Esc schließt zuerst nur das Fenster, nicht das Vollbild")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(200)
        # --- Urlaubskalender
        await chef.evaluate("calFull = false; setView('vac')"); await chef.wait_for_timeout(400)
        await chef.click('#vacNewBtn'); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.getElementById('dlg').open"), "Urlaub eintragen: Fenster offen")
        vb0 = await box(chef); await drag(chef, -350, 80); vb1 = await box(chef)
        check(abs(vb1['x'] - vb0['x'] + 350) < 3, "Urlaubsfenster lässt sich verschieben")
        vm0 = await chef.evaluate("vacMonth.getMonth()"); vs0 = await chef.evaluate("vacSel")
        await chef.click(".vnav button[title='Einen Monat vor']"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("vacMonth.getMonth()") == (vm0 + 1) % 12 and await chef.evaluate("document.getElementById('dlg').open"), "Urlaubskalender: Monat wechseln bei offenem Fenster")
        await chef.locator('.vday').nth(10).click(force=True); await chef.wait_for_timeout(300)
        check(await chef.evaluate("vacSel") == vs0 and await chef.evaluate("document.getElementById('dlg').open"), "Urlaubskalender: Tag anklicken im Hintergrund gesperrt")
        await chef.screenshot(path='screenshot_v734_urlaub.png')
        # Tastatur: Tab aus dem Fenster heraus springt zurück ins Fenster
        await chef.evaluate("document.querySelector('#tabCal') && document.querySelector('#tabCal').focus()"); await chef.wait_for_timeout(100)
        check(await chef.evaluate("!!document.activeElement.closest('#dlg')"), "Fokus bleibt im Fenster")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(200)
        # Anleitung
        await chef.evaluate("openGuide('start')"); await chef.wait_for_timeout(300)
        check('Fenster verschieben' in await chef.inner_text('#gBody'), "Anleitung: neuer Abschnitt „Fenster verschieben“")
        await chef.fill('#guideQ', 'fenster verschieben'); await chef.wait_for_timeout(400)
        check('Fenster verschieben' in await chef.inner_text('#gBody'), "Anleitung: Suche findet ihn")
        check(not errs, f"Keine JS-Fehler {errs}")
        print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')
        await b.close()

asyncio.run(main())
