"""Test Version 7.74: Arbeitsbereiche – „➕ Wer darf neue Aufgaben anlegen?“ je Arbeitsplatz (nur Chef-Büro stellt ein, direkt ohne Freigabe)
und „🔁 Ersatz“ bei fester Person (fehlt auch der Ersatz: Vertretung offen). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

PEOPLE = json.dumps([{'name': 'Anna Beispiel', 'short': 'AB', 'grp': 'apo'}, {'name': 'Bert Muster', 'short': 'BM', 'grp': 'pta'}, {'name': 'Cleo Probe', 'short': 'CP', 'grp': 'pka'}])

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.74', "Version 7.74")
        await chef.evaluate(f"""mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.areas.items = [{{ id: 'a1', title: 'Kühlschrank prüfen', freq: 'weekly', assign: 'person', person: 'Anna Beispiel', days: [], order: 1 }}]; d.areas.absent = []; delete d.areas.newBy; delete d.areas.propOn; }})""")
        await chef.wait_for_timeout(400); await sync(wawi)

        # ---------- 1. Wer darf neue Aufgaben anlegen? ----------
        await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#arNewDirect").count() == 0 and await wawi.evaluate("arCanNew()") is False, "Ab Werk: Warenwirtschaft darf keine neuen Aufgaben anlegen")
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#arNewCard #arNewBy input[data-r]").count() == 3, "⚙️ → 🧹: Karte „➕ Neue Aufgaben anlegen“ mit HV, Warenwirtschaft, Backoffice")
        await chef.locator("#arNewBy input[data-r=wawi]").check(); await chef.wait_for_timeout(500)
        d = await chef.evaluate("readDisk()")
        check(d['areas'].get('newBy') == ['wawi'], f"Gespeichert in der Datei (areas.newBy) {d['areas'].get('newBy')}")
        await chef.locator("#arNewCard").screenshot(path=os.path.join(HERE, 'screenshot_v774_anlegen.png'))
        await sync(wawi); await wawi.evaluate("setView('cal')"); await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#arNewDirect").count() == 1, "Warenwirtschaft sieht „➕ Neue Aufgabe“")
        await wawi.evaluate("openSettings('areas')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#arNewCard input").count() == 0 and 'Warenwirtschaft' in await wawi.inner_text("#arNewCard"), "Mitarbeiter-PC sieht die Einstellung nur (ändern nur das Chef-Büro)")
        await wawi.evaluate("arSetNewBy('hv', true)"); await wawi.wait_for_timeout(400)
        check((await wawi.evaluate("readDisk()"))['areas'].get('newBy') == ['wawi'], "Mitarbeiter-PC kann die Einstellung nicht ändern")
        await wawi.evaluate("setView('areas')"); await wawi.wait_for_timeout(200)
        await wawi.click("#arNewDirect"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#arNum").is_hidden() and await wawi.locator("#arOff").is_hidden() and 'direkt' in await wawi.inner_text("#dlg"), "Fenster: direkt anlegen, ohne Nummer/Pausieren")
        await wawi.fill("#arT", "Leergut sortieren"); await wawi.select_option("#arF", "weekly"); await wawi.select_option("#arA", "none")
        await wawi.click("#dlg button:has-text('Speichern')"); await wawi.wait_for_timeout(600)
        d = await wawi.evaluate("readDisk()")
        it = next((x for x in d['areas']['items'] if x['title'] == 'Leergut sortieren'), None)
        check(it is not None and it.get('createdByRole') == 'wawi' and not any(t.get('prop') for t in d.get('tasks', [])), "Neue Aufgabe direkt angelegt (keine Freigabe-Aufgabe)")
        check(it is not None and it.get('order') == 2, f"kommt ans Ende ({it and it.get('order')})")
        check(await wawi.evaluate("(() => { arEdit('a1'); return document.getElementById('dlg').open ? 'offen' : 'zu'; })()") == 'zu', "Bestehende Aufgaben ändert die Warenwirtschaft weiter nicht (ohne Vorschlagsrecht)")
        await chef.evaluate("mutate(d => { d.areas.propOn = true; })"); await chef.wait_for_timeout(300); await sync(wawi)
        await wawi.evaluate("arEdit('a1')"); await wawi.wait_for_timeout(200)
        check('vorschlagen' in (await wawi.inner_text("#dlgH")).lower(), "Mit Vorschlagsrecht: Ändern bleibt ein Vorschlag")
        await wawi.evaluate("closeDlg()")
        await chef.evaluate("openSettings('rights')"); await chef.wait_for_timeout(300)
        check('Warenwirtschaft' in await chef.inner_text("#rightsSum") and 'Warenwirtschaft' in await chef.inner_text("#rightsAreas"), "🛡️ Berechtigungen zeigt, wer neue Aufgaben anlegen darf")
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(300)
        await chef.locator("#arNewBy input[data-r=wawi]").uncheck(); await chef.wait_for_timeout(500)
        check('newBy' not in (await chef.evaluate("readDisk()"))['areas'], "Ausschalten entfernt das Feld wieder")

        # ---------- 2. Ersatz bei fester Person ----------
        await chef.evaluate("arEdit('a1')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#arSBox").is_visible(), "Bearbeiten: Feld „🔁 Ersatz“ bei fester Person")
        opts = await chef.locator("#arSub option").all_inner_texts()
        check(len(opts) == 4 and 'Bert Muster' in opts, f"Ersatz aus der Mitarbeiter-Liste {opts}")
        await chef.select_option("#arA", "group"); check(await chef.locator("#arSBox").is_hidden(), "bei Gruppe ausgeblendet")
        await chef.select_option("#arA", "person"); await chef.select_option("#arSub", "Cleo Probe")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v774_ersatz.png'))
        await chef.click("#dlg button:has-text('Speichern')"); await chef.wait_for_timeout(600)
        it = next(x for x in (await chef.evaluate("readDisk()"))['areas']['items'] if x['id'] == 'a1')
        check(it.get('subst') == 'Cleo Probe' and it.get('person') == 'Anna Beispiel', f"Gespeichert: subst {it.get('subst')}")
        who = lambda extra: f"""(() => {{ const it = arItem('a1'), pp = arPeriod(it, arRef()); arAbsExtra = {extra}; try {{ return arWhoInfo(it, pp); }} finally {{ arAbsExtra = null; }} }})()"""
        r = await chef.evaluate(who("null"))
        check(r['text'] == 'Anna Beispiel', f"Person da → sie selbst ({r['text']})")
        await chef.evaluate("""mutate(d => { const it = d.areas.items.find(x => x.id === 'a1'), p = arPeriod(it, arRef()); d.areas.absent = [{ id: 'k1', name: 'Anna Beispiel', why: 'krank', from: p.start, to: p.end, by: 'x', at: 1 }]; })"""); await chef.wait_for_timeout(400)
        r = await chef.evaluate(who("null"))
        check(r['text'] == 'Cleo Probe (Ersatz für Anna Beispiel)' and r['names'] == ['Cleo Probe'], f"Person krank → Ersatz übernimmt ({r['text']})")
        r = await chef.evaluate(who("{ id: '_', name: 'Cleo Probe', why: 'urlaub', from: '2000-01-01', to: '2100-01-01' }"))
        check('Vertretung offen' in r['text'] and r['names'] == [], f"Ersatz fehlt auch → Vertretung offen ({r['text']})")
        await chef.evaluate("setView('areas')"); await chef.wait_for_timeout(300)
        check('Ersatz für Anna Beispiel' in await chef.inner_text("#app"), "Anzeige im Reiter: „Cleo Probe 🔄 Ersatz für Anna Beispiel“")
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(300)
        check('Ersatz: Cleo Probe' in await chef.inner_text("[data-arl=a1]"), "Liste unter ⚙️ → 🧹: „fest: … · Ersatz: …“")
        # Umbenennen nimmt den Ersatz mit
        await chef.evaluate("mutate(d => arRename(d.areas, 'Cleo Probe', 'Cleo Neu', d))"); await chef.wait_for_timeout(400)
        it = next(x for x in (await chef.evaluate("readDisk()"))['areas']['items'] if x['id'] == 'a1')
        check(it.get('subst') == 'Cleo Neu', f"Umbenennen ändert den Ersatz mit ({it.get('subst')})")
        # Ersatz wieder entfernen
        await chef.evaluate("arEdit('a1')"); await chef.wait_for_timeout(200); await chef.select_option("#arSub", ""); await chef.click("#dlg button:has-text('Speichern')"); await chef.wait_for_timeout(600)
        it = next(x for x in (await chef.evaluate("readDisk()"))['areas']['items'] if x['id'] == 'a1')
        check('subst' not in it, "„kein fester Ersatz“ entfernt das Feld")
        # cleanData
        c = await chef.evaluate("(() => { const d = { areas: { items: [{ id: 'q', title: 'x', subst: 5 }, { id: 'r', title: 'y', subst: 'Bert Muster' }], newBy: ['chef', 'wawi', 'xyz', 'wawi'] } }; cleanData(d); return [d.areas.items.map(x => x.subst ?? null), d.areas.newBy]; })()")
        check(c == [[None, 'Bert Muster'], ['wawi']], f"Datei wird gesäubert {c}")
        # Anleitung
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Wer darf neue Aufgaben anlegen' in g and 'Ersatz' in g, "Anleitung erklärt beides")

        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
        print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
