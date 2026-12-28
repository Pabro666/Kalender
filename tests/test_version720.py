"""Test Version 7.20: schmale Bildschirme – Aufgaben-Leiste links einklappbar (‹ ›), „Aufgabe erstellen“ schmal rechts und aufklappbar,
Vergrößern-Knopf bleibt an derselben Stelle, Urlaubsplanung mit einklappbarer Seitenleiste, Einstellungen: Liste links scrollt selbst,
Unterpunkte der Benachrichtigungen nur aufgeklappt. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

R = "(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        for pg in (chef, wawi):
            await pg.set_viewport_size({'width': 1280, 'height': 900}); await pg.evaluate("lsSet('ntOpen', null); setView('cal')"); await pg.wait_for_timeout(200)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.51', "Version 7.30")
        # ---- Aufgabe erstellen: zugeklappt rechts
        check(await chef.locator('#tCol #nNew.ntmini #ntBtn').count() == 1 and await chef.locator('#nTitle').count() == 0, "„Aufgabe erstellen“ steht zugeklappt in der Leiste links (ab 7.22)")
        side0 = await chef.evaluate(R + "('.cal-side')"); cal0 = await chef.evaluate(R + "('.cmain')"); tc0 = await chef.evaluate(R + "('#tCol')")
        check(tc0[0] < cal0[0] < side0[0] and side0[2] <= 300 and tc0[2] <= 300 and cal0[2] >= 560, f"1280 px: Leiste links schmal, Kalender Mitte, rechts schmal {tc0[2]} | {cal0[2]} | {side0[2]}")
        await chef.click('#ntBtn'); await chef.wait_for_timeout(250)
        side1 = await chef.evaluate(R + "('#tCol')"); side0 = tc0
        check(await chef.locator('#nTitle').count() == 1 and side1[2] >= side0[2] + 30 and await chef.evaluate("document.activeElement.id") == 'nTitle', f"Klick: Formular klappt auf, Leiste links wird breiter ({side0[2]} → {side1[2]}), Cursor im Titel")
        await chef.fill('#nTitle', 'Regal auffüllen'); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.tasks.some(t => t.title === 'Regal auffüllen')"), "Aufgabe anlegen klappt weiterhin")
        await chef.click('#nNew .ntclose'); await chef.wait_for_timeout(200)
        check(await chef.locator('#nTitle').count() == 0 and await chef.evaluate("lsGet('ntOpen')") is None, "✕ klappt das Formular wieder zu")
        # ---- Aufgaben-Leiste
        await chef.evaluate("mutate(d => { const t = d.tasks.find(x => x.title === 'Regal auffüllen'); t.desc = 'Zeile eins\\nZeile zwei\\nZeile drei\\nZeile vier'; t.lastEditBy = 'Test'; t.lastEditAt = Date.now(); })"); await chef.wait_for_timeout(400)
        t = await chef.inner_text("#tOpen .task:has-text('Regal auffüllen')")
        check('Fällig' in t and 'Angelegt' not in t and 'Mehr ▾' in t, "Schmale Leiste: nur das Wichtigste, „Mehr ▾“ für Details")
        await chef.click("#tOpen .task:has-text('Regal auffüllen') .tmore"); await chef.wait_for_timeout(200)
        t = await chef.inner_text("#tOpen .task:has-text('Regal auffüllen')")
        check('Angelegt' in t and 'Geändert von Test' in t and 'Weniger ▴' in t, "„Mehr ▾“ zeigt alle Angaben")
        await chef.click('#tcTog'); await chef.wait_for_timeout(250)
        tc1 = await chef.evaluate(R + "('#tCol')"); cal1 = await chef.evaluate(R + "('.cmain')")
        check(tc1[2] <= 50 and cal1[2] > cal0[2] + 200 and await chef.locator('#tOpen').count() == 0, f"‹ klappt die Leiste ein, Kalender wird breiter ({cal0[2]} → {cal1[2]})")
        check((await chef.inner_text('#tcMini .tcn')).strip() == await chef.evaluate("String(openTaskCount())"), "Eingeklappt: Zahl der offenen Aufgaben bleibt sichtbar")
        await chef.evaluate("setView('vac'); setView('cal')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#tcMini').count() == 1 and await chef.evaluate("lsGet('tcolClosed')") == '1', "Eingeklappt bleibt gemerkt (je PC gespeichert)")
        await chef.click('#tcMini'); await chef.wait_for_timeout(250)
        check(await chef.locator('#tOpen').count() == 1, "› klappt die Leiste wieder aus")
        # Mitarbeiter-PC: eingeklappt → nicht „gesehen“
        await chef.evaluate("mutate(d => d.tasks.push({id:'tx1', title:'Nur für WaWi', due: today(), status:'offen', createdAt: Date.now(), createdByRole:'chef', for:['wawi'], updatedAt: Date.now(), updatedByPc: 'x'}))"); await chef.wait_for_timeout(300)
        await wawi.evaluate("lsSet('tcolClosed','1')"); await sync(wawi); await wawi.evaluate("render(); markSeen()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!data.tasks.find(t => t.id === 'tx1').seenAt"), "Eingeklappte Leiste: Aufgabe gilt nicht als „gesehen“")
        await wawi.click('#tcMini'); await wawi.wait_for_timeout(800)
        check(await wawi.evaluate("!!data.tasks.find(t => t.id === 'tx1').seenAt"), "Ausgeklappt: jetzt gesehen")
        # ---- Vergrößern bleibt an derselben Stelle
        f0 = await chef.evaluate(R + "('#fsBtn')"); c0 = await chef.evaluate(R + "('.cmain > .card')")
        check(abs((c0[0] + c0[2]) - (f0[0] + f0[2])) <= 22 and abs(f0[1] - c0[1]) <= 20, f"Knopf in der rechten oberen Ecke des Kalenders {f0} {c0}")
        await chef.click('#fsBtn'); await chef.wait_for_timeout(300)
        f1 = await chef.evaluate(R + "('#fsBtn')")
        check(abs((f1[0] + f1[2]) - (f0[0] + f0[2])) <= 30 and 'Verkleinern' in await chef.inner_text('#fsBtn'), f"Im Vollbild: „Verkleinern“ fast an derselben Stelle (rechts: {f0[0] + f0[2]} → {f1[0] + f1[2]})")
        await chef.screenshot(path='screenshot_v720_vollbild.png')
        await chef.click('#fsBtn'); await chef.wait_for_timeout(250)
        await chef.screenshot(path='screenshot_v720_kalender_1280.png')
        # ---- Urlaubsplanung
        await chef.evaluate("mutate(d=>{d.areas=d.areas||{};d.areas.people=[{name:'Anna Beispiel',short:'AB',grp:'apo'},{name:'Bert Muster',short:'BM',grp:'pta'}]})"); await chef.wait_for_timeout(400)
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(300)
        m = await chef.evaluate("[...document.querySelectorAll('.vmon')].map(e => Math.round(e.getBoundingClientRect().y))")
        check(await chef.locator('#vsTog').count() == 1, "Urlaubsplanung: Pfeil an der Seitenleiste")
        await chef.click('#vsTog'); await chef.wait_for_timeout(250)
        m2 = await chef.evaluate("[...document.querySelectorAll('.vmon')].map(e => Math.round(e.getBoundingClientRect().y))")
        check(await chef.locator('#vsMini').count() == 1 and await chef.locator('#vsNeu').count() == 0 and len(m2) == 2 and m2[0] == m2[1], f"Eingeklappt: beide Monate nebeneinander ({m} → {m2})")
        await chef.screenshot(path='screenshot_v720_urlaub_zu.png')
        await chef.click('#vsMini'); await chef.wait_for_timeout(250)
        check(await chef.locator('#vsNeu').count() == 1, "‹ klappt die Seitenleiste wieder aus")
        fv = await chef.evaluate(R + "('#fsBtn')"); await chef.click('#fsBtn'); await chef.wait_for_timeout(300); fv2 = await chef.evaluate(R + "('#fsBtn')")
        check(abs((fv[0] + fv[2]) - (fv2[0] + fv2[2])) <= 30 and abs(fv2[1] - 32) < 30, f"Urlaubsplanung: Verkleinern-Knopf bleibt rechts oben ({fv} → {fv2})")
        await chef.click('#fsBtn'); await chef.wait_for_timeout(200)
        # ---- Einstellungen
        await chef.evaluate("openSettings('setup')"); await chef.wait_for_timeout(300)
        check(not await chef.locator("button.subn[data-sec=nc_memo]").is_visible(), "Unterpunkte der Benachrichtigungen sind zugeklappt")
        await chef.click('.set-nav .setth[data-th=notif]'); await chef.wait_for_timeout(150)
        check(await chef.locator("button.subn[data-sec=nc_memo]").is_visible(), "Klick auf das Thema 🔔 zeigt die Unterpunkte (ab 7.49)")
        await chef.click('.set-nav .setth[data-th=allg]'); await chef.wait_for_timeout(150)
        check(not await chef.locator("button.subn[data-sec=nc_memo]").is_visible(), "… ein anderes Thema klappt sie wieder zu")
        await chef.evaluate("goSec('notif')"); await chef.wait_for_timeout(150)
        check(await chef.locator("button.subn[data-sec=nc_memo]").is_visible(), "In den Benachrichtigungen: Unterpunkte offen")
        await chef.click("button.subn[data-sec=nc_memo]"); await chef.wait_for_timeout(150)
        check(await chef.locator("button.subn[data-sec=nc_memo].active").is_visible(), "Unterpunkt bleibt sichtbar, solange man darin ist")
        await chef.set_viewport_size({'width': 1280, 'height': 600}); await chef.wait_for_timeout(200)
        nv = await chef.evaluate("(() => { const n = document.querySelector('.set-nav'), s = getComputedStyle(n); return [s.overflowY, n.scrollHeight > n.clientHeight, Math.round(n.getBoundingClientRect().height) <= innerHeight]; })()")
        check(nv == ['auto', True, True], f"Liste links scrollt eigenständig {nv}")
        await chef.evaluate("window.scrollTo(0, 500)"); await chef.wait_for_timeout(150)
        check(await chef.evaluate("document.querySelector('.set-nav').getBoundingClientRect().top") >= 0, "Liste bleibt beim Scrollen der Seite sichtbar")
        await chef.set_viewport_size({'width': 1280, 'height': 900}); await chef.evaluate("goSec('setup')"); await chef.wait_for_timeout(200)
        await chef.screenshot(path='screenshot_v720_einstellungen.png')
        # ---- sehr schmal
        await chef.set_viewport_size({'width': 700, 'height': 900}); await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200)
        xs = await chef.evaluate("['#tCol', '.cmain', '.cal-side'].map(s => Math.round(document.querySelector(s).getBoundingClientRect().x))")
        check(len(set(xs)) == 1 and await chef.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"Handy-breit: alles untereinander, nichts ragt heraus {xs}")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
