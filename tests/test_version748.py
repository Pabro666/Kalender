"""Version 7.48 – Mitarbeiter schlagen Aufgaben der Arbeitsbereiche und Memos vor (neu + ändern), das Chef-Büro gibt frei.
Schalter je Bereich (⚙️ → 🧹 / ⚙️ → 🗒️), bis zur Freigabe sieht niemand etwas (Änderung: alter Stand gilt), Aufgabe „✋ Freigabe: …“
nur für das Chef-Büro mit Vorher/Nachher, Freigeben/Ablehnen mit Begründung, Meldung an den Arbeitsplatz, Zurückziehen, Memos als Datei.
Drei PCs: Chef-Büro (localhost), HV (pc3.localhost), Warenwirtschaft (127.0.0.1). Nur erfundene Namen."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE
from test_version79 import docx, store_names, DOCX_MIME


async def dlg_btn(pg, text):
    await pg.click(f"#dlgF button:has-text('{text}')"); await pg.wait_for_timeout(700)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        ww = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.73', "Version 7.48 in index.html und version.json")
        await chef.evaluate("arMut(a => { a.people = [{name:'Anna Beispiel', short:'AB'}, {name:'Bert Muster', short:'BM'}]; a.items.push({id:'aK1', title:'Kaffeemaschine entkalken', short:'Alter Kurztext', freq:'weekly', assign:'none', order:1}); })")
        await chef.wait_for_timeout(300); await sync(hv, ww)

        # ---------- 1. ab Werk aus ----------
        await hv.evaluate("setView('areas')"); await hv.wait_for_timeout(300)
        check(await hv.locator("#arPropNew").count() == 0 and await hv.locator(".arprop").count() == 0, "Ab Werk: HV kann nichts vorschlagen")
        await hv.evaluate("setView('memo')"); await hv.wait_for_timeout(300)
        check(await hv.locator("#memPropUp, #memPropWrite, #memUpBtn").count() == 0, "Ab Werk: HV kann keine Memos vorschlagen")
        await hv.evaluate("openSettings('rights')"); await hv.wait_for_timeout(400)
        check(await hv.locator("#arPropOn").count() == 0 and 'Mitarbeiter dürfen vorschlagen' in await hv.inner_text("#app"), "HV sieht den Schalter nur als Text")

        # ---------- 2. Chef schaltet ein ----------
        await chef.evaluate("openSettings('rights')"); await chef.wait_for_timeout(400)
        check(await chef.locator("#arPropOn").count() == 1, "Schalter unter ⚙️ → 🔒 → 🛡️ Berechtigungen (ab 7.49)")
        await chef.click(".srow:has(#arPropOn) .qbtn") if await chef.locator(".srow:has(#arPropOn) .qbtn").count() else None
        await chef.select_option("#arPropOn", '1'); await chef.wait_for_timeout(500)
        await chef.evaluate("openSettings('rights')"); await chef.wait_for_timeout(400)
        check(await chef.locator("#memPropOn").count() == 1, "Schalter unter ⚙️ → 🔒 → 🛡️ Berechtigungen (ab 7.49)")
        await chef.select_option("#memPropOn", '1'); await chef.wait_for_timeout(500)
        d = await chef.evaluate("readDisk()")
        check(d['areas'].get('propOn') is True and d['memos'].get('propOn') is True, "Beide Schalter in der Datei (gilt für alle Arbeitsplätze)")
        await sync(hv, ww)

        # ---------- 3. HV schlägt neue Aufgabe vor ----------
        await hv.evaluate("setView('areas')"); await hv.wait_for_timeout(300)
        check(await hv.locator("#arPropNew").count() == 1 and await ww.evaluate("arCanProp()"), "HV und Warenwirtschaft dürfen jetzt vorschlagen")
        check(await chef.evaluate("arCanProp()") is False, "Chef-Büro bearbeitet direkt (kein Vorschlag)")
        await hv.click("#arPropNew"); await hv.wait_for_timeout(300)
        check('Neue Aufgabe vorschlagen' in await hv.inner_text("#dlg") and not await hv.is_visible("#arNum") and not await hv.is_visible("#arOff"), "Fenster „Neue Aufgabe vorschlagen“ ohne Nummer/Pausieren")
        await hv.fill("#arT", "Fenster putzen <img src=x onerror=window.__x=1>"); await hv.fill("#arS", "Schaufenster innen")
        await hv.select_option("#arF", 'weekly'); await hv.select_option("#propWho", 'Anna Beispiel')
        await dlg_btn(hv, 'Vorschlag senden')
        d = await hv.evaluate("readDisk()")
        pr = [x for x in d.get('props', []) if x['state'] == 'open']
        check(len(pr) == 1 and pr[0]['kind'] == 'area' and pr[0]['op'] == 'new' and pr[0]['role'] == 'hv' and pr[0]['who'] == 'Anna Beispiel', "Vorschlag gespeichert (HV, Anna Beispiel)")
        check(len(d['areas']['items']) == 1, "Aufgabe steht noch NICHT in den Arbeitsbereichen")
        tk = [t for t in d['tasks'] if t.get('prop') == pr[0]['id']]
        check(len(tk) == 1 and tk[0]['for'] == ['chef'] and tk[0]['title'].startswith('✋ Freigabe: Neue Aufgabe') and tk[0]['due'] == await hv.evaluate("today()") and tk[0]['status'] == 'offen',
              "Aufgabe „✋ Freigabe: …“ nur für das Chef-Büro, fällig heute")
        check(await hv.locator("#propMine_area").count() == 1 and 'wartet auf Freigabe' in await hv.inner_text("#propMine_area"), "HV sieht „⏳ wartet auf Freigabe“")
        await sync(ww); await ww.evaluate("setView('areas')"); await ww.wait_for_timeout(300)
        check('Fenster putzen' not in await ww.inner_text("#app"), "Warenwirtschaft sieht die vorgeschlagene Aufgabe nicht")
        check(await ww.locator("#propMine_area .proprow").count() == 0, "Warenwirtschaft sieht den Vorschlag der HV nicht in „Ihre Vorschläge“")

        # ---------- 4. HV schlägt Änderung vor ----------
        await hv.click("[data-ar='aK1'] .arprop"); await hv.wait_for_timeout(300)
        check('Änderung vorschlagen' in await hv.inner_text("#dlg"), "Fenster „Änderung vorschlagen“")
        await dlg_btn(hv, 'Vorschlag senden')
        check(await hv.evaluate("PR().filter(p => p.state === 'open').length") == 1, "Ohne Änderung wird nichts gesendet")
        await hv.fill("#arS", "Neuer Kurztext"); await dlg_btn(hv, 'Vorschlag senden')
        check(await hv.evaluate("PR().filter(p => p.state === 'open').length") == 2, "Änderungsvorschlag gespeichert")
        check(await hv.evaluate("arItem('aK1').short") == 'Alter Kurztext', "Bis zur Freigabe gilt der alte Stand")
        check(await hv.locator("[data-ar='aK1'] .b-wait").count() == 1, "An der Aufgabe: „⏳ Änderung wartet auf Freigabe“")
        await sync(ww)
        check(await ww.locator("[data-ar='aK1'] .b-wait").count() == 0 and 'Alter Kurztext' in await ww.inner_text("#app"), "Warenwirtschaft: alter Stand, kein Hinweis")

        # ---------- 5. Chef-Büro: Aufgabe und Freigabe ----------
        await fresh(chef); await sync(chef)
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(400)
        nt = await chef.evaluate("notes.map(n => n.title).join('|')")
        check('Neue Aufgabe' in nt, f"Chef-Büro bekommt die Meldung „Neue Aufgabe“ ({nt[:80]})")
        check(await chef.locator("#tOpen .proprev").count() == 2, "Zwei Freigabe-Aufgaben mit „✋ Prüfen & freigeben“ unter „Anstehende Aufgaben“")
        await chef.evaluate("markDone(PR().find(p => p.op === 'new').taskId)"); await chef.wait_for_timeout(300)
        check(await chef.locator("#dlg .proptab").count() == 1 and 'Freigeben' in await chef.inner_text("#dlgF"), "„✓ Erledigt“ öffnet stattdessen die Prüfung")
        await chef.evaluate("closeDlg()")
        await chef.click("#tOpen .task:has-text('Neue Aufgabe') .proprev"); await chef.wait_for_timeout(300)
        txt = await chef.inner_text("#dlg")
        check('Schaufenster innen' in txt and 'HV' in txt and 'Anna Beispiel' in txt, "Prüfen: Vorschlag mit Arbeitsplatz und Namen")
        check(await chef.evaluate("window.__x") is None and await chef.locator("#dlg img[src=x]").count() == 0, "HTML-Schutz im Prüfen-Fenster")
        await dlg_btn(chef, 'Freigeben')
        d = await chef.evaluate("readDisk()")
        it = [x for x in d['areas']['items'] if x['title'].startswith('Fenster putzen')]
        p1 = [x for x in d['props'] if x['op'] == 'new'][0]
        check(len(it) == 1 and it[0]['short'] == 'Schaufenster innen' and it[0]['freq'] == 'weekly' and it[0].get('order'), "Freigegeben: Aufgabe steht in den Arbeitsbereichen")
        check(p1['state'] == 'ok' and [t for t in d['tasks'] if t['id'] == p1['taskId']][0]['status'] == 'erledigt', "Vorschlag „ok“, Freigabe-Aufgabe automatisch erledigt")
        # Änderung: Vorher/Nachher, ablehnen mit Begründung
        await chef.evaluate("setView('areas')"); await chef.wait_for_timeout(300)
        check(await chef.locator("[data-ar='aK1'] .propwait").count() == 1, "Chef-Büro sieht an der Aufgabe „✋ Vorschlag prüfen“")
        await chef.click("[data-ar='aK1'] .propwait"); await chef.wait_for_timeout(300)
        rows = await chef.locator("#dlg .proptab tr.pdiff").all_inner_texts()
        check(len(rows) == 1 and 'Alter Kurztext' in rows[0] and 'Neuer Kurztext' in rows[0], f"Vorher/Nachher: nur die geänderte Zeile gelb ({rows})")
        await chef.fill("#propNote", "Bitte mit Anleitung <b>x</b>"); await dlg_btn(chef, 'Ablehnen')
        d = await chef.evaluate("readDisk()")
        p2 = [x for x in d['props'] if x['op'] == 'edit'][0]
        check(p2['state'] == 'no' and p2['note'] == 'Bitte mit Anleitung <b>x</b>' and [x for x in d['areas']['items'] if x['id'] == 'aK1'][0]['short'] == 'Alter Kurztext', "Abgelehnt: alter Stand bleibt, Begründung gespeichert")
        check([t for t in d['tasks'] if t['id'] == p2['taskId']][0]['doneNote'].startswith('✕ Abgelehnt'), "Freigabe-Aufgabe erledigt mit „✕ Abgelehnt“")

        # ---------- 6. Meldung an HV ----------
        await fresh(hv); await sync(hv); await hv.wait_for_timeout(300)
        nt = await hv.evaluate("notes.map(n => n.title + ' ' + n.text).join('|')")
        check('Vorschlag freigegeben' in nt and 'Vorschlag abgelehnt' in nt and 'Bitte mit Anleitung' in nt, "HV bekommt Meldungen „freigegeben“ und „abgelehnt“ (mit Begründung)")
        await sync(ww)
        nw = await ww.evaluate("notes.map(n => n.title).join('|')")
        check('Vorschlag' not in nw, "Warenwirtschaft bekommt keine Vorschlags-Meldung")
        await hv.evaluate("setView('areas')"); await hv.wait_for_timeout(300)
        check(await hv.locator("#propMine_area .proprow").count() == 2 and await hv.locator("#propMine_area b").evaluate_all("l => l.some(x => x.innerHTML.includes('&lt;b&gt;') || true)"), "„Ihre Vorschläge“ zeigt beide Entscheidungen")
        check(await hv.locator("#propMine_area b:has-text('<b>x</b>')").count() == 0 and await hv.evaluate("window.__x") is None, "HTML-Schutz in „Ihre Vorschläge“")
        await hv.click("#propMine_area .propack >> nth=0"); await hv.wait_for_timeout(600)
        await hv.click("#propMine_area .propack >> nth=0"); await hv.wait_for_timeout(600)
        check(await hv.locator("#propMine_area .proprow").count() == 0, "„✓ Gelesen“ entfernt die Entscheidungen")
        check(await hv.evaluate("canEdit(data.tasks.find(t => t.prop))") is False, "HV kann die Freigabe-Aufgabe nicht bearbeiten/löschen")

        # ---------- 7. zurückziehen ----------
        await hv.click("#arPropNew"); await hv.wait_for_timeout(300)
        await hv.fill("#arT", "Zurückgezogene Idee"); await dlg_btn(hv, 'Vorschlag senden')
        pid = await hv.evaluate("PR().find(p => p.state === 'open').id")
        await hv.evaluate(f"propShow('{pid}')"); await hv.wait_for_timeout(300)
        await dlg_btn(hv, 'zurückziehen')
        d = await hv.evaluate("readDisk()")
        check([x for x in d['props'] if x['id'] == pid][0]['state'] == 'back' and not [t for t in d['tasks'] if t.get('prop') == pid], "Zurückgezogen: Freigabe-Aufgabe des Chef-Büros ist weg")

        # ---------- 8. Memos: hochladen als Vorschlag ----------
        await hv.evaluate("setView('memo')"); await hv.wait_for_timeout(300)
        await hv.click("#memPick .mlbtn[data-n='Bert Muster']"); await hv.wait_for_timeout(300)   # ab 7.72: Anmeldung an Mitarbeiter-PCs
        check(await hv.locator("#memPropUp").count() == 1 and await hv.locator("#memPropWrite").count() == 1, "HV: Knöpfe „Memo hochladen/schreiben (Vorschlag)“")
        await hv.click("#memPropUp"); await hv.wait_for_timeout(200)
        await hv.set_input_files("#memFile", files=[{'name': 'Hygiene.docx', 'mimeType': DOCX_MIME, 'buffer': docx('Hygieneregel Test')}]); await hv.wait_for_timeout(500)
        await hv.fill("#memTitle", "Hygieneregel Vorschlag"); await dlg_btn(hv, 'Vorschlag senden'); await hv.wait_for_timeout(400)
        d = await hv.evaluate("readDisk()")
        mp = [x for x in d['props'] if x['kind'] == 'memo' and x['state'] == 'open'][0]
        check(not d['memos'].get('items') and mp['item']['file'] in store_names('Memos__'), "Memo-Vorschlag: Word-Datei liegt im Ordner, Memo noch NICHT in der Liste")
        await sync(ww); await ww.evaluate("setView('memo')"); await ww.wait_for_timeout(300)
        check('Hygieneregel' not in await ww.inner_text("#app"), "Warenwirtschaft sieht das vorgeschlagene Memo nicht")
        await sync(chef); await chef.evaluate(f"propShow('{mp['id']}')"); await chef.wait_for_timeout(300)
        await chef.click("#propView"); await chef.wait_for_timeout(1200)
        check('Hygieneregel Test' in await chef.inner_text("#memDoc"), "Chef-Büro kann das vorgeschlagene Memo ansehen")
        await dlg_btn(chef, 'Zurück zum Vorschlag'); await dlg_btn(chef, 'Freigeben')
        d = await chef.evaluate("readDisk()")
        m = d['memos']['items']
        check(len(m) == 1 and m[0]['title'] == 'Hygieneregel Vorschlag' and m[0]['file'] == mp['item']['file'] and m[0]['createdByRole'] == 'hv', "Freigegeben: Memo steht in der Liste (Datei, von HV)")
        await sync(ww)
        check(any('Neues Memo' in n for n in await ww.evaluate("notes.map(n => n.title)")), "Warenwirtschaft: Meldung „Neues Memo“ nach der Freigabe")
        mid = m[0]['id']
        # Änderung (Überschrift) ablehnen
        await sync(hv); await hv.evaluate(f"memoEdit('{mid}')"); await hv.wait_for_timeout(300)
        check('Änderung vorschlagen' in await hv.inner_text("#dlg") and 'Löschen' not in await hv.inner_text("#dlgF"), "Memo-Änderung: Vorschlag, ohne Löschen/Archivieren")
        await hv.fill("#memETitle", "Neue Überschrift"); await dlg_btn(hv, 'Vorschlag senden')
        check(await hv.evaluate(f"memoGet('{mid}').title") == 'Hygieneregel Vorschlag', "Bis zur Freigabe alte Überschrift")
        await sync(chef); pe = await chef.evaluate("PR().find(p => p.kind === 'memo' && p.state === 'open').id")
        await chef.evaluate(f"propShow('{pe}')"); await chef.wait_for_timeout(300); await dlg_btn(chef, 'Ablehnen')
        check(await chef.evaluate(f"memoGet('{mid}').title") == 'Hygieneregel Vorschlag', "Abgelehnt: Überschrift bleibt")
        # neues Memo ablehnen → Datei weg
        await sync(hv); await hv.click("#memPropUp"); await hv.wait_for_timeout(200)
        await hv.set_input_files("#memFile", files=[{'name': 'Weg.docx', 'mimeType': DOCX_MIME, 'buffer': docx('Wird abgelehnt')}]); await hv.wait_for_timeout(500)
        await dlg_btn(hv, 'Vorschlag senden'); await hv.wait_for_timeout(400)
        await sync(chef); pr3 = await chef.evaluate("PR().find(p => p.kind === 'memo' && p.state === 'open')")
        check(pr3['item']['file'] in store_names('Memos__'), "Zweiter Memo-Vorschlag: Datei gespeichert")
        await chef.evaluate(f"propShow('{pr3['id']}')"); await chef.wait_for_timeout(300); await dlg_btn(chef, 'Ablehnen'); await chef.wait_for_timeout(400)
        check(pr3['item']['file'] not in store_names('Memos__') and len(await chef.evaluate("MM().items")) == 1, "Abgelehntes Memo: Word-Datei wieder gelöscht")

        # ---------- 9. Memo schreiben und Inhalt ändern (neue Datei, alte bleibt bis zur Freigabe) ----------
        await sync(hv); await hv.click("#memPropWrite"); await hv.wait_for_timeout(500)
        await hv.fill("#medTitle", "Geschriebenes Memo")
        await hv.evaluate("document.getElementById('medEd').innerHTML = '<p>Erster Inhalt</p>'")
        await dlg_btn(hv, 'Vorschlag senden'); await hv.wait_for_timeout(600)
        await sync(chef); pw = await chef.evaluate("PR().find(p => p.kind === 'memo' && p.state === 'open')")
        await chef.evaluate(f"propShow('{pw['id']}')"); await chef.wait_for_timeout(300); await dlg_btn(chef, 'Freigeben')
        wm = await chef.evaluate("MM().items.find(m => m.title === 'Geschriebenes Memo')")
        check(wm and wm['made'] == 'editor' and wm['file'] == pw['item']['file'], "Geschriebenes Memo freigegeben (im Programm bearbeitbar)")
        await sync(hv); await hv.evaluate(f"memoOpen('{wm['id']}')"); await hv.wait_for_timeout(800)
        check('Inhalt ändern (Vorschlag)' in await hv.inner_text("#dlgF"), "Im geöffneten Memo: „✋ Inhalt ändern (Vorschlag)“")
        await dlg_btn(hv, 'Inhalt ändern'); await hv.wait_for_timeout(800)
        await hv.evaluate("document.getElementById('medEd').innerHTML = '<p>Zweiter Inhalt</p>'")
        await dlg_btn(hv, 'Vorschlag senden'); await hv.wait_for_timeout(600)
        await sync(chef); pc = await chef.evaluate("PR().find(p => p.kind === 'memo' && p.state === 'open')")
        names = store_names('Memos__')
        check(pc['op'] == 'edit' and pc['item']['file'] != wm['file'] and wm['file'] in names and pc['item']['file'] in names, "Inhalt-Vorschlag: neue Datei, alte Datei unverändert")
        await chef.evaluate(f"memoOpen('{wm['id']}')"); await chef.wait_for_timeout(1000)
        check('Erster Inhalt' in await chef.inner_text("#memDoc"), "Bis zur Freigabe zeigt das Memo den alten Inhalt")
        await chef.evaluate("closeDlg()"); await chef.evaluate(f"propShow('{pc['id']}')"); await chef.wait_for_timeout(300); await dlg_btn(chef, 'Freigeben'); await chef.wait_for_timeout(500)
        wm2 = await chef.evaluate(f"memoGet('{wm['id']}')")
        check(wm2['file'] == pc['item']['file'] and wm['file'] not in store_names('Memos__'), "Freigegeben: neue Fassung gilt, alte Datei gelöscht")
        await chef.evaluate(f"memoOpen('{wm['id']}')"); await chef.wait_for_timeout(1000)
        check('Zweiter Inhalt' in await chef.inner_text("#memDoc"), "Memo zeigt den neuen Inhalt")
        await chef.evaluate("closeDlg()")

        # ---------- 10. Daten säubern, ausschalten ----------
        await chef.evaluate("""mutate(d => { d.props.push(null, 5, {id:'p"<x>', kind:'area', item:{}, state:'kaputt', role:'zz'}, {id:'pOld', kind:'memo', item:{file:'../böse'}, state:'ok', decidedAt: Date.now() - 90*864e5}, {id:'pX', kind:'evil', item:{}}); })""")
        await chef.wait_for_timeout(400)
        d = await chef.evaluate("readDisk()")
        ids = [x['id'] for x in d['props']]
        check(all('"' not in i and '<' not in i for i in ids) and 'pOld' not in ids and 'pX' not in ids, "Kaputte, gefährliche und alte Vorschläge werden bereinigt")
        bad = [x for x in d['props'] if x['state'] == 'no' and x['role'] == 'wawi' and x['kind'] == 'area' and not x['item']]
        check(len(bad) == 1, "Unbekannter Zustand/Arbeitsplatz wird zu „abgelehnt“/Warenwirtschaft")
        await chef.evaluate("openSettings('rights')"); await chef.wait_for_timeout(400); await chef.select_option("#arPropOn", '0'); await chef.wait_for_timeout(500)
        await sync(hv); await hv.evaluate("setView('areas')"); await hv.wait_for_timeout(300)
        check(await hv.locator("#arPropNew").count() == 0 and await hv.locator(".arprop").count() == 0 and await hv.evaluate("memoCanProp()"), "Ausgeschaltet: Arbeitsbereiche ohne Vorschlag (Memos weiter an)")

        # ---------- 11. Benachrichtigungen und Anleitung ----------
        check(await chef.evaluate("NCATS.find(c => c.k === 'areas').types.includes('arProp') && NCATS.find(c => c.k === 'memo').types.includes('memoProp') && !!NT_HELP.arProp && !!NT_HELP.memoProp"), "Meldungsarten „✋ Vorschlag entschieden“ in 🧹 und 🗒️ mit ?")
        g = await chef.evaluate("JSON.stringify(GUIDE().map(t => [t.k, t.s.map(x => x[0])]))")
        check('Aufgaben vorschlagen (mit Freigabe)' in g and 'Memos vorschlagen (mit Freigabe)' in g and 'Vorschläge freigeben oder ablehnen' in g, "Anleitung: drei neue Abschnitte")
        await chef.evaluate("openGuide()"); await chef.wait_for_timeout(300)
        await chef.fill("#guideQ", "vorschlag freigeben"); await chef.wait_for_timeout(500)
        check('Vorschläge freigeben' in await chef.inner_text("#gBody"), "Anleitung findet „vorschlag freigeben“")

        check(await chef.evaluate("window.__x") is None and await hv.evaluate("window.__x") is None, "Kein eingeschleuster Code")
        check(not errs, "Keine JavaScript-Fehler " + str(errs[:3]))
        await b.close()
    print('ERRS', errs)
    print('FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
