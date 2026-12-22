"""Test Version 7.29: Einträge direkt im Kalender anklicken – Termin, Aufgabe, wiederkehrende Aufgabe öffnen (ansehen, bearbeiten, abhaken, löschen),
auch im Vollbild; Urlaubskalender: Urlaub/Antrag, Krank/Urlaub aus Arbeitsbereichen und Schichttausch (wer, wann, wie) anklicken.
Doppelklick auf einen Eintrag legt nichts Neues an. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

PEOPLE = "[{name:'Anna Beispiel',short:'AB'},{name:'Bert Muster',short:'BM'},{name:'Cleo Probe',short:'CP'}]"

async def dlg(pg): return await pg.evaluate("document.getElementById('dlg').open ? document.getElementById('dlgH').textContent : ''")
async def closedlg(pg):
    if await pg.evaluate("document.getElementById('dlg').open"): await pg.evaluate("closeDlg()")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=1000)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.32', "Version 7.32 in index.html und version.json")
        # Tag in diesem Monat (nicht heute, damit „Tag wählen“ sichtbar wird)
        d0 = await wawi.evaluate("(()=>{ const t = today(); const n = dnum(t) + (+t.slice(8) > 20 ? -2 : 2); return isoFromDnum(n); })()")
        await wawi.evaluate(f"""mutate(d => {{ const now = Date.now();
          d.events.push({{id:'e1', title:'Lieferung Großhandel', date:'{d0}', allDay:false, start:'10:00', end:'11:00', note:'Rampe hinten benutzen', color:'blue', remind:15, for:[], createdAt:now, createdBy:'Test', createdByRole:'wawi', updatedAt:now}});
          d.tasks.push({{id:'t1', title:'Kasse zählen', desc:'Am Abend', due:'{d0}', status:'offen', prio:'normal', createdAt:now, createdByRole:'wawi', for:[], updatedAt:now}}); }})"""); await wawi.wait_for_timeout(400)
        await wawi.evaluate(f"setView('cal'); calMode='month'; calMonth=firstOfMonth(new Date('{d0}T12:00')); selDay=today(); render()"); await wawi.wait_for_timeout(200)
        # ---- Termin anklicken
        chip = f".day .chip[data-ev='e1']"
        check(await wawi.locator(chip).count() == 1 and await wawi.evaluate(f"getComputedStyle(document.querySelector(\"{chip}\")).cursor") == 'pointer', "Termin im Kalender ist anklickbar (Hand-Zeiger)")
        await wawi.click(chip); await wawi.wait_for_timeout(300)
        body = await wawi.inner_text('#dlgB')
        check('Termin' in await dlg(wawi) and 'Lieferung Großhandel' in body and 'Rampe hinten benutzen' in body and '10:00 – 11:00' in body and 'Erstellt am' in body, "Klick öffnet den Termin mit allen Angaben")
        check(await wawi.evaluate("selDay") == d0 and 'Lieferung Großhandel' in await wawi.inner_text('.cal-side, #app'), "Der Tag wird gleichzeitig gewählt")
        check([await wawi.locator(f"#dlgF >> text={t}").count() for t in ['Bearbeiten', 'Abhaken', 'Löschen', 'Schließen']] == [1, 1, 1, 1], "Knöpfe Bearbeiten / Abhaken / Löschen / Schließen")
        await wawi.click("#dlgF >> text=Bearbeiten"); await wawi.wait_for_timeout(250)
        check('Termin bearbeiten' in await dlg(wawi), "Bearbeiten öffnet das Termin-Formular")
        await wawi.fill('#evTitle', 'Lieferung Großhandel (geändert)') if await wawi.locator('#evTitle').count() else None
        await wawi.click("#dlgF >> text=Speichern"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("data.events.find(e => e.id === 'e1').title") == 'Lieferung Großhandel (geändert)', "Änderung gespeichert")
        await wawi.click(chip); await wawi.wait_for_timeout(250); await wawi.click("#dlgF >> text=✓ Abhaken"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"!!evDone(data.events.find(e => e.id === 'e1'), '{d0}')") and not await dlg(wawi), "Abhaken aus dem Fenster")
        await wawi.click(chip); await wawi.wait_for_timeout(250)
        check('Abgehakt' in await wawi.inner_text('#dlgB') and await wawi.locator("#dlgF >> text=Abhaken zurücknehmen").count() == 1, "Abgehakt wird angezeigt, Zurücknehmen möglich")
        await wawi.click("#dlgF >> text=Abhaken zurücknehmen"); await wawi.wait_for_timeout(500)
        check(not await wawi.evaluate(f"evDone(data.events.find(e => e.id === 'e1'), '{d0}')"), "Abhaken zurückgenommen")
        # Doppelklick auf den Termin legt keinen neuen an
        await wawi.dblclick(chip); await wawi.wait_for_timeout(300)
        check('Neuer Termin' not in await dlg(wawi) and 'Termin' in await dlg(wawi), "Doppelklick auf einen Termin öffnet ihn – kein neuer Termin"); await closedlg(wawi)
        await wawi.dblclick(f".day[onclick*=\"{d0}\"] .num"); await wawi.wait_for_timeout(300)
        check('Neuer Termin' in await dlg(wawi), "Doppelklick auf eine freie Stelle trägt weiterhin einen Termin ein"); await closedlg(wawi)
        # ---- Aufgabe anklicken
        await wawi.click(".day .chip.tk[data-id='t1']"); await wawi.wait_for_timeout(250)
        check('Aufgabe' in await dlg(wawi) and 'Kasse zählen' in await wawi.inner_text('#dlgB') and 'Am Abend' in await wawi.inner_text('#dlgB'), "Aufgabe öffnet sich mit Beschreibung")
        check([await wawi.locator(f"#dlgF >> text={t}").count() for t in ['Erledigt', 'Bearbeiten', 'Löschen']] == [1, 1, 1] and await wawi.locator('#dlgB .actions').is_visible() is False, "Aufgabe: Erledigt / Bearbeiten / Löschen unten")
        await wawi.click("#dlgF >> text=✓ Erledigt"); await wawi.wait_for_timeout(250)
        check('erledigt' in (await dlg(wawi)).lower() and await wawi.locator('#dName').count() == 1, "„✓ Erledigt“ führt zum Abhaken mit Name"); await closedlg(wawi)
        # Chef-Aufgabe am Mitarbeiter-PC: nur abhaken
        await chef.evaluate(f"mutate(d => {{ d.tasks.push({{id:'t2', title:'Chef-Aufgabe', due:'{d0}', status:'offen', prio:'normal', createdAt:Date.now(), createdByRole:'chef', for:[], updatedAt:Date.now()}}); }})"); await chef.wait_for_timeout(300)
        await sync(wawi); await wawi.click(".day .chip.tk[data-id='t2']"); await wawi.wait_for_timeout(250)
        check(await wawi.locator("#dlgF >> text=Bearbeiten").count() == 0 and await wawi.locator("#dlgF >> text=Erledigt").count() == 1, "Chef-Aufgabe: am Mitarbeiter-PC nur abhaken"); await closedlg(wawi)
        # ---- Vollbild
        await wawi.evaluate("toggleCalFull()"); await wawi.wait_for_timeout(200)
        await wawi.click(chip); await wawi.wait_for_timeout(250)
        check('Termin' in await dlg(wawi), "Auch im Vollbild lässt sich der Termin öffnen"); await closedlg(wawi); await wawi.evaluate("toggleCalFull()")
        # ---- Löschen über das Fenster
        await wawi.click(chip); await wawi.wait_for_timeout(250); await wawi.click("#dlgF >> text=🗑 Löschen"); await wawi.wait_for_timeout(200); await wawi.click("#dlgF >> text=Löschen"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!data.events.some(e => e.id === 'e1')"), "Löschen über das Fenster (mit Rückfrage)")
        # ---- HTML-Schutz
        await wawi.evaluate(f"""mutate(d => {{ d.events.push({{id:'e2', title:'<img src=x onerror="window.__x=1">', note:'<b>fett</b>', date:'{d0}', allDay:true, for:[], createdAt:Date.now(), updatedAt:Date.now()}}); }})"""); await wawi.wait_for_timeout(300)
        await wawi.click(".day .chip[data-ev='e2']"); await wawi.wait_for_timeout(200)
        check(await wawi.locator('#dlgB img').count() == 0 and not await wawi.evaluate("window.__x") and '<b>fett</b>' in await wawi.inner_text('#dlgB'), "HTML-Schutz im Fenster"); await closedlg(wawi)

        # ================= Urlaubskalender =================
        dA = await chef.evaluate("(()=>{let n=dnum(today())+14; for(;;n++){const d=isoFromDnum(n); if(wdIdx(d)===0 && !vacLegalHol(d) && !vacLegalHol(isoFromDnum(n+1))) return d;}})()")
        dB = await chef.evaluate(f"isoFromDnum(dnum('{dA}')+1)"); dC = await chef.evaluate(f"isoFromDnum(dnum('{dA}')+2)")
        await chef.evaluate(f"""mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.areas.absent = [{{id:'ab1', name:'Cleo Probe', why:'krank', from:'{dC}', to:'{dC}', by:'X', at:Date.now()}}]; const now = Date.now();
          d.vac = {{ reqs: [{{id:'v1', who:'Cleo Probe', short:'CP', kind:'urlaub', from:'{dA}', to:'{dA}', prio:'normal', createdAt:now, updatedAt:now}}],
            swaps: [{{id:'w1', title:'Notdienst-Tausch', note:'Geheime Notiz', a:'Anna Beispiel', b:'Bert Muster', day:{{d:'{dA}', h:'v'}}, mode:'tausch', offers:[{{d:'{dB}', h:'all'}}], state:'ok', turn:'Bert Muster', take:{{d:'{dB}', h:'all'}},
              hist:[{{at:now-60000, by:'Anna Beispiel', act:'neu', text:'Geheime Notiz'}}, {{at:now, by:'Bert Muster', act:'ok', text:''}}], ack:{{}}, arch:{{}}, createdAt:now-60000, createdBy:'Test', createdByRole:'hv', updatedAt:now}}] }}; }})"""); await chef.wait_for_timeout(400)
        await chef.evaluate(f"setView('vac'); vacMonth = firstOfMonth(new Date('{dA}T12:00')); render()"); await chef.wait_for_timeout(250)
        await chef.click(f".vday[data-d='{dA}'] .vch[data-id='v1']"); await chef.wait_for_timeout(250)
        check('Urlaub' in await dlg(chef) and 'Cleo Probe' in await dlg(chef) and await chef.locator("#dlgF >> text=Genehmigen").count() == 1, "Chef: Urlaub im Urlaubskalender anklicken öffnet den Antrag zum Entscheiden"); await closedlg(chef)
        await chef.click(f".vday[data-d='{dA}'] .vch.k-swap"); await chef.wait_for_timeout(250)
        t = await chef.inner_text('#dlgB')
        check('Notdienst-Tausch' in await dlg(chef) and 'Geheime Notiz' in t and 'Löschen' in await chef.inner_text('#dlgF'), "Chef: Schichttausch anklicken – mit Notiz, Löschen möglich"); await closedlg(chef)
        await chef.click(f".vday[data-d='{dC}'] .vch.s-abs"); await chef.wait_for_timeout(200)
        check('Cleo Probe' in await chef.inner_text('#dlgB') and 'Krank' in await dlg(chef), "Krank/Urlaub aus den Arbeitsbereichen anklicken: Hinweis"); await closedlg(chef)
        # Unbeteiligte Mitarbeiterin sieht genau, wer wann wie tauscht – ohne Notiz
        await sync(wawi); await wawi.evaluate(f"setView('vac'); vacLogin('Cleo Probe'); vacMonth = firstOfMonth(new Date('{dA}T12:00')); render()"); await wawi.wait_for_timeout(250)
        await wawi.click(f".vday[data-d='{dB}'] .vch.k-swap"); await wawi.wait_for_timeout(250)
        t = await wawi.inner_text('#dlgB')
        check(all(x in t for x in ['Wer gibt ab?', 'Anna Beispiel', 'Wer übernimmt?', 'Bert Muster', 'Wann?', 'nur vormittags', 'Wie ausgeglichen?', 'Tausch', 'Stand', 'vereinbart', 'Wo eingetragen?', 'Arbeitsplatz HV']), f"Schichttausch anklicken: wer, wann, wie, Stand, wo eingetragen {t!r}")
        check('Geheime Notiz' not in t and await wawi.locator('#swTitleE').count() == 0, "Unbeteiligte: keine Notiz, kein Bearbeiten"); await closedlg(wawi)
        # Beteiligter: Überschrift bearbeiten
        await wawi.evaluate("vacLogin('Bert Muster')"); await wawi.wait_for_timeout(200)
        await wawi.click(f".vday[data-d='{dA}'] .vch.k-swap"); await wawi.wait_for_timeout(250)
        check(await wawi.locator('#swTitleE').count() == 1 and 'Geheime Notiz' in await wawi.inner_text('#dlgB'), "Beteiligte sehen Notiz/Verlauf und können die Überschrift ändern")
        await wawi.fill('#swTitleE', 'Notdienst getauscht'); await wawi.click("#dlgB >> text=Speichern"); await wawi.wait_for_timeout(500); await closedlg(wawi)
        check('Notdienst getauscht' in await wawi.inner_text(f".vday[data-d='{dA}'] .vchips"), "Geänderte Überschrift steht im Kalender")
        # Mitarbeiter klickt fremden Antrag: ansehen, ohne Grund
        await wawi.click(f".vday[data-d='{dA}'] .vch[data-id='v1']"); await wawi.wait_for_timeout(250)
        check('Cleo Probe' in await dlg(wawi) and await wawi.locator("#dlgF >> text=Genehmigen").count() == 0, "Mitarbeiter: fremden Urlaub ansehen (ohne Entscheiden)"); await closedlg(wawi)
        # Doppelklick auf einen Eintrag: kein neuer Antrag
        await wawi.dblclick(f".vday[data-d='{dA}'] .vch.k-swap"); await wawi.wait_for_timeout(500)
        check('eintragen' not in (await dlg(wawi)).lower(), f"Doppelklick auf einen Eintrag legt keinen Urlaub an ({await dlg(wawi)})"); await closedlg(wawi)
        # „Im Kalender anklicken“ bei einer Tauschanfrage: Klick auf einen Eintrag zählt als Tag
        await wawi.evaluate(f"vacSwapNew('{dC}')"); await wawi.wait_for_timeout(200); await wawi.click(".swslot[data-k='day'] .swcal"); await wawi.wait_for_timeout(200)
        await wawi.click(f".vday[data-d='{dA}'] .vch.k-swap"); await wawi.wait_for_timeout(300)
        check('Tauschanfrage stellen' in await dlg(wawi) and await wawi.input_value(".swslot[data-k='day'] input") == dA, "Beim Tag-Anklicken für die Tauschanfrage zählt ein Klick auf einen Eintrag als Tag"); await wawi.evaluate("swCancel()")
        # ---- Anleitung
        g = await chef.evaluate("GUIDE().find(x => x.k === 'cal').s.map(s => s[0])")
        check('Einen Eintrag im Kalender anklicken' in g, "Anleitung: neuer Abschnitt „Einen Eintrag im Kalender anklicken“")
        await chef.evaluate("openGuide()"); await chef.wait_for_timeout(200); await chef.fill('#guideQ', 'termin anklicken bearbeiten'); await chef.wait_for_timeout(400)
        check('Einen Eintrag im Kalender anklicken' in await chef.inner_text('#gBody'), "Anleitung: Suche findet es")
        # ---- Bilder
        await wawi.evaluate(f"setView('cal'); calMonth=firstOfMonth(new Date('{d0}T12:00')); render(); document.getElementById('toasts').innerHTML=''"); await wawi.wait_for_timeout(200)
        await wawi.evaluate(f"""mutate(d => {{ d.events.push({{id:'e3', title:'Teambesprechung', date:'{d0}', allDay:false, start:'14:00', end:'15:00', note:'Thema: Urlaubsplanung 2027', color:'green', remind:30, for:[], createdAt:Date.now(), createdBy:'Test', createdByRole:'chef', updatedAt:Date.now()}}); }})"""); await wawi.wait_for_timeout(300)
        await wawi.click(".day .chip[data-ev='e3']"); await wawi.wait_for_timeout(300)
        await wawi.screenshot(path='screenshot_v729_termin.png'); await closedlg(wawi)
        await wawi.evaluate(f"setView('vac'); vacLogin('Cleo Probe'); vacMonth = firstOfMonth(new Date('{dA}T12:00')); render(); document.getElementById('toasts').innerHTML=''"); await wawi.wait_for_timeout(250)
        await wawi.click(f".vday[data-d='{dA}'] .vch.k-swap"); await wawi.wait_for_timeout(300)
        await wawi.screenshot(path='screenshot_v729_tausch.png'); await closedlg(wawi)
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
