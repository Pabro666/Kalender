"""Test Version 7.27: Meldungsliste (Glocke) trennt deutlich „Neu“ und „Bereits gelesen“; Termine „🔒 Nur für Chef sichtbar“.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

TITLE = 'Gespräch Steuerbüro Beispiel'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.41', "Version 7.30")

        # ================= 1. Meldungen: neu / gelesen =================
        await chef.evaluate("""notes = [
          { id: 'n1', title: 'Alte Meldung', text: 'schon gelesen', ts: Date.now() - 7200000, read: true, kind: 'info' },
          { id: 'n2', title: 'Termin <b>X</b>', text: 'neu 1', ts: Date.now() - 600000, kind: 'rem' },
          { id: 'n3', title: 'Neue Aufgabe', text: 'neu 2', ts: Date.now() - 60000, kind: 'info' } ]; saveNotes(); document.getElementById('toasts').innerHTML = ''""")
        await chef.click("#bellBtn"); await chef.wait_for_timeout(200)
        r = await chef.evaluate("""(() => { const p = document.getElementById('npanel'), s = [...p.querySelectorAll('.nsec, .nitem')].map(e => e.classList.contains('nsec') ? (e.classList.contains('nsnew') ? 'NEU' : 'GELESEN') : e.dataset.id);
          return [s, p.querySelector('.ncount')?.textContent, p.querySelectorAll('.nitem.unread .npill').length, p.querySelectorAll('.nitem.read .nread').length]; })()""")
        check(r == [['NEU', 'n3', 'n2', 'GELESEN', 'n1'], '2 neu', 2, 1], f"Oben „Neu“ (mit Schild NEU und Anzahl), darunter „Bereits gelesen“ {r}")
        st = await chef.evaluate("[getComputedStyle(document.querySelector('.nitem.unread')).borderLeftWidth, getComputedStyle(document.querySelector('.nitem.read')).opacity]")
        check(st[0] == '5px' and float(st[1]) < 0.8, f"Neu = roter Rand, gelesen = blass {st}")
        check(await chef.locator("#npanel .nitem[data-id=n2] b").inner_text() == 'Termin <b>X</b>', "Text wird sicher angezeigt")
        v0 = await chef.evaluate("view")
        await chef.click("#npanel .nitem[data-id=n3] .nok"); await chef.wait_for_timeout(200)
        r = await chef.evaluate("[notes.find(n => n.id === 'n3').read, document.getElementById('npanel').style.display, view, document.querySelectorAll('#npanel .nitem.unread').length, document.querySelector('#npanel .ncount')?.textContent]")
        check(r == [True, '', v0, 1, '1 neu'], f"Kleines ✓ markiert als gelesen, ohne zu öffnen; Liste bleibt offen {r}")
        await chef.click("#nAllRead"); await chef.wait_for_timeout(200)
        r = await chef.evaluate("[document.querySelectorAll('#npanel .nitem.unread').length, !!document.querySelector('#npanel .nnone'), !!document.getElementById('nAllRead'), document.querySelectorAll('#npanel .nitem.read').length, !!document.querySelector('#npanel .ncount')]")
        check(r == [0, True, False, 3, False], f"„✓ Alle gelesen“: alles unter „Bereits gelesen“, Hinweis „Keine neuen“ {r}")
        await chef.evaluate("notes = []; saveNotes(); renderNotes()")
        check('Keine Benachrichtigungen' in await chef.inner_text("#npanel"), "Leere Liste: „Keine Benachrichtigungen.“")
        await chef.evaluate("toggleNotes()")

        # ================= 2. Nur für Chef sichtbar =================
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        chef2 = await open_pc(b, 'http://pc3.localhost:8765', 'Chef-Büro', errs, h=900)
        await wawi.evaluate("addEvent(today())"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#evPriv").count() == 0 and await wawi.locator("#evFor").count() == 1, "Mitarbeiter-PC: kein Kästchen „Nur für Chef sichtbar“")
        await wawi.evaluate("closeDlg()")
        await chef.evaluate("setView('cal'); selDay = today(); render(); addEvent(today())"); await chef.wait_for_timeout(200)
        check(await chef.locator("label.evpriv").is_visible() and 'Nur für Chef sichtbar' in await chef.inner_text("label.evpriv") and await chef.locator("#evForBox").is_visible(), "Chef-Büro: Kästchen „🔒 Nur für Chef sichtbar“ im Termin-Fenster")
        await chef.fill("#evTitle", TITLE); await chef.select_option("#evRem", "15")
        await chef.evaluate("document.getElementById('evAll').checked = false; document.getElementById('evTimes').style.display = ''; const t = new Date(Date.now() + 3 * 60000); document.getElementById('evStart').value = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0')")
        await chef.check("#evPriv"); await chef.wait_for_timeout(100)
        check(not await chef.locator("#evForBox").is_visible(), "Angekreuzt: Auswahl der Arbeitsplätze verschwindet")
        await chef.click("#dlg button:has-text('Speichern')"); await chef.wait_for_timeout(600)
        e = await chef.evaluate(f"data.events.find(e => e.title === '{TITLE}')")
        check(e and e.get('priv') is True and e.get('for') == ['chef'], f"Gespeichert mit priv und für Chef-Büro (ältere Programmstände) {e and (e.get('priv'), e.get('for'))}")
        check(await chef.locator(f".chip:has-text('{TITLE}')").count() >= 1 and '🔒' in await chef.locator(f".chip:has-text('{TITLE}')").first.inner_text(), "Chef sieht den Termin im Kalender mit 🔒")
        check(await chef.locator(f"#dayCard .ev:has-text('{TITLE}') .b-priv").count() == 1, "Tagesansicht: Abzeichen „🔒 Nur für Chef sichtbar“")
        eid = e['id']

        await sync(wawi, chef2); await wawi.wait_for_timeout(300); await chef2.wait_for_timeout(300)
        r = await wawi.evaluate(f"[eventsOn(today()).some(e => e.id === '{eid}'), document.body.innerText.includes('{TITLE}'), notes.some(n => (n.title + n.text).includes('{TITLE}')), JSON.stringify(localStorage).includes('{TITLE}')]")
        check(r == [False, False, False, False], f"Warenwirtschaft: Termin unsichtbar, keine Meldung, nichts gemerkt {r}")
        await wawi.evaluate("setView('cal'); calMode = 'list'; render()"); await wawi.wait_for_timeout(200)
        check(not await wawi.evaluate(f"document.body.innerText.includes('{TITLE}')"), "Auch in „Nächste 30 Tage“ nicht zu sehen")
        r = await chef2.evaluate(f"[eventsOn(today()).some(e => e.id === '{eid}'), notes.some(n => n.title.includes('Neuer Termin') && n.text.includes('{TITLE}'))]")
        check(r == [True, True], f"Zweiter PC im Chef-Büro: sieht den Termin und bekommt die Meldung {r}")
        # Erinnerung: nur im Chef-Büro
        await chef.wait_for_timeout(200)
        for pg in (chef, wawi, chef2):
            await pg.evaluate("lsSet('fired', '{}'); checkReminders()")
        await chef.wait_for_timeout(300)
        rw = await wawi.evaluate(f"notes.some(n => (n.title + n.text).includes('{TITLE}'))")
        rc = await chef2.evaluate(f"notes.some(n => n.kind === 'rem' && n.title.includes('{TITLE}'))")
        check(not rw and rc, f"Erinnerung nur im Chef-Büro (Warenwirtschaft: {rw}, Chef-PC 2: {rc})")
        # Arbeitsplatz am Chef-PC gewechselt → nicht mehr sichtbar
        await chef2.evaluate("role = 'hv'; render()"); await chef2.wait_for_timeout(150)
        check(not await chef2.evaluate(f"eventsOn(today()).some(e => e.id === '{eid}')"), "Als HV angemeldet: nicht sichtbar")
        await chef2.evaluate("role = 'chef'; render()")

        # Bearbeiten: Häkchen bleibt, dann aufheben
        await chef.evaluate(f"editEvent('{eid}')"); await chef.wait_for_timeout(200)
        check(await chef.is_checked("#evPriv") and not await chef.locator("#evForBox").is_visible(), "Bearbeiten: Häkchen ist gesetzt")
        await chef.uncheck("#evPriv"); await chef.wait_for_timeout(100)
        check(await chef.locator("#evForBox").is_visible(), "Häkchen weg: Auswahl der Arbeitsplätze wieder da")
        await chef.click("#dlg button:has-text('Speichern')"); await chef.wait_for_timeout(600)
        e = await chef.evaluate(f"data.events.find(e => e.id === '{eid}')")
        disk = await chef.evaluate(f"readRawText().then(t => JSON.parse(t).events.find(e => e.id === '{eid}'))")
        check(not e.get('priv') and e.get('for') in (None, []) and 'priv' not in disk, f"Aufgehoben: für alle sichtbar, Feld in der Datei entfernt {e.get('priv')} {e.get('for')} {'priv' in disk}")
        await sync(wawi); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate(f"eventsOn(today()).some(e => e.id === '{eid}')"), "Warenwirtschaft sieht den Termin jetzt")

        # ================= Anleitung =================
        await chef.evaluate("openGuide(); guideInput('privat chef')"); await chef.wait_for_timeout(400)
        check('Termine nur für den Chef' in await chef.inner_text("#gRes"), "Anleitung: Suche „privat chef“ findet die Erklärung")
        await chef.evaluate("guideInput('gelesen meldungen')"); await chef.wait_for_timeout(400)
        check('Neue und gelesene Meldungen' in await chef.inner_text("#gRes"), "Anleitung: Suche „gelesen meldungen“ findet die Erklärung")

        # Screenshots
        await chef.evaluate("""setView('cal'); notes = [
          { id: 'a1', title: 'Gestern erledigt', text: 'Kaffee bestellen', ts: Date.now() - 86400000, read: true, kind: 'info' },
          { id: 'a2', title: 'Kuchen essen', text: 'In 7 Min., 11:05 Uhr', ts: Date.now() - 300000, read: true, kind: 'rem' },
          { id: 'a3', title: 'Neuer Termin von HV', text: 'Lieferung Großhandel', ts: Date.now() - 120000, kind: 'info' },
          { id: 'a4', title: 'Paul fragen, ob er etwas braucht', text: 'Heute, 10:00 Uhr', ts: Date.now() - 30000, kind: 'rem' } ]; saveNotes(); document.getElementById('toasts').innerHTML = ''""")
        await chef.set_viewport_size({'width': 1212, 'height': 760}); await chef.click("#bellBtn"); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v727_meldungen.png')
        await chef.evaluate("toggleNotes(); addEvent(today())"); await chef.wait_for_timeout(200); await chef.check("#evPriv")
        await chef.evaluate("document.querySelector('label.evpriv').scrollIntoView({block: 'center'})"); await chef.wait_for_timeout(200)
        await chef.screenshot(path='screenshot_v727_nurchef.png'); await chef.evaluate("closeDlg()")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
