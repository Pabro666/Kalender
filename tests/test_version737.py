"""Test Version 7.37: Sicherheit – manipulierte Kennungen (kein eingeschleuster Code), javascript:-Links, gleichzeitiges Speichern zweier PCs,
Serientermin mit riesiger Anzahl friert nicht ein, kaputte Einträge stürzen nicht ab, leere Datendatei wird nicht überschrieben,
„Zip-Bombe“ in Word-Dateien, besondere Namen (__proto__, constructor). Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, io, zipfile, base64, time
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

BAD1 = 'q1"><img src=x onerror="window.__x=1">'
BAD2 = "c');window.__x=2;//"
BAD3 = "e1\\');window.__x=3;//"

def bomb():
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<Types/>')
        z.writestr('word/document.xml', b'<w:document>' + b'0' * (60 * 1024 * 1024) + b'</w:document>')
    return base64.b64encode(b.getvalue()).decode()

async def raw_write(pg, obj):
    await pg.evaluate("d => writeDisk(d)", obj); await pg.wait_for_timeout(100)

async def views(pg):
    for v in ['cal', 'areas', 'apo', 'memo', 'vac', 'guide']:
        await pg.evaluate(f"setView('{v}')"); await pg.wait_for_timeout(250)
    await pg.evaluate("openSettings('vac')"); await pg.wait_for_timeout(250)
    await pg.evaluate("setView('cal')"); await pg.wait_for_timeout(200)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.40', "Version 7.37 in index.html und version.json")
        base = await chef.evaluate("JSON.parse(JSON.stringify(data))")
        T = await chef.evaluate("today()")

        # ---- 1+2: manipulierte Kennungen
        d = json.loads(json.dumps(base))
        d['tasks'] = [{'id': BAD1, 'title': 'Testaufgabe A', 'status': 'offen', 'due': T, 'createdAt': 1, 'updatedAt': 1},
                      {'id': 'normal_123', 'title': 'Testaufgabe B', 'status': 'offen', 'due': T, 'createdAt': 1, 'updatedAt': 1}]
        d['events'] = [{'id': BAD3, 'title': 'Testtermin', 'date': T, 'allDay': True, 'exdates': []}]
        d['taskSeries'] = [{'id': BAD1, 'title': 'Testserie', 'date': T, 'rec': {'freq': 'day', 'interval': 1, 'endType': 'never'}, 'genUntil': T}]
        d['chat'] = [{'id': BAD2, 'at': int(time.time() * 1000), 'pc': 'x', 'role': 'wawi', 'name': 'Test', 'text': 'Hallo'}]
        d['areas'] = {'people': [{'name': 'Anna Beispiel', 'short': 'AB'}], 'items': [{'id': BAD1, 'title': 'Testbereich', 'freq': 'daily', 'days': [0,1,2,3,4,5], 'assign': 'none', 'order': 1, 'createdAt': 1}],
                      'absent': [{'id': BAD2, 'name': 'Anna Beispiel', 'why': 'krank', 'from': T, 'to': T}]}
        d['vac'] = {'minSp': [{'id': BAD1, 'kind': 'range', 'name': 'Test', 'from': '01-01', 'to': '12-31', 'm': {}}]}
        await raw_write(chef, d); await sync(chef, wawi)
        ids = await chef.evaluate("[data.tasks.map(t => t.id), data.events[0].id, data.taskSeries[0].id, data.chat[0].id, data.areas.items[0].id, data.areas.absent[0].id, data.vac.minSp[0].id]")
        check(ids[0][1] == 'normal_123' and all(x.startswith('x') for x in [ids[0][0]] + ids[1:]), f"Gefährliche Kennungen ersetzt, normale bleiben {ids}")
        ids2 = await wawi.evaluate("[data.tasks[0].id, data.events[0].id]")
        check(ids2 == [ids[0][0], ids[1]], "Ersatz-Kennung ist auf jedem PC gleich")
        await views(chef); await views(wawi)
        # Löschen-Knöpfe anklicken (früher: Code beim Klick)
        for pg in (chef, wawi):
            for sel, v in [("[onclick^='arAbsDel']", 'areas'), ("[onclick^='chatDel']", 'cal')]:
                await pg.evaluate(f"setView('{v}')"); await pg.wait_for_timeout(250)
                k = await pg.evaluate("s => { const e = document.querySelector(s); if (!e) return 0; e.click(); return 1; }", sel)
                if pg is chef: check(k == 1, f"Löschen-Knopf {sel} vorhanden"); await pg.wait_for_timeout(200); await pg.evaluate("closeDlg()")
            await pg.evaluate("setView('cal')"); await pg.wait_for_timeout(200)
        x = [await chef.evaluate("window.__x"), await wawi.evaluate("window.__x")]
        check(x == [None, None] and await chef.locator("img[src=x]").count() == 0, f"Kein eingeschleuster Code in allen Reitern und beim Löschen-Klick {x}")
        check(await chef.locator(".tcard:has-text('Testaufgabe A'), .task:has-text('Testaufgabe A'), #tCol :text('Testaufgabe A')").count() > 0, "Eintrag mit ersetzter Kennung wird normal angezeigt")
        n = await chef.evaluate("data.tasks.length")
        await chef.evaluate(f"markDone(data.tasks[0].id)"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.tasks.find(t => t.title === 'Testaufgabe A').status") == 'erledigt' or await chef.evaluate("!!document.getElementById('dlg').open"), "… und lässt sich bedienen (Abhaken)")
        await chef.evaluate("closeDlg()")
        # Meldungs-Knöpfe mit gefährlicher Kennung aus dem PC-Speicher
        await chef.evaluate(f"notes.push({{id: {json.dumps(BAD2)}, ts: Date.now(), title: 'T', text: 'x', kind: 'rem', read: false, ref: {{type: 'ev', id: {json.dumps(BAD2)}, day: {json.dumps(BAD2)}, clear: true}}, target: {{view: 'cal'}}, cat: 'cal'}}); renderNotes && renderNotes(); 0")
        await chef.evaluate("document.getElementById('bellBtn').click()"); await chef.wait_for_timeout(300)
        for sel in ["#npanel [onclick*='toggleEvDone']", "#npanel [onclick*='markRead']"]:
            l = chef.locator(sel)
            if await l.count(): await l.first.click(force=True); await chef.wait_for_timeout(150)
        check(await chef.evaluate("window.__x") is None, "Meldungs-Knöpfe: kein eingeschleuster Code")
        await chef.evaluate("document.getElementById('npanel').style.display = 'none'; closeDlg()")

        # ---- 3: javascript:-Links
        opened = []
        await chef.evaluate("window.__open = []; window.open = (u, t, f) => { window.__open.push([u, f]); return null; }; 0")
        await chef.evaluate(f"setView('cal'); addEvent('{T}')"); await chef.wait_for_timeout(300)
        await chef.fill('#evTitle', 'Linktest'); await chef.fill('#evLink', 'javascript:window.__x=9')
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("!data.events.some(e => e.title === 'Linktest')") and await chef.evaluate("document.getElementById('evLink').classList.contains('bad')"), "javascript:-Link wird beim Speichern abgelehnt (Fenster bleibt offen, Feld rot)")
        check(await chef.input_value('#evTitle') == 'Linktest', "Eingetipptes bleibt erhalten")
        await chef.fill('#evLink', 'X:\\Rechnungen'); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.events.some(e => e.title === 'Linktest' && e.link === 'X:\\\\Rechnungen')"), "Datei-Pfad als Link wird gespeichert")
        await chef.evaluate("closeDlg()")
        for link, ok in [('javascript:window.__x=9', False), ('JaVaScRiPt:alert(1)', False), ('data:text/html,<b>x</b>', False), ('www.beispiel.de', True), ('info@beispiel.de', True), ('X:\\Rechnungen', True), ('https://beispiel.de/a b', True)]:
            await chef.evaluate("d => mutate(x => { x.events.push({id: 'lk' + Math.random().toString(36).slice(2), title: 'L', date: today(), allDay: true, link: d}); })", link); await chef.wait_for_timeout(300)
            await chef.evaluate("window.__open = []; openLink(data.events[data.events.length - 1].id)"); await chef.wait_for_timeout(100)
            o = await chef.evaluate("window.__open"); await chef.evaluate("closeDlg()")
            check((len(o) == 1 and o[0][1] == 'noopener') if ok else (o == []), f"Link {link!r}: {'wird geöffnet (noopener)' if ok else 'wird NICHT geöffnet'} {o}")
        check(await chef.evaluate("window.__x") is None, "Kein javascript: ausgeführt")

        # ---- 4: gleichzeitiges Speichern
        await chef.evaluate("mutate(d => { d.tasks = []; })"); await chef.wait_for_timeout(400); await sync(wawi)
        js = "k => { for (let i = 0; i < 15; i++) mutate(d => { d.tasks.push({id: k + i, title: 'Gleichzeitig ' + k + i, status: 'offen', createdAt: Date.now(), updatedAt: Date.now()}); }); return queue; }"
        await asyncio.gather(chef.evaluate(js, 'c'), wawi.evaluate(js, 'w'))
        await chef.wait_for_timeout(800); await sync(chef)
        cnt = await chef.evaluate("data.tasks.filter(t => t.title.startsWith('Gleichzeitig')).length")
        check(cnt == 30, f"15 + 15 gleichzeitig gespeicherte Aufgaben – alle da ({cnt} von 30)")

        # ---- 5: Serientermin friert nicht ein
        await chef.evaluate("mutate(d => { d.events.push({id: 'frz', title: 'Riesenserie', date: '1000-01-01', allDay: true, rec: {freq: 'day', interval: 1, endType: 'count', count: 999999999}, exdates: []}); })"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.events.find(e => e.id === 'frz').rec.count") == 5000, "Anzahl der Wiederholungen auf 5000 begrenzt")
        t0 = time.time(); await chef.evaluate("for (let i = 0; i < 3; i++) { calMonth = new Date(calMonth.getFullYear(), calMonth.getMonth() + 1, 1); render(); } calMonth = firstOfMonth(new Date()); render()")
        dt = time.time() - t0
        check(dt < 5, f"Kalender bleibt schnell ({dt:.1f} s)")
        check(await chef.evaluate("occursOn(data.events.find(e => e.id === 'frz'), today())") is False, "Riesenserie aus dem Jahr 1000 ist längst zu Ende")
        await chef.evaluate("setView('cal'); addEvent(today())"); await chef.wait_for_timeout(300)
        check(await chef.get_attribute('#rCount', 'max') == '1000', "Formular: höchstens 1000 Wiederholungen")
        await chef.evaluate("closeDlg(); mutate(d => { d.events = d.events.filter(e => e.id !== 'frz'); })"); await chef.wait_for_timeout(400)

        # ---- 6: kaputte Einträge
        d = await chef.evaluate("JSON.parse(JSON.stringify(data))")
        d['tasks'] = [None, 5, 'x', {'id': 'ok1', 'title': 'Heile Aufgabe', 'status': 'offen', 'due': 5}]
        d['events'] = [None, {'id': 'e5', 'title': 'Kaputt', 'date': 5}, {'id': 'e6', 'title': 'Heil', 'date': T, 'allDay': True, 'rec': 'kaputt'}]
        d['taskSeries'] = [None]
        d['areas']['items'] = [None, {'id': 'a1', 'title': 'Heil', 'freq': 'daily', 'assign': 'none'}]
        await raw_write(chef, d); e0 = len(errs); await sync(chef, wawi); await views(chef); await views(wawi)
        check(len(errs) == e0 and await chef.locator('#renderErr').count() == 0, f"Kaputte Einträge: kein Absturz {errs[e0:]}")
        check(await chef.evaluate("[data.tasks.length, data.tasks[0].due, data.events.length, data.events[0].rec]") == [1, None, 1, None], "Kaputtes entfernt bzw. repariert, Heiles bleibt")
        # Fehler beim Zeichnen → Hinweis statt leerer Seite
        await chef.evaluate("window.__r = renderMain; renderMain = () => { throw new Error('Testfehler'); }; render()"); await chef.wait_for_timeout(150)
        check(await chef.locator('#renderErr').count() == 1 and 'Testfehler' in await chef.inner_text('#renderErr'), "Fehler beim Zeichnen: Hinweis mit Ausweg")
        await chef.evaluate("renderMain = window.__r; setView('cal')"); await chef.wait_for_timeout(200)

        # ---- 7: leere Datendatei
        await chef.evaluate("mutate(d => { d.tasks.push({id: 'keep', title: 'Bleibt erhalten', status: 'offen'}); })"); await chef.wait_for_timeout(500)
        full = await chef.evaluate("readRawText()")
        await chef.evaluate("(async () => { const w = await (await dirHandle.getFileHandle(DATA_FILE)).createWritable(); await w.write(''); await w.close(); })()"); await chef.wait_for_timeout(200)
        await chef.evaluate("closeDlg(); mutate(d => { d.tasks.push({id: 'neu', title: 'Neu', status: 'offen'}); })"); await chef.wait_for_timeout(500)
        raw = await chef.evaluate("readRawText()")
        check(raw == '', "Leere Datendatei wird NICHT mit leeren Daten überschrieben")
        check('leer' in await chef.inner_text('#dlgB') and 'nicht' in await chef.inner_text('#dlgB'), "Hinweis „Datendatei leer … nicht gespeichert“")
        await chef.evaluate("closeDlg(); reload(true)"); await chef.wait_for_timeout(300)
        check('leer' in await chef.inner_text('#statusTxt'), f"Statusanzeige oben: {await chef.inner_text('#statusTxt')}")
        await chef.evaluate("t => (async () => { const w = await (await dirHandle.getFileHandle(DATA_FILE)).createWritable(); await w.write(t); await w.close(); })()", full)
        await sync(chef)
        check(await chef.evaluate("data.tasks.some(t => t.id === 'keep')"), "Nach dem Zurückkopieren ist alles wieder da")

        # ---- 8: Zip-Bombe
        r = await chef.evaluate("""b64 => (async () => { const u = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); try { const z = await zipOpen(u.buffer); await z.text('word/document.xml'); return 'geöffnet'; } catch(e){ return e.message; } })()""", bomb())
        check('zu groß' in r, f"„Zip-Bombe“ wird nicht entpackt ({r[:60]})")
        r = await chef.evaluate("""(async () => { try { await zipOpen(new Uint8Array(100).buffer); return 'x'; } catch(e){ return e.message; } })()""")
        check('keine gültige' in r, "Kaputte Datei: verständliche Meldung")

        # ---- 9: besondere Namen
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(300)
        await chef.fill('#arNewName', '__proto__'); await chef.evaluate("arPersonAdd()"); await chef.wait_for_timeout(300)
        check('nicht möglich' in await chef.inner_text('#dlg') and await chef.evaluate("!A().people.some(p => p.name === '__proto__')"), "Name „__proto__“ wird abgelehnt")
        await chef.evaluate("closeDlg()")
        d = await chef.evaluate("JSON.parse(JSON.stringify(data))")
        d['areas']['people'] = [{'name': 'constructor', 'short': 'CO'}, {'name': 'Bert Muster', 'short': 'BM'}]
        await raw_write(chef, d); await sync(chef)
        check(await chef.evaluate("A().people.map(p => p.name)") == ['constructor_', 'Bert Muster'], "Gespeicherter Name „constructor“ wird zu „constructor_“")
        await chef.evaluate("vacSetRaw(v => { vacPerson(v, '__proto__').days = 5; vacPerson(v, 'Bert Muster').days = 7; })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[({}).days, vacDaysOf('Bert Muster')]") == [None, 7], "Kein Verändern aller Objekte über „__proto__“")

        # ---- Anleitung
        await chef.evaluate("openGuide('help')"); await chef.wait_for_timeout(300)
        g = await chef.inner_text('#gBody')
        check('Datendatei leer oder beschädigt' in g and 'selben Augenblick' in g, "Anleitung: Abschnitt „Datendatei leer oder beschädigt“")
        await chef.evaluate("openGuide('cal')"); await chef.wait_for_timeout(300)
        check('höchstens 1000' in await chef.inner_text('#gBody') and 'rot markiert' in await chef.inner_text('#gBody'), "Anleitung Kalender: Link-Regel und 1000 Wiederholungen")

        errs = [e for e in errs if 'Testfehler' not in e]
        print('ERRS', errs)
        check(not errs, "Keine JavaScript-Fehler")
        await b.close()
        print('FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
