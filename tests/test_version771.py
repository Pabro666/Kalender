"""Test Version 7.71: Einteilung Arbeitsbereiche – unten „📋 Alle Aufgaben in der Apotheke“ (Hinweise, Häufigkeit, Filter, Suche);
feste Aufgaben einer Person (feste Person + Tagesplan) und „Ohne Gruppe“ vollständig im Fenster. Erst tests/testserver.py starten (frisch). Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.75', "Version 7.71 in index.html und version.json")
        await chef.evaluate("""arMut(a => {
          const P = ['Anna Beispiel', 'Bert Muster', 'Cleo Probe'];
          a.people = P.map(n => ({ name: n, short: n.split(' ').map(w => w[0]).join('') })).concat([{ name: 'Pia Kasse', short: 'PK', grp: 'pka' }]);
          a.groups = ['A', 'B', 'C']; a.rotCycle = 3; a.rot = {}; a.notes = 'Bitte sauber arbeiten.';
          a.groups.forEach((g, gi) => { a.rot[g] = Array.from({ length: 12 }, (_, m) => P[(gi + m) % 3]); });
          const mk = (id, title, freq, extra) => ({ id, title, short: title, freq, days: [0,1,2,3,4,5], win: 'w1', createdAt: 1, ...extra });
          const plan = { odd: Array.from({ length: 5 }, () => ['Pia Kasse', '']), even: Array.from({ length: 5 }, () => ['', 'Pia Kasse']) };
          a.items = [mk('i1', 'Kasse zählen', 'daily', { assign: 'group', group: 'A', desc: 'Zuerst Münzen,\\ndann Scheine.', no: '3', mins: 10 }),
            mk('i2', 'Lager prüfen', 'weekly', { assign: 'group', group: 'B', desc: 'Verfall beachten.' }),
            mk('i3', 'Ware einbuchen', 'daily', { assign: 'person', person: 'Pia Kasse', desc: 'Lieferschein abgleichen.' }),
            mk('i4', 'Retouren', 'weekly', { assign: 'person', person: 'Pia Kasse' }),
            mk('i5', 'Botengang', 'daily', { assign: 'plan', plan }),
            mk('i6', 'Fenster putzen', 'monthly', { assign: 'none', desc: 'Nur innen.' }),
            mk('i7', 'Alter Bereich', 'weekly', { assign: 'person', person: 'Pia Kasse', off: true })];
        })"""); await chef.wait_for_timeout(300)
        await sync(wawi)
        await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(250)
        await wawi.click("#arModes button[data-m=plan]"); await wawi.wait_for_timeout(300)

        # ===== feste Aufgaben (PKA) =====
        check(await wawi.locator(".apg-card[data-n='Pia Kasse']").count() == 1 and await wawi.locator(".apg-card[data-n='Pia Kasse'] .apg-strip").count() == 0 and await wawi.locator(".apg-card[data-n='Pia Kasse'] .apg-nog").count() == 1, "PKA mit festen Aufgaben hat eine Karte (ohne Gruppe: kein leerer Monatsstreifen)")
        t = await wawi.inner_text(".apg-card[data-n='Pia Kasse'] .apg-fix")
        check('3 Aufgaben' in t and 'Ware einbuchen' in t and 'Botengang' in t and 'Alter Bereich' not in t, f"Kasten „📌 Feste Aufgaben“: feste Person + Tagesplan, ohne Pausiertes ({t!r})")
        await wawi.click(".apg-card[data-n='Pia Kasse'] .apg-fix"); await wawi.wait_for_timeout(300)
        rows = await wawi.evaluate("[...document.querySelectorAll('#dlg .apg-row')].map(r => r.dataset.id)")
        check(sorted(rows) == ['i3', 'i4', 'i5'] and 'Pia Kasse' in await wawi.inner_text("#dlgH"), f"Fenster zeigt alle festen Aufgaben vollständig {rows}")
        dt = await wawi.inner_text("#dlg"); check("Nach Tagesplan" in dt, f"… mit „Nach Tagesplan“ {dt[-300:]!r}")
        await wawi.screenshot(path='screenshot_v771_1_fest.png')
        await wawi.click("#dlg .apg-row[data-id=i3]"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#dlg .arshow-t").count() == 1, "Klick → genaue Ansicht")
        await wawi.evaluate("closeDlg()")
        await wawi.click("#apgLoose"); await wawi.wait_for_timeout(300)
        rows = await wawi.evaluate("[...document.querySelectorAll('#dlg .apg-row')].map(r => r.dataset.id)")
        check(sorted(rows) == ['i3', 'i4', 'i5', 'i6'], f"„📌 Ohne Gruppe“ in der Legende: alle Aufgaben ohne Gruppe {rows}")
        await wawi.evaluate("closeDlg()")

        # ===== Alle Aufgaben =====
        check(await wawi.locator("#arAll").count() == 1 and await wawi.evaluate("document.querySelector('#arPlan').compareDocumentPosition(document.querySelector('#arAll')) & 4"), "Ganz unten: „📋 Alle Aufgaben in der Apotheke“")
        ids = await wawi.evaluate("[...document.querySelectorAll('#arAll .apa-row')].map(r => r.dataset.id)")
        check(sorted(ids) == ['i1', 'i2', 'i3', 'i4', 'i5', 'i6'], f"Alle aktiven Aufgaben, Pausiertes nicht {ids}")
        secs = await wawi.evaluate("[...document.querySelectorAll('#arAll .apa-sec')].map(s => s.dataset.sec)")
        check(secs == ['daily', 'weekly', 'monthly'], f"Nach Häufigkeit geordnet {secs}")
        r1 = await wawi.inner_text("#arAll .apa-row[data-id=i1]")
        check('Zuerst Münzen' in r1 and 'dann Scheine' in r1 and 'Täglich' in r1 and 'Gruppe A' in r1 and 'Anl. 3' in r1 and 'ca. 10 Min.' in r1, f"Zeile mit Hinweis, Häufigkeit, Gruppe, Anl.-Nr., Zeit ({r1!r})")
        r3 = await wawi.inner_text("#arAll .apa-row[data-id=i3]"); r4 = await wawi.inner_text("#arAll .apa-row[data-id=i4]"); check("Immer Pia Kasse" in r3 and "Kein Hinweis" in r4, f"Feste Person genannt, fehlender Hinweis vermerkt {r3!r} {r4!r}")
        check('Bitte sauber arbeiten.' in await wawi.evaluate("document.querySelector('#arAll .apa-notes').textContent"), "Allgemeine Hinweise stehen dabei (zugeklappt)")
        await wawi.screenshot(path='screenshot_v771_2_alle.png', full_page=True)
        await wawi.click("#apaF button[data-f=weekly]"); await wawi.wait_for_timeout(250)
        check(await wawi.evaluate("[...document.querySelectorAll('#arAll .apa-sec')].map(s => s.dataset.sec)") == ['weekly'], "Filter „Wöchentlich“")
        await wawi.click("#apaF button[data-f='']"); await wawi.wait_for_timeout(250)
        await wawi.fill("#apaQ", 'muenzen'); await wawi.wait_for_timeout(150)
        vis = await wawi.evaluate("[...document.querySelectorAll('#arAll .apa-row')].filter(r => r.offsetParent).map(r => r.dataset.id)")
        check(vis == ['i1'], f"Suche findet auch im Hinweis (ü = ue) {vis}")
        await sync(wawi); await wawi.evaluate("render()"); await wawi.wait_for_timeout(200)
        vis = await wawi.evaluate("[...document.querySelectorAll('#arAll .apa-row')].filter(r => r.offsetParent).map(r => r.dataset.id)")
        check(vis == ['i1'] and await wawi.input_value("#apaQ") == 'muenzen', "Suche bleibt beim Neuzeichnen")
        await wawi.fill("#apaQ", 'xyzxyz'); await wawi.wait_for_timeout(150)
        check(await wawi.locator("#apaNo").is_visible(), "„Keine Aufgabe gefunden“")
        await wawi.fill("#apaQ", ''); await wawi.wait_for_timeout(150)
        await wawi.click("#arAll .apa-row[data-id=i6]"); await wawi.wait_for_timeout(300)
        check('Fenster putzen' in await wawi.inner_text("#dlg") and await wawi.locator("#dlg .arshow-t").count() == 1, "Klick auf eine Aufgabe: genaue Ansicht")
        await wawi.evaluate("closeDlg()")
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Alle Aufgaben in der Apotheke' in g and 'Feste Aufgaben' in g, "Anleitung erklärt beides")
        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
