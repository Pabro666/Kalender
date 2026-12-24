"""Test Version 7.7: Reiter „💊 Apothekenaufgaben“ – Rezeptabholung, Notdienste mit Notdienstbestellung am letzten Werktag davor,
weitere Aufgaben, Abhaken (Pflicht), Verantwortliche Apotheker und Verantwortungsbereiche mit Vertretung, eigene Benachrichtigungen,
Kalender, rote Zahl, Meldungen an andere PCs, Rückwärtskompatibilität. Nur erfundene Namen.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'], "Version in index.html und version.json gleich")

        # ---------- Rechenregeln: Notdienstbestellung am letzten Werktag VOR dem Notdienst ----------
        cases = {  # Notdienst: erwarteter Bestelltag (Samstag kein Werktag)
            '2027-01-04': '2026-12-31',   # Montag, Freitag davor ist Neujahr → Donnerstag (Silvester gilt als Werktag)
            '2027-01-11': '2027-01-08',   # Montag → Freitag
            '2027-01-10': '2027-01-08',   # Sonntag → Freitag
            '2027-01-09': '2027-01-08',   # Samstag → Freitag
            '2027-01-13': '2027-01-12',   # Mittwoch → Dienstag
            '2027-03-30': '2027-03-25',   # Dienstag nach Ostern: Ostermontag, So, Sa, Karfreitag → Gründonnerstag
            '2027-05-18': '2027-05-14',   # Dienstag nach Pfingstmontag → Freitag
            '2026-12-28': '2026-12-24',   # Montag nach Weihnachten → Heiligabend (Donnerstag, kein gesetzlicher Feiertag)
        }
        got = await chef.evaluate(f"Object.fromEntries(Object.keys({json.dumps(cases)}).map(d => [d, apoOrderDay(d, false)]))")
        check(got == cases, f"Bestelltag immer am letzten Werktag davor (Wochenende, Feiertage NRW) {got}")
        check(await chef.evaluate("apoOrderDay('2027-01-11', true)") == '2027-01-09', "Mit 'Samstag zählt als Werktag': Notdienst Montag → Bestellung Samstag")
        check(await chef.evaluate("lsSet('holidays','aus'); const x = apoOrderDay('2027-03-30', false); lsSet('holidays', null); x") == '2027-03-25', "Feiertage zählen auch, wenn sie im Kalender ausgeblendet sind")
        pd2 = await chef.evaluate("apoParseDates('2027.01.05 · Version 1.2.3 · 05.01.202 · 12.12.26 - 13.12.26')")
        check(pd2['ok'] == ['2026-12-12', '2026-12-13', '2027-01-05'] and pd2['bad'] == ['1.2.3', '05.01.202'], f"Jahr zuerst mit Punkten richtig, Versionsnummern/3-stellige Jahre werden gemeldet {pd2}")
        pd = await chef.evaluate("apoParseDates('Mo, 05.01.2027 und 19.1.27; 2027-02-02\\r\\n31.02.2027 · ab 8.30 Uhr, 08:30 · 05.01.2027')")
        check(pd['ok'] == ['2027-01-05', '2027-01-19', '2027-02-02'] and pd['bad'] == ['31.02.2027'], f"Daten aus Text erkennen (doppelte nur einmal, Uhrzeiten keine Daten) {pd}")

        # ---------- Reiter und Grundzustand ----------
        check(await chef.locator("#tabApo").count() == 1 and '💊' in await chef.inner_text("#tabApo"), "Neuer Reiter '💊 Apothekenaufgaben'")
        await chef.click("#tabApo"); await chef.wait_for_timeout(300)
        txt = await chef.inner_text("#app")
        check('Nächste Notdienste' in txt and 'Rezeptabholung' in txt and 'Jetzt zu erledigen' in txt, "Reiter zeigt Notdienste, Rezeptabholung und 'Jetzt zu erledigen'")
        check(await chef.evaluate("AP().items.map(i => i.id + ':' + !!i.virtual).sort().join()") == 'notdienst:true,rezept:true', "Rezeptabholung und Notdienst gibt es von Anfang an (noch nicht gespeichert)")
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check('apo' not in raw, "Datei bleibt unverändert, solange nichts eingetragen wird")

        # ---------- Einstellungen: Apotheker und Verantwortungsbereiche ----------
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(300)
        check('Verantwortliche Apotheker' in await chef.inner_text("#setBody") and 'Verantwortungsbereiche' in await chef.inner_text("#setBody"), "⚙️ → 💊: Apotheker und Verantwortungsbereiche")
        # ab 7.38: Apotheker kommen aus ⚙️ → 👥 (Berufsgruppe Apotheker)
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(300)
        for n, k in [('Anna Muster', 'AM'), ('Bernd Probe', 'BP'), ('Clara Test', 'CT')]:
            await chef.fill("#arNewName", n); await chef.fill("#arNewShort", k); await chef.select_option("#arNewGrp", "apo"); await chef.evaluate("arPersonAdd()"); await chef.wait_for_timeout(400)
        await chef.fill("#arNewName", "anna muster"); await chef.evaluate("arPersonAdd()"); await chef.wait_for_timeout(300); await chef.evaluate("closeDlg()")
        check(await chef.evaluate("apoPharm().map(p => p.name + '/' + p.short).join()") == 'Anna Muster/AM,Bernd Probe/BP,Clara Test/CT', "Drei Apotheker (aus 👥) gespeichert, doppelter Name abgelehnt")
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(300)
        check('Clara Test' in await chef.inner_text("#apoPhCard"), "⚙️ → 💊 zeigt die Apotheker aus 👥")
        await chef.click("button:text-is('+ Rezeptabrechnung')"); await chef.wait_for_timeout(350)
        await chef.fill("#apoRespName", "Notdienst-Organisation"); await chef.click("button:text-is('+ Bereich anlegen')"); await chef.wait_for_timeout(350)
        check(await chef.evaluate("AP().resp.map(r => r.name).join()") == 'Rezeptabrechnung,Notdienst-Organisation', "Verantwortungsbereiche angelegt (Vorschlag und eigener)")
        sels = chef.locator("#setBody .srow select")
        await chef.evaluate("apoRespSet(0, 'main', 'Anna Muster')"); await chef.wait_for_timeout(300)
        await chef.evaluate("apoRespSet(0, 'dep', 'Bernd Probe')"); await chef.wait_for_timeout(300)
        await chef.evaluate("apoRespSet(1, 'main', 'Clara Test')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("JSON.stringify(AP().resp)") == json.dumps([{"name": "Rezeptabrechnung", "main": "Anna Muster", "dep": "Bernd Probe"}, {"name": "Notdienst-Organisation", "main": "Clara Test", "dep": ""}], separators=(',', ':'), ensure_ascii=False), "Verantwortlich und Vertretung gespeichert")
        await chef.screenshot(path='screenshot_v77_1_einstellungen.png', full_page=True)

        # ---------- Rezeptabholung: Daten auf einmal eintragen ----------
        await fresh(wawi)
        T = await chef.evaluate("today()")
        d = lambda n: chef.evaluate(f"isoFromDnum(dnum(today()) + {n})")
        r1, r2, r3 = await d(0), await d(14), await d(28)
        await chef.evaluate("setView('apo')"); await chef.wait_for_timeout(200)
        await chef.click("#apoRz >> text=✏️ Daten eintragen"); await chef.wait_for_timeout(300)
        check('Rezeptabholung' in await chef.evaluate("document.getElementById('dlgH').textContent"), "Fenster 'Rezeptabholung' öffnet sich")
        await chef.click("#apoBulkBox summary")
        fmt = lambda iso: iso[8:10] + '.' + iso[5:7] + '.' + iso[0:4]
        await chef.fill("#apoBulk", f"Abholung {fmt(r1)}\n{fmt(r2)}, {fmt(r3)} und 31.02.2027")
        await chef.click("text=Daten übernehmen"); await chef.wait_for_timeout(200)
        msg = await chef.inner_text("#apoBulkMsg")
        check('3 Daten übernommen' in msg and '31.02.2027' in msg, f"3 Daten übernommen, falsches Datum gemeldet ({msg})")
        await chef.fill("#apoTime", "11:00"); await chef.select_option("#apoResp", "Rezeptabrechnung")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        rz = await chef.evaluate("(() => { const i = apoItem('rezept'); return [i.virtual || false, i.dates, i.time, i.resp, !!i.createdAt]; })()")
        check(rz == [False, [r1, r2, r3], '11:00', 'Rezeptabrechnung', True], f"Rezeptabholung gespeichert {rz}")
        who = await chef.evaluate(f"apoWho(apoOccByKey('rezept|{r1}|m')).text")
        check(who == 'Anna Muster', f"Verantwortlich laut Bereich: Anna Muster ({who})")

        # Vertretung bei Krank/Urlaub (Liste aus den Arbeitsbereichen)
        await chef.evaluate(f"arMut(a => {{ a.absent = [{{ id: 'x1', name: 'Anna Muster', why: 'krank', from: '{r2}', to: '{r2}', by: 'T', at: Date.now() }}]; }})"); await chef.wait_for_timeout(400)
        who2 = await chef.evaluate(f"apoWho(apoOccByKey('rezept|{r2}|m')).text")
        check(who2 == 'Bernd Probe (Vertretung für Anna Muster)', f"Krank → Vertretung übernimmt automatisch ({who2})")
        check(await chef.evaluate(f"apoWho(apoOccByKey('rezept|{r3}|m')).text") == 'Anna Muster', "An anderen Tagen wieder die Verantwortliche")

        # ---------- Notdienste mit Apotheker und Bestellung ----------
        # Nächster Montag (mind. 3 Tage weg) → Bestellung am Werktag davor; zusätzlich ein Notdienst morgen
        mon = await chef.evaluate("(() => { let n = dnum(today()) + 3; while (wdIdx(isoFromDnum(n)) !== 0) n++; return isoFromDnum(n); })()")
        tmr = await d(1)
        await chef.click("#apoNd >> text=✏️ Notdienste eintragen"); await chef.wait_for_timeout(300)
        await chef.click("#apoBulkBox summary"); await chef.fill("#apoBulk", f"{fmt(mon)}\n{fmt(tmr)}"); await chef.click("text=Daten übernehmen"); await chef.wait_for_timeout(200)
        await chef.select_option(f"#apoDates select[data-d='{mon}']", "Clara Test")
        await chef.select_option(f"#apoDates select[data-d='{tmr}']", "Bernd Probe")
        od = await chef.evaluate(f"apoOrderDay('{mon}', false)")
        check(f"{fmt(od)[:6]}" in await chef.inner_text("#apoDates"), f"Im Fenster steht bei jedem Notdienst der Bestelltag ({od})")
        await chef.select_option("#apoBstResp", "Notdienst-Organisation")
        await chef.screenshot(path='screenshot_v77_2_notdienst_fenster.png')
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        nd = await chef.evaluate("(() => { const i = apoItem('notdienst'); return [i.dates, i.ndPh, i.bst.on, i.bst.resp, i.time]; })()")
        check(nd == [sorted([mon, tmr]), {mon: 'Clara Test', tmr: 'Bernd Probe'}, True, 'Notdienst-Organisation', '08:30'], f"Notdienste mit Apotheker gespeichert {nd}")
        occ = await chef.evaluate(f"apoOccs('{T}', '{mon}', [apoItem('notdienst')]).map(o => o.part + ':' + o.date + '>' + o.due)")
        check(f"o:{mon}>{od}" in occ and f"m:{mon}>{mon}" in occ, f"Zu jedem Notdienst: Notdienst + Bestellung am Werktag davor {occ}")
        check(await chef.evaluate(f"apoWho(apoOccByKey('notdienst|{mon}|m')).text") == 'Clara Test', "Notdienst: eingetragene Apothekerin")
        check(await chef.evaluate(f"apoWho(apoOccByKey('notdienst|{mon}|o')).text") == 'Clara Test', "Bestellung: Verantwortliche laut Bereich 'Notdienst-Organisation'")
        txt = await chef.inner_text("#apoNd")
        check(fmt(mon) in txt and 'Clara Test' in txt, "Übersicht 'Nächste Notdienste' mit Datum und Apothekerin")

        # ---------- Weitere Aufgabe mit Wiederholung ----------
        await chef.click("button:text-is('+ Neue Aufgabe')"); await chef.wait_for_timeout(300)
        await chef.fill("#apoTitle", "Kühlschrank-Temperatur prüfen"); await chef.fill("#apoTime", "09:00")
        await chef.click("#apoRecBox summary"); await chef.select_option("#rType", "day")
        await chef.evaluate("recPreset && recPreset()")
        await chef.select_option("#apoPerson", "Bernd Probe")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        ku = await chef.evaluate("(() => { const i = AP().items.find(x => x.title === 'Kühlschrank-Temperatur prüfen'); return i ? [i.kind, i.rec && i.rec.freq, i.start, i.person] : null; })()")
        check(ku == ['custom', 'day', T, 'Bernd Probe'], f"Weitere Aufgabe 'täglich' angelegt {ku}")
        n3 = await chef.evaluate(f"apoOccs('{T}', isoFromDnum(dnum('{T}') + 2)).filter(o => o.title === 'Kühlschrank-Temperatur prüfen').length")
        check(n3 == 3, f"Tägliche Aufgabe erscheint jeden Tag ({n3} in 3 Tagen)")
        await chef.evaluate("setView('apo')"); await chef.wait_for_timeout(300)
        sc = await chef.evaluate("(() => { const i = AP().items.find(x => x.title === 'Kühlschrank-Temperatur prüfen'); return [document.querySelectorAll(`#apoSoonCard [data-apo^='${i.id}|']`).length, document.querySelector('#apoSoonCard .apomore')?.textContent || '']; })()")
        check(sc[0] == 1 and 'weitere' in sc[1], f"Demnächst: tägliche Aufgabe nur einmal mit '+ N weitere' ({sc})")
        # Neue Aufgabe ohne Datum und ohne Wiederholung wird abgelehnt
        await chef.click("button:text-is('+ Neue Aufgabe')"); await chef.wait_for_timeout(300)
        await chef.fill("#apoTitle", "Ohne Datum"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.getElementById('dlg').open") and not await chef.evaluate("AP().items.some(x => x.title === 'Ohne Datum')"), "Aufgabe ohne Datum/Wiederholung wird nicht gespeichert (Hinweis)")
        await chef.click("#dlgF >> text=Abbrechen")

        # ---------- Warenwirtschaft: sieht alles, Meldung über neue Einträge, hakt ab ----------
        await sync(wawi)
        titles = await wawi.evaluate("notes.map(n => n.title)")
        check(any('Notdienst' in t for t in titles) and all('Bernd' not in t for t in titles), f"Warenwirtschaft: Meldung über neue/geänderte Apothekenaufgaben {titles}")
        await wawi.click("#tabApo"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("button:text-is('+ Neue Aufgabe')").count() == 0, "Warenwirtschaft darf (Voreinstellung) nicht einrichten, nur abhaken")
        check(await wawi.locator(f"[data-apo='rezept|{r1}|m']").count() == 1, "Rezeptabholung heute steht bei 'Jetzt zu erledigen'")
        await wawi.click(f"[data-apo='rezept|{r1}|m'] .ckbtn"); await wawi.wait_for_timeout(300)
        check('Erledigt' in await wawi.evaluate("document.getElementById('dlgH').textContent") and await wawi.locator("#dlg .kz button").count() == 3, "Abhaken fragt Kürzel (Apotheker zur Auswahl)")
        await wawi.fill("#apoNote", "3 Kisten abgeholt"); await wawi.click("#dlg .kz button:has-text('BP')"); await wawi.wait_for_timeout(500)
        dn = await wawi.evaluate(f"AP().done['rezept|{r1}|m']")
        check(dn and dn['by'] == 'BP' and dn['note'] == '3 Kisten abgeholt' and dn['pcid'], f"Abgehakt mit Kürzel und Bemerkung {dn}")
        await fresh(chef); await sync(chef)
        cn = await chef.evaluate("notes.filter(n => n.cat === 'apo').map(n => n.title + ' | ' + n.text)")
        check(any('Erledigt: Rezeptabholung' in x and 'BP' in x and '3 Kisten' in x for x in cn), f"Chef-Büro: Meldung 'Erledigt' mit Kürzel und Bemerkung {cn}")
        # Zurücknehmen
        await wawi.evaluate("apoFilter='erledigt'; render()")
        await wawi.click(f"[data-apo='rezept|{r1}|m'] .ckbtn"); await wawi.click("#dlgF >> text=Ja, wieder öffnen"); await wawi.wait_for_timeout(500)
        check(not await wawi.evaluate(f"AP().done['rezept|{r1}|m']"), "Abhaken lässt sich zurücknehmen")
        await wawi.evaluate("apoFilter='offen'; render()")

        # ---------- Erinnerungen: zum Zeitpunkt, danach jeden Morgen; nur abhaken oder vertagen ----------
        await fresh(wawi)
        await wawi.evaluate("(() => { const f = JSON.parse(lsGet('fired') || '{}'); Object.keys(f).forEach(k => { if (k.startsWith('apo')) delete f[k]; }); lsSet('fired', JSON.stringify(f)); })()")
        await wawi.evaluate(f"(() => {{ const n = Date.now; Date.now = () => new Date('{r1}T11:00:30').getTime(); try {{ checkReminders(); }} finally {{ Date.now = n; }} }})()"); await wawi.wait_for_timeout(300)
        rn = await wawi.evaluate("notes.filter(n => n.cat === 'apo' && n.kind === 'rem').map(n => n.title)")
        check(any('Rezeptabholung' in t for t in rn), f"Erinnerung zur Uhrzeit der Rezeptabholung {rn}")
        toast = wawi.locator("#toasts .toast:has-text('Rezeptabholung')")
        check(await toast.locator("button:text-is('✓ Abhaken')").count() == 1 and await toast.locator("button:text-is('Später')").count() == 1 and await toast.locator("button:text-is('OK')").count() == 0,
              "Hinweisfenster: nur '✓ Abhaken' oder 'Später' (kein einfaches OK)")
        await toast.locator("button:text-is('Später')").click(); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("notes.some(n => n.cat === 'apo' && n.ref && n.ref.key && n.ref.key.startsWith('rezept') && !n.read)"), "'Später' vertagt nur – Meldung bleibt ungelesen")
        before = await wawi.evaluate("notes.length")
        await wawi.evaluate(f"(() => {{ const n = Date.now; Date.now = () => new Date('{r1}T11:05:00').getTime(); try {{ checkReminders(); }} finally {{ Date.now = n; }} }})()")
        check(await wawi.evaluate("notes.length") == before, "Erinnerung kommt zum Zeitpunkt nur einmal")
        # Überfällig: am nächsten Morgen erneut (Aufgabe vor dem Datum angelegt)
        y = await wawi.evaluate("isoFromDnum(dnum(today()) - 1)")
        await chef.evaluate(f"apoMut(a => {{ const i = apoStored(a, 'rezept'); i.dates.push('{y}'); i.createdAt = new Date('{y}T00:00').getTime() - 864e5 * 3; i.updatedAt = Date.now(); i.updatedByPc = PC; }})"); await chef.wait_for_timeout(400)
        await sync(wawi); await fresh(wawi)
        st = await wawi.evaluate(f"apoState(apoOccByKey('rezept|{y}|m')).st")
        check(st == 'late', f"Gestern nicht abgehakt → überfällig ({st})")
        await wawi.evaluate("(() => { const f = JSON.parse(lsGet('fired') || '{}'); Object.keys(f).forEach(k => { if (k.startsWith('apo')) delete f[k]; }); lsSet('fired', JSON.stringify(f)); })()")
        await wawi.evaluate(f"(() => {{ const n = Date.now; Date.now = () => new Date(today() + 'T08:01').getTime(); try {{ checkReminders(); }} finally {{ Date.now = n; }} }})()"); await wawi.wait_for_timeout(200)
        lt = await wawi.evaluate("notes.filter(n => n.cat === 'apo' && /Noch nicht abgehakt/.test(n.text)).length")
        check(lt >= 1, f"Überfällig: Erinnerung am Morgen '⚠️ Noch nicht abgehakt' ({lt})")
        cnt = await wawi.evaluate("[apoDue(true).length, attentionCount(), document.getElementById('cntApo').textContent]")
        check(cnt[0] >= 2 and cnt[1] >= cnt[0] and cnt[2] == str(cnt[0]), f"Rote Zahl und Zahl am Reiter zählen offene Apothekenaufgaben {cnt}")
        # Abhaken über das Hinweisfenster → Meldung verschwindet, Zahl sinkt
        await wawi.evaluate(f"apoCheck('rezept|{y}|m')"); await wawi.wait_for_timeout(200); await wawi.click("#dlgF >> text=✓ Abhaken"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"!notes.some(n => n.ref && n.ref.key === 'rezept|{y}|m' && !n.read)") and await wawi.evaluate("apoDue(true).length") == cnt[0] - 1, "Nach dem Abhaken: Meldung erledigt, Zahl eins weniger")
        # Alte (vor dem Anlegen) Daten erinnern nicht
        old = await chef.evaluate("isoFromDnum(dnum(today()) - 40)")
        await chef.evaluate(f"apoMut(a => {{ apoStored(a, 'rezept').dates.push('{old}'); }})"); await chef.wait_for_timeout(300)
        check(await chef.evaluate(f"apoState(apoOccByKey('rezept|{old}|m')).st") == 'old', "Über 31 Tage alte Daten: 'nicht abgehakt', aber keine Erinnerung")

        # ---------- Notdienstbestellung: überfällig, wenn Bestelltag schon vorbei, Notdienst aber neu ----------
        mon2 = await chef.evaluate("(() => { for (let n = dnum(today()) + 1; n < dnum(today()) + 4; n++) { const d = isoFromDnum(n); if (apoOrderDay(d, false) < today()) return d; } return ''; })()")
        if mon2:
            await chef.evaluate(f"apoMut(a => {{ apoStored(a, 'notdienst').dates.push('{mon2}'); }})"); await chef.wait_for_timeout(300)
            check(await chef.evaluate(f"apoState(apoOccByKey('notdienst|{mon2}|o')).st") == 'late', "Neuer Notdienst, Bestelltag schon vorbei → Bestellung 'überfällig'")
        else:
            print('  (Test „Bestelltag schon vorbei“ heute nicht möglich – übersprungen)')

        # ---------- Eigene Benachrichtigungs-Seite ----------
        await chef.evaluate("openSettings('nc_apo')"); await chef.wait_for_timeout(300)
        sb = await chef.inner_text("#setBody")
        check('Apothekenaufgaben' in sb and 'Erinnerungen an Apothekenaufgaben' in sb and 'abgehakt' in sb, "⚙️ → 🔔 → 💊: eigene Benachrichtigungs-Einstellungen")
        check(await chef.evaluate("[pref('n_apoDone'), prefFor('wawi', 'n_apoDone'), pref('n_remApo'), toneFor('tonApo')]") == ['an', 'aus', 'an', 'glocke'], "Voreinstellungen: Chef bekommt 'abgehakt', WaWi nicht; Ton 'Glocke'")
        await chef.evaluate("setPref('apoLevel', 'aus')"); await chef.wait_for_timeout(300); await fresh(chef)
        await chef.evaluate(f"(() => {{ const n = Date.now; Date.now = () => new Date('{r2}T11:00:30').getTime(); try {{ checkReminders(); }} finally {{ Date.now = n; }} }})()")
        check(await chef.evaluate("notes.filter(n => n.cat === 'apo').length") == 0, "Bereich 'Gar keine': keine Meldungen")
        ac0 = await chef.evaluate("[attentionCount(), apoDue(true).length]")
        await chef.evaluate("setPref('apoLevel', 'alle')"); await chef.wait_for_timeout(300)
        ac1 = await chef.evaluate("attentionCount()")
        check(ac0[1] > 0 and ac1 == ac0[0] + ac0[1], f"Bereich 'Gar keine': offene Apothekenaufgaben zählen nicht in der roten Zahl ({ac0} → {ac1})")

        # ---------- Kalender ----------
        await chef.evaluate(f"calMonth = firstOfMonth(new Date('{mon}T12:00')); selDay = '{mon}'; calMode = 'month'; setView('cal')"); await chef.wait_for_timeout(300)
        check(await chef.locator(".day.sel .chip.apo").count() >= 1 and await chef.locator("#dayCard .ai.apo").count() >= 1, "Kalender: Notdienst im Monat und beim Tag (zum Abhaken)")
        await chef.screenshot(path='screenshot_v77_3_kalender.png', full_page=True)
        await chef.evaluate("calMode = 'list'; render()")
        check(await chef.locator("#app .ai.apo").count() >= 2, "Kalender 'Nächste 30 Tage': Apothekenaufgaben erscheinen")
        await chef.evaluate("calMode = 'month'; setView('apo')"); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v77_4_reiter.png', full_page=True)

        # ---------- Namen ändern: überall mit ----------
        await chef.evaluate("arPerson(A().people.findIndex(p => p.name === 'Clara Test'), 'name', 'Clara Neu')"); await chef.wait_for_timeout(500)
        r = await chef.evaluate(f"[AP().resp[1].main, apoItem('notdienst').ndPh['{mon}']]")
        check(r == ['Clara Neu', 'Clara Neu'], f"Name geändert → auch bei Bereich und Notdienst {r}")

        # ---------- Nur Chef-Büro richtet ein; umschaltbar ----------
        await chef.evaluate("apoSetEditAll(true)"); await chef.wait_for_timeout(400); await sync(wawi)
        check(await wawi.evaluate("apoCanEdit()"), "Einstellung 'Alle Arbeitsplätze dürfen einrichten' wirkt an der Warenwirtschaft")
        await chef.evaluate("apoSetEditAll(false)"); await chef.wait_for_timeout(400); await sync(wawi)
        check(not await wawi.evaluate("apoCanEdit()"), "… und wieder nur das Chef-Büro")

        # ---------- Nachbesserungen aus der Prüfung ----------
        X1 = await chef.evaluate("isoFromDnum(dnum(today()) + 50)"); X2 = await chef.evaluate("isoFromDnum(dnum(today()) + 57)"); P = await chef.evaluate("isoFromDnum(dnum(today()) - 3)")
        await chef.evaluate("apoEdit('notdienst')"); await chef.wait_for_timeout(300)
        # Während das Fenster offen ist, trägt ein anderer PC ein Datum ein
        await wawi.evaluate(f"apoMut(a => {{ const i = apoStored(a, 'notdienst'); i.dates.push('{X2}'); }})"); await wawi.wait_for_timeout(400)
        await chef.evaluate(f"apoDraft.dates.push('{X1}', '{P}'); apoSave()"); await chef.wait_for_timeout(500)
        nd = await chef.evaluate("apoItem('notdienst')")
        check('{0}'.format(X1) in nd['dates'] and X2 in nd['dates'], f"Zwei PCs tragen gleichzeitig Notdienste ein → beide bleiben erhalten {nd['dates'][-4:]}")
        check(nd.get('added', {}).get(X1) == T and nd.get('added', {}).get(P) == T, "Je Datum wird gemerkt, seit wann es eingetragen ist")
        st = await chef.evaluate(f"[apoState(apoOccByKey('notdienst|{P}|m')).st, apoState(apoOccByKey('notdienst|{P}|o')).st]")
        check(st == ['old', 'old'], f"Nachträglich eingetragener vergangener Notdienst nervt nicht ({st})")
        await chef.evaluate(f"apoEdit('notdienst')"); await chef.wait_for_timeout(300)
        await chef.evaluate(f"apoDraft.dates = apoDraft.dates.filter(d => d !== '{X1}' && d !== '{X2}' && d !== '{P}'); apoSave()"); await chef.wait_for_timeout(500)
        check(await chef.evaluate(f"!apoItem('notdienst').dates.some(d => ['{X1}','{X2}','{P}'].includes(d))"), "Entfernen von Daten funktioniert weiterhin")
        # „Später“ bei Apothekenaufgaben klingelt nicht jede Minute nach
        rr = await wawi.evaluate(f"(() => {{ notes.unshift({{ id: 'nzz', ts: Date.now() - 5 * 60000, title: 't', text: '', kind: 'rem', read: false, snoozed: Date.now(), cat: 'apo', ref: {{ type: 'apo', key: 'rezept|{r2}|m', clear: true }} }}); ringAgain(); const n = notes.find(x => x.id === 'nzz'); const r = n.rings || 0; notes = notes.filter(x => x.id !== 'nzz'); saveNotes(); return r; }})()")
        check(rr == 0, f"'Später' vertagt wirklich – kein Nachklingeln jede Minute ({rr})")

        # ---------- Sicherheit: Texte werden nicht als HTML ausgeführt ----------
        await chef.evaluate("apoMut(a => { a.items.push({ id: 'xss', kind: 'custom', title: '<img src=x onerror=window.__xss=1>', desc: '<b>x</b>', dates: [today()], createdAt: Date.now() }); a.resp.push({ name: '<i>Bereich</i>', main: '<u>N</u>' }); })"); await chef.wait_for_timeout(400)
        await chef.evaluate("render(); openSettings('apo')"); await chef.wait_for_timeout(300); await chef.evaluate("setView('apo')"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("window.__xss") and await chef.locator("#app img[src=x]").count() == 0, "Titel mit HTML wird als Text angezeigt")

        # ---------- Kaputte / alte Daten ----------
        await chef.evaluate("mutate(d => { d.apo = { items: [null, 5, { id: 'k', kind: 'quatsch', dates: ['2027-02-30', 'x', '2027-02-01'], remind: 'abc', bst: 3 }], done: [], pharmacists: 'x', resp: [{}] }; d.zukunft = 1; })"); await chef.wait_for_timeout(400)
        await chef.evaluate("render()")
        k = await chef.evaluate("(() => { const i = apoItem('k'); return [i.kind, i.dates, i.remind, AP().pharmacists.length, AP().resp.length]; })()")
        check(k == ['custom', ['2027-02-01'], 0, 0, 0], f"Kaputte Einträge werden sicher gelesen {k}")
        await chef.evaluate("apoSetDone('k|2027-02-01|m', true, 'X')"); await chef.wait_for_timeout(400)
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(raw.get('zukunft') == 1 and raw['apo']['done'].get('k|2027-02-01|m') and isinstance(raw['apo']['pharmacists'], list), "Datei: unbekannte Felder bleiben, kaputte Teile werden repariert")
        await chef.evaluate("mutate(d => { delete d.apo; })"); await chef.wait_for_timeout(300)
        await chef.evaluate("setView('apo')"); await wawi.evaluate("setView('apo')"); await sync(wawi)
        check(await chef.evaluate("AP().items.length") == 2, "Ohne Apothekenaufgaben in der Datei: Programm läuft normal")

        # ---------- Hinweis 'Neu in Version 7.7' für bestehende PCs ----------
        await wawi.evaluate("lsSet('welcome77', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!document.getElementById('dlg').open"), "Ab 7.21: bestehende PCs bekommen kein Fenster 'Neu in Version …' mehr")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS: ' + ('FEHLER gefunden' if check.failed else 'alles OK'))

asyncio.run(main())
