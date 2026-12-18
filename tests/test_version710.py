"""Test Version 7.10: Memos suchen – nach der Überschrift oder im Inhalt (Text der Word-Dateien), in aktuellen UND archivierten Memos.
Umlaute (ä = ae …), mehrere Wörter, Bereich (aktuell/archiviert), Ausschnitt mit Markierung, Fundstellen im geöffneten Memo,
einmaliges Lesen mit Fortschritt und Merken je PC, ältere .doc-Dateien, fehlende Dateien, HTML-Schutz.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/). Nur erfundene Namen."""
import asyncio, os, json, io, zipfile
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, CHROME, HERE
from test_version79 import upload, DOCX_MIME

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

def mk(paras, title=''):
    """paras: Liste von Absätzen; ein Absatz ist eine Liste von Stücken (Text, Art): Art '' normal, 'b' fett, 'h' Überschrift-Absatz,
    'hide' verborgener Text, 'del' gelöschte Änderung. Ein Absatz als ('tbl', [Zellen]) wird eine Tabelle."""
    out = []
    for p in paras:
        if isinstance(p, tuple) and p[0] == 'tbl':
            out.append('<w:tbl><w:tr>' + ''.join(f'<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>' for c in p[1]) + '</w:tr></w:tbl>'); continue
        h = any(k == 'h' for _, k in p); rs = ''
        for t, k in p:
            if k == 'del': rs += f'<w:del w:id="1" w:author="x"><w:r><w:delText>{t}</w:delText></w:r></w:del>'
            elif k == 'hide': rs += f'<w:r><w:rPr><w:vanish/></w:rPr><w:t xml:space="preserve">{t}</w:t></w:r>'
            elif k == 'b': rs += f'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{t}</w:t></w:r>'
            else: rs += f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>'
        out.append(f'<w:p>{"<w:pPr><w:pStyle w:val=\"berschrift1\"/></w:pPr>" if h else ""}{rs}</w:p>')
    doc = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>{"".join(out)}</w:body></w:document>'
    root = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'''
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr('_rels/.rels', root); z.writestr('word/document.xml', doc)
    return b.getvalue()

# Erfundene Memos
KUEHL = mk([[('Kühlschrank-Regeln', 'h')],
            [('Die ', ''), ('Tempe', ''), ('ratur', 'b'), (' im Kühlschrank muss täglich geprüft werden.', ''), (' Geheimwort', 'hide'), ('Altwort ', 'del')],
            ('tbl', ['Montag', 'Zellwort'])])
URLAUB = mk([[('Hinweis', 'h')], [('Bitte bis Ende Januar eintragen. Straße und Größe angeben.', '')]])
INVENTUR = mk([[('Inventur', 'h')], [('Die Zählliste liegt im Büro. Die Temperatur ist hier egal.', '')]])
LANG = mk([[('Langes Memo', 'h')]] + [[(f'Absatz {i}: Füllwörter ohne Bedeutung, damit der Text lang wird. ', '')] for i in range(30)]
          + [[('Hier steht das Zielwort mitten im langen Text.', '')]] + [[(f'Noch ein Absatz {i} danach. ', '')] for i in range(30)])
OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\x00' * 504 + 'Hygieneplan für die Rezeptur'.encode('utf-16-le') + b'\x00\x00\x01\x02' + b'Wartung der Waage\r' + b'\x00\x03' * 40

async def search(pg, q, mode='all', scope='all'):
    await pg.evaluate("setView('memo')"); await pg.wait_for_timeout(100)
    await pg.select_option("#memSM", mode); await pg.select_option("#memSA", scope)
    await pg.fill("#memS", q); await pg.wait_for_timeout(450)
    for _ in range(60):
        if await pg.evaluate("!memoIdxRun"): break
        await pg.wait_for_timeout(150)
    await pg.wait_for_timeout(100)
    return await pg.evaluate("[...document.querySelectorAll('#memSRes .msrow')].map(r => r.querySelector('b').textContent)")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.10', "Version 7.10 in index.html und version.json")
        T = await chef.evaluate("today()")

        # ================= 1. Memos anlegen (aktuell, dauerhaft, .doc, archiviert) =================
        await upload(chef, 'kuehl.docx', KUEHL, title='Kühlschrank-Regeln'); await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(700)
        await upload(chef, 'urlaub.docx', URLAUB, title='Urlaubsplanung 2027', date='2026-12-01'); await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(700)
        await upload(chef, 'lang.docx', LANG, title='Lange Liste', perm=True); await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(700)
        await upload(chef, 'alt.doc', OLE, title='Altes Word-Memo', mime='application/msword'); await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(700)
        await chef.evaluate("openSettings('memo')"); await chef.wait_for_timeout(250)
        await chef.set_input_files("#memImpFile", files=[{'name': 'Inventur-Hinweis.docx', 'mimeType': DOCX_MIME, 'buffer': INVENTUR}]); await chef.wait_for_timeout(900)
        await chef.click("#dlgF >> text=Als archivierte Memos übernehmen"); await chef.wait_for_timeout(1200); await chef.click("#dlgF >> text=OK")
        st = await chef.evaluate("MM().items.map(m => [m.title, memoArchived(m)])")
        check(len(st) == 5 and ['Inventur-Hinweis', True] in st, f"5 Memos, eines davon im Archiv {st}")
        await chef.wait_for_timeout(1500)
        check(await chef.evaluate("MM().items.every(m => memoTxt.has(memoKey(m)))"), "Hochladen/Übernehmen: Text ist sofort durchsuchbar (ohne erneutes Lesen)")
        tx = await chef.evaluate("memoTxt.get(memoKey(MM().items.find(m => m.title === 'Kühlschrank-Regeln')))")
        check('Temperatur im Kühlschrank' in tx and 'Zellwort' in tx, f"Text aus Absätzen und Tabellen, in Word getrennte Stücke zusammen ({tx[:80]!r})")
        check('Geheimwort' not in tx and 'Altwort' not in tx, "Verborgener und gelöschter Text zählt nicht")
        dt = await chef.evaluate("memoTxt.get(memoKey(MM().items.find(m => m.title === 'Altes Word-Memo')))")
        check('Hygieneplan für die Rezeptur' in dt and 'Wartung der Waage' in dt, f"Ältere .doc-Datei: Text gelesen ({dt!r})")

        # ================= 2. Suchfeld, Überschrift / Inhalt =================
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(150)
        check(await chef.locator(".mhead #memS").count() == 1 and await chef.locator("#memQ").count() == 0, "Ein Suchfeld oben auf der Memo-Seite (statt nur im Archiv)")
        opts = await chef.evaluate("[[...document.querySelectorAll('#memSM option')].map(o => o.textContent), [...document.querySelectorAll('#memSA option')].map(o => o.textContent)]")
        check(opts[0] == ['in Überschrift und Inhalt', 'nur in der Überschrift'] and opts[1][0] == 'aktuelle und archivierte Memos', f"Auswahl Wo/Welche {opts}")
        check(await chef.locator("#memSRes .msres").count() == 0, "Ohne Suchwort keine Ergebnis-Karte")
        r = await search(chef, 'urlaub', 'title')
        check(r == ['Urlaubsplanung 2027'], f"Nach Überschrift: 'urlaub' → {r}")
        check(await chef.locator("#memSRes .msrow b mark").first.inner_text() == 'Urlaub', "Treffer in der Überschrift gelb markiert")
        r = await search(chef, 'temperatur', 'title')
        check(r == [] and 'Nichts gefunden' in await chef.inner_text("#memSRes") and 'in Überschrift und Inhalt' in await chef.inner_text("#memSRes"), "Nur Überschrift: Wort aus dem Text wird nicht gefunden (mit Tipp)")
        r = await search(chef, 'temperatur')
        check(sorted(r) == ['Inventur-Hinweis', 'Kühlschrank-Regeln'], f"Im Inhalt: aktuelle UND archivierte Memos {r}")
        row = await chef.inner_text("#memSRes .msrow:has-text('Inventur-Hinweis')")
        check('Archiv' in row and 'im Text (1 Stelle)' in row, f"Ergebnis zeigt 'Archiv' und wo gefunden ({row!r})")
        snip = await chef.inner_html("#memSRes .msrow:has-text('Kühlschrank-Regeln') .msnip")
        check('<mark>Temperatur</mark>' in snip and 'Kühlschrank' in snip, f"Textausschnitt mit Markierung ({snip[:100]!r})")
        r = await search(chef, 'temperatur', 'all', 'cur'); check(r == ['Kühlschrank-Regeln'], f"Nur aktuelle {r}")
        r = await search(chef, 'temperatur', 'all', 'arch'); check(r == ['Inventur-Hinweis'], f"Nur archivierte {r}")
        r = await search(chef, 'zielwort'); check(r == ['Lange Liste'], f"Dauerhaftes Memo, Wort mitten in langem Text {r}")
        snip = await chef.inner_text("#memSRes .msnip")
        check(snip.startswith('… ') and 'Zielwort' in snip and len(snip) < 300, f"Langer Text: nur ein Ausschnitt rund um die Fundstelle ({len(snip)} Zeichen)")
        check('📌 Dauerhaft' in await chef.inner_text("#memSRes .msrow"), "Abzeichen 📌 Dauerhaft")

        # ================= 3. Umlaute, Groß/klein, mehrere Wörter, Datum, .doc =================
        r = await search(chef, 'KUEHLSCHRANK'); check(r == ['Kühlschrank-Regeln'], f"'KUEHLSCHRANK' findet 'Kühlschrank' {r}")
        r = await search(chef, 'strasse'); check(r == ['Urlaubsplanung 2027'], f"'strasse' findet 'Straße' {r}")
        r = await search(chef, 'größe'); check(r == ['Urlaubsplanung 2027'], f"'größe' {r}")
        r = await search(chef, 'groesse'); check(r == ['Urlaubsplanung 2027'], f"'groesse' findet 'Größe' {r}")
        r = await search(chef, 'temperatur zählliste'); check(r == ['Inventur-Hinweis'], f"Mehrere Wörter: alle müssen vorkommen {r}")
        r = await search(chef, 'urlaubsplanung januar'); check(r == ['Urlaubsplanung 2027'], f"Ein Wort in der Überschrift, eines im Text {r}")
        r = await search(chef, 'temperatur urlaub'); check(r == [], f"Wörter in verschiedenen Memos → nichts {r}")
        r = await search(chef, 'geheimwort'); r2 = await search(chef, 'altwort'); check(r == [] and r2 == [], "Verborgener/gelöschter Text wird nicht gefunden")
        r = await search(chef, '01.12.2026'); check(r == ['Urlaubsplanung 2027'], f"Suche nach Erstellungsdatum {r}")
        check('im Datum' in await chef.inner_text("#memSRes .msrow"), "… 'gefunden im Datum'")
        r = await search(chef, 'hygieneplan')
        check(r == ['Altes Word-Memo'] and 'ältere Word-Datei' in await chef.inner_text("#memSRes .msrow"), f"Ältere .doc-Datei: im Inhalt gefunden, mit Hinweis {r}")
        await search(chef, 'a')
        check('mindestens 2 Buchstaben' in await chef.inner_text("#memSRes"), "1 Buchstabe: Hinweis 'mindestens 2 Buchstaben'")

        # ================= 4. Öffnen aus den Ergebnissen: Fundstellen markiert =================
        await search(chef, 'temperatur')
        await chef.click("#memSRes .msrow:has-text('Kühlschrank-Regeln')"); await chef.wait_for_timeout(800)
        mk_ = await chef.evaluate("[...document.querySelectorAll('#memDoc mark.mhit')].map(x => [x.textContent, x.dataset.h])")
        check(''.join(x[0] for x in mk_) == 'Temperatur' and all(x[1] == '0' for x in mk_) and len(mk_) == 2, f"Im Memo gelb markiert – auch wenn Word das Wort in Stücke teilt {mk_}")
        check('1 Stelle gelb markiert' in await chef.inner_text("#memHits") and await chef.locator('#memHitN').count() == 0, "Leiste: '1 Stelle gelb markiert' (ohne Blättern)")
        check(await chef.evaluate("document.querySelectorAll('#memDoc mark.mhit.cur').length") == 2, "Erste Fundstelle hervorgehoben")
        await chef.click("#dlgF >> text=Schließen")
        await search(chef, 'kühlschrank')
        await chef.click("#memSRes .msrow:has-text('Kühlschrank-Regeln')"); await chef.wait_for_timeout(800)
        check(await chef.evaluate("document.getElementById('memDoc').dataset.hits") == '2' and '1 von 2' in await chef.inner_text("#memHits"), "Zwei Fundstellen, '1 von 2'")
        await chef.click("#memHits >> text=Nächste"); await chef.wait_for_timeout(200)
        check('2 von 2' in await chef.inner_text("#memHits") and await chef.evaluate("document.querySelector('#memDoc mark.mhit.cur').dataset.h") == '1', "'▼ Nächste' springt zur zweiten Stelle")
        await chef.click("#memHits >> text=Nächste"); await chef.wait_for_timeout(200)
        check('1 von 2' in await chef.inner_text("#memHits"), "… und wieder zur ersten")
        await chef.click("#memHits >> text=Vorherige"); await chef.wait_for_timeout(200)
        check('2 von 2' in await chef.inner_text("#memHits"), "'▲ Vorherige'")
        await chef.click("#dlgF >> text=Schließen")
        await search(chef, 'urlaubsplanung')
        await chef.click("#memSRes .msrow"); await chef.wait_for_timeout(800)
        check('steht nicht im Text' in await chef.inner_text("#memHits") and await chef.locator("#memDoc mark").count() == 0, "Nur in der Überschrift gefunden: Hinweis statt Markierung")
        await chef.click("#dlgF >> text=Schließen")
        await search(chef, 'hygieneplan')
        await chef.click("#memSRes .msrow"); await chef.wait_for_timeout(800)
        check('Strg + F' in await chef.inner_text("#memHits"), "Ältere .doc-Datei: Hinweis auf Word und Strg + F")
        await chef.click("#dlgF >> text=Schließen")
        await chef.evaluate("memoOpen(MM().items.find(m => m.title === 'Kühlschrank-Regeln').id)"); await chef.wait_for_timeout(600)
        check(await chef.locator("#memHits").count() == 0 and await chef.locator("#memDoc mark").count() == 0, "Normal geöffnet (ohne Suche): keine Markierung")
        await chef.click("#dlgF >> text=Schließen")

        # ================= 5. Einmal lesen, merken, Fortschritt (zweiter PC) =================
        await sync(wawi); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(150)
        check(await wawi.evaluate("memoTxt.size") == 0, "Anderer PC kennt die Texte noch nicht")
        await wawi.evaluate("window.__reads = 0; const _mb = memoBytes; memoBytes = async m => { window.__reads++; await new Promise(r => setTimeout(r, 150)); return _mb(m); }; 0")
        await wawi.select_option("#memSM", "all"); await wawi.fill("#memS", "temperatur"); await wawi.wait_for_timeout(700)
        prog = await wawi.inner_text("#memSRes")
        check('einmalig gelesen' in prog and 'von 5' in prog, f"Fortschritt beim ersten Suchen ({prog.splitlines()[1] if len(prog.splitlines()) > 1 else prog!r})")
        for _ in range(60):
            if await wawi.evaluate("!memoIdxRun"): break
            await wawi.wait_for_timeout(150)
        r = await wawi.evaluate("[...document.querySelectorAll('#memSRes .msrow')].map(r => r.querySelector('b').textContent)")
        check(sorted(r) == ['Inventur-Hinweis', 'Kühlschrank-Regeln'] and await wawi.evaluate("window.__reads") == 5, f"WaWi (ohne Verwalten-Recht) sucht genauso, jede Datei einmal gelesen {r}")
        check('einmalig gelesen' not in await wawi.inner_text("#memSRes"), "Danach kein Fortschritt mehr")
        await wawi.wait_for_timeout(1500)
        await wawi.evaluate("memoTxt.clear(); memoTxtN.clear(); memoTxtLoaded = null; window.__reads = 0")
        await wawi.fill("#memS", "zielwort"); await wawi.wait_for_timeout(700)
        r = await wawi.evaluate("[...document.querySelectorAll('#memSRes .msrow')].map(r => r.querySelector('b').textContent)")
        check(r == ['Lange Liste'] and await wawi.evaluate("window.__reads") == 0, f"Gemerkt (IndexedDB): beim nächsten Mal ohne erneutes Lesen {r}")
        # Eingabe bleibt beim automatischen Neuzeichnen erhalten
        await wawi.focus("#memS"); await wawi.evaluate("render()")
        check(await wawi.evaluate("[document.activeElement.id, document.getElementById('memS').value, document.querySelectorAll('#memSRes .msrow').length]") == ['memS', 'zielwort', 1], "Neuzeichnen: Suchwort, Ergebnisse und Cursor bleiben")
        await wawi.click("#memSX"); await wawi.wait_for_timeout(150)
        check(await wawi.evaluate("[document.getElementById('memS').value, document.getElementById('memSRes').innerHTML, memoS]") == ['', '', ''], "'✕ Suche leeren'")

        # ================= 6. Fehlende Datei, Löschen, HTML-Schutz =================
        await chef.evaluate("(async () => { const m = MM().items.find(x => x.title === 'Urlaubsplanung 2027'); window.__urlaub = new Uint8Array(await (await fetch('/fs/Memos__' + m.file)).arrayBuffer()); await fetch('/fs/Memos__' + m.file, {method: 'DELETE'}); memoTxtSet(memoKey(m), null); })()"); await chef.wait_for_timeout(300)
        r = await search(chef, 'urlaub')
        txt = await chef.inner_text("#memSRes")
        check(r == ['Urlaubsplanung 2027'] and '1 Memo konnte nicht gelesen werden' in txt, f"Fehlende Datei: Hinweis, Überschrift wird trotzdem gefunden {r}")
        # Datei wieder da (z. B. Laufwerk war kurz weg) → nach 2 Minuten neuer Versuch
        await chef.evaluate("(async () => { const m = MM().items.find(x => x.title === 'Urlaubsplanung 2027'); await fetch('/fs/Memos__' + m.file, {method: 'PUT', body: new Blob([window.__urlaub])}); memoIdxFail.set(memoKey(m), Date.now() - 200000); })()")
        r = await search(chef, 'januar')
        check(r == ['Urlaubsplanung 2027'] and 'nicht gelesen' not in await chef.inner_text("#memSRes"), f"Nicht lesbare Datei wird nach 2 Minuten erneut versucht {r}")
        key = await chef.evaluate("memoKey(MM().items.find(m => m.title === 'Kühlschrank-Regeln'))")
        await chef.click("#memCur .mcard:has-text('Kühlschrank-Regeln') button[title='Löschen']"); await chef.click("#dlgF >> text=Ja, löschen"); await chef.wait_for_timeout(700)
        check(await chef.evaluate(f"memoTxt.has({json.dumps(key)})") is False, "Gelöschtes Memo: Text wird auch aus dem Suchspeicher entfernt")
        r = await search(chef, 'temperatur'); check(r == ['Inventur-Hinweis'], f"… und nicht mehr gefunden {r}")
        await search(chef, '<img src=x onerror="window.__y=1"> "test"')
        check(await chef.evaluate("window.__y") is None and await chef.locator("#memSRes img").count() == 0, "HTML im Suchwort wird nicht ausgeführt")
        await chef.evaluate("memoMut(m => { const x = m.items.find(y => y.title === 'Lange Liste'); x.title = 'Liste <img src=x onerror=\"window.__z=1\"> Zielwort'; })"); await chef.wait_for_timeout(300)
        r = await search(chef, 'zielwort')
        check(await chef.evaluate("window.__z") is None and await chef.locator("#memSRes img").count() == 0 and len(r) == 1 and '<img' in r[0], f"HTML in Überschrift wird als Text gezeigt {r}")
        await chef.click("#memSX")

        # ================= Schnell auch bei vielen langen Memos =================
        ms = await chef.evaluate("""(() => { const save = data.memos.items, big = 'Füllwort '.repeat(11000) + ' Kühlschrank Ende';
          data.memos.items = save.concat(Array.from({length: 300}, (_, i) => ({ id: 'p' + i, file: 'p' + i + '.docx', size: 1, title: 'Test ' + i, date: '2026-01-01', perm: true })));
          for (let i = 0; i < 300; i++) memoTxtSet('p' + i + '.docx|1', big);
          memoS = 'kühlschrank'; memoSM = 'all'; memoSScope = 'all';
          const t = performance.now(), h = memoResHtml(), d1 = performance.now() - t, t2 = performance.now(); memoResHtml(); const d2 = performance.now() - t2;
          data.memos.items = save; for (let i = 0; i < 300; i++) memoTxtSet('p' + i + '.docx|1', null); memoS = '';
          return [Math.round(d1), Math.round(d2), (h.match(/class="mrow msrow/g) || []).length, h.includes('und 240 weitere')]; })()""")
        check(ms[0] < 2500 and ms[1] < 800 and ms[2] == 60 and ms[3], f"300 lange Memos (je ~100.000 Zeichen): schnell, höchstens 60 Ergebnisse angezeigt {ms} ms")

        # ================= 7. Begrüßung, Bild =================
        await wawi.evaluate("lsSet('welcome710', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("document.getElementById('dlgH').textContent") == 'Neu in Version 7.10', "Bestehende PCs: 'Neu in Version 7.10'")
        await wawi.click("#dlgF >> text=Zu den Memos"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("[view, document.activeElement && document.activeElement.id]") == ['memo', 'memS'], "Knopf führt zu den Memos, Cursor im Suchfeld")
        await chef.set_viewport_size({'width': 1400, 'height': 1000})
        await search(chef, 'temperatur')
        await chef.screenshot(path='screenshot_v710_1_suche.png', full_page=True)
        await chef.click("#memSRes .msrow"); await chef.wait_for_timeout(800)
        await chef.screenshot(path='screenshot_v710_2_markiert.png')
        await chef.click("#dlgF >> text=Schließen")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
