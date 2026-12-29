"""Test Version 7.23: Einstellungs-Liste links scrollt auch bei größerer Schrift bis ganz unten; Arbeits-Rhythmus je Wochentag
(z. B. samstags nur jede 2. Woche, Mo–Fr jede Woche). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync
from test_version711 import PEOPLE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=700)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.61', "Version 7.30")
        # ================= 1. Einstellungs-Liste =================
        await chef.set_viewport_size({'width': 1418, 'height': 700})
        NAV = "(() => { const n = document.querySelector('.set-nav'), bs = [...n.querySelectorAll('button[data-sec], button[data-th]')], l = bs[bs.length - 1]; return [Math.round(n.getBoundingClientRect().bottom), Math.round(l.getBoundingClientRect().bottom), innerHeight, l.dataset.sec || l.dataset.th, scrollY]; })()"
        for z in ('100', '110', '125', '150'):
            # wie beim Nutzer: Seite ganz oben, Maus über der Liste links, Mausrad nach unten (ab 7.24; 7.23 prüfte erst nach Herunterrücken der Seite)
            await chef.evaluate(f"lsSet('zoom', '{z}'); applyZoom(); openSettings('notif'); scrollTo(0, 0)"); await chef.wait_for_timeout(250)
            r = await chef.evaluate(NAV)
            check(r[0] <= r[2], f"Schrift {z} %: Liste links endet schon bei ganz oben stehender Seite im Fenster {r}")
            box = await chef.locator('.set-nav').bounding_box()
            await chef.mouse.move(box['x'] + 100, 300)
            for i in range(40):
                await chef.mouse.wheel(0, 120); await chef.wait_for_timeout(30)
            await chef.wait_for_timeout(300)
            r = await chef.evaluate(NAV)
            check(r[0] <= r[2] and r[1] <= r[2] and r[3] == 'help', f"Schrift {z} %: nur mit dem Mausrad über der Liste bis zum letzten Punkt sichtbar {r}")
            # Seite rechts herunterscrollen: Liste bleibt stehen, wird höher und passt weiter
            await chef.evaluate("scrollTo(0, 600)"); await chef.wait_for_timeout(250)
            r = await chef.evaluate(NAV)
            check(r[0] <= r[2] and r[1] <= r[2], f"Schrift {z} %: auch nach Scrollen der rechten Seite passt die Liste {r}")
        # kleineres Fenster (Größe ändern)
        await chef.evaluate("lsSet('zoom', '125'); applyZoom(); scrollTo(0, 0)"); await chef.set_viewport_size({'width': 1418, 'height': 560}); await chef.wait_for_timeout(300)
        r = await chef.evaluate(NAV)
        check(r[0] <= r[2], f"Fenster verkleinert: Liste passt sich an {r}")
        await chef.set_viewport_size({'width': 1418, 'height': 700}); await chef.wait_for_timeout(200)
        await chef.evaluate("goSec('info')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'info', "Letzter Punkt ist anklickbar")
        await chef.evaluate("lsSet('zoom', null); applyZoom()")
        # ================= 2. Rhythmus je Wochentag =================
        await chef.set_viewport_size({'width': 1400, 'height': 900})
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; }})"); await chef.wait_for_timeout(400)
        await chef.evaluate("openSettings('work')"); await chef.wait_for_timeout(200)
        row = lambda: chef.locator(".vperson:has-text('Dora Test')")
        check(await row().locator(".vsd[data-wd='5'] select.vrhyd").count() == 0 and await row().locator("select.vrhyd").count() == 5, "Auswahl „jede … Woche“ an jedem Arbeitstag (Samstag ohne Arbeit: keine)")
        await row().locator(".vsd[data-wd='5'] input").nth(0).check(); await chef.wait_for_timeout(400)
        await row().locator(".vsd[data-wd='5'] select.vrhyd").select_option('2'); await chef.wait_for_timeout(400)
        sat0 = datetime.date.today() + datetime.timedelta(days=(5 - datetime.date.today().weekday()) % 7 or 7)   # nächster Samstag …
        while await chef.evaluate(f"vacLegalHol('{sat0.isoformat()}') || vacLegalHol('{(sat0 + datetime.timedelta(days=14)).isoformat()}') || [...Array(14).keys()].some(i => vacLegalHol(isoFromDnum(dnum('{sat0.isoformat()}') + i)))"):
            sat0 += datetime.timedelta(days=7)   # … ohne Feiertage in den nächsten zwei Wochen
        await row().locator(".vsd[data-wd='5'] input.vrhyfrom").fill(sat0.isoformat()); await row().locator(".vsd[data-wd='5'] input.vrhyfrom").dispatch_event('change'); await chef.wait_for_timeout(400)
        sats = [(sat0 + datetime.timedelta(days=7 * k)).isoformat() for k in range(4)]
        tues = [(sat0 + datetime.timedelta(days=7 * k + 3)).isoformat() for k in range(4)]
        r = await chef.evaluate(f"[{sats}.map(d => vacWorks('Dora Test', d)), {tues}.map(d => vacWorks('Dora Test', d))]")
        check(r == [[True, False, True, False], [True] * 4], f"Samstags nur jede 2. Woche, dienstags weiter jede Woche {r}")
        r = await chef.evaluate(f"[vacStaff('{sats[0]}').names[0].includes('Dora Test'), vacStaff('{sats[1]}').names[0].includes('Dora Test'), vacWorkDays('Dora Test', '{sats[0]}', '{(sat0 + datetime.timedelta(days=13)).isoformat()}').length]")
        check(r == [True, False, 11], f"Besetzung und Urlaubstage rechnen damit (2 Wochen = 10 Werktage + 1 Samstag) {r}")
        info = await row().locator(".vsd[data-wd='5'] .vrhyinfo").inner_text()
        check(sat0.strftime('%d.%m.') in info and (sat0 + datetime.timedelta(days=14)).strftime('%d.%m.') in info and (sat0 + datetime.timedelta(days=7)).strftime('%d.%m.') not in info, f"Anzeige der nächsten Arbeits-Samstage ({info})")
        check(await row().locator(".vsd[data-wd='5'].rhy").count() == 1 and await row().locator(".vsd.rhy").count() == 1, "Tag mit Rhythmus ist hervorgehoben")
        # zweiter Tag mit anderem Rhythmus
        await row().locator(".vsd[data-wd='0'] select.vrhyd").select_option('3'); await chef.wait_for_timeout(400)
        mons = await chef.evaluate("(() => { const m = vacMonday(today()); return [0, 1, 2, 3].map(k => isoFromDnum(dnum(m) + 7 * k)); })()")
        r = await chef.evaluate(f"{mons}.map(d => vacWorks('Dora Test', d))")
        check(r == [True, False, False, True] and await chef.evaluate(f"{sats}.map(d => vacWorks('Dora Test', d))") == [True, False, True, False], f"Montags jede 3. Woche, samstags bleibt jede 2. {r}")
        raw = await chef.evaluate("VC().people['Dora Test'].rhyD")
        check(set(raw.keys()) == {'0', '5'} and raw['5']['n'] == 2 and raw['0']['n'] == 3, f"Gespeichert je Wochentag {raw}")
        await row().locator(".vsd[data-wd='0'] select.vrhyd").select_option('1'); await chef.wait_for_timeout(400)
        check(await chef.evaluate(f"{mons}.every(d => vacWorks('Dora Test', d))") and list((await chef.evaluate("VC().people['Dora Test'].rhyD")).keys()) == ['5'], "Zurück auf „jede Woche“ entfernt die Regel")
        # alte Regel aus 7.22 (ganze Woche) gilt weiter und wird beim Ändern übernommen
        mo = mons[0]
        await chef.evaluate(f"mutate(d => {{ d.vac.people['Cleo Probe'] = {{ rhy: 2, rhyFrom: '{mo}' }}; }})"); await chef.wait_for_timeout(400)
        wk = [(datetime.date.fromisoformat(mo) + datetime.timedelta(days=7 * k + 2)).isoformat() for k in range(2)]
        check(await chef.evaluate(f"{wk}.map(d => vacWorks('Cleo Probe', d))") == [True, False], "Alte Regel (7.22, ganze Woche jede 2.) gilt weiter")
        await chef.locator(".vperson:has-text('Cleo Probe') .vsd[data-wd='4'] select.vrhyd").select_option('1'); await chef.wait_for_timeout(400)
        cp = await chef.evaluate("VC().people['Cleo Probe']")
        fr = [(datetime.date.fromisoformat(mo) + datetime.timedelta(days=7 * k + 4)).isoformat() for k in (3, 4)]   # Freitage ohne Feiertag
        check('rhy' not in cp and '4' not in cp['rhyD'] and {'0', '1', '2', '3'} <= set(cp['rhyD'].keys()) and await chef.evaluate(f"{wk}.map(d => vacWorks('Cleo Probe', d))") == [True, False] and await chef.evaluate(f"{fr}.map(d => vacWorks('Cleo Probe', d))") == [True, True], f"Beim Ändern in Tagesregeln übernommen, nur Freitag jetzt jede Woche {cp}")
        await chef.evaluate("document.querySelector(\".vperson:has(.rhy)\").scrollIntoView({block: 'center'})"); await chef.screenshot(path='screenshot_v723_rhythmus.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
