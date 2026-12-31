"""Test Version 7.69: Arbeitsbereiche – neuer Reiter „🗓️ Einteilung Arbeitsbereiche“: eine Karte je Person (12 Monate ab jetzt, Farbe je Gruppe),
Klick auf eine Gruppe zeigt alle Bereiche der Gruppe, Mitarbeiter-PCs sehen es auch, nur Ansicht. Erst tests/testserver.py starten (frisch). Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, CHROME, HERE

PPL = ['Anna Beispiel', 'Bert Muster', 'Cleo Probe', 'Dora Test']

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.73', "Version 7.69 in index.html und version.json")
        # Monats-Zuteilung im Rhythmus „alle 4 Monate“: A: Anna, Dora, Cleo, Bert … (je Monat verschoben), Emil hat nichts
        await chef.evaluate("""arMut(a => {
          const P = ['Anna Beispiel', 'Bert Muster', 'Cleo Probe', 'Dora Test'];
          a.people = P.map((n, i) => ({ name: n, short: n.split(' ').map(w => w[0]).join(''), grp: 'pta' })).concat([{ name: 'Emil Ohne', short: 'EO' }]);
          a.groups = ['A', 'B', 'C', 'D']; a.rotCycle = 4; a.rot = {};
          a.groups.forEach((g, gi) => { a.rot[g] = Array.from({ length: 12 }, (_, m) => P[(gi + m) % 4]); });
          const mk = (id, title, group, gpos, extra) => ({ id, title, short: title, freq: 'monthly', win: 'w1', assign: 'group', group, gpos, createdAt: 1, ...extra });
          a.items = [mk('i1', 'Fertigarzneimittel prüfen', 'A', 0, { no: '12', mins: 30 }), mk('i2', 'Rechnungen ablegen', 'A', 1), mk('i3', 'Abholer löschen', 'A', 2), mk('i4', 'Kundenkartei', 'A', 3), mk('i5', 'Ordner sortieren', 'A', 4),
            mk('i6', 'Beratungsraum aufräumen', 'B', 0), mk('i7', 'Rote Tonne prüfen', 'C', 0), mk('i8', 'Kühlschrank-Doku', 'D', 0, { col: 'blau' }),
            mk('i9', 'Pausierter Bereich', 'A', 9, { off: true }),
            { id: 'i10', title: 'Botendienst-Liste', short: 'Botendienst', freq: 'weekly', assign: 'person', person: 'Bert Muster', createdAt: 1 }];
        })"""); await chef.wait_for_timeout(300)
        await sync(wawi)
        mi = await chef.evaluate("new Date().getMonth()")
        want_now = {n: 'ABCD'[(PPL.index(n) - mi) % 4] for n in PPL}   # Gruppe gi hat Person (gi + mi) % 4

        # ================= 1. Reiter und Karten =================
        for pg, nm in ((chef, 'Chef-Büro'), (wawi, 'Warenwirtschaft')):
            await pg.evaluate("setView('areas')"); await pg.wait_for_timeout(250)
            btn = pg.locator("#arModes button[data-m=plan]")
            check(await btn.count() == 1 and 'Einteilung Arbeitsbereiche' in await btn.inner_text(), f"{nm}: Reiter „🗓️ Einteilung Arbeitsbereiche“ neben „Aufgaben abhaken“")
            await btn.click(); await pg.wait_for_timeout(250)
            check(await pg.locator("#arPlan").count() == 1 and await pg.locator(".ar-sec").count() == 0, f"{nm}: Übersicht statt Abhak-Liste")
        cards = await wawi.evaluate("[...document.querySelectorAll('.apg-card')].map(c => c.dataset.n)")
        check(cards == PPL, f"Eine Karte je eingeteilter Person {cards}")
        check('Emil Ohne' in await wawi.inner_text(".apg-none"), "Wer nichts hat, steht unten „Ohne Einteilung“")
        for n in PPL:
            g = await wawi.evaluate(f"document.querySelector('.apg-card[data-n=\"{n}\"] .apg-now').dataset.g")
            check(g == want_now[n], f"{n}: diesen Monat Gruppe {g} (erwartet {want_now[n]})")
        strip = await wawi.evaluate("[...document.querySelectorAll('.apg-card[data-n=\"Anna Beispiel\"] .apg-strip .apg-s')].map(s => s.textContent)")
        exp = ['ABCD'[(0 - (mi + k)) % 4] for k in range(12)]
        check(strip == exp, f"Farbstreifen über 12 Monate ab jetzt {strip}")
        check(await wawi.locator(".apg-card[data-n='Anna Beispiel'] .apg-strip .apg-s.cur").count() == 1 and await wawi.evaluate("document.querySelector('.apg-card .apg-strip > *').classList.contains('cur')"), "Aktueller Monat gold umrandet, steht vorn")
        cols = await wawi.evaluate("[...new Set([...document.querySelectorAll('.apg-lg:not(.apg-lg0)')].map(b => getComputedStyle(b).backgroundColor))].length")
        check(cols == 4, f"Jede Gruppe hat ihre eigene Farbe ({cols})")
        a_now = [n for n in PPL if want_now[n] == 'A'][0]
        t = await wawi.inner_text(f".apg-card[data-n='{a_now}'] .apg-now")
        check('Fertigarzneimittel prüfen' in t and '+ 1 weitere' in t and 'Pausierter' not in t and '5 Bereiche' in t, f"Diesen Monat: erste Bereiche, „+ 1 weitere“, Pausiertes fehlt ({t!r})")
        check('Botendienst-Liste' in await wawi.inner_text(".apg-card[data-n='Bert Muster']"), "Feste Bereiche einer Person stehen in ihrer Karte")
        await wawi.screenshot(path='screenshot_v769_1_karten.png', full_page=True)

        # ================= 2. Klick auf eine Gruppe → Fenster mit allen Bereichen =================
        await wawi.click(f".apg-card[data-n='{a_now}'] .apg-now"); await wawi.wait_for_timeout(300)
        rows = await wawi.evaluate("[...document.querySelectorAll('#dlg .apg-row')].map(r => r.dataset.id)")
        check(rows == ['i1', 'i2', 'i3', 'i4', 'i5'], f"Fenster zeigt alle Bereiche der Gruppe A in der Reihenfolge der Gruppe {rows}")
        dt = await wawi.inner_text("#dlg")
        check('Gruppe A' in dt and a_now in dt and 'Anl. 12' in dt and 'ca. 30 Min.' in dt, "… mit Zuständigem, Anleitungs-Nr. und Zeitaufwand")
        check(await wawi.locator("#dlg .apg-w").count() == 12 and await wawi.locator("#dlg .apg-w.sel").count() == 1, "… und wer die Gruppe in den 12 Monaten hat")
        await wawi.screenshot(path='screenshot_v769_2_gruppe.png')
        await wawi.click("#dlg .apg-row[data-id=i1]"); await wawi.wait_for_timeout(300)
        check('Fertigarzneimittel prüfen' in await wawi.inner_text("#dlg") and await wawi.locator("#dlg .arshow-t").count() == 1, "Klick auf einen Bereich: genaue Ansicht")
        await wawi.evaluate("closeDlg()")
        # Monat im Streifen anklicken → Fenster für diesen Monat
        await wawi.click(".apg-card[data-n='Anna Beispiel'] .apg-strip .apg-s >> nth=2"); await wawi.wait_for_timeout(250)
        m2 = await wawi.evaluate("MONTHS[(new Date().getMonth() + 2) % 12]")
        check(m2 in await wawi.inner_text("#dlgH") and 'Anna Beispiel' in await wawi.inner_text("#dlg .apg-dh"), f"Klick auf einen Monat im Streifen: Gruppe in diesem Monat ({m2})")
        await wawi.evaluate("closeDlg()")
        await wawi.click(".apg-lg[data-g=D]"); await wawi.wait_for_timeout(250)
        check(await wawi.evaluate("[...document.querySelectorAll('#dlg .apg-row')].map(r => r.dataset.id)") == ['i8'], "Klick auf die Gruppe oben in der Legende")
        await wawi.evaluate("closeDlg()")

        # ================= 3. Blättern, eigene Karte vorn, nur Ansicht =================
        await wawi.click("#apgNext"); await wawi.wait_for_timeout(200)
        strip = await wawi.evaluate("[...document.querySelectorAll('.apg-card[data-n=\"Anna Beispiel\"] .apg-strip .apg-s')].map(s => s.textContent)")
        check(strip == exp[1:] + ['ABCD'[(0 - (mi + 12)) % 4]] and await wawi.locator("#apgNow").count() == 1, "› blättert einen Monat weiter, „Ab diesem Monat“ erscheint")
        await wawi.click("#apgNow"); await wawi.wait_for_timeout(200)
        await wawi.select_option("#arWhoSel", 'Cleo Probe'); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("[...document.querySelectorAll('.apg-card')][0].dataset.n") == 'Cleo Probe' and await wawi.locator(".apg-card.me").count() == 1, "„👤 Nur Cleo“: Cleos Karte steht vorn, gold umrandet")
        check(await wawi.locator("#arPlan select, #arPlan input").count() == 0, "Nur Ansicht – nichts zum Ändern am Mitarbeiter-PC")
        await wawi.select_option("#arWhoSel", ''); await wawi.wait_for_timeout(200)
        # Änderung im Chef-Büro kommt an
        await chef.evaluate("arMut(a => { a.rot.A[new Date().getMonth()] = 'Dora Test'; })"); await chef.wait_for_timeout(300)
        await sync(wawi); await wawi.wait_for_timeout(200)
        check('A' in await wawi.evaluate("document.querySelector('.apg-card[data-n=\"Dora Test\"] .apg-strip .apg-s').textContent"), "Änderung der Monats-Zuteilung erscheint sofort")
        await wawi.evaluate("setView('cal')"); await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#arPlan").count() == 0, "Nach dem Verlassen des Reiters wieder „Aufgaben abhaken“")
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Einteilung' in g and 'Klick auf eine Gruppe' in g, "Anleitung erklärt die Einteilung")
        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
