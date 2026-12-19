"""Test Version 7.15: Arbeitsplatz bleibt nach Neustart erhalten, Kalender/Feiertage bis 2100, neue Symbolleiste (Symbole, Hilfe, Stumm-Anzeige).
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, datetime
from playwright.async_api import async_playwright
from dateutil.easter import easter
from test_version74 import open_pc, check, CHROME, FAKE

async def reopen(pg):
    """Wie ein Neustart des PCs: neue Seite im selben Browser-Profil (gleicher localStorage), Programm startet von selbst."""
    p2 = await pg.context.new_page(); p2.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    await p2.goto(pg.url.split('/index.html')[0] + '/index.html'); await p2.wait_for_timeout(300)
    await p2.evaluate(FAKE)
    await p2.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await p2.wait_for_timeout(700)
    return p2

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        w2 = await reopen(wawi)
        check(await w2.locator('.choice').count() == 0 and await w2.inner_text('#roleLbl') == 'Warenwirtschaft', "Neustart: meldet sich automatisch wieder als Warenwirtschaft an (keine Auswahl)")
        check(await w2.evaluate("role") == 'wawi' and await w2.evaluate("pref('startView')") == 'cal', "Arbeitsplatz-Kennung bleibt gespeichert")
        hv = await open_pc(b, 'http://localhost:8765', 'HV', errs); h2 = await reopen(hv)
        check(await h2.inner_text('#roleLbl') == 'HV' and await h2.locator('.choice').count() == 0, "Neustart: HV bleibt HV")
        # Wechsel wird ebenfalls gemerkt
        await h2.evaluate("switchRole('backoffice')"); await h2.wait_for_timeout(500)
        h3 = await reopen(h2)
        check(await h3.inner_text('#roleLbl') == 'Backoffice', "Nach Wechsel des Arbeitsplatzes: Neustart bleibt beim neuen Arbeitsplatz")

        # --- Feiertage/Kalender bis 2100 ---
        bad = []
        for y in range(2024, 2101):
            r = await w2.evaluate(f"(()=>{{const h=holidaysOf({y});const o={{}};Object.entries(h).forEach(([k,v])=>o[v.n]=k);return o}})()")
            e = easter(y)
            exp = {'Ostersonntag': e, 'Karfreitag': e - datetime.timedelta(2), 'Ostermontag': e + datetime.timedelta(1), 'Christi Himmelfahrt': e + datetime.timedelta(39),
                   'Pfingstmontag': e + datetime.timedelta(50), 'Fronleichnam': e + datetime.timedelta(60), 'Rosenmontag': e - datetime.timedelta(48),
                   'Neujahr': datetime.date(y, 1, 1), 'Tag der Arbeit': datetime.date(y, 5, 1), 'Tag der Deutschen Einheit': datetime.date(y, 10, 3),
                   'Allerheiligen': datetime.date(y, 11, 1), '1. Weihnachtstag': datetime.date(y, 12, 25), '2. Weihnachtstag': datetime.date(y, 12, 26)}
            for n, d in exp.items():
                if r.get(n) != str(d): bad.append((y, n, r.get(n), str(d)))
        check(not bad, f"Feiertage NRW stimmen für alle Jahre 2024–2100 {bad[:3]}")
        await w2.evaluate("calMonth=new Date(2070,2,1); selDay='2070-03-15'; render()"); await w2.wait_for_timeout(250)
        check('März 2070' in await w2.inner_text('.cal-head h2'), "Kalender zeigt März 2070")
        await w2.click(".navpair button >> nth=1"); await w2.wait_for_timeout(150)
        check('April 2070' in await w2.inner_text('.cal-head h2'), "Pfeil weiter funktioniert 2070")
        await w2.evaluate("calMonth=new Date(2080,3,1); render()"); await w2.wait_for_timeout(250)
        check(await w2.locator('.hol').count() >= 2, "2080: Feiertage werden angezeigt (Ostern)")

        # --- Symbolleiste ---
        await w2.evaluate("setView('cal')"); await w2.wait_for_timeout(200)
        ids = ['chatBtn', 'bellBtn', 'muteBtn', 'saveBtn', 'syncBtn', 'gearBtn', 'helpBtn']
        check(all([await w2.locator(f'#{i} svg.ic path, #{i} svg.ic circle, #{i} svg.ic polyline, #{i} svg.ic rect').count() >= 1 for i in ids]), "Alle Knöpfe haben ein Linien-Symbol")
        check(all([len(await w2.get_attribute(f'#{i}', 'title') or '') > 15 for i in ids]), "Alle Knöpfe haben einen erklärenden Hinweistext")
        check(await w2.locator('#hdr .hl').count() >= 6, "Beschriftung unter den Symbolen")
        await w2.click('#helpBtn'); await w2.wait_for_timeout(250)
        t = await w2.inner_text('#dlg')
        check('Was bedeuten die Symbole' in t and all(x in t for x in ['Chat', 'Meldungen', 'Stummschalten', 'Speichern', 'Aktualisieren', 'Einstellungen', 'Arbeitsplatz']), "Hilfe-Fenster erklärt alle Symbole")
        await w2.evaluate("closeDlg()")
        # Stumm-Anzeige
        await w2.evaluate("setPause(Date.now()+3600000)"); await w2.wait_for_timeout(250)
        mt = await w2.inner_text('#muteBtn'); check(mt.startswith('Stumm bis') and 'mute-on' in await w2.get_attribute('#muteBtn', 'class') and await w2.locator('#muteBtn svg').count() == 1, f"Stumm: roter Knopf mit Symbol '{mt}'")
        await w2.click('#muteBtn'); await w2.wait_for_timeout(250)
        check('Stummschalten' in await w2.inner_text('#muteBtn') and not await w2.evaluate("paused()"), "Klick schaltet wieder ein, Symbol bleibt")
        # Chat/Meldungen-Zahlen
        await w2.evaluate("document.getElementById('bellN').textContent=7;document.getElementById('bellN').style.display=''")
        bx = await w2.evaluate("(()=>{const n=document.getElementById('bellN').getBoundingClientRect(),b=document.getElementById('bellBtn').getBoundingClientRect();return n.right<=b.right+2&&n.left>=b.left})()")
        check(bx, "Rote Zahl liegt innerhalb des Knopfes")
        await w2.click('#syncBtn'); await w2.wait_for_timeout(300)
        check(await w2.locator('#hdr').is_visible(), "Aktualisieren-Knopf geht ohne Fehler")
        await w2.screenshot(path='screenshot_v715_leiste.png', clip={'x': 0, 'y': 0, 'width': 1400, 'height': 140})
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
