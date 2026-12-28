"""Test Version 7.33: Besondere Mindestbesetzung für eigene Zeiträume (z. B. 01.11.–01.02.) und für Ferien (richtet sich nach den eingetragenen Ferien).
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.56', "Version 7.37 in index.html und version.json")
        # Grundwerte: Winter 5/5, Sommer 4/4 (Mo–Sa); Sommer April–September; eigene Ferien
        await chef.evaluate("""vacMut(v => { v.sumFrom = 4; v.sumTo = 9; v.min = { winter: {}, sommer: {} }; for (let d = 0; d < 6; d++) { v.min.winter[d] = [5, 5]; v.min.sommer[d] = [4, 4]; }
          v.ferienOff = true;   /* ab 7.43: nur eigene Ferien prüfen (eingebaute Ferienordnung reicht bis 2030) */
          v.ferien = [{ id: 'fx1', name: 'Sommerferien 2030', from: '2030-07-15', to: '2030-08-27' }, { id: 'fx2', name: 'Herbstferien', from: '2030-10-14', to: '2030-10-26' }]; })"""); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[vacMin('2030-07-16', 0), vacMin('2030-11-12', 0), vacMin('2030-03-12', 1)]") == [4, 5, 5], "Ohne Besonderes: Sommer/Winter wie bisher")
        await chef.evaluate("openSettings('min')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#vspAddR').count() == 1 and await chef.locator('#vspAddF').count() == 1, "Knöpfe „＋ Zeitraum“ und „＋ Ferien“ unter der Mindestbesetzung")
        # --- Zeitraum 01.11.–01.02.
        await chef.click('#vspAddR'); await chef.wait_for_timeout(500)
        sp = chef.locator('.vsp').first
        check(await sp.count() == 1 and 'jedes Jahr vom 01.11. bis 01.02. (über Neujahr)' in await sp.inner_text(), "Neuer Zeitraum: Vorschlag 01.11.–01.02., über Neujahr")
        await sp.locator('.vspn').fill('Erkältungszeit'); await sp.locator('.vspn').dispatch_event('change'); await chef.wait_for_timeout(400)
        sp = chef.locator('.vsp').first
        await sp.locator('input.vnum').nth(0).fill('7'); await sp.locator('input.vnum').nth(0).dispatch_event('change'); await chef.wait_for_timeout(400)   # Montag vormittags
        x = await chef.evaluate("VC().minSp")
        check(len(x) == 1 and x[0]['name'] == 'Erkältungszeit' and x[0]['from'] == '11-01' and x[0]['to'] == '02-01' and x[0]['m']['0'] == [7, ''], f"Gespeichert {x}")
        # 2030-11-11 ist ein Montag, 2031-01-13 Montag, 2031-02-03 Montag (außerhalb), 2030-11-12 Dienstag
        r = await chef.evaluate("[vacMin('2030-11-11', 0), vacMin('2031-01-13', 0), vacMin('2031-02-03', 0), vacMin('2030-11-12', 0), vacMin('2030-11-11', 1), vacMinInfo('2030-11-11', 0).src]")
        check(r == [7, 7, 5, 5, 5, 'Erkältungszeit'], f"Zeitraum gilt jedes Jahr über Neujahr, leer = wie sonst {r}")
        # Ende ändern: bis 15. Februar
        sp = chef.locator('.vsp').first
        await sp.locator('select.vspd').nth(1).select_option('15'); await chef.wait_for_timeout(400)
        check(await chef.evaluate("VC().minSp[0].to") == '02-15' and await chef.evaluate("vacMin('2031-02-10', 0)") == 7, "Ende auf 15. Februar geändert")
        # 31. auf Monat mit 30 Tagen wird gekürzt
        sp = chef.locator('.vsp').first
        await sp.locator('select.vspd').nth(0).select_option('31'); await chef.wait_for_timeout(400)
        await chef.locator('.vsp').first.locator('select.vspm').nth(0).select_option('11'); await chef.wait_for_timeout(400)
        check(await chef.evaluate("VC().minSp[0].from") == '11-30', f"31. November wird zum 30. November ({await chef.evaluate('VC().minSp[0].from')})")
        await chef.locator('.vsp').first.locator('select.vspd').nth(0).select_option('1'); await chef.wait_for_timeout(400)
        # --- Ferien: Sommerferien vermindert
        await chef.click('#vspAddF'); await chef.wait_for_timeout(500)
        fs = chef.locator('.vsp').nth(1)
        await fs.locator('select.vspf').select_option(label='Sommerferien'); await chef.wait_for_timeout(400)
        fs = chef.locator('.vsp').nth(1)
        check('15.07.2030' in await fs.inner_text() or '15.07.' in await fs.inner_text(), "Ferien-Eintrag zeigt die eingetragenen Sommerferien")
        await fs.locator('button:has-text("Normale Werte übernehmen")').click(); await chef.wait_for_timeout(400)
        fs = chef.locator('.vsp').nth(1)
        for i in range(12):
            await fs.locator('input.vnum').nth(i).fill('2'); await fs.locator('input.vnum').nth(i).dispatch_event('change'); await chef.wait_for_timeout(250)
            fs = chef.locator('.vsp').nth(1)
        check(await chef.evaluate("[vacMin('2030-07-16', 0), vacMin('2030-08-27', 1), vacMin('2030-08-28', 0), vacMinInfo('2030-07-16', 0).src]") == [2, 2, 4, 'Sommerferien'], "Sommerferien: verminderte Besetzung genau in den eingetragenen Ferien")
        # neue Sommerferien eintragen → gilt automatisch auch dort
        await chef.evaluate("vacMut(v => { v.ferien.push({ id: 'fx3', name: 'Sommerferien', from: '2031-07-07', to: '2031-08-19' }); })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[vacMin('2031-07-08', 0), vacMin('2031-08-20', 0)]") == [2, 4], "Neu eingetragene Sommerferien: gilt automatisch")
        # Ferien verschoben → folgt
        await chef.evaluate("vacMut(v => { const f = v.ferien.find(x => x.id === 'fx1'); f.from = '2030-07-22'; })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[vacMin('2030-07-16', 0), vacMin('2030-07-23', 0)]") == [4, 2], "Ferientermine geändert: Besetzung folgt")
        # Vorrang: Ferien vor Zeitraum (Herbstferien im Zeitraum)
        await chef.evaluate("vacMut(v => { v.minSp.push({ id: 'nh', kind: 'ferien', name: 'Herbst ruhig', fer: 'Herbstferien', m: { 0: [1, 1] } }); v.minSp.push({ id: 'nr', kind: 'range', name: 'Oktober', from: '10-01', to: '10-31', m: { 0: [6, 6] } }); })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[vacMin('2030-10-14', 0), vacMinInfo('2030-10-14', 0).src, vacMin('2030-10-07', 0)]") == [1, 'Herbst ruhig', 6], "Vorrang: Ferien vor eigenem Zeitraum")
        # zwei Zeiträume überschneiden sich: der obere gilt; mit ▲ umsortieren
        await chef.evaluate("vacMut(v => { v.minSp.push({ id: 'nr2', kind: 'range', name: 'Oktober-Mitte', from: '10-05', to: '10-10', m: { 0: [3, 3] } }); })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("vacMin('2030-10-07', 0)") == 6, "Überschneidung: der obere gilt")
        await chef.evaluate("openSettings('min')"); await chef.wait_for_timeout(300)
        await chef.locator('.vsp[data-id="nr2"] button[title^="Nach oben"]').click(); await chef.wait_for_timeout(400)
        check(await chef.evaluate("vacMin('2030-10-07', 0)") == 3, "Nach ▲: der jetzt obere gilt")
        # Ausschalten
        await chef.locator('.vsp[data-id="nr2"] .vspoff input').uncheck(); await chef.wait_for_timeout(400)
        check(await chef.evaluate("vacMin('2030-10-07', 0)") == 6 and await chef.locator('.vsp[data-id="nr2"].dim').count() == 1, "„aktiv“ aus: gilt nicht mehr, bleibt aber stehen")
        # Entfernen mit Rückfrage
        await chef.locator('.vsp[data-id="nr2"] button:has-text("Entfernen")').click(); await chef.wait_for_timeout(200)
        await chef.click("#dlgF >> button:has-text('Entfernen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("VC().minSp.some(x => x.id === 'nr2')") is False, "Entfernen mit Rückfrage")
        # Ferien, die nicht mehr eingetragen sind → Warnung
        await chef.evaluate("vacMut(v => { v.minSp.push({ id: 'nw', kind: 'ferien', name: '', fer: 'Pfingstferien', m: {} }); })"); await chef.wait_for_timeout(400)
        check('keine kommenden' in await chef.locator('.vsp[data-id="nw"]').inner_text(), "Warnung, wenn solche Ferien nicht eingetragen sind")
        await chef.screenshot(path='screenshot_v733_mindestbesetzung.png', full_page=True)
        # Urlaubskalender (anderer PC): Tag rot nach der besonderen Besetzung, Tagesansicht nennt die Regel
        await sync(wawi)
        st = await wawi.evaluate("vacStaff('2031-07-08')")
        check(st['min'] == [2, 2] and st['minSrc'] == ['Sommerferien', 'Sommerferien'], f"Besetzung nutzt die besondere Mindestbesetzung {st['min']} {st['minSrc']}")
        await chef.evaluate("setView('vac'); vacMonth = new Date(2031, 6, 1); vacSel = '2031-07-08'; render()"); await chef.wait_for_timeout(400)
        check('Mindestbesetzung 2 – Sommerferien' in await chef.inner_text('#app'), "Tagesansicht: „Mindestbesetzung 2 – Sommerferien“")
        # Kaputte Daten werden ignoriert, ältere Felder bleiben
        await chef.evaluate("vacMut(v => { v.minSp.push(null, { id: 'bad', kind: 'range', from: '13-40', to: 'x' }, { id: 'bad2', kind: 'ferien', fer: '' }); })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("VC().minSp.every(x => x.id !== 'bad' && x.id !== 'bad2') && vacMin('2030-07-23', 0) === 2"), "Kaputte Einträge werden übergangen")
        # HTML-Schutz
        await chef.evaluate("vacMut(v => { v.minSp.find(x => x.id === 'nh').name = '<img src=x onerror=window.__x=1>'; })"); await chef.wait_for_timeout(300)
        await chef.evaluate("openSettings('min')"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("window.__x"), "HTML-Schutz im Namen")
        # Mitarbeiter-PC sieht die Einstellungen nicht
        await wawi.evaluate("openSettings('min')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#vspAddR').count() == 0, "Mitarbeiter-PC: keine Einstellungen")
        # Anleitung
        await chef.evaluate("openGuide('vac')"); await chef.wait_for_timeout(300)
        check('Besondere Mindestbesetzung' in await chef.inner_text('#gBody'), "Anleitung: neuer Abschnitt")
        await chef.fill('#guideQ', 'sommerferien mindestbesetzung'); await chef.wait_for_timeout(400)
        check('Besondere Mindestbesetzung' in await chef.inner_text('#gBody'), "Anleitung: Suche findet ihn")
        check(await chef.evaluate("GUIDE().find(t => t.k === 'vac').s[1][0]") == 'Urlaub oder Fortbildung beantragen', "Anleitung: Abschnitt 1 unverändert")
        check(not errs, f"Keine JS-Fehler {errs}")
        print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')
        await b.close()

asyncio.run(main())
