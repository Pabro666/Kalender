"""Version 7.43 – Ferien: vollständige Ferienordnung NRW eingebaut (bis 2029/30, wie im Chefkalender), keine falsche Warnung „Ferien fehlen“,
selbst eingetragene Ferien gehen vor (nichts doppelt). Nur erfundene Namen."""
import asyncio, os, json, re
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.43")

        # 1. eingebaute Liste = Liste im Chefkalender (amtliche Ferienordnung)
        src = open(os.path.join(HERE, '..', 'chef', 'js', 'views', 'events.js'), encoding='utf-8').read()
        chefl = [list(x) for x in re.findall(r"\{ name: '([^']+)', start: '([\d-]+)', end: '([\d-]+)' \}", src)]
        main = await chef.evaluate("VAC_FERIEN.map(f => [f.name, f.from, f.to])")
        check(len(chefl) == 27 and main == chefl, f"Eingebaute Ferien = Ferienordnung im Chefkalender ({len(main)} Einträge)")
        check(await chef.evaluate("new Set(VAC_FERIEN.map(f => f.id)).size === VAC_FERIEN.length"), "Eindeutige Kennungen")
        r = await chef.evaluate("[vacFerien('2026-12-28'), vacFerien('2027-03-25'), vacFerien('2027-10-30'), vacFerien('2027-05-18'), vacFerien('2027-09-15')]")
        check(r == [['Weihnachtsferien'], ['Osterferien'], ['Herbstferien'], ['Pfingstferien'], []], f"Weihnachten 26/27, Ostern 27, Herbst 27 bekannt {r}")

        # 2. keine falsche Warnung (Fall des Nutzers)
        check(await chef.evaluate("vacFerienMissing()") == [], "Keine Warnung „Ferien fehlen“, obwohl alles eingetragen ist")
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(400)
        check(await chef.locator('.vferwarn').count() == 0, "Urlaubsplanung: kein gelber Hinweis")
        await chef.evaluate("openSettings('ferien')"); await chef.wait_for_timeout(400)
        t = await chef.inner_text('#setBody')
        check('Ferien fehlen' not in t, "⚙️ → 🏖️: kein gelber Hinweis")
        check('Osterferien\n22.03.' in t.replace(' ', '\n') or '22.03.–03.04.2027' in t, "Liste zeigt Osterferien 2027")
        check('2025' not in re.sub(r'\d{2}\.\d{2}\.2025', '', t) or '14.04.–26.04.2025' not in t, "Vergangene eingebaute Ferien (2025) stehen nicht mehr in der Liste")
        check('14.04.–26.04.2025' not in t and '17.10.–31.10.2026' not in t, "Vergangene eingebaute Ferien ausgeblendet")
        check('bis 2029/30' in t and 'dieselbe Liste wie im Chefkalender' in t, "Erklärtext angepasst")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v743_ferien.png'))

        # 3. selbst eingetragen geht vor – nichts doppelt
        await chef.evaluate("vacSetRaw(v => { v.ferien = [{ id: 'own1', name: 'Herbstferien 2027', from: '2027-10-25', to: '2027-11-05' }, { id: 'own2', name: 'Brückentag Schule', from: '2027-05-07', to: '2027-05-07' }]; })"); await chef.wait_for_timeout(500)
        r = await chef.evaluate("[vacFerien('2027-10-23'), vacFerien('2027-10-30'), vacFerien('2027-05-07'), vacFerienAll().filter(f => /herbst/i.test(f.name) && f.from.startsWith('2027')).length]")
        check(r == [[], ['Herbstferien 2027'], ['Brückentag Schule'], 1], f"Eigene Herbstferien ersetzen die eingebauten (kein Doppel), eigene Zusatztage zählen {r}")
        await chef.evaluate("openSettings('ferien')"); await chef.wait_for_timeout(300)
        t = await chef.inner_text('#setBody')
        check(t.count('Herbstferien') >= 1 and '23.10.–06.11.2027' not in t and '25.10.–05.11.2027' in t, "Liste: nur die eigenen Herbstferien 2027")
        check(await chef.evaluate("vacMinInfo('2027-10-30', 0) && true"), "Mindestbesetzung rechnet weiter")

        # 4. eingebaute ausgeschaltet → Warnung kommt (für dieses/nächstes Jahr)
        await chef.evaluate("vacSetRaw(v => { v.ferienOff = true; v.ferien = []; })"); await chef.wait_for_timeout(500)
        m = await chef.evaluate("vacFerienMissing()")
        check(len(m) >= 3 and any('Osterferien 2027' == x for x in m), f"Eingebaute ausgeschaltet → Warnung zeigt fehlende {m}")
        await chef.evaluate("vacSetRaw(v => { v.ferienOff = false; })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("vacFerienMissing()") == [], "Wieder eingeschaltet → keine Warnung")

        # 5. Anleitung
        g = await chef.evaluate("GUIDE().find(t => t.k === 'vac').s.find(s => /Ferien fehlen/.test(s[0]))[1]")
        check('bis zu den Sommerferien 2030' in g and 'nicht doppelt' in g, "Anleitung erklärt eingebaute Ferienordnung und Vorrang")
        check(not errs, f"Keine Fehler {errs}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
