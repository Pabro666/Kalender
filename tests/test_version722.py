"""Test Version 7.22: Chat unter dem Kalender, „Aufgabe erstellen“ wieder links (in der einklappbaren Leiste), rechte Tages-Leiste einklappbar mit „＋ Termin“,
Memo-Einstellungen verweisen auf 👥, Urlaubskalender: Doppelklick/Ziehen trägt ein, Zurückziehen nur die Person selbst, E-Mail unter 👥, Wochen-Rhythmus,
Mail-Text (Nachricht mit Überschrift, Betreff mit Luisen-Apotheke, Hinweis zum Resturlaub). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime, urllib.parse
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync
from test_version711 import PEOPLE

R = "(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.74', "Version 7.30")
        for pg in (chef, wawi):
            await pg.set_viewport_size({'width': 1280, 'height': 900}); await pg.evaluate("lsSet('ntOpen', null); setView('cal')"); await pg.wait_for_timeout(250)
        # ================= 1. Chat unter dem Kalender =================
        check(await chef.locator('.cmain > #chatCard').count() == 1 and await chef.locator('.cal-side #chatCard').count() == 0, "Team-Chat steht unter dem Kalender (nicht mehr in der rechten Spalte)")
        cc = await chef.evaluate(R + "('#chatCard')"); cal = await chef.evaluate(R + "('.cmain > .card')")
        over = await chef.evaluate("(() => { const c = document.getElementById('chatCard').getBoundingClientRect(); return [...document.querySelectorAll('#chatCard *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > c.right + 0.5 || r.left < c.left - 0.5); }).map(e => e.tagName + '.' + e.className); })()")
        check(cc[1] > cal[1] + cal[3] - 2 and abs(cc[0] - cal[0]) <= 1 and abs(cc[2] - cal[2]) <= 1 and not over, f"Chat so breit wie der Kalender, nichts ragt heraus (Senden-Knopf) {over}")
        await chef.set_viewport_size({'width': 900, 'height': 900}); await chef.wait_for_timeout(200)
        over = await chef.evaluate("(() => { const c = document.getElementById('chatCard').getBoundingClientRect(); return [...document.querySelectorAll('#chatCard *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > c.right + 0.5; }).length; })()")
        check(over == 0, "Auch bei 900 px ragt im Chat nichts heraus")
        await chef.set_viewport_size({'width': 1280, 'height': 900}); await chef.wait_for_timeout(200)
        # ================= 2. Aufgabe erstellen links =================
        h2 = await chef.evaluate("[...document.querySelectorAll('#tCol > .card > h2')].map(h => h.textContent.trim())")
        check(await chef.locator('#tCol #nNew #ntBtn').count() == 1 and h2[0].startswith('📋 Anstehende') and await chef.locator('.cal-side #nNew').count() == 0, f"„Aufgabe erstellen“ steht links in der Aufgaben-Leiste {h2}")
        check(await wawi.locator('#tCol #wNew #ntBtn').count() == 1, "… auch an Mitarbeiter-PCs")
        tc0 = await chef.evaluate(R + "('#tCol')")
        await chef.click('#ntBtn'); await chef.wait_for_timeout(250)
        tc1 = await chef.evaluate(R + "('#tCol')")
        check(await chef.locator('#tCol #nTitle').count() == 1 and tc1[2] > tc0[2] + 20 and await chef.evaluate("document.activeElement.id") == 'nTitle', f"Klick: Formular klappt in der Leiste auf, Leiste wird breiter ({tc0[2]} → {tc1[2]})")
        await chef.fill('#nTitle', 'Kühlschrank prüfen'); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.tasks.some(t => t.title === 'Kühlschrank prüfen')"), "Aufgabe anlegen funktioniert")
        await chef.click('#nNew .ntclose'); await chef.click('#tcTog'); await chef.wait_for_timeout(250)
        check(await chef.locator('#tcMini #tcAdd').count() == 1 and await chef.locator('#nNew').count() == 0, "Eingeklappte Leiste: ＋ für neue Aufgabe")
        await chef.click('#tcAdd'); await chef.wait_for_timeout(300)
        check(await chef.locator('#tOpen').count() == 1 and await chef.locator('#nTitle').count() == 1 and await chef.evaluate("document.activeElement.id") == 'nTitle', "＋ klappt Leiste und Formular auf, Cursor im Titel")
        await chef.click('#nNew .ntclose'); await chef.wait_for_timeout(200)
        # ================= 3. Rechte Leiste (Tag/Termine) einklappbar =================
        cal0 = await chef.evaluate(R + "('.cmain')")
        check(await chef.locator('#dsTog').count() == 1 and await chef.locator('#dayCard').count() == 1, "Pfeil an der rechten Leiste")
        await chef.click('#dsTog'); await chef.wait_for_timeout(250)
        cal1 = await chef.evaluate(R + "('.cmain')"); ds = await chef.evaluate(R + "('#calSide')")
        t = await chef.inner_text('#dsMini')
        check(await chef.locator('#dayCard').count() == 0 and ds[2] <= 50 and cal1[2] > cal0[2] + 200 and 'Termin eintragen' in t and await chef.locator('#dsAdd').count() == 1, f"Eingeklappt: schmaler Streifen „＋ Termin eintragen“, Kalender breiter ({cal0[2]} → {cal1[2]})")
        check(await chef.evaluate("lsGet('daySideClosed')") == '1', "Je PC gemerkt")
        d = (datetime.date.today() + datetime.timedelta(days=3)).isoformat()
        await chef.evaluate(f"selDay = '{d}'; render()"); await chef.wait_for_timeout(150)
        await chef.click('#dsAdd'); await chef.wait_for_timeout(250)
        check(await chef.evaluate("document.getElementById('dlgH').textContent") == 'Neuer Termin' and await chef.input_value('#evDate') == d, "＋ öffnet direkt „Neuer Termin“ für den gewählten Tag")
        await chef.fill('#evTitle', 'Lieferant kommt'); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.events.some(e => e.title === 'Lieferant kommt')"), "Termin aus dem Streifen gespeichert")
        check('1' in await chef.inner_text('#dsMini .tcn'), "Streifen zeigt die Zahl der Termine am Tag")
        await chef.click('#fsBtn'); await chef.wait_for_timeout(250)
        check(await chef.locator('#dayCard').count() == 1 and await chef.locator('#dsMini').count() == 0, "Vollbild: Tagesansicht immer da")
        await chef.click('#fsBtn'); await chef.wait_for_timeout(200)
        await chef.click('#dsMini'); await chef.wait_for_timeout(250)
        check(await chef.locator('#dayCard').count() == 1 and await chef.evaluate("lsGet('daySideClosed')") is None, "Klick auf den Streifen klappt die Leiste wieder aus")
        await chef.screenshot(path='screenshot_v722_kalender.png')
        await chef.evaluate("toggleDs(); toggleTCol()"); await chef.wait_for_timeout(200); await chef.screenshot(path='screenshot_v722_kalender_zu.png'); await chef.evaluate("toggleDs(); toggleTCol()")
        # ================= 4. Memo-Einstellungen → 👥 =================
        await chef.evaluate("openSettings('memo')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#setBody button:has-text('Mitarbeiter-Liste')").count() == 0, "Memos: kein doppelter Verweis auf die Mitarbeiter-Liste mehr (ab 7.49; steht unter 👥 bei „Wo die Liste benutzt wird“)")
        await chef.evaluate("goSec('team')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'team' and await chef.locator('#arNewName').count() == 1, "⚙️ → 👥 Mitarbeiter & Arbeitsplätze mit der Liste")
        # ================= 7. E-Mail unter 👥 =================
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.vac = d.vac || {{}}; d.vac.people = {{ 'Bert Muster': {{ mail: 'bert.alt@beispiel.de' }} }}; }})"); await chef.wait_for_timeout(400)
        await chef.locator("tr:has(input[value='Anna Beispiel']) .tmmail").fill('anna@beispiel.de'); await chef.locator("tr:has(input[value='Anna Beispiel']) .tmmail").dispatch_event('change'); await chef.wait_for_timeout(450)
        r = await chef.evaluate("[vacMailOf('Anna Beispiel'), A().people.find(p => p.name === 'Anna Beispiel').mail, VC().people['Anna Beispiel'].mail, vacMailOf('Bert Muster')]")
        check(r == ['anna@beispiel.de'] * 3 + ['bert.alt@beispiel.de'], f"E-Mail unter 👥 gespeichert (auch am alten Platz für ältere Versionen); alte Adressen gelten weiter {r}")
        await chef.locator("tr:has(input[value='Cleo Probe']) .tmmail").fill('kaputt'); await chef.locator("tr:has(input[value='Cleo Probe']) .tmmail").dispatch_event('change'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("vacMailOf('Cleo Probe')") == '' and 'keine gültige' in await chef.inner_text('body'), "Ungültige Adresse wird abgelehnt")
        await chef.evaluate("openSettings('work')"); await chef.wait_for_timeout(200)
        check(await chef.locator('.vperson input[type=email]').count() == 0, "Urlaubs-Einstellungen: kein E-Mail-Feld mehr")
        await chef.click("button:has-text('Mitarbeiter & E-Mail')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'team', "Verweis von der Urlaubsplanung zu den E-Mail-Adressen")
        await sync(wawi); await wawi.evaluate("openSettings('team')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator('.tmmail').count() == 0 and 'anna@beispiel.de' not in await wawi.inner_text('body'), "Mitarbeiter-PC sieht keine E-Mail-Adressen")
        await wawi.evaluate("setView('cal')")
        mon = datetime.date.today() + datetime.timedelta(days=7 - datetime.date.today().weekday())   # nächster Montag
        w = [(mon + datetime.timedelta(days=7 * k + 1)).isoformat() for k in range(4)]   # Dienstage (Rhythmus: siehe test_version723.py)
        # ================= 5./6. Doppelklick und Ziehen =================
        await sync(wawi); await wawi.evaluate(f"setView('vac'); vacUser = 'Anna Beispiel'; vacMonth = firstOfMonth(new Date('{mon.isoformat()}T12:00')); render()"); await wawi.wait_for_timeout(300)
        d1 = (mon + datetime.timedelta(days=1)).isoformat()
        await wawi.dblclick(f".vday[data-d='{d1}']", position={'x': 6, 'y': 6}); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("document.getElementById('dlg').open") and await wawi.input_value('#vVon') == d1 and await wawi.input_value('#vBis') == d1 and await wawi.evaluate("vacDraft.who") == 'Anna Beispiel', "Doppelklick auf einen Tag: „Urlaub eintragen“ mit diesem Tag (eigener Name schon gewählt)")
        await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"VC().reqs.some(r => r.who === 'Anna Beispiel' && r.from === '{d1}' && r.to === '{d1}')"), "Antrag für den Tag gespeichert")
        await wawi.click(f".vday[data-d='{mon.isoformat()}']", position={'x': 6, 'y': 6}); await wawi.wait_for_timeout(200)
        check(not await wawi.evaluate("document.getElementById('dlg').open") and await wawi.evaluate("vacSel") == mon.isoformat(), "Einfacher Klick: nur Tag ansehen (wie bisher)")
        a, z = (mon + datetime.timedelta(days=3)).isoformat(), (mon + datetime.timedelta(days=8)).isoformat()   # Do bis Di der Folgewoche (über zwei Zeilen)
        for frm, to in ((a, z), (z, a)):
            await wawi.evaluate(f"document.querySelector(\".vday[data-d='{a}']\").scrollIntoView({{block: 'center'}})"); await wawi.evaluate("document.getElementById('toasts').innerHTML = ''"); await wawi.wait_for_timeout(100)
            ba = await wawi.locator(f".vday[data-d='{frm}']").bounding_box(); bz = await wawi.locator(f".vday[data-d='{to}']").bounding_box()
            await wawi.mouse.move(ba['x'] + 20, ba['y'] + 20); await wawi.mouse.down(); await wawi.mouse.move(ba['x'] + 60, ba['y'] + 30, steps=4)
            await wawi.mouse.move(bz['x'] + 20, bz['y'] + 20, steps=8)
            marked = await wawi.evaluate("[...document.querySelectorAll('.vday.vdrag')].map(e => e.dataset.d)")
            await wawi.mouse.up(); await wawi.wait_for_timeout(300)
            check(len(marked) == 6 and await wawi.input_value('#vVon') == a and await wawi.input_value('#vBis') == z, f"Ziehen über 6 Tage, zwei Kalenderzeilen ({'vorwärts' if frm == a else 'rückwärts'}): markiert und Zeitraum übernommen {marked}")
            await wawi.evaluate("closeDlg()")
        await wawi.screenshot(path='screenshot_v722_urlaub.png')
        # ================= 6b. Zurückziehen nur die Person selbst =================
        await chef.evaluate(f"mutate(d => d.vac.reqs.push({{id:'vB1', who:'Bert Muster', short:'BM', kind:'urlaub', from:'{a}', to:'{a}', prio:'normal', note:'', ok:[], no:[], createdAt: Date.now(), createdBy:'HV', createdByRole:'hv', updatedAt: Date.now()}}))"); await chef.wait_for_timeout(300)
        await sync(wawi); await wawi.evaluate("document.getElementById('toasts').innerHTML = ''; vacOpen('vB1')"); await wawi.wait_for_timeout(200)
        t = await wawi.inner_text('#dlgF'); body = await wawi.inner_text('#dlgB')
        check('zurückziehen' not in t and 'nur Bert Muster' in body, "Anna kann Berts Antrag nicht zurückziehen (Hinweis, wer es darf)")
        await wawi.evaluate("closeDlg(); vacWithdraw('vB1')"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("VC().reqs.some(r => r.id === 'vB1')"), "Auch nicht über Umwege")
        await wawi.evaluate("vacUser = 'Bert Muster'; vacOpen('vB1')"); await wawi.wait_for_timeout(200)
        check('zurückziehen' in await wawi.inner_text('#dlgF'), "Bert selbst kann zurückziehen")
        await wawi.click("#dlgF >> text=zurückziehen"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!VC().reqs.some(r => r.id === 'vB1')"), "… und hat zurückgezogen")
        # ================= 9. Mail-Text =================
        await chef.evaluate(f"mutate(d => {{ d.vac.people['Anna Beispiel'] = Object.assign(d.vac.people['Anna Beispiel'] || {{}}, {{ days: 30 }}); d.vac.reqs.push({{id:'vA9', who:'Anna Beispiel', short:'AB', kind:'urlaub', from:'{w[0]}', to:'{(mon + datetime.timedelta(days=4)).isoformat()}', prio:'normal', note:'', ok:['{w[0]}'], no:['{(mon + datetime.timedelta(days=2)).isoformat()}'], decidedAt: Date.now(), noteMa:'k', createdAt: Date.now(), updatedAt: Date.now()}}); }})"); await chef.wait_for_timeout(400)
        m = await chef.evaluate("(() => { data.settings.chefCal = { off: true }; try { return vacMailText(vacGet('vA9')); } finally { delete data.settings.chefCal; } })()")   # ab 7.60: Rest sonst aus dem Chefkalender
        L = m['body'].split('\n')
        check(m['subject'].startswith('Luisen-Apotheke: Urlaub teilweise genehmigt'), f"Betreff mit „Luisen-Apotheke“ ({m['subject']})")
        check('k' not in L or L[L.index('k') - 1] == 'Nachricht vom Chef-Büro:', "Nachricht steht nicht mehr allein im Text, sondern unter „Nachricht vom Chef-Büro:“")
        check('voraussichtlich noch' in m['body'] and 'nicht zwingend zutreffend' in m['body'], "Hinweis: Resturlaub nicht zwingend zutreffend")
        await chef.evaluate("mutate(d => { d.vac.reqs.find(r => r.id === 'vA9').noteMa = '   '; })"); await chef.wait_for_timeout(300)
        check('Nachricht vom Chef-Büro' not in (await chef.evaluate("vacMailText(vacGet('vA9'))"))['body'], "Ohne Nachricht: keine leere Überschrift")
        await chef.evaluate("window.__mail = ''; vacOpenMail = u => { window.__mail = u; }; vacMail('vA9')"); await chef.wait_for_timeout(200)
        mail = urllib.parse.unquote(await chef.evaluate("window.__mail"))
        check(mail.startswith('mailto:anna@beispiel.de?subject=Luisen-Apotheke: '), f"Outlook-Aufruf an die Adresse aus 👥 ({mail[:70]})")
        await chef.evaluate("mutate(d => { d.areas.people.find(p => p.name === 'Cleo Probe').mail = ''; d.vac.reqs.push({id:'vC9', who:'Cleo Probe', short:'CP', kind:'urlaub', from:'2027-03-01', to:'2027-03-01', prio:'normal', note:'', ok:['2027-03-01'], no:[], decidedAt: Date.now(), createdAt: Date.now(), updatedAt: Date.now()}); })"); await chef.wait_for_timeout(300)
        await chef.evaluate("vacDoneDlg('vC9')"); await chef.wait_for_timeout(200)
        await chef.click("#dlgF >> text=Adresse eintragen"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view + '/' + setSec") == 'settings/team', "„Adresse eintragen“ führt zu ⚙️ → 👥")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
