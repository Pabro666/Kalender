"""Version 7.49 – Einstellungen als Übersicht mit 8 Themen (Kacheln), Unterpunkte je Thema, Liste links zum Aufklappen,
Weg „Übersicht › Thema › Unterpunkt“, Suche auf der Übersicht, aufgeräumte Doppelungen (🛡️ Berechtigungen, Kalender-Ansicht unter 🖥️,
🔐 Passwort des Chefkalenders, Markierungsfarben unter 🖌️). Chef-Büro (localhost) und HV (pc3.localhost). Nur erfundene Namen."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

THEMES = ['allg', 'design', 'cpers', 'cplan', 'secu', 'notif', 'tabs', 'help']


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.49 in index.html und version.json")

        # ---------- 1. Übersicht ----------
        await chef.evaluate("openSettings('pin')"); await chef.wait_for_timeout(200)
        await chef.click('#gearBtn'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("[view, setSec]") == ['settings', 'home'] and await chef.locator('#setHome').count() == 1, "⚙️ öffnet immer die Übersicht")
        th = await chef.evaluate("[...document.querySelectorAll('#setHome .settile')].map(e => e.dataset.th)")
        check(th == THEMES, f"8 Themen in der gewünschten Reihenfolge {th}")
        names = await chef.evaluate("[...document.querySelectorAll('#setHome .settile h3')].map(e => e.textContent)")
        check(names == ['Allgemeine Einstellungen', 'Design & Layout', 'Chef · Personal', 'Chef · Planung & Kalender', 'Sicherheit & Daten', 'Benachrichtigungen', 'Kalender-Bereiche', 'Fragen & Anleitung'], f"Namen der Themen {names}")
        check(await chef.locator('#setHome .set-nav').count() == 0 and await chef.locator('#setHome #setQ').count() == 1, "Übersicht: großes Suchfeld, keine Liste links")
        chips = await chef.evaluate("Object.fromEntries([...document.querySelectorAll('#setHome .settile')].map(t => [t.dataset.th, [...t.querySelectorAll('.stchip[data-go]')].map(c => c.dataset.go)]))")
        check(chips['allg'] == ['setup', 'pc'] and chips['design'] == ['disp', 'c_aussehen'] and chips['cpers'] == ['team', 'work', 'min', 'vacrules'], f"Kacheln zeigen ihre Unterpunkte {chips}")
        check(chips['cplan'] == ['chefcal', 'ferien', 'c_notdienst', 'c_apotheken', 'c_kuerzel'] and chips['secu'] == ['rights', 'pin', 'c_sicher', 'save', 'c_daten'], "Chef · Planung und Sicherheit & Daten vollständig")
        check(chips['notif'] == ['notif', 'tone'] and chips['tabs'] == ['cal', 'areas', 'apo', 'memo', 'vac'] and chips['help'] == ['info'], "Benachrichtigungen, Kalender-Bereiche (Reiter), Fragen & Anleitung")
        allk = await chef.evaluate("SET_THEMES.flatMap(t => themeSecs(t))")
        vis = await chef.evaluate("SET_SECS.filter(setVis).map(x => x[0]).concat(NCV().map(c => 'nc_' + c.k))")
        check(sorted(allk) == sorted(vis) and len(allk) == len(set(allk)), f"Jeder Bereich steht in genau einem Thema (nichts fehlt, nichts doppelt)")
        check('vac' in allk, "🏖️ Urlaubskalender ist ab 7.68 wieder ein eigener Bereich (mit E-Mail-Vorlagen)")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v749_uebersicht.png'), full_page=True)

        # ---------- 2. Thema → Unterpunkte → Bereich ----------
        await chef.click('#setHome .settile[data-th=secu]'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'th_secu' and await chef.locator('#setSecs .setsec').count() == 5, "Klick auf ein Thema: seine Unterpunkte als große Knöpfe")
        crumb = await chef.inner_text('#setCrumb')
        check('Übersicht' in crumb and 'Sicherheit & Daten' in crumb, f"Weg oben: {crumb}")
        open_th = await chef.evaluate("[...document.querySelectorAll('.set-nav .setth.open')].map(b => b.dataset.th)")
        check(open_th == ['secu'] and await chef.locator('.set-nav .setth').count() == 8, f"Liste links: 8 Themen, nur das aktuelle aufgeklappt {open_th}")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v749_thema.png'))
        await chef.click('#setSecs .setsec[data-go=rights]'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'rights' and await chef.locator('#rightsSum .rtab').count() == 1, "Unterpunkt öffnet 🛡️ Berechtigungen mit „Wer darf was?“")
        crumb = await chef.inner_text('#setCrumb')
        check('Sicherheit & Daten' in crumb and 'Berechtigungen' in crumb, f"Weg: Übersicht › Sicherheit & Daten › Berechtigungen ({crumb})")
        check(await chef.locator('.set-nav button[data-sec=rights].active').count() == 1, "Links ist der Unterpunkt markiert")
        for sel in ['#memEditAll', '#apoEditAll', '#arPropOn', '#memPropOn']:
            check(await chef.locator(f'#setBody {sel}').count() == 1, f"Berechtigungen: {sel} steht hier")
        await chef.select_option('#apoEditAll', '1'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("AP().editAll") and 'alle Arbeitsplätze' in await chef.inner_text('#rightsSum'), "Ändern wirkt sofort, Übersicht „Wer darf was?“ zeigt es")
        await chef.select_option('#apoEditAll', '0'); await chef.wait_for_timeout(500)
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v749_rechte.png'), full_page=True)
        await chef.click('#setCrumb a[data-th=secu]'); await chef.wait_for_timeout(250)
        check(await chef.evaluate("setSec") == 'th_secu', "Weg oben: Klick auf das Thema führt zurück")
        await chef.click('.set-nav .setth[data-th=design]'); await chef.wait_for_timeout(250)
        check(await chef.evaluate("setSec") == 'th_design' and await chef.evaluate("[...document.querySelectorAll('.set-nav .setth.open')].map(b => b.dataset.th)") == ['design'], "Links ein anderes Thema anklicken klappt es auf")
        await chef.click('#setHomeBtn'); await chef.wait_for_timeout(250)
        check(await chef.evaluate("setSec") == 'home', "🏠 Übersicht führt zu den Kacheln")
        await chef.click('#setHome .settile[data-th=cpers] .stchip[data-go=min]'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'min' and await chef.locator('.vmintab').count() >= 2, "Knopf in der Kachel springt direkt zum Unterpunkt")
        await chef.click('#setHomeBtn'); await chef.wait_for_timeout(200)
        await chef.click('#setHome .settile[data-th=notif] .stchip.more'); await chef.wait_for_timeout(250)
        check(await chef.locator('#setSecsNc .setsec').count() >= 7, "Benachrichtigungen: alle Bereiche einzeln als Unterpunkte")
        await chef.click('#setSecsNc .setsec[data-go=nc_chat]'); await chef.wait_for_timeout(250)
        check(await chef.evaluate("setSec") == 'nc_chat' and 'Benachrichtigungen' in await chef.inner_text('#setCrumb'), "… führt zur Seite des Bereichs, Weg mit Thema Benachrichtigungen")

        # ---------- 3. Alle Bereiche lassen sich öffnen ----------
        for k in allk:
            await chef.evaluate(f"goSec('{k}')"); await chef.wait_for_timeout(100)
            ok = await chef.evaluate("setSec") == k and await chef.locator('#setBody .sechd').count() == 1 and await chef.locator('#setCrumb').count() == 1
            check(ok, f"Bereich {k} öffnet sich mit Kopf und Weg")
        for t in THEMES:
            await chef.evaluate(f"goTheme('{t}')"); await chef.wait_for_timeout(100)
            check(await chef.locator('#setSecs .setsec').count() >= 1, f"Thema {t} zeigt Unterpunkte")

        # ---------- 4. Aufgeräumt: was wohin gezogen ist ----------
        await chef.evaluate("goSec('disp')"); await chef.wait_for_timeout(250)
        check(all([await chef.locator(f'#setBody {i}').count() == 1 for i in ['#p_calStart', '#p_holidays', '#p_kw', '#p_zoom', '#p_startView']]), "🖥️ Anzeige & Bedienung: Startseite, Kalender-Ansicht, Feiertage, KW, Schrift")
        await chef.evaluate("goSec('cal')"); await chef.wait_for_timeout(250)
        check(await chef.locator('#setBody #p_kw, #setBody #p_calStart').count() == 0 and await chef.locator('#setBody #p_defTaskRem').count() == 1, "📅 Kalender & Aufgaben: nur noch die Vorschläge für neue Einträge")
        await chef.evaluate("goSec('areas')"); await chef.wait_for_timeout(250)
        t = await chef.inner_text('#setBody')
        check('Kürzel beim Abhaken' not in t and await chef.locator('#setBody #arPropOn').count() == 0 and 'Mitarbeiter-Liste' not in t, "🧹: keine doppelten Zeilen (Kürzel, Vorschläge, Mitarbeiter-Verweis)")
        await chef.evaluate("goSec('apo')"); await chef.wait_for_timeout(250)
        check(await chef.locator('#setBody #apoEditAll').count() == 0 and 'Benachrichtigungen einstellen' not in await chef.inner_text('#setBody'), "💊: Berechtigung und Verweis auf 🔔 nicht mehr doppelt")
        await chef.evaluate("goSec('memo')"); await chef.wait_for_timeout(250)
        check(await chef.locator('#setBody #memEditAll, #setBody #memPropOn').count() == 0 and await chef.locator('#setBody #memArchM').count() == 1, "🗒️: nur noch Archiv und alte Memos übernehmen")
        await chef.evaluate("goSec('pc')"); await chef.wait_for_timeout(250)
        check('Als App installiert' not in await chef.inner_text('#setBody'), "💻: „Als App installiert“ steht nur noch unter 🛠️")
        await chef.evaluate("goSec('chefcal')"); await chef.wait_for_timeout(300)
        tabs = await chef.evaluate("[...document.querySelectorAll('#chefSubs button')].map(b => b.dataset.sub)")
        check(tabs == ['main', 'c:gemeinsam'], f"👔 Chefkalender: Ein/Aus und Verbindung {tabs}")
        check(await chef.evaluate("CHEF_SUBS.c_sicher[0][0]") == 'c:sicherheit' and await chef.evaluate("CHEF_SUBS.c_aussehen.map(x => x[0])") == ['c:darstellung', 'c:kalenderfarben', 'c:markierungen', 'c:legende'], "Passwort eigener Punkt, Markierungsfarben beim Aussehen")
        check(await chef.evaluate("[CHEF_TAB2SEC.sicherheit, CHEF_TAB2SEC.markierungen]") == ['c_sicher', 'c_aussehen'], "Links aus dem Chefkalender führen an die neuen Stellen")
        await chef.evaluate("goSec('vac')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'vac', "Punkt 🏖️ → ab 7.68 eigene Seite Urlaubskalender (unter 🗂️ Kalender-Bereiche)")
        await chef.evaluate("goSec('gibtsnicht')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'home' and await chef.locator('#setHome').count() == 1, "Unbekannter Bereich → Übersicht")

        # ---------- 5. Suche ----------
        await chef.click('#gearBtn'); await chef.wait_for_timeout(200)
        await chef.fill('#setHome #setQ', 'kalenderwochen'); await chef.wait_for_timeout(500)
        t = await chef.inner_text('#setQRes')
        check('Kalenderwochen' in t and 'Anzeige & Bedienung' in t, f"Suche auf der Übersicht findet die Kalenderwochen unter 🖥️")
        await chef.click('#setQRes button >> nth=0'); await chef.wait_for_timeout(600)
        check(await chef.evaluate("setSec") == 'disp' and await chef.locator('.setflash').count() == 1, "Klick auf Treffer springt hin und hebt hervor")
        await chef.fill('#setQ', 'wer darf memos'); await chef.wait_for_timeout(500)
        check('Berechtigungen' in await chef.inner_text('#setQRes'), "Suche: „wer darf memos“ → Berechtigungen")
        await chef.fill('#setQ', 'passwort'); await chef.wait_for_timeout(500)
        check('Passwort des Chefkalenders' in await chef.inner_text('#setQRes'), "Suche: Passwort des Chefkalenders")
        await chef.fill('#setQ', '<img src=x onerror=alert(1)>'); await chef.wait_for_timeout(400)
        check(await chef.locator('#setQRes img').count() == 0, "HTML-Schutz in der Suche")
        await chef.fill('#setQ', ''); await chef.evaluate("setQ = ''")

        # ---------- 6. Mitarbeiter-PC ----------
        await sync(hv); await hv.click('#gearBtn'); await hv.wait_for_timeout(300)
        hth = await hv.evaluate("[...document.querySelectorAll('#setHome .settile')].map(e => e.dataset.th)")
        check('cplan' not in hth and 'allg' in hth and 'secu' in hth, f"HV: nur Themen mit Punkten für diesen PC {hth}")
        hk = await hv.evaluate("SET_THEMES.flatMap(t => themeSecs(t))")
        check(not any(k in hk for k in ['work', 'min', 'ferien', 'chefcal', 'c_aussehen', 'c_sicher']), f"HV: keine Chef-Punkte {hk}")
        check(await hv.locator('#setHome .stchip[data-go=rights] .slock').count() == 1, "HV: 🔒 an Berechtigungen")
        await hv.evaluate("goSec('rights')"); await hv.wait_for_timeout(300)
        check(await hv.locator('#setBody select:not(#setJump)').count() == 0 and 'Wer darf was?' in await hv.inner_text('#setBody') and 'Chef-Büro' in await hv.inner_text('#setBody'), "HV: Berechtigungen nur ansehen")
        await hv.evaluate("goSec('min')"); await hv.wait_for_timeout(200)
        check(await hv.evaluate("setSec") == 'home' and await hv.locator('.vnum').count() == 0, "HV: Chef-Punkt direkt aufgerufen → Übersicht")
        await hv.screenshot(path=os.path.join(HERE, 'screenshot_v749_hv.png'), full_page=True)

        # ---------- 7. Anleitung ----------
        g = await chef.evaluate("GUIDE().find(t => t.k === 'settings').s.map(s => s[0]).join('|')")
        check('Die acht Themen' in g and 'umgezogen' in g and 'Berechtigungen' in g, f"Anleitung: acht Themen, Umzüge, Berechtigungen")
        txt = await chef.evaluate("GUIDE().find(t => t.k === 'settings').s.map(s => s[1]).join(' ')")
        check('Übersicht' in txt and 'Kacheln' in txt and 'Gruppen' not in txt, "Anleitung beschreibt Übersicht/Kacheln statt der alten Gruppen")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
