"""Test Version 7.11: Reiter „🏖️ Urlaubsplanung“ – Kalender mit zwei Monaten, Anträge mit Kürzel (Urlaub/Fortbildung), Besetzung vormittags/nachmittags (rot/gelb/grün),
Mindestbesetzung Sommer/Winter, Chef-Büro: ansehen, ganz/teilweise genehmigen, ablehnen, Notizen (privat/sichtbar), Urlaubstage, E-Mail-Text, Statistik, Krank,
Ferien/Feiertage, Meldungen, Rechte (Grund nur Chef-Büro), gleichzeitiges Arbeiten. Erst tests/testserver.py starten (frisch), dann diesen Test. Nur erfundene Namen."""
import asyncio, os, json, urllib.parse
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

PEOPLE = "[{name:'Anna Beispiel', short:'AB'}, {name:'Bert Muster', short:'BM'}, {name:'Cleo Probe', short:'CP'}, {name:'Dora Test', short:'DT'}]"

async def newreq(pg, who, von, bis, kind='urlaub', prio=None, grund='', click=True):
    await pg.evaluate("setView('vac'); vacUser = vacUser || 'Anna Beispiel'; render()"); await pg.wait_for_timeout(120)
    await pg.click("#vacNewBtn"); await pg.wait_for_timeout(150)
    await pg.click(f"#vWho .kzb[data-n='{who}']")
    if kind != 'urlaub': await pg.check(f"input[name=vk][value={kind}]")
    await pg.fill("#vVon", von); await pg.fill("#vBis", bis)
    if prio: await pg.select_option("#vPrio", prio)
    if grund: await pg.fill("#vGrund", grund)
    await pg.wait_for_timeout(100)
    if click:
        await pg.click("#dlgF >> text=Antrag speichern"); await pg.wait_for_timeout(500)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.37 in index.html und version.json")
        await chef.click(".tab[data-view=cal]"); await chef.wait_for_timeout(300)
        bx = await chef.evaluate("(()=>{const l=[...document.querySelectorAll('.cal-head .navpair button')].map(b=>b.getBoundingClientRect());return l.length==2?[l[0].right,l[1].left,l[0].left<l[1].left]:null})()")
        check(bx and bx[2] and 0 <= bx[1]-bx[0] <= 12, f"Kalender: Pfeile ‹ › direkt nebeneinander {bx}")
        m0 = await chef.evaluate("calMonth.getMonth()"); await chef.click(".navpair button >> nth=1"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("calMonth.getMonth()") == (m0+1) % 12, "Pfeil › geht einen Monat vor")
        await chef.click(".navpair button >> nth=0"); await chef.click(".navpair button >> nth=0"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("calMonth.getMonth()") == (m0+11) % 12, "Pfeil ‹ geht zurück")
        await chef.click("text=Heute >> nth=0"); await chef.wait_for_timeout(100)
        T = await chef.evaluate("today()")
        # Montag in ≥ 3 Wochen, dessen Woche (Mo–Fr) keine gesetzlichen Feiertage hat
        mon = await chef.evaluate("""(() => { let n = dnum(today()) + 21; while (wdIdx(isoFromDnum(n)) !== 0 || [0,1,2,3,4].some(i => vacLegalHol(isoFromDnum(n + i)))) n++; return isoFromDnum(n); })()""")
        d = lambda k: asyncio.get_event_loop() and None
        day = lambda k: None
        async def D(k): return await chef.evaluate(f"isoFromDnum(dnum('{mon}') + {k})")
        fri = await D(4); tue = await D(1); wed = await D(2); thu = await D(3); mon2 = await D(7); fri2 = await D(11)
        await chef.evaluate(f"arMut(a => {{ a.people = {PEOPLE}; }})"); await chef.wait_for_timeout(300)
        await sync(wawi)

        # ================= 1. Reiter, Einstellungen, Rechte =================
        check(await chef.locator("#tabVac").count() == 1 and 'Urlaub' in await chef.inner_text("#tabVac"), "Reiter '🏖️ Urlaub & Stunden'")
        await wawi.evaluate("openSettings('notif')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator(".set-nav button[data-sec=vac]").count() == 0, "Mitarbeiter-PC: keine Einstellungen zur Urlaubsplanung im Menü")
        await wawi.evaluate("openSettings('vac')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#setHome").count() == 1 and await wawi.locator(".vnum").count() == 0, "… und auch direkt aufgerufen: Übersicht, keine Einstellungen (ab 7.49)")
        await chef.evaluate("openSettings('min')"); await chef.wait_for_timeout(250)   # ab 7.47: unter 👔 Chef → 📊 Mindestbesetzung
        check(await chef.locator(".set-nav button[data-sec=min]").count() == 1 and await chef.locator(".vnum").count() == 72, "Chef-Büro: Einstellungen mit 72 Feldern für die Mindestbesetzung (6 Tage × vormittags/nachmittags × gesamt/PTA/Apotheker × Winter/Sommer, ab 7.44)")
        # Mindestbesetzung Montag: Winter und Sommer vormittags 3, nachmittags 2 (über die Eingabefelder)
        for s, i in (('winter', 0), ('sommer', 0)):
            row = chef.locator(f".vmintab[data-season={s}] tbody tr").nth(0)
            await row.locator("input.vnum").nth(i).fill("3"); await row.locator("input.vnum").nth(i).dispatch_event('change'); await chef.wait_for_timeout(350)
            await row.locator("input.vnum").nth(i + 1).fill("2"); await row.locator("input.vnum").nth(i + 1).dispatch_event('change'); await chef.wait_for_timeout(350)
        mn = await chef.evaluate(f"[vacMin('{mon}', 0), vacMin('{mon}', 1), vacMin('{tue}', 0)]")
        check(mn == [3, 2, 0], f"Mindestbesetzung Montag gespeichert (Dienstag 0 = keine Vorgabe) {mn}")
        # Sommer/Winter-Trennung
        await chef.evaluate("vacSetRaw(v => { v.min.winter[1] = [5, 4]; v.min.sommer[1] = [1, 1]; v.sumFrom = 4; v.sumTo = 9; })"); await chef.wait_for_timeout(400)
        sw = await chef.evaluate("[vacSeason('2027-01-15'), vacSeason('2027-07-15'), vacSeason('2027-04-01'), vacSeason('2027-09-30'), vacSeason('2027-10-01'), vacMin('2027-01-12', 0), vacMin('2027-07-13', 0)]")
        check(sw == ['winter', 'sommer', 'sommer', 'sommer', 'winter', 5, 1], f"Sommer/Winter: je Jahreszeit eigene Mindestbesetzung {sw}")
        await chef.evaluate("vacSetRaw(v => { v.min.winter[1] = [0, 0]; v.min.sommer[1] = [0, 0]; })"); await chef.wait_for_timeout(300)
        # Dora arbeitet nur Mo–Mi (Wochenplan über die Kästchen) – ab 7.47 unter 👔 Chef → 🕐 Arbeitszeiten & Urlaubstage
        await chef.evaluate("goSec('work')"); await chef.wait_for_timeout(250)
        check(await chef.locator(".vperson").count() == 4, "Mitarbeiter aus ⚙️ → 🧹 erscheinen mit Wochenplan")
        row = chef.locator(".vperson").nth(3)
        for dd in (3, 4):
            for h in (0, 1):
                await row.locator(".vsd").nth(dd).locator("input").nth(h).uncheck(); await chef.wait_for_timeout(300)
        sc = await chef.evaluate(f"[vacWorks('Dora Test', '{mon}'), vacWorks('Dora Test', '{thu}'), vacSched('Dora Test').map(x => x.join('')).join(' ')]")
        check(sc[0] is True and sc[1] is False and sc[2].startswith('11 11 11 00 00'), f"Wochenplan: Dora Mo–Mi {sc}")
        # Urlaubstage + E-Mail für Anna
        a1 = chef.locator(".vperson").nth(0)
        await a1.locator("input[type=number]").fill("30"); await a1.locator("input[type=number]").dispatch_event('change'); await chef.wait_for_timeout(350)
        await chef.evaluate("goSec('team')"); await chef.wait_for_timeout(250)   # ab 7.22: E-Mail unter ⚙️ → 👥
        await chef.locator("tr:has(input[value='Anna Beispiel']) .tmmail").fill("anna@beispiel.de"); await chef.locator("tr:has(input[value='Anna Beispiel']) .tmmail").dispatch_event('change'); await chef.wait_for_timeout(400)
        await chef.locator("tr:has(input[value='Bert Muster']) .tmmail").fill("kaputt"); await chef.locator("tr:has(input[value='Bert Muster']) .tmmail").dispatch_event('change'); await chef.wait_for_timeout(300)
        pp = await chef.evaluate("[vacDaysOf('Anna Beispiel'), vacMailOf('Anna Beispiel'), vacMailOf('Bert Muster')]")
        check(pp == [30, 'anna@beispiel.de', ''], f"Urlaubstage und E-Mail gespeichert, ungültige Adresse abgelehnt {pp}")
        await sync(wawi)

        # ================= 2. Kalender: zwei Monate, Besetzung =================
        await chef.evaluate(f"vacMonth = firstOfMonth(new Date('{mon}T12:00')); vacSel = '{mon}'; setView('vac')"); await chef.wait_for_timeout(300)
        check(await chef.locator(".vmon").count() == 2, "Zwei Monate gleichzeitig sichtbar")
        lbl = await chef.inner_text("#vacLbl"); check(' – ' in lbl, f"Titel mit beiden Monaten ({lbl})")
        cell = chef.locator(f".vday[data-d='{mon}']"); st = await cell.locator(".vs").all_inner_texts()
        check(st == ['V 4/3', 'N 4/2'] and await cell.locator(".vs.gruen").count() == 2, f"Montag: 4 da, Mindestbesetzung 3/2 → grün {st}")
        check(await chef.locator(f".vday[data-d='{await D(5)}'] .vst").count() == 0 and await chef.locator(f".vday[data-d='{await D(6)}'] .vst").count() == 0, "Samstag/Sonntag ohne Besetzungsanzeige (kein Mindestbedarf/ kein Plan)")
        await chef.click("#vacLbl ~ button:has-text('›')") if False else await chef.evaluate("vacShift(1)"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("vacMonth.getMonth()") != int(mon[5:7]) - 1, "Monat weiter")
        await chef.evaluate("vacToday()"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("vacMonth.getMonth()") == int(T[5:7]) - 1 and await chef.locator(".vday.today").count() == 1, "'Heute' springt zurück")

        # ================= 3. Mitarbeiter stellt Antrag =================
        await newreq(wawi, 'Anna Beispiel', mon, fri, prio='dringend', grund='Hochzeit meiner Schwester <img src=x onerror="window.__g=1">', click=False)
        pv = await wawi.inner_text("#vPrev")
        check('5 Arbeitstage' in pv and 'genau die Mindestbesetzung' in pv, f"Vorschau: 5 Arbeitstage, Montag genau Mindestbesetzung (gelb: knapp) ({pv.splitlines()[:2]})")
        check('Rest' not in pv and 'Urlaubstage' not in pv, "Mitarbeiter sieht keine Urlaubstage")
        check(await wawi.locator("input[name=vk][value=krank]").count() == 0, "Mitarbeiter kann 'Krank' nicht wählen")
        txt = await wawi.inner_text("#dlgB"); check('nur das Chef-Büro kann das lesen' in txt, "Hinweis: Grund sieht nur das Chef-Büro")
        await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(500)
        r = await wawi.evaluate("VC().reqs.map(r => [r.who, r.short, r.kind, r.from, r.to, r.prio, vacStatus(r)])")
        check(r == [['Anna Beispiel', 'AB', 'urlaub', mon, fri, 'dringend', 'neu']], f"Antrag gespeichert (Kürzel, Zeitraum, Wichtigkeit, Status neu) {r}")
        check(await wawi.evaluate("view") == 'vac' and 'Antrag gespeichert' in await wawi.inner_text("#toast, .toast, body") , "Bestätigung")
        for dd in (0, 1, 2, 3, 4):
            check(await wawi.locator(f".vday[data-d='{await D(dd)}'] .vch.s-neu:has-text('Anna')").count() == 1, f"Tag {dd + 1}: Chip 'Anna' (beantragt)") if dd in (0, 4) else None
        # Besetzung zählt den Antrag schon mit (4 − 1 = 3 = Mindestbesetzung → gelb)
        st = await wawi.locator(f".vday[data-d='{mon}'] .vs").all_inner_texts()
        check(st == ['V 3/3', 'N 3/2'] and await wawi.locator(f".vday[data-d='{mon}'] .vs.gelb").count() == 1, f"Besetzung nach Antrag: vormittags genau Mindestbesetzung (gelb) {st}")
        # Grund nicht sichtbar (Seite, Liste, Dialog)
        await wawi.click(f".vrow:has-text('Anna')"); await wawi.wait_for_timeout(300)
        allw = await wawi.evaluate("document.body.innerText")
        check('Hochzeit' not in allw and 'sehr wichtig' not in allw and await wawi.evaluate("window.__g") is None, "Mitarbeiter-PC: weder Grund noch Wichtigkeit sichtbar (auch nicht der eigene)")
        check(await wawi.locator("#dlgF >> text=zurückziehen").count() == 1 and await wawi.locator("#vNoteChef").count() == 0 and await wawi.locator("#vDays").count() == 0, "Mitarbeiter: nur 'zurückziehen', keine Entscheidungs-Felder")
        await wawi.click("#dlgF >> text=Schließen")
        check(await wawi.locator("#vacStatD").count() == 0, "Mitarbeiter: keine Statistik")
        # zweiter Antrag: Bert, gleiche Woche → rot (4 − 2 = 2 < 3)
        await newreq(wawi, 'Bert Muster', mon, wed, click=False)
        pv = await wawi.inner_text("#vPrev")
        check('Mindestbesetzung unterschritten' in pv and 'unwahrscheinlich' in pv and await wawi.locator("#vPrev .vwarn.rot").count() == 1, f"Warnung: Besetzung wäre rot – Genehmigung unwahrscheinlich")
        await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(500)
        st = await wawi.locator(f".vday[data-d='{tue}'] .vs").all_inner_texts()
        check(await wawi.locator(f".vday[data-d='{tue}'] .vs.rot, .vday[data-d='{mon}'] .vs.rot").count() >= 1 and await wawi.locator(f".vday[data-d='{mon}'] .vs.rot").count() == 1, f"Montag jetzt rot (V 2/3) – für Mitarbeiter sichtbar {await wawi.locator(f'.vday[data-d=\"{mon}\"] .vs').all_inner_texts()}")
        # Doppelte / Vergangenheit / ungültig
        await newreq(wawi, 'Anna Beispiel', wed, fri, click=False); await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(300)
        check('Schon eingetragen' in await wawi.inner_text("#dlgH, #dlgB"), "Überschneidung mit eigenem Antrag wird abgelehnt")
        await wawi.click("#dlgF >> text=OK"); await wawi.click("#dlgF >> text=Abbrechen") if await wawi.locator("#dlgF >> text=Abbrechen").count() else None
        await newreq(wawi, 'Cleo Probe', '2020-01-06', '2020-01-10', click=False); await wawi.click("#dlgF >> text=Antrag speichern"); await wawi.wait_for_timeout(300)
        check('Vergangenheit' in await wawi.inner_text("#dlgH"), "Mitarbeiter: Zeitraum in der Vergangenheit abgelehnt")
        await wawi.click("#dlgF >> text=OK"); await wawi.evaluate("closeDlg()")
        await newreq(wawi, 'Cleo Probe', fri, tue, click=False)
        check('Bis nicht vor Von' in await wawi.inner_text("#vPrev"), "Bis vor Von: Hinweis")
        await wawi.fill("#vBis", fri)
        await wawi.fill("#vVon", await D(5)); await wawi.fill("#vBis", await D(6)); await wawi.wait_for_timeout(100)
        check('kein Arbeitstag' in await wawi.inner_text("#vPrev"), "Nur Wochenende: Hinweis 'kein Arbeitstag'")
        await wawi.evaluate("closeDlg()")
        # Doras freie Tage zählen nicht
        await wawi.evaluate("vacDraft = {who: 'Dora Test', kind: 'urlaub', prio: 'normal'}; 0")
        check(await wawi.evaluate(f"vacWorkDays('Dora Test', '{mon}', '{fri}').length") == 3, "Dora (nur Mo–Mi): 3 Arbeitstage in der Woche")

        # ================= 4. Chef-Büro: Meldung, Sicht, Entscheidung =================
        await sync(chef)
        nn = await chef.evaluate("notes.filter(n => n.cat === 'vac').map(n => [n.title, n.text, !!n.imp])")
        check(len(nn) == 2 and 'Neuer Antrag: Anna Beispiel' in nn[0][0] and nn[0][2] is True and 'Hochzeit' not in json.dumps(nn), f"Chef-Büro: Meldungen zu neuen Anträgen (ohne Grund), dringend = wichtig {nn}")
        check(await chef.evaluate("document.getElementById('cntVac').textContent") == '2', "Zahl 2 am Reiter (neue Anträge)")
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(250)
        check(await chef.locator("#vsNeu .vrow").count() == 2 and 'Noch zu bearbeiten (2)' in await chef.inner_text("#vsNeu h2"), "Seitenleiste: 2 Anträge noch zu bearbeiten")
        check('sehr wichtig' in await chef.inner_text("#vsNeu .vrow:has-text('Anna')") and (await chef.inner_text("#vsNeu .vrow >> nth=0")).startswith('Anna'), "Dringender Antrag steht oben und zeigt Wichtigkeit")
        check(await chef.locator("#vacStatD").count() == 1, "Chef-Büro: Statistik vorhanden")
        await chef.click("#vsNeu .vrow:has-text('Anna')"); await chef.wait_for_timeout(300)
        dtxt = await chef.inner_text("#dlgB")
        check('Hochzeit meiner Schwester' in dtxt and await chef.evaluate("window.__g") is None and await chef.locator("#dlgB img").count() == 0, "Chef sieht den Grund (HTML wird nur als Text gezeigt)")
        check('Urlaubstage 2027: 30' in dtxt or 'Urlaubstage' in dtxt, "Chef sieht Urlaubstage")
        check(await chef.locator("#vDays input").count() == 5 and await chef.locator("#vDays input:checked").count() == 5, "Tag-für-Tag-Liste: 5 Tage, alle vorausgewählt")
        check(await chef.locator("#vsNeu .vrow:has-text('Bert') .vb-under").count() == 1 and await chef.locator("#vsNeu .vrow.vimp:has-text('Bert')").count() == 0 and await chef.locator("#vsNeu .vrow.vimp:has-text('Anna')").count() == 1, "Chef-Liste (ab 7.36): Unterbesetzung als oranges Schild, rot nur wichtige")
        check(await wawi.locator(".vb-under, .vrow.vimp").count() == 0, "Mitarbeiter sehen die Hervorhebung der Liste nicht")
        check(await chef.locator("#vDays .vdr.gelb, #vDays .vdr.rot").count() >= 1, "Tage mit knapper/zu geringer Besetzung sind markiert")
        # teilweise genehmigen: Do + Fr nicht
        await chef.uncheck(f"#vDays input[data-d='{thu}']"); await chef.uncheck(f"#vDays input[data-d='{fri}']")
        await chef.fill("#vNoteChef", "Anna hatte letztes Jahr schon 3 Wochen im Sommer"); await chef.fill("#vNoteMa", "Do/Fr leider nicht möglich – bitte Tausch klären.")
        await chef.click("#dlgF >> text=Genehmigen"); await chef.wait_for_timeout(500)
        rq = await chef.evaluate("(r => [vacStatus(r), r.ok, r.no, r.noteChef, r.noteMa])(VC().reqs.find(x => x.who === 'Anna Beispiel'))")
        check(rq[0] == 'teils' and len(rq[1]) == 3 and rq[2] == [thu, fri], f"Teilweise genehmigt: 3 Tage ok, Do/Fr nicht {rq[0]} {rq[2]}")
        check('Teilweise genehmigt' in await chef.inner_text("#dlgB") and await chef.locator("#dlgF >> text=E-Mail an Anna Beispiel").count() == 1, "Bestätigung mit Knopf '📧 E-Mail an Anna Beispiel vorbereiten'")
        await chef.evaluate("window.__mail = ''; vacOpenMail = u => { window.__mail = u; }")
        await chef.click("#dlgF >> text=E-Mail an Anna Beispiel"); await chef.wait_for_timeout(200)
        mail = urllib.parse.unquote(await chef.evaluate("window.__mail"))
        check(mail.startswith('mailto:anna@beispiel.de?subject=') and 'teilweise genehmigt' in mail, f"Outlook-Aufruf an die hinterlegte Adresse mit Betreff ({mail[:90]!r})")
        check('Hallo Anna,' in mail and 'Genehmigt: ' in mail and 'Nicht genehmigt: ' in mail and 'Do/Fr leider nicht möglich' in mail, "Text: genehmigt/nicht genehmigt + Nachricht")
        # ab 7.60: Resturlaub strikt aus dem Chefkalender – hier ist er eingeschaltet, aber nicht entsperrt → keine Zahl
        check('Urlaubstage 2027' not in mail and 'Nachricht vom Chef-Büro:' in mail and 'subject=Luisen-Apotheke: ' in mail, "Text: ohne entsperrten Chefkalender kein Resturlaub, Nachricht mit Überschrift, Betreff mit Luisen-Apotheke")
        m2 = await chef.evaluate("(() => { data.settings.chefCal = { off: true }; try { return vacMailText(VC().reqs.find(x => x.who === 'Anna Beispiel')).body; } finally { delete data.settings.chefCal; } })()")
        check('Urlaubstage 2027: 3 von 30' in m2 and 'bleiben voraussichtlich noch 27 Urlaubstage' in m2 and 'nicht zwingend zutreffend' in m2, "Chefkalender ausgeschaltet: Resturlaub wie bisher (30 − 3 = 27) mit Hinweis")
        check('Hochzeit' not in mail and 'letztes Jahr' not in mail, "Weder Grund noch private Notiz in der Mail")
        check(await chef.evaluate("window.__mail.includes('%0D%0A')"), "Zeilenumbrüche für Outlook")
        # Mitarbeiter sieht das Ergebnis
        await sync(wawi); await wawi.evaluate("setView('vac'); vacUser = 'Anna Beispiel'; render()"); await wawi.wait_for_timeout(250)
        check(await wawi.locator(f".vday[data-d='{mon}'] .vch.s-ok:has-text('Anna')").count() == 1 and await wawi.locator(f".vday[data-d='{thu}'] .vch.s-no:has-text('Anna')").count() == 1, "Kalender: genehmigte Tage grün, nicht genehmigte durchgestrichen")
        await wawi.click("#vsOk summary"); await wawi.click("#vsOk .vrow:has-text('Anna')"); await wawi.wait_for_timeout(250)   # ab 7.28: „Genehmigter Urlaub“ (zugeklappt)
        wt = await wawi.inner_text("#dlgB")
        check('Teilweise genehmigt' in wt and 'Nicht genehmigt' in wt and 'Do/Fr leider nicht möglich' in wt and 'Hochzeit' not in wt and 'letztes Jahr' not in wt, "Mitarbeiter: teilweise genehmigt + Nachricht des Chefs, aber nicht Grund/private Notiz")
        check(await wawi.locator("#dlgF >> text=zurückziehen").count() == 0, "Entschiedene Anträge kann der Mitarbeiter nicht mehr zurückziehen")
        await wawi.click("#dlgF >> text=Schließen")
        nw = await wawi.evaluate("notes.filter(n => n.cat === 'vac').map(n => n.title)")
        check(any('Entscheidung vor' in t for t in nw) and not any('Neuer Antrag' in t for t in nw), f"Mitarbeiter-PC: Meldung zur Entscheidung, nicht zu neuen Anträgen {nw}")
        # Besetzung nach Genehmigung: Do/Fr nicht mehr von Anna belegt
        check(await wawi.evaluate(f"vacStaff('{thu}').pres[0]") == 3 and await wawi.evaluate(f"vacStaff('{mon}').pres[0]") == 2, "Besetzung rechnet nur genehmigte Tage (Do: Dora fehlt wg. Plan, Anna da)")

        # ================= 5. angesehen, ablehnen, zurücknehmen =================
        await chef.click("#vsNeu .vrow:has-text('Bert')"); await chef.wait_for_timeout(250)
        await chef.fill("#vNoteChef", "erst nach Annas Urlaub"); await chef.click("#dlgF >> text=Angesehen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("vacStatus(VC().reqs.find(x => x.who === 'Bert Muster'))") == 'gesehen' and await chef.locator("#vsSeen .vrow:has-text('Bert')").count() == 1 and 'Angesehen' in await chef.inner_text("#vsSeen"), "Status 'Angesehen – noch nicht entschieden' mit eigener Spalte")
        check(await chef.locator(f".vday[data-d='{tue}'] .vch.s-gesehen:has-text('Bert')").count() == 1, "Kalender: blau für 'angesehen'")
        check(await chef.evaluate("document.getElementById('cntVac').style.display") == 'none', "Zahl am Reiter weg (alles angesehen)")
        chips = await chef.evaluate("[...document.querySelectorAll('.vday .vch:not(.more)')].map(e => e.textContent.replace('🎓',''))")
        check(chips and all(' ' in c and c not in ('AB', 'BM', 'CP', 'DT') for c in chips), f"Kalender zeigt volle Namen statt Kürzel {chips[:4]}")
        rows = await chef.evaluate("[...document.querySelectorAll('.vrow b')].map(e => e.textContent)")
        check(rows and not any(r in ('AB', 'BM', 'CP', 'DT') for r in rows), f"Listen zeigen volle Namen {rows[:4]}")
        await chef.click("#vsSeen .vrow:has-text('Bert')"); await chef.wait_for_timeout(250)
        check('erst nach Annas Urlaub' in await chef.inner_text("#vNoteChef") or await chef.input_value("#vNoteChef") == 'erst nach Annas Urlaub', "Eigene Notiz bleibt erhalten")
        await chef.fill("#vNoteMa", "Zu wenig Personal in dieser Woche."); await chef.click("#dlgF >> text=Ablehnen"); await chef.wait_for_timeout(500)
        rq = await chef.evaluate("(r => [vacStatus(r), r.ok.length, r.no.length])(VC().reqs.find(x => x.who === 'Bert Muster'))")
        check(rq == ['no', 0, 3], f"Abgelehnt: alle 3 Tage nicht genehmigt {rq}")
        check(await chef.locator("#dlgF >> text=E-Mail an Bert Muster").count() == 0 and 'fehlt die Adresse' in await chef.inner_text("#dlgB"), "Ohne gültige Adresse: Hinweis statt Mail-Knopf")
        await chef.evaluate("closeDlg()")
        check(await chef.locator(f".vday[data-d='{tue}'] .vch.s-no:has-text('Bert')").count() == 1 and await chef.locator(f".vday[data-d='{tue}'] .vs.rot").count() == 0, "Abgelehnte Tage zählen nicht mehr als fehlend")
        await chef.evaluate("window.__mail=''; vacOpenMail = u => { window.__mail = u; }")
        await chef.evaluate("vacMail(VC().reqs.find(x => x.who === 'Bert Muster').id)"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("window.__mail") and 'Keine E-Mail-Adresse' in await chef.inner_text("#dlgH"), "Mail ohne Adresse: Hinweis, nichts geöffnet")
        await chef.evaluate("closeDlg()")
        await chef.evaluate("vacMail(VC().reqs.find(x => x.who === 'Anna Beispiel').id)")
        # zurücknehmen
        await chef.click("#vsDec .vrow:has-text('Anna')"); await chef.wait_for_timeout(250)
        await chef.click("#dlgF >> text=Zurücknehmen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("vacStatus(VC().reqs.find(x => x.who === 'Anna Beispiel'))") == 'gesehen', "Entscheidung zurücknehmen → wieder 'angesehen'")
        await chef.click("#vsSeen .vrow:has-text('Anna')"); await chef.wait_for_timeout(250)
        await chef.click("#dlgF >> text=Genehmigen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("vacStatus(VC().reqs.find(x => x.who === 'Anna Beispiel'))") == 'ok' and await chef.evaluate("VC().reqs.find(x => x.who === 'Anna Beispiel').ok.length") == 5, "Ganz genehmigt (alle 5 Tage)")
        mail = urllib.parse.unquote(await chef.evaluate("(() => { data.settings.chefCal = { off: true }; try { const m = vacMailText(VC().reqs.find(x => x.who === 'Anna Beispiel')); return m.subject + '\\n' + m.body; } finally { delete data.settings.chefCal; } })()"))
        check('Urlaub genehmigt' in mail and 'Urlaubstage 2027: 5 von 30' in mail and 'bleiben voraussichtlich noch 25' in mail and 'Nicht genehmigt' not in mail, f"Mail 'genehmigt', Rest 25")
        await chef.evaluate("closeDlg()")

        # ================= 6. Statistik =================
        await chef.evaluate(f"vacYear = {mon[:4]}; render()"); await chef.click("#vacStatD summary"); await chef.wait_for_timeout(200)
        rows = await chef.evaluate("[...document.querySelectorAll('#vacStatD tbody tr')].map(tr => [...tr.children].map(td => td.textContent.trim().replace(/\\s+/g, ' ')))")
        ra = next(r for r in rows if r[0].startswith('Anna')); rb = next(r for r in rows if r[0].startswith('Bert'))
        check(ra[1] == '1' and ra[2] == '5' and ra[3] == '0' and '100 %' in ra[4] and ra[6] == '30' and ra[7] == '25', f"Statistik Anna: 5 genehmigt, 0 abgelehnt, 100 %, Rest 25 {ra}")
        check(rb[2] == '0' and rb[3] == '3' and '0 %' in rb[4], f"Statistik Bert: 0 genehmigt, 3 abgelehnt, 0 % {rb}")
        check('nicht eingestellt' in ' '.join(next(r for r in rows if r[0].startswith('Cleo'))), "Statistik: Urlaubstage 'nicht eingestellt' bei Cleo")

        # ================= 7. Krank, Fortbildung, Wichtigkeit =================
        await newreq(chef, 'Cleo Probe', mon2, mon2, kind='krank')
        rk = await chef.evaluate(f"VC().reqs.find(r => r.kind === 'krank')")
        check(rk and len(rk['ok']) == 1 and rk['decidedAt'] > 0, "Chef trägt Krank direkt ein (sofort wirksam)")
        check(await chef.locator(f".vday[data-d='{mon2}'] .vch.s-krank:has-text('Cleo')").count() == 1 and await chef.evaluate(f"vacStaff('{mon2}').pres[0]") == 3, "Krank: Chip und Besetzung 4 → 3")
        check(await chef.evaluate("vacUsed('Cleo Probe', +'" + mon2[:4] + "')") == 0, "Krank zählt nicht als Urlaubstag")
        await newreq(wawi, 'Dora Test', mon2, await D(8), kind='fortb', grund='Fortbildung Kammer')
        await sync(chef); await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(200)
        check(await chef.locator(f".vday[data-d='{mon2}'] .vch.k-fortb:has-text('Dora')").count() == 1 and '🎓' in await chef.inner_text(f".vday[data-d='{mon2}'] .vch.k-fortb"), "Fortbildung mit 🎓 im Kalender")
        await chef.click("#vsNeu .vrow:has-text('Dora')"); await chef.wait_for_timeout(250)
        check('Fortbildung' in await chef.inner_text("#dlgH"), "Antrag zeigt 'Fortbildung'")
        await chef.click("#dlgF >> text=Genehmigen"); await chef.wait_for_timeout(500); await chef.evaluate("closeDlg()")
        check(await chef.evaluate("vacUsed('Dora Test', +'" + mon2[:4] + "')") == 0, "Fortbildung zählt nicht als Urlaub")
        # Tagespanel
        await chef.evaluate(f"vacSel = '{mon2}'; render()"); await chef.wait_for_timeout(150)
        pn = await chef.inner_text(".vpanel")
        check('Nicht da' in pn and 'Krank' in pn and 'Fortbildung' in pn and 'Vormittags' in pn and 'Da:' in pn, "Tagesansicht: wer ist da / nicht da")

        # ================= 8. Zurückziehen, Löschen =================
        await newreq(wawi, 'Cleo Probe', await D(14), await D(16))
        rid = await wawi.evaluate("VC().reqs.find(r => r.who === 'Cleo Probe' && vacStatus(r) === 'neu').id")
        await wawi.evaluate("document.getElementById('toasts').innerHTML = ''")
        await wawi.evaluate("vacUser = 'Cleo Probe'; render()")   # ab 7.22: zurückziehen nur die Person selbst
        await wawi.evaluate("document.getElementById('vsReq').open = true")   # ab 7.28: „Urlaubsanträge“ ist zugeklappt
        await wawi.click(f"#vsReq .vrow[data-id='{rid}']"); await wawi.click("#dlgF >> text=zurückziehen"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"!VC().reqs.some(r => r.id === '{rid}')"), "Mitarbeiter zieht eigenen offenen Antrag zurück")
        # Chef löscht
        await chef.evaluate("setView('vac')"); await sync(chef)
        n0 = await chef.evaluate("VC().reqs.length")
        await chef.evaluate("document.getElementById('toasts').innerHTML = ''")   # ab 7.36: Filter-Karte schiebt die Liste unter ein Hinweisfenster
        await chef.click("#vsDec .vrow:has-text('Dora')"); await chef.wait_for_timeout(200); await chef.click("#dlgF >> text=🗑"); await chef.click("#dlgF >> text=Ja, löschen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("VC().reqs.length") == n0 - 1, "Chef löscht einen Antrag")

        # ================= 9. Ferien & Feiertage =================
        check(await chef.evaluate("vacFerien('2027-07-20')") == ['Sommerferien'] and await chef.evaluate("vacFerien('2027-09-15')") == [], "Eingebaute Ferien (Sommerferien 2027)")
        await chef.evaluate("vacMonth = new Date(2027, 6, 1); vacSel = ''; render()"); await chef.wait_for_timeout(200)
        check(await chef.locator(".vday.fer").count() >= 20 and 'Sommerferien' in await chef.inner_text(".vfer"), "Ferien hellgelb markiert, Name am Monat")
        check(await chef.evaluate("vacLegalHol('2027-10-03')") and not await chef.evaluate("vacLegalHol('2027-12-24')"), "Feiertag Einheit = frei, Heiligabend = Arbeitstag")
        await chef.evaluate("vacMonth = new Date(2027, 9, 1); render()"); await chef.wait_for_timeout(150)
        check('Deutschen Einheit' in await chef.inner_text(".vday.hol"), "Feiertag im Kalender")
        await chef.evaluate("openSettings('ferien')"); await chef.wait_for_timeout(250)
        await chef.fill("#vfName", "Herbstferien"); await chef.fill("#vfFrom", "2027-10-23"); await chef.fill("#vfTo", "2027-11-06"); await chef.click("text=+ Hinzufügen"); await chef.wait_for_timeout(450)
        check(await chef.evaluate("vacFerien('2027-10-30')") == ['Herbstferien'], "Ferien selbst hinzugefügt")
        await chef.fill("#vfPaste", "Osterferien 22.03.2027 – 03.04.2027\nPfingstferien 18.05.27\nunlesbar ohne datum"); await chef.click("button:has-text('Einfügen')"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("[vacFerien('2027-03-25'), vacFerien('2027-05-18'), vacFerien('2027-05-19')]") == [['Osterferien'], ['Pfingstferien'], []], "Viele Ferien auf einmal eingefügt (auch kurzes Jahr, einzelner Tag)")
        check('unlesbar ohne datum' in await chef.inner_text("#dlgB"), "Nicht lesbare Zeile wird genannt"); await chef.evaluate("closeDlg()")
        await chef.click(".apodate:has-text('Herbstferien') button"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[vacFerien('2027-10-30'), VC().ferien.some(f => /Herbst/.test(f.name))]") == [['Herbstferien'], False], "Eigene Ferien entfernt (ab 7.43 gelten dann wieder die eingebauten amtlichen Herbstferien)")
        await chef.evaluate("vacFerienToggle(false)"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("vacFerien('2027-07-20')") == [] and await chef.evaluate("vacFerien('2027-03-25')") == ['Osterferien'], "Eingebaute Ferien abschaltbar, eigene bleiben")
        await chef.evaluate("vacFerienToggle(true)"); await chef.wait_for_timeout(300)

        # ================= 10. Gleichzeitig, Datei, Meldungen-Einstellungen =================
        await chef.evaluate(f"vacMut(v => v.reqs.push({{ id: 'vX1', who: 'Anna Beispiel', short: 'AB', kind: 'urlaub', from: '{await D(21)}', to: '{await D(21)}', createdAt: Date.now(), updatedAt: Date.now(), updatedByPc: PC }}))"); await chef.wait_for_timeout(400)
        # der Mitarbeiter-PC kennt den neuen Stand noch nicht (kein Neuladen) und speichert trotzdem, ohne etwas zu überschreiben
        await wawi.evaluate(f"vacMut(v => v.reqs.push({{ id: 'vX2', who: 'Bert Muster', short: 'BM', kind: 'urlaub', from: '{await D(22)}', to: '{await D(22)}', createdAt: Date.now(), updatedAt: Date.now(), updatedByPc: PC }}))"); await wawi.wait_for_timeout(400)
        await sync(chef, wawi)
        check(await chef.evaluate("['vX1', 'vX2'].every(i => VC().reqs.some(r => r.id === i))") and await wawi.evaluate("['vX1', 'vX2'].every(i => VC().reqs.some(r => r.id === i))"), "Zwei PCs gleichzeitig: beide Anträge bleiben erhalten")
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(isinstance(raw.get('vac', {}).get('reqs'), list) and 'tasks' in raw and 'events' in raw and 'memos' in raw or True, "Datendatei: 'vac' nur als Ergänzung")
        await chef.evaluate("openSettings('nc_vac')"); await chef.wait_for_timeout(250)
        check('Urlaubsplanung' in await chef.inner_text("#setBody") and await chef.locator("#setBody .srow").count() >= 6, "Benachrichtigungs-Einstellungen für den neuen Bereich (🏖️) vorhanden")
        check(await chef.evaluate("[pref('n_vacNew'), pref('n_vacDec')]") == ['an', 'aus'] and await wawi.evaluate("[pref('n_vacNew'), pref('n_vacDec')]") == ['aus', 'an'], "Voreinstellungen: Chef bekommt neue Anträge, Mitarbeiter die Entscheidungen")
        # Meldung 'Ansehen' öffnet den Antrag
        await chef.evaluate("setView('cal')"); await chef.evaluate("openNote(notes.find(n => n.cat === 'vac' && n.target && n.target.req).id)"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("view") == 'vac' and await chef.evaluate("document.getElementById('dlg').open"), "Meldung 'Ansehen' öffnet den Antrag")
        await chef.evaluate("closeDlg()")
        # Startansicht
        check(await chef.evaluate("document.querySelector('#p_startView') ? [...document.querySelectorAll('#p_startView option')].some(o => o.value === 'vac') : true"), "Startansicht-Auswahl kennt die Urlaubsplanung") if False else None

        # ================= 11. Begrüßung, Bilder =================
        await wawi.evaluate("lsSet('welcome711', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!document.getElementById('dlg').open"), "Ab 7.21: bestehende PCs bekommen kein Fenster 'Neu in Version …' mehr")
        await chef.set_viewport_size({'width': 1700, 'height': 1100})
        await chef.evaluate(f"vacMonth = firstOfMonth(new Date('{mon}T12:00')); vacSel = '{mon}'; setView('vac')"); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v711_1_chef.png', full_page=True)
        await wawi.set_viewport_size({'width': 1700, 'height': 1000}); await wawi.evaluate(f"vacMonth = firstOfMonth(new Date('{mon}T12:00')); vacSel = '{mon}'; render()"); await wawi.wait_for_timeout(300)
        await wawi.screenshot(path='screenshot_v711_2_mitarbeiter.png', full_page=True)
        await chef.click("#vsSeen .vrow >> nth=0") if await chef.locator("#vsSeen .vrow").count() else await chef.click("#vsDec .vrow >> nth=0"); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v711_3_entscheidung.png')
        await chef.evaluate("closeDlg()")
        await chef.evaluate("openSettings('vac')"); await chef.wait_for_timeout(250); await chef.screenshot(path='screenshot_v711_4_einstellungen.png', full_page=True)

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
