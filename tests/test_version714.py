"""Test Version 7.14: Neue Einträge gelten ab Werk für alle Arbeitsplätze AUSSER dem Chef-Büro (Chef-Büro muss aktiv angehakt werden);
Chef-Büro meldet nur, was ausdrücklich für es bestimmt ist (einstellbar). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME

DEF = '["wawi","hv","backoffice"]'
async def vals(pg, box):
    return await pg.evaluate(f"[...document.querySelectorAll('#{box} input')].map(c=>c.value+':'+(c.checked?1:0)).join(',')")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, forDef='ohne')
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, forDef='ohne')
        await chef.click(".tab[data-view=cal]"); await wawi.click(".tab[data-view=cal]"); await chef.wait_for_timeout(300)

        # --- Voreinstellung im Aufgaben-Formular ---
        v = await vals(chef, 'nFor')
        check(v == ':0,chef:0,wawi:1,hv:1,backoffice:1', f"Neue Aufgabe: Voreinstellung = alle außer Chef-Büro ({v})")
        check('Chef-Büro bekommt nur dann' in await chef.inner_text('#nFor'), "Hinweis im Formular: Chef-Büro nur wenn angehakt")
        await chef.fill("#nTitle", "Standard-Aufgabe"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("JSON.stringify(data.tasks.find(t=>t.title==='Standard-Aufgabe').for)") == DEF, "Aufgabe gespeichert für Warenwirtschaft, HV, Backoffice")
        check(await vals(chef, 'nFor') == ':0,chef:0,wawi:1,hv:1,backoffice:1', "Formular steht danach wieder auf der Voreinstellung")
        # Chef anhaken → alle vier = „alle“ (leer)
        await chef.fill("#nTitle", "Mit Chef"); await chef.click("#nFor label:has(input[value=chef])"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("JSON.stringify(data.tasks.find(t=>t.title==='Mit Chef').for||[])") == '[]', "Alle vier angehakt = für alle (leer gespeichert)")
        await chef.fill("#nTitle", "Nur Chef"); await chef.click("#nFor label:has(input[value=chef])")
        for r in ['Warenwirtschaft', 'HV', 'Backoffice']: await chef.click(f"#nFor label:has-text('{r}')")
        await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        nc = await chef.evaluate("JSON.stringify(data.tasks.find(t=>t.title==='Nur Chef').for)"); check(nc == '["chef"]', f"Nur Chef-Büro anhaken geht {nc}")
        # alte Aufgabe ohne for → beim Bearbeiten steht „Alle“
        await chef.evaluate("mutate(d=>{d.tasks.push({id:'told1',title:'Alte Aufgabe',status:'offen',due:today(),createdAt:Date.now(),updatedAt:Date.now(),createdByRole:'chef'})})"); await chef.wait_for_timeout(500)
        await chef.evaluate("editTask('told1')"); await chef.wait_for_timeout(250)
        v = await vals(chef, 'eFor')
        check(v == ':1,chef:0,wawi:0,hv:0,backoffice:0', f"Alte Aufgabe beim Bearbeiten: weiter „Alle“ ({v})")
        await chef.evaluate("closeDlg()")

        # --- Termin ---
        await chef.evaluate("addEvent(today())"); await chef.wait_for_timeout(200)
        v = await vals(chef, 'evFor'); check(v == ':0,chef:0,wawi:1,hv:1,backoffice:1', f"Neuer Termin: Voreinstellung ohne Chef-Büro ({v})")
        await chef.fill("#evTitle", "Eigener Termin"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.locator(".ev:has-text('Eigener Termin')").count() >= 1 and await chef.locator(".ev.notme:has-text('Eigener Termin'), .chip.notme:has-text('Eigener Termin')").count() == 0, "Chef-Büro sieht den Termin normal (nicht ausgegraut)")
        await sync(wawi)
        check(await wawi.locator(".chip:has-text('Eigener Termin'), .ev:has-text('Eigener Termin')").count() >= 1, "Warenwirtschaft sieht den Termin")
        await chef.evaluate("addEvent(today())"); await chef.fill("#evTitle", "Termin nur WaWi"); await chef.click("#evFor label:has-text('HV')"); await chef.click("#evFor label:has-text('Backoffice')")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("JSON.stringify(data.events.find(e=>e.title==='Termin nur WaWi').for)") == '["wawi"]', "Termin nur für Warenwirtschaft")
        # alter Termin ohne for → Bearbeiten zeigt „Alle“
        await chef.evaluate("mutate(d=>{d.events.push({id:'eold1',title:'Alter Termin',date:today(),allDay:true,createdAt:Date.now(),updatedAt:Date.now()})})"); await chef.wait_for_timeout(500)
        await chef.evaluate("editEvent('eold1')"); await chef.wait_for_timeout(250)
        check(await vals(chef, 'evFor') == ':1,chef:0,wawi:0,hv:0,backoffice:0', "Alter Termin beim Bearbeiten: weiter „Alle“")
        await chef.evaluate("closeDlg()")

        # --- Meldungen im Chef-Büro ---
        check(await chef.evaluate("isOn('allTasks')") is False, "Chef-Büro: „auch für andere melden“ ab Werk AUS")
        await sync(chef, wawi); await fresh(chef); await fresh(wawi)
        await wawi.fill("#wTitle", "WaWi-Aufgabe ohne Chef"); await wawi.click("button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        check(await chef.evaluate("notes.filter(n=>JSON.stringify(n).includes('WaWi-Aufgabe ohne Chef')).length") == 0, "Chef-Büro bekommt KEINE Meldung zu einer Aufgabe, die nicht für es bestimmt ist")
        check(await chef.locator(".task:has-text('WaWi-Aufgabe ohne Chef')").count() == 1, "…sieht sie aber in der Liste")
        # mit Chef angehakt → Meldung
        await wawi.fill("#wTitle", "WaWi-Aufgabe mit Chef"); await wawi.click("#wFor label:has(input[value=chef])"); await wawi.click("button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        check(await chef.evaluate("notes.filter(n=>JSON.stringify(n).includes('WaWi-Aufgabe mit Chef')).length") >= 1, "Chef-Büro bekommt eine Meldung, wenn es ausdrücklich angehakt ist")
        # eigene Chef-Aufgabe erledigt → Rückmeldung
        await fresh(chef)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(300)
        await wawi.evaluate("reload(true)"); await wawi.wait_for_timeout(400)
        await wawi.evaluate("markDone(data.tasks.find(t=>t.title==='Standard-Aufgabe').id)") if False else None
        await wawi.click(".task:has-text('Standard-Aufgabe') >> text=Erledigt"); await wawi.wait_for_timeout(300)
        if await wawi.locator("#dlgF").count(): await wawi.click("#dlgF >> text=Erledigt")
        await wawi.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        check(await chef.evaluate("notes.filter(n=>n.title.includes('erledigt') && JSON.stringify(n).includes('Standard-Aufgabe')).length") >= 1, "Chef-Büro bekommt weiter die Rückmeldung „erledigt“ zu seinen eigenen Aufgaben")
        # Schalter an → auch fremde
        await chef.evaluate("setPref('allTasks','an')"); await chef.wait_for_timeout(500); await fresh(chef)
        await wawi.fill("#wTitle", "WaWi-Aufgabe Schalter an"); await wawi.click("button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        check(await chef.evaluate("notes.filter(n=>JSON.stringify(n).includes('WaWi-Aufgabe Schalter an')).length") >= 1, "Schalter an: Chef-Büro meldet wieder alles")
        await chef.evaluate("setPref('allTasks','aus')"); await chef.wait_for_timeout(400)

        # --- Einstellungen: Karte im Chef-Büro, nicht bei Mitarbeitern ---
        await chef.evaluate("openSettings('notif')"); await chef.wait_for_timeout(300)
        check('nur Meldungen, die für mich bestimmt sind' in await chef.inner_text('#app, body'), "Einstellungen → Benachrichtigungen: Karte für das Chef-Büro vorhanden")
        await chef.screenshot(path='screenshot_v714_chef_einstellung.png', full_page=True)
        await wawi.evaluate("openSettings('notif')"); await wawi.wait_for_timeout(300)
        check('nur Meldungen, die für mich bestimmt sind' not in await wawi.inner_text('body'), "Bei der Warenwirtschaft gibt es diese Karte nicht")
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v714_formular.png', full_page=True)
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
