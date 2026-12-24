"""Test Version 7.36: Urlaubsplanung im Chef-Büro – Reihenfolge (Wichtigkeit, dann Zeitpunkt der Anfrage), rot nur wichtige,
Unterbesetzung als oranges Schild, Sortieren & Filtern (Anfragezeitpunkt, Urlaubsbeginn, nur wichtige, nur unterbesetzte, Mitarbeiter);
Fenster mit ✕ oben rechts statt „verschieben“. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

PEOPLE = "[{name:'Anna Beispiel', short:'AB'}, {name:'Bert Muster', short:'BM'}, {name:'Cleo Probe', short:'CP'}, {name:'Dora Test', short:'DT'}]"

async def order(pg, sel='#vsNeu'):
    return await pg.evaluate(f"[...document.querySelectorAll('{sel} .vrow')].map(e => e.dataset.id)")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.41', "Version 7.37 in index.html und version.json")
        t = datetime.date.today(); m0 = t + datetime.timedelta(days=(7 - t.weekday()) % 7 + 21)   # Montag in gut 3 Wochen
        W = lambda w, d=0: (m0 + datetime.timedelta(days=7 * w + d)).isoformat()
        T0 = int(datetime.datetime.now().timestamp() * 1000) - 10 * 864e5
        H = 3600e3
        def R(i, who, prio, wk, cr, extra=''):
            return f"{{id:'{i}', who:'{who}', kind:'urlaub', prio:'{prio}', from:'{W(wk)}', to:'{W(wk, 2)}', createdAt:{int(T0 + cr * 24 * H)}, createdBy:'Test', createdByRole:'wawi'{extra}}}"
        reqs = ",".join([
            R('r1', 'Anna Beispiel', 'normal', 0, 0),
            R('r2', 'Bert Muster', 'wichtig', 1, 2),
            R('r3', 'Cleo Probe', 'dringend', 2, 3),
            R('r4', 'Dora Test', 'normal', 1, 1),
            R('r5', 'Anna Beispiel', 'wichtig', 3, 4),
            R('r6', 'Bert Muster', 'normal', 4, 5, f", decidedAt:{int(T0 + 6 * 24 * H)}, ok:['{W(4)}','{W(4,1)}','{W(4,2)}']"),
            R('r7', 'Cleo Probe', 'normal', 5, 6, f", seenAt:{int(T0 + 7 * 24 * H)}"),
            R('r8', '<img src=x onerror=window.__h=1>', 'normal', 6, 7),
        ])
        await chef.evaluate(f"arMut(a => {{ a.people = {PEOPLE}; }})"); await chef.wait_for_timeout(300)
        await chef.evaluate("vacSetRaw(v => { v.min ||= {}; for (const s of ['sommer','winter']) { v.min[s] = {}; for (let d = 0; d < 5; d++) v.min[s][d] = [3, 3]; } v.reqs = [" + reqs + "]; })")
        await chef.wait_for_timeout(500)
        await chef.evaluate("lsSet('vacSort', null); setView('vac')"); await chef.wait_for_timeout(400)

        # --- 1. Reihenfolge ab Werk: Wichtigkeit, dann Zeitpunkt der Anfrage
        check(await chef.input_value('#vfSort') == 'prio' and await chef.input_value('#vfWho') == '', "Ab Werk: „Wichtigste zuerst“ und alle Mitarbeiter")
        o = await order(chef)
        check(o == ['r3', 'r2', 'r5', 'r1', 'r4', 'r8'], f"Noch zu bearbeiten: sehr wichtig, wichtig (ältere Anfrage zuerst), dann normal nach Anfragezeitpunkt {o}")
        check(await chef.evaluate("[...document.querySelectorAll('#vSide > *')].map(e => e.id).indexOf('vacFilt') < [...document.querySelectorAll('#vSide > *')].map(e => e.id).indexOf('vsNeu')"), "Filter steht über „Noch zu bearbeiten“")

        # --- 2. Farben: rot nur wichtig/sehr wichtig, Unterbesetzung als oranges Schild
        imp = sorted(await chef.evaluate("[...document.querySelectorAll('#vSide .vrow.vimp')].map(e => e.dataset.id)"))
        check(imp == ['r2', 'r3', 'r5'], f"Rot nur offene Anträge mit „wichtig“/„sehr wichtig“ {imp}")
        und = sorted(await chef.evaluate("[...document.querySelectorAll('#vSide .vrow')].filter(e => e.querySelector('.vb-under')).map(e => e.dataset.id)"))
        check(und == ['r2', 'r4'], f"Unterbesetzt (W2: Bert + Dora gleichzeitig): oranges Schild {und}")
        st = await chef.evaluate("(() => { const r = document.querySelector('#vsNeu .vrow[data-id=r4]'), c = getComputedStyle(r); return [c.borderLeftColor, getComputedStyle(r.querySelector('.vb-under')).backgroundColor]; })()")
        check(st[0] == 'rgb(224, 160, 48)' and st[1] == 'rgb(255, 240, 220)', f"Normaler unterbesetzter Antrag: gelb mit orangem Schild, nicht rot {st}")
        st2 = await chef.evaluate("getComputedStyle(document.querySelector('#vsNeu .vrow[data-id=r3]')).borderLeftColor")
        check(st2 == 'rgb(192, 57, 43)', f"Sehr wichtiger Antrag: roter Rand {st2}")
        check(await chef.locator('#vsSeen .vrow[data-id=r7].vimp').count() == 0 and await chef.locator('#vsDec .vrow[data-id=r6].vimp').count() == 0, "Angesehene normale und entschiedene Anträge nicht rot")
        check(await chef.locator('.vb-red').count() == 0, "Altes rotes Unterbesetzt-Schild gibt es nicht mehr")

        # --- 3. Sortieren
        async def sort(v):
            await chef.select_option('#vfSort', v); await chef.wait_for_timeout(300)
        await sort('reqOld'); o = await order(chef)
        check(o == ['r1', 'r4', 'r2', 'r3', 'r5', 'r8'], f"Anfrage eingereicht: älteste zuerst {o}")
        await sort('reqNew'); o = await order(chef)
        check(o == ['r8', 'r5', 'r3', 'r2', 'r4', 'r1'], f"Anfrage eingereicht: neueste zuerst {o}")
        await sort('fromOld'); o = await order(chef)
        check(o == ['r1', 'r4', 'r2', 'r3', 'r5', 'r8'], f"Urlaubsbeginn: frühester zuerst (gleicher Beginn → ältere Anfrage) {o}")
        await sort('fromNew'); o = await order(chef)
        check(o == ['r8', 'r5', 'r3', 'r4', 'r2', 'r1'], f"Urlaubsbeginn: spätester zuerst {o}")
        await sort('imp'); o = await order(chef)
        check(o == ['r3', 'r2', 'r5'] and await chef.locator('#vsSeen .vrow').count() == 0 and await chef.locator('#vsDec .vrow').count() == 0, f"Nur wichtige (auch in den anderen Listen) {o}")
        check(await chef.locator('#vfOn').count() == 1 and 'nur wichtige' in await chef.inner_text('#vfOn'), "Hinweis „Gefiltert: nur wichtige“")
        check('Keine passenden Anträge' in await chef.inner_text('#vsSeen'), "Leere Liste: „Keine passenden Anträge.“")
        await sort('under'); o = await order(chef)
        check(o == ['r2', 'r4'], f"Nur unterbesetzte {o}")
        await sort('prio')
        check(await chef.locator('#vfOn').count() == 0, "Ohne Filter kein Hinweis")

        # --- 4. Mitarbeiter-Filter (alle Listen), kombinierbar
        opts = await chef.evaluate("[...document.querySelectorAll('#vfWho option')].map(o => o.value)")
        check(opts[0] == '' and sorted(opts[1:]) == sorted(['Anna Beispiel', 'Bert Muster', 'Cleo Probe', 'Dora Test', '<img src=x onerror=window.__h=1>']), f"Auswahl: alle Mitarbeiter einzeln {opts}")
        await chef.select_option('#vfWho', 'Bert Muster'); await chef.wait_for_timeout(300)
        check(await order(chef) == ['r2'] and await order(chef, '#vsDec') == ['r6'] and await chef.locator('#vsSeen .vrow').count() == 0, "Nur Bert: nur seine Anträge in allen Listen")
        check('nur Bert Muster' in await chef.inner_text('#vfOn'), "Hinweis nennt den Mitarbeiter")
        check(await chef.locator(".vch:has-text('Anna Beispiel')").count() > 0 or await chef.evaluate(f"vacMonth = firstOfMonth(new Date('{W(0)}T12:00')); render(); document.querySelectorAll('.vch').length > 0"), "Kalender zeigt weiter alle")
        await chef.wait_for_timeout(200)
        check(await chef.locator(".vch:has-text('Anna Beispiel')").count() > 0, "Kalender: auch Anna sichtbar, obwohl nach Bert gefiltert")
        await chef.select_option('#vfWho', 'Anna Beispiel'); await sort('imp')
        check(await order(chef) == ['r5'], "Kombiniert: Anna + nur wichtige")
        await sort('reqOld')
        check(await order(chef) == ['r1', 'r5'], "Kombiniert: Anna + Anfrage älteste zuerst")
        await chef.click('#vfReset'); await chef.wait_for_timeout(300)
        check(await chef.input_value('#vfWho') == '' and await chef.input_value('#vfSort') == 'prio' and len(await order(chef)) == 6, "„Alle zeigen“ hebt beide Filter auf")
        # Merken: Reihenfolge ja, Mitarbeiter nein
        await sort('fromNew'); await chef.select_option('#vfWho', 'Dora Test'); await chef.wait_for_timeout(300)
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200); await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(300)
        check(await chef.input_value('#vfSort') == 'fromNew' and await chef.input_value('#vfWho') == '', "Reiter verlassen: Reihenfolge gemerkt, Mitarbeiter-Filter wieder „Alle“")
        check(await chef.evaluate("localStorage.getItem('la_vacSort')") == 'fromNew', "Reihenfolge ist am PC gespeichert (bleibt nach Neustart)")
        await sort('prio')
        check(await chef.evaluate("window.__h") is None and await chef.locator('#vSide img[src=x]').count() == 0, "HTML-Schutz (Name in Liste und Filter)")
        await chef.evaluate("vacSetRaw(v => { v.reqs.find(r => r.id === 'r1').prio = 'dringend'; })"); await chef.wait_for_timeout(500)
        o = await order(chef)
        check(o[:2] == ['r1', 'r3'], f"Wichtigkeit geändert → sofort neu sortiert (beide sehr wichtig, r1 früher angefragt) {o}")

        # --- 5. Mitarbeiter-PC: keine Filter, keine Hervorhebung
        await sync(wawi); await wawi.evaluate("setView('vac')"); await wawi.wait_for_timeout(300)
        await wawi.evaluate("vacLogin('Dora Test')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#vacFilt').count() == 0 and await wawi.locator('.vrow.vimp, .vb-under').count() == 0, "Mitarbeiter-PC: kein Filter, keine Hervorhebung")

        # --- 6. Fenster: ✕ oben rechts schließt, Ziehen geht weiter
        await chef.click("#vsNeu .vrow[data-id=r3]"); await chef.wait_for_timeout(300)
        hb = await chef.locator('#dlgH').bounding_box(); xb = await chef.locator('#dlgX').bounding_box()
        check(xb and xb['x'] + xb['width'] > hb['x'] + hb['width'] - 20 and 'verschieben' not in await chef.inner_text('#dlgH') and await chef.evaluate("getComputedStyle(document.getElementById('dlgH'), '::after').content") in ('none', 'normal', ''), f"✕ oben rechts, kein „verschieben“ mehr")
        check(await chef.get_attribute('#dlgX', 'title') == 'Fenster schließen (Esc)' and await chef.evaluate("getComputedStyle(document.getElementById('dlgX'), '::before').content") == '"✕"', "✕ mit Hinweistext")
        b0 = await chef.locator('#dlg').bounding_box()
        await chef.mouse.move(hb['x'] + 40, hb['y'] + hb['height'] / 2); await chef.mouse.down()
        for i in range(1, 11): await chef.mouse.move(hb['x'] + 40 - 20 * i, hb['y'] + hb['height'] / 2 + 5 * i)
        await chef.mouse.up(); await chef.wait_for_timeout(150)
        b1 = await chef.locator('#dlg').bounding_box()
        check(abs(b1['x'] - b0['x'] + 200) < 3 and abs(b1['y'] - b0['y'] - 50) < 3, "Leiste ziehen verschiebt weiterhin")
        await chef.mouse.move(xb['x'] - 200 + xb['width'] / 2, xb['y'] + 50 + xb['height'] / 2); await chef.mouse.down(); await chef.mouse.move(xb['x'] - 300, xb['y'] + 80); await chef.mouse.up(); await chef.wait_for_timeout(150)
        b2 = await chef.locator('#dlg').bounding_box()
        check(abs(b2['x'] - b1['x']) < 1 and await chef.evaluate("document.getElementById('dlg').open"), "Ziehen am ✕ verschiebt nicht (und schließt beim Wegziehen nicht)")
        await chef.click('#dlgX'); await chef.wait_for_timeout(200)
        check(not await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("getComputedStyle(document.getElementById('dlgShade')).display") == 'none', "Klick auf ✕ schließt das Fenster")
        check(await chef.evaluate("vacStatus(VC().reqs.find(r => r.id === 'r3'))") == 'neu', "✕ ändert nichts am Antrag")
        await chef.evaluate("alertBox('Test', 'Hallo')"); await chef.wait_for_timeout(150)
        check(await chef.locator('#dlgX').count() == 1, "✕ auch in anderen Fenstern")
        await chef.click('#dlgX'); await chef.wait_for_timeout(150)
        await chef.evaluate("setView('cal')"); await chef.evaluate("addEvent(today())"); await chef.wait_for_timeout(300)
        await chef.fill('#evTitle', 'Nicht speichern'); await chef.click('#dlgX'); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("!data.events.some(e => e.title === 'Nicht speichern')"), "✕ bei „Neuer Termin“: schließt ohne zu speichern")

        # --- 7. Anleitung
        await chef.evaluate("openGuide('vac')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('Sortieren & Filtern' in g and 'Zeitpunkt der Anfrage' in g and 'oranges Schild' in g, "Anleitung Urlaubsplanung: Reihenfolge, Farben, Sortieren & Filtern")
        await chef.evaluate("openGuide('start')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('✕' in g and '„✥ verschieben“' not in g, "Anleitung Fenster: ✕ statt „verschieben“")
        await chef.fill('#guideQ', 'filtern mitarbeiter'); await chef.wait_for_timeout(400)
        check('Anträge entscheiden' in await chef.inner_text('#gBody'), "Anleitung: Suche findet „filtern mitarbeiter“")
        await chef.evaluate("lsSet('vacSort', null)")

        print('ERRS', errs)
        check(not errs, "Keine JavaScript-Fehler")
        await chef.evaluate("openGuide('start')")
        await b.close()
        print('FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
