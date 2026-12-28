"""Test Version 7.38: Einstellungen übersichtlich – „Erste Einrichtung dieses PCs“, neuer Bereich „🖥️ Anzeige & Bedienung“, keine doppelten
Schalter, richtige Schildchen, Schnell-Einstellung Laut/Normal/Leise/Aus je Bereich (Feineinstellungen zugeklappt), Suche nach Treffergüte,
Liste links mit „weitere Punkte“, 🧹 ohne Speichern-Knöpfe, Warnung „Ferien fehlen“, Apotheker aus 👥 (einmalige Übernahme),
Memo-Archivzeit einstellbar. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

async def raw(pg):
    return json.loads(await pg.evaluate("readRawText()"))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        for pg in (chef, wawi): await pg.evaluate("lsSet('ncFine', null)")
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.49', "Version 7.38 in index.html und version.json")

        # ---- Liste links, Namen
        await chef.evaluate("openSettings('setup')"); await chef.wait_for_timeout(300)
        nav = await chef.inner_text('.set-nav')
        check('Erste Einrichtung dieses PCs' in nav and 'Initialisierung' not in nav, "„Installation und Initialisierung“ heißt jetzt „Erste Einrichtung dieses PCs“")
        order = await chef.evaluate("[...document.querySelectorAll('.set-nav .setths button[data-sec]')].map(b => b.dataset.sec)")
        check(order == ['setup', 'pc'] and await chef.evaluate("themeOf('disp')[0]") == 'design', f"Thema „Allgemeine Einstellungen“: Einrichtung, Arbeitsplatz; Anzeige & Bedienung unter 🎨 Design & Layout (ab 7.49) {order}")
        check('💻' in await chef.inner_text(".set-nav button[data-sec=pc]") and '🖥️' in await chef.evaluate("secTitle('disp')[0]"), "Symbole 🖥️ Anzeige & Bedienung, 💻 Arbeitsplatz & Programm")

        # ---- Anzeige & Bedienung
        await chef.evaluate("goSec('disp')"); await chef.wait_for_timeout(300)
        body = await chef.inner_text('#setBody')
        check(await chef.evaluate("['p_startView', 'p_zoom', 'p_closeAsk', 'p_arAsk'].every(i => document.getElementById(i))"), "🖥️ Anzeige & Bedienung: Startseite, Schriftgröße, Beim Schließen nachfragen, Kürzel beim Abhaken")
        check(body.count('gilt nur für diesen PC') >= 3 and 'gilt für alle PCs' not in body, "Alles dort mit dem Schild „gilt nur für diesen PC“")
        await chef.select_option('#p_zoom', '115'); await chef.wait_for_timeout(200)
        check(await chef.evaluate("document.body.style.zoom") == '1.15', "Schriftgröße wirkt sofort")
        await chef.select_option('#p_zoom', '100'); await chef.wait_for_timeout(200)
        await chef.click('#p_closeAsk + span'); await chef.wait_for_timeout(200)
        check(await chef.evaluate("pref('closeAsk')") == 'aus', "Beim Schließen nachfragen ausschaltbar")
        await chef.click('#p_closeAsk + span'); await chef.wait_for_timeout(200)
        await chef.screenshot(path='screenshot_v738_anzeige.png')
        for sec in ['cal', 'pc', 'areas', 'apo']:
            await chef.evaluate(f"openSettings('{sec}')"); await chef.wait_for_timeout(250)
            ids = await chef.evaluate("['p_zoom', 'p_startView', 'p_closeAsk', 'p_arAsk'].filter(i => document.getElementById(i))")
            check(ids == [], f"⚙️ → {sec}: keine doppelten Schalter mehr {ids}")
        await chef.evaluate("openSettings('cal')"); await chef.wait_for_timeout(250)
        cal = await chef.inner_text('#setBody')
        check('Startseite und Schriftgröße' not in cal and await chef.locator('#p_kw').count() == 0 and 'gilt für alle PCs' in cal, "📅: keine doppelten Verweise mehr, Kalender-Ansicht nicht mehr hier (ab 7.49)")
        await chef.evaluate("openSettings('disp')"); await chef.wait_for_timeout(250)
        check(await chef.locator('#p_kw').count() == 1 and await chef.locator('#p_calStart').count() == 1, "🖥️ Anzeige & Bedienung: mit Kalender-Ansicht (Monat/Liste, Feiertage, Kalenderwochen)")
        await wawi.evaluate("openSettings('areas')"); await wawi.wait_for_timeout(250)
        check('Kürzel beim Abhaken' not in await wawi.inner_text('#setBody') and await wawi.locator('#p_arAsk').count() == 0, "Warenwirtschaft 🧹: kein doppelter Schalter und kein Verweis mehr")

        # ---- Schildchen „auch für andere Arbeitsplätze“
        await chef.evaluate("openSettings('notif')"); await chef.wait_for_timeout(300)
        h = await chef.inner_text("#setBody .card:has(#p_allTasks) > h2")
        check('gilt für den Arbeitsplatz Chef-Büro' in h and 'nur für diesen PC' not in h, f"„Nur Meldungen für mich“: richtiges Schild „Arbeitsplatz“ ({h.strip()[:70]})")
        await chef.evaluate("lsSet('ncFine', '1'); openSettings('nc_tasks')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#p_allTasks').count() == 0 and 'ganz oben unter 🔔' in await chef.inner_text('#setBody'), "Chef-Büro: Schalter nur einmal (unter 🔔), bei Aufgaben ein Verweis")
        await wawi.evaluate("lsSet('ncFine', '1'); openSettings('nc_tasks')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#p_allTasks').count() == 1, "Warenwirtschaft: Schalter bei 🔔 Aufgaben")
        for pg in (chef, wawi): await pg.evaluate("lsSet('ncFine', null)")

        # ---- Schnell einstellen
        await chef.evaluate("openSettings('nc_tasks')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#npPre .npb').count() == 4 and await chef.inner_text('#npPre .npb.on') and 'Normal' in await chef.inner_text('#npPre .npb.on'), "4 Knöpfe, ab Werk „Normal“ hervorgehoben")
        check(await chef.evaluate("document.getElementById('ncFine').open") is False and not await chef.is_visible('#p_tasksToastSec'), "„Genau einstellen“ ist ab Werk zugeklappt")
        await chef.screenshot(path='screenshot_v738_schnell.png')
        await chef.click('#npPre .npb[data-np=laut]'); await chef.wait_for_timeout(700)
        r = await raw(chef); np = r['settings']['np']['chef']
        check(np.get('tasksVol') == 'sehrlaut' and np.get('tasksToastSec') == '0' and np.get('tasksWinStay') == 'an' and np.get('tasksRep') == '10', f"„Laut“: sehr laut, Fenster bleibt, Windows bleibt, 10× nachklingeln {np}")
        check('Laut' in await chef.inner_text('#npPre .npb.on'), "„Laut“ ist jetzt hervorgehoben")
        await chef.click('#npPre .npb[data-np=leise]'); await chef.wait_for_timeout(700)
        check(await chef.evaluate("[ep('tasksVol'), ep('tasksWin'), ep('tasksToastSec'), ep('tasksRep'), ep('tasksImpLoud'), npPresetOf(ncat('tasks'))]") == ['leise', 'aus', '15', '0', 'an', 'leise'], "„Leise“: leise, keine Windows-Meldung, 15 Sek., kein Nachklingeln, Wichtiges deutlich")
        await chef.click('#npPre .npb[data-np=aus]'); await chef.wait_for_timeout(700)
        check(await chef.evaluate("[ep('tasksLevel'), wants('newTask'), wants('remEv')]") == ['aus', False, True], "„Aus“: Bereich ganz aus, andere Bereiche unberührt")
        await chef.click('#npPre .npb[data-np=normal]'); await chef.wait_for_timeout(700)
        r = await raw(chef); np = r['settings']['np'].get('chef', {})
        check(not any(k.startswith('tasks') for k in np), f"„Normal“: alles zurück auf ab Werk (nichts mehr gespeichert) {np}")
        await chef.click('#ncFine > summary'); await chef.wait_for_timeout(200)
        check(await chef.is_visible('#p_tasksToastSec') and await chef.evaluate("lsGet('ncFine')") == '1', "„Genau einstellen ▾“ klappt auf und bleibt gemerkt")
        await chef.select_option('#p_tasksToastSec', '30'); await chef.wait_for_timeout(500)
        check(await chef.locator('#npPre .npb.on').count() == 0 and await chef.locator('#npOwn').count() == 1, "Genau eingestellt: kein Knopf hervorgehoben, Hinweis „eigene Einstellung“")
        await chef.evaluate("render()"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("document.getElementById('ncFine').open"), "Aufgeklappt bleibt nach dem Neuzeichnen offen")
        await chef.click('#ncFine > summary'); await chef.wait_for_timeout(200)
        check(await chef.evaluate("lsGet('ncFine')") is None, "Zuklappen wird gemerkt")
        # Chat: Glocke bleibt eigene Sache; Memo ohne Nachklingeln
        await chef.evaluate("openSettings('nc_chat')"); await chef.wait_for_timeout(300)
        await chef.click('#npPre .npb[data-np=laut]'); await chef.wait_for_timeout(600)
        check(await chef.evaluate("[ep('chatBell'), ep('chatVol')]") == ['aus', 'sehrlaut'], "Chat „Laut“: Glocke bleibt wie sie war (Chat hat eigene Liste)")
        await chef.evaluate("openSettings('nc_memo')"); await chef.wait_for_timeout(300)
        check('nachklingeln' not in (await chef.inner_text("#npPre .npb[data-np=laut]")).lower(), "Memos: kein „Nachklingeln“ im Text (gibt es dort nicht)")
        # Chef stellt HV ein
        await chef.evaluate("openSettings('nc_cal'); npEdit = 'hv'; render()"); await chef.wait_for_timeout(300)
        await chef.click('#npPre .npb[data-np=leise]'); await chef.wait_for_timeout(700)
        r = await raw(chef)
        check(r['settings']['np'].get('hv', {}).get('calVol') == 'leise' and 'calVol' not in r['settings']['np'].get('chef', {}), "Chef-Büro stellt „Leise“ für HV ein – Chef-Büro selbst unverändert")
        await chef.evaluate("npEdit = ''; openSettings('notif')"); await chef.wait_for_timeout(300)
        tiles = await chef.inner_text('.ncgrid')
        check('⚡ 🔊 Laut' in tiles and '⚙️ Genau eingestellt' in tiles, "Kacheln zeigen die gewählte Schnell-Einstellung")

        # ---- Suche
        await chef.fill('#setQ', 'ton'); await chef.wait_for_timeout(500)
        first = await chef.inner_text('#setQRes button >> nth=0')
        check('Ton' in first.split('\n')[1] if '\n' in first else 'Ton' in first, f"Suche „ton“: erster Treffer ist eine Einstellung namens Ton ({first.replace(chr(10), ' | ')})")
        check('Beim Schließen' not in await chef.inner_text('#setQRes button >> nth=0'), "… nicht mehr „Beim Schließen nachfragen“")
        await chef.fill('#setQ', 'schrift'); await chef.wait_for_timeout(500)
        check('Schriftgröße' in await chef.inner_text('#setQRes button >> nth=0'), "Suche „schrift“: Schriftgröße zuerst")
        await chef.fill('#setQ', 'verschwindet nach'); await chef.wait_for_timeout(500)
        await chef.click('#setQRes button >> nth=0'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("setSec.startsWith('nc_') && document.getElementById('ncFine').open"), "Treffer in „Genau einstellen“: Abschnitt wird aufgeklappt")
        await chef.evaluate("lsSet('ncFine', null)"); await chef.fill('#setQ', ''); await chef.evaluate("setQ = ''; setSearch(''); openSettings('notif')"); await chef.wait_for_timeout(300)

        # ---- Liste links bei 1280 × 720
        await chef.set_viewport_size({'width': 1280, 'height': 720}); await chef.evaluate("window.scrollTo(0, 0); openSettings('notif')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.querySelector('.set-nav').classList.contains('more')"), "Kleiner Bildschirm: Hinweis „▼ weitere Punkte“")
        await chef.screenshot(path='screenshot_v738_liste.png')
        await chef.evaluate("const n = document.querySelector('.set-nav'); n.scrollTop = n.scrollHeight"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("document.querySelector('.set-nav').classList.contains('more')"), "… verschwindet, wenn ganz unten")
        await chef.set_viewport_size({'width': 1300, 'height': 1000}); await chef.wait_for_timeout(200)

        # ---- 🧹 ohne Speichern-Knöpfe
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(300)
        btns = await chef.evaluate("[...document.querySelectorAll('#setBody button')].map(b => b.textContent.trim()).filter(t => /speichern/i.test(t))")
        check(btns == [], f"🧹: keine Speichern-Knöpfe {btns}")
        await chef.fill('#arNameIn', 'Putzplan Test'); await chef.press('#arNameIn', 'Tab'); await chef.wait_for_timeout(500)
        await chef.fill('#arNotesIn', 'Testhinweis für alle'); await chef.click('#setBody .sechd'); await chef.wait_for_timeout(500)
        r = await raw(chef)
        check(r['settings'].get('areasName') == 'Putzplan Test' and r['areas'].get('notes') == 'Testhinweis für alle', "Name und Hinweise werden beim Verlassen des Feldes gespeichert")
        await chef.fill('#arNameIn', 'Arbeitsbereiche'); await chef.press('#arNameIn', 'Tab'); await chef.wait_for_timeout(400)

        # ---- Ferien fehlen (ab 7.43 sind alle Ferien bis 2030 eingebaut → für die Prüfung die eingebauten ausschalten)
        check(await chef.evaluate("vacFerienMissing()") == [], "Eingebaute Ferienordnung vollständig: keine Warnung")
        await chef.evaluate("vacSetRaw(v => { v.ferienOff = true; })"); await chef.wait_for_timeout(400)
        miss = await chef.evaluate("vacFerienMissing()")
        check(len(miss) >= 1, f"Fehlende Ferien erkannt: {miss}")
        await chef.evaluate("setView('vac')"); await chef.wait_for_timeout(400)
        w = await chef.inner_text('#vferWarn')
        check('Ferien fehlen' in w and miss[0] in w, "Urlaubsplanung (Chef-Büro): Hinweis „Ferien fehlen“")
        await chef.screenshot(path='screenshot_v738_ferien.png')
        await wawi.evaluate("setView('vac'); vacUser = null; render()"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('.vferwarn').count() == 0, "Mitarbeiter-PC: kein Hinweis")
        await chef.click('#vferWarn button'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("setSec") == 'ferien' and await chef.input_value('#vfName') == miss[0] and await chef.evaluate("document.activeElement.id") == 'vfName', "„Ferien eintragen“ öffnet ⚙️ → 🏖️, Name vorgeschlagen, Feld bereit")
        await chef.evaluate("""m => vacSetRaw(v => { v.ferien = (v.ferien || []).concat(m.map((n, i) => { const y = +n.match(/\\d{4}/)[0]; const mo = /Oster/.test(n) ? '04' : /Sommer/.test(n) ? '07' : /Herbst/.test(n) ? '10' : '12'; return { id: 'ft' + i, name: n, from: y + '-' + mo + '-20', to: y + '-' + mo + '-28' }; })); })""", miss)
        await chef.wait_for_timeout(500)
        check(await chef.evaluate("vacFerienMissing()") == [] and await chef.locator('.vferwarn').count() == 0, "Alle eingetragen → Hinweis verschwindet")
        await chef.evaluate("vacSetRaw(v => { v.ferienOff = false; v.ferien = (v.ferien || []).filter(f => !/^ft/.test(f.id)); })"); await chef.wait_for_timeout(400)

        # ---- Apotheker aus 👥 (einmalige Übernahme)
        d = await chef.evaluate("JSON.parse(JSON.stringify(data))")
        d['areas']['people'] = [{'name': 'Bert Muster', 'short': 'BM'}, {'name': 'Pia Probe', 'short': 'PP', 'grp': 'pta'}]
        d['apo'] = {'items': [{'id': 'notdienst', 'kind': 'notdienst', 'title': 'Notdienst', 'dates': ['2030-03-05'], 'ndPh': {'2030-03-05': 'Dr. Anna Beispiel'}}],
                    'pharmacists': [{'name': 'Dr. Anna Beispiel', 'short': 'AB'}, {'name': 'Bert Muster', 'short': 'BMU'}], 'resp': [{'name': 'Rezeptabrechnung', 'main': 'Dr. Anna Beispiel', 'dep': 'Bert Muster'}]}
        await chef.evaluate("d => writeDisk(d)", d); await sync(chef)
        check(await chef.evaluate("apoPharm().map(p => p.name).sort().join()") == 'Bert Muster,Dr. Anna Beispiel', "Vor der Übernahme: alte Apotheker-Liste zählt weiter")
        await chef.evaluate("apoPhMigrate()"); await chef.wait_for_timeout(700)
        r = await raw(chef); ppl = {x['name']: x for x in r['areas']['people']}
        check(ppl.get('Dr. Anna Beispiel', {}).get('grp') == 'apo' and ppl['Dr. Anna Beispiel'].get('short') == 'AB', "Übernahme: neuer Mitarbeiter mit Berufsgruppe Apotheker")
        check(ppl['Bert Muster'].get('grp') == 'apo' and ppl['Bert Muster']['short'] == 'BM' and ppl['Pia Probe'].get('grp') == 'pta', "Vorhandene Person ohne Gruppe → Apotheker (Kürzel bleibt), andere unberührt")
        check(r['apo'].get('phMig') == 1 and len(r['apo']['pharmacists']) == 2 and len(r['areas']['people']) == 3, "Nur einmal, alte Liste bleibt für ältere Programmstände in der Datei")
        await chef.evaluate("apoPhMigrate()"); await chef.wait_for_timeout(400)
        check(len((await raw(chef))['areas']['people']) == 3, "Zweiter Aufruf ändert nichts")
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(300)
        t = await chef.inner_text('#apoPhCard')
        check('Dr. Anna Beispiel' in t and 'Bert Muster' in t and 'Pia Probe' not in t and await chef.locator('#apoPhName').count() == 0, "⚙️ → 💊 zeigt die Apotheker aus 👥, keine eigene Eingabe mehr")
        await chef.screenshot(path='screenshot_v738_apotheker.png')
        await chef.click('#apoPhTeam'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'team', "Knopf führt zu 👥 Mitarbeiter")
        await chef.evaluate("arPerson(A().people.findIndex(p => p.name === 'Dr. Anna Beispiel'), 'name', 'Dr. Anna Neu')"); await chef.wait_for_timeout(600)
        r = await raw(chef)
        check(r['apo']['resp'][0]['main'] == 'Dr. Anna Neu' and r['apo']['items'][0]['ndPh']['2030-03-05'] == 'Dr. Anna Neu', "Umbenennen in 👥 ändert Verantwortungsbereich und Notdienst mit")
        check(await chef.evaluate("apoPhOpts('').includes('Dr. Anna Neu') && !apoPhOpts('').includes('Pia Probe')"), "Notdienst-Auswahl: nur Apotheker")

        # ---- Memo-Archivzeit
        def ago(days): return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
        d = await chef.evaluate("JSON.parse(JSON.stringify(data))")
        d['memos'] = {'items': [{'id': 'm1', 'title': 'Testmemo drei Monate', 'file': 'a.docx', 'date': ago(95), 'createdAt': 1},
                                {'id': 'm2', 'title': 'Testmemo fünf Wochen', 'file': 'b.docx', 'date': ago(36), 'createdAt': 1},
                                {'id': 'm3', 'title': 'Testmemo von Hand', 'file': 'c.docx', 'date': ago(5), 'createdAt': 1, 'arch': {'at': 1, 'by': 'Chef-Büro'}}]}
        await chef.evaluate("d => writeDisk(d)", d); await sync(chef, wawi)
        st = "MM().items.map(m => m.id + ':' + (memoArchived(m) ? 'A' : '-')).join()"
        check(await chef.evaluate(st) == 'm1:A,m2:-,m3:A' and await chef.evaluate("memoMonths()") == 2, "Ab Werk 2 Monate")
        await chef.evaluate("openSettings('memo')"); await chef.wait_for_timeout(300)
        await chef.select_option('#memArchM', '1'); await chef.wait_for_timeout(600)
        check(await chef.evaluate(st) == 'm1:A,m2:A,m3:A', "1 Monat: auch das 5 Wochen alte Memo im Archiv")
        await chef.select_option('#memArchM', '6'); await chef.wait_for_timeout(600)
        check(await chef.evaluate(st) == 'm1:-,m2:-,m3:A', "6 Monate: beide wieder aktuell, von Hand Archiviertes bleibt im Archiv")
        await chef.select_option('#memArchM', '0'); await chef.wait_for_timeout(600)
        check(await chef.evaluate(st) == 'm1:-,m2:-,m3:A' and 'nie automatisch' in await chef.inner_text('#setBody'), "„Nie“: nichts kommt automatisch ins Archiv")
        await sync(wawi)
        check(await wawi.evaluate(st) == 'm1:-,m2:-,m3:A', "Gilt an allen PCs")
        await wawi.evaluate("openSettings('memo')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator('#memArchM').count() == 0, "Mitarbeiter-PC kann es nicht ändern")
        await chef.select_option('#memArchM', '2'); await chef.wait_for_timeout(600)
        check('archM' not in (await raw(chef))['memos'], "Zurück auf 2: Eintrag fällt aus der Datei (wie ab Werk)")
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(300)

        # ---- Anleitung
        await chef.evaluate("openGuide('notif')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('Schnell einstellen' in g and 'Genau einstellen' in g, "Anleitung: „⚡ Schnell einstellen“")
        await chef.evaluate("openGuide('settings')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('Anzeige & Bedienung' in g and 'Wo gilt eine Einstellung?' in g and 'Erste Einrichtung dieses PCs' in g, "Anleitung Einstellungen: neue Bereiche, Schildchen")
        await chef.evaluate("openGuide('vac')"); await chef.wait_for_timeout(300)
        check('Ferien fehlen' in await chef.inner_text('#gBody'), "Anleitung Urlaub: Ferien-Warnung")
        await chef.evaluate("openGuide('apo')"); await chef.wait_for_timeout(300)
        check('Berufsgruppe' in await chef.inner_text('#gBody'), "Anleitung Apotheke: Apotheker aus 👥")
        await chef.evaluate("openGuide('memo')"); await chef.wait_for_timeout(300)
        check('12 Monaten' in await chef.inner_text('#gBody'), "Anleitung Memos: Archivzeit")
        await chef.fill('#guideQ', 'initialisierung'); await chef.wait_for_timeout(500)
        check('Die acht Themen' in await chef.inner_text('#gBody'), "Suche nach dem alten Namen findet die Einstellungen")
        await chef.evaluate("openSettings('disp')"); await chef.wait_for_timeout(200)

        print('ERRS', errs)
        check(not errs, "Keine JavaScript-Fehler")
        await b.close()
        print('FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
