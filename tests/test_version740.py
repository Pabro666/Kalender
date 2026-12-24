# Test Version 7.40: Memo im Programm schreiben (echte Word-Datei), Vorlagen, Werkzeuge, Einfügen aus Word, Bearbeiten, Entwurf, Rechte.
# Nur erfundene Inhalte.
import asyncio, os, io, zipfile, re, struct, zlib, base64
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE
from test_version79 import store_names

def png(w=40, h=20):
    def chunk(t, d): c = struct.pack('>I', len(d)) + t + d; return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b'\xff\x00\x00' * w for _ in range(h))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

def stored(name):
    import urllib.request
    return urllib.request.urlopen('http://localhost:8765/fs/' + name).read()

async def sel_text(pg, text):   # Text im Editor markieren
    await pg.evaluate("""t => { const ed = document.getElementById('medEd'), w = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT); let n;
      while ((n = w.nextNode())) { const i = n.nodeValue.indexOf(t); if (i >= 0) { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + t.length); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus(); return; } } }""", text)
    await pg.wait_for_timeout(80)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        await chef.set_viewport_size({'width': 1400, 'height': 1000})

        # ===== 1. Knopf und Rechte =====
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#memWriteBtn").count() == 0, "Mitarbeiter-PC: kein „Memo schreiben“ (wie Hochladen nur Chef-Büro)")
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#memWriteBtn").count() == 1, "Chef-Büro: Knopf „✍️ Memo schreiben“")
        await chef.click("#memWriteBtn"); await chef.wait_for_timeout(300)
        check(await chef.locator("dialog.medit #medEd[contenteditable=true]").count() == 1, "Editor öffnet sich (Seite zum Schreiben)")
        for sel, name in [('#medBlock', 'Überschriften'), ('#medSize', 'Größe'), ('#medCol', 'Farbe'), ('#medHl', 'Markieren'), ("button[data-c=bold]", 'Fett'), ("button[data-c=italic]", 'Kursiv'),
                          ("button[data-c=underline]", 'Unterstrichen'), ("button[data-c=justifyCenter]", 'Zentriert'), ("button[data-c=insertUnorderedList]", 'Liste'),
                          ("button[data-c=insertOrderedList]", 'Nummern'), ('#medTblBtn', 'Tabelle'), ('#medImg', 'Bild')]:
            check(await chef.locator('#medBar ' + sel).count() == 1, f"Werkzeug: {name}")
        check(await chef.locator("#medTpl [data-tpl]").count() == 4, "Vier Vorlagen (Leer, Dienstanweisung, Info an alle, Neue Regelung)")

        # ===== 2. Vorlagen =====
        await chef.click("#medTpl [data-tpl=anw]"); await chef.wait_for_timeout(150)
        t = await chef.inner_text("#medEd")
        today = await chef.evaluate("fmtDate(today())")
        check('Luisen-Apotheke Aachen' in t and 'Dienstanweisung' in t and today in t, "Dienstanweisung mit Apotheken-Kopf und Datum")
        check(await chef.locator("#medEd img").count() == 0, "Vorlage ohne Logo")
        check(await chef.input_value("#medTitle") == 'Dienstanweisung', "Überschrift wird vorgeschlagen")
        chef.once('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await chef.click("#medTpl [data-tpl=neu]"); await chef.wait_for_timeout(200)
        check(await chef.locator("#medFromBox").is_visible(), "„Neue Regelung ab …“ fragt das Datum")
        await chef.fill("#medFrom", "2027-03-01"); await chef.dispatch_event("#medFrom", 'change'); await chef.wait_for_timeout(150)
        check('Neue Regelung ab 01.03.2027' in await chef.inner_text("#medEd") and await chef.input_value("#medTitle") == 'Neue Regelung ab 01.03.2027', "Datum steht in Text und Überschrift")
        await chef.click("#medTpl [data-tpl=info]"); await chef.wait_for_timeout(150)   # unverändert: ohne Rückfrage
        check('Info an alle' in await chef.inner_text("#medEd"), "Vorlage „Info an alle“")

        # ===== 3. Schreiben mit allen Werkzeugen =====
        await chef.click("#medTpl [data-tpl=leer]"); await chef.wait_for_timeout(150)
        await chef.fill("#medTitle", "Testmemo Kassenschluss")
        await chef.click("#medEd"); await chef.keyboard.type("Hauptueberschrift"); await chef.select_option("#medBlock", "h1"); await chef.keyboard.press("End"); await chef.keyboard.press("Enter")
        await chef.select_option("#medBlock", "p")
        await chef.keyboard.type("Normaler Satz mit Fettwort und Rotwort und Gelbwort und Grosswort.")
        await sel_text(chef, "Fettwort"); await chef.click("#medBar button[data-c=bold]")
        await sel_text(chef, "Rotwort"); await chef.select_option("#medCol", "#ff0000")
        await sel_text(chef, "Gelbwort"); await chef.select_option("#medHl", "#ffff00")
        await sel_text(chef, "Grosswort"); await chef.select_option("#medSize", "20")
        await chef.evaluate("(() => { const ed = document.getElementById('medEd'), r = document.createRange(); r.selectNodeContents(ed); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus(); })()")
        await chef.keyboard.press("Enter"); await chef.keyboard.type("Mittig")
        await chef.click("#medBar button[data-c=justifyCenter]"); await chef.keyboard.press("Enter"); await chef.click("#medBar button[data-c=justifyLeft]")
        await chef.click("#medBar button[data-c=insertUnorderedList]"); await chef.keyboard.type("Punkt eins"); await chef.keyboard.press("Enter"); await chef.keyboard.type("Punkt zwei"); await chef.keyboard.press("Enter"); await chef.keyboard.press("Enter")
        await chef.click("#medBar button[data-c=insertOrderedList]"); await chef.keyboard.type("Schritt eins"); await chef.keyboard.press("Enter"); await chef.keyboard.type("Schritt zwei"); await chef.keyboard.press("Enter"); await chef.keyboard.press("Enter")
        await chef.click("#medTblBtn"); await chef.select_option("#medTr", "2"); await chef.select_option("#medTc", "3"); await chef.click("#medTblMenu >> text=Einfügen"); await chef.wait_for_timeout(150)
        check(await chef.locator("#medEd table tr").count() == 2 and await chef.locator("#medEd table td").count() == 6, "Tabelle 2 × 3 eingefügt")
        await chef.click("#medEd table td >> nth=0"); await chef.keyboard.type("Zelle A"); await chef.wait_for_timeout(100)
        await chef.evaluate("medState()")
        if await chef.locator("#medTblMenu").is_hidden(): await chef.click("#medTblBtn")
        await chef.click("#medTblIn >> text=＋ Spalte"); await chef.wait_for_timeout(100)
        check(await chef.locator("#medEd table tr >> nth=0").locator("td").count() == 4, "＋ Spalte in der Tabelle")
        await chef.click("#medTblIn >> text=＋ Zeile"); await chef.wait_for_timeout(100)
        check(await chef.locator("#medEd table tr").count() == 3, "＋ Zeile in der Tabelle")
        await chef.click("#medTblIn >> text=− Zeile"); await chef.wait_for_timeout(100)
        check(await chef.locator("#medEd table tr").count() == 2, "− Zeile")
        await chef.click("#medEd table td >> nth=0"); await chef.keyboard.type("Zelle A"); await chef.wait_for_timeout(100)
        check('Zelle A' in await chef.inner_text("#medEd table"), "Text in der Tabellenzelle")
        # Bild
        await chef.evaluate("(() => { const ed = document.getElementById('medEd'), p = document.createElement('p'); p.textContent = 'Bildzeile '; ed.appendChild(p); const r = document.createRange(); r.selectNodeContents(p); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus(); })()")
        await chef.set_input_files("#medImg", files=[{'name': 'rot.png', 'mimeType': 'image/png', 'buffer': png()}]); await chef.wait_for_timeout(600)
        check(await chef.locator("#medEd img[src^='data:image/png']").count() == 1, "Bild eingefügt")
        ed = await chef.evaluate("""(() => { const ed = document.getElementById('medEd'), sp = [...ed.querySelectorAll('span,b,font')];
          const f = t => sp.find(s => s.textContent === t);
          return { h1: ed.querySelector('h1')?.textContent, bold: !!(f('Fettwort') && (f('Fettwort').nodeName === 'B' || /bold|700/.test(getComputedStyle(f('Fettwort')).fontWeight))),
            red: f('Rotwort') ? getComputedStyle(f('Rotwort')).color : '', hl: f('Gelbwort') ? getComputedStyle(f('Gelbwort')).backgroundColor : '', big: f('Grosswort') ? getComputedStyle(f('Grosswort')).fontSize : '',
            center: [...ed.querySelectorAll('p,div')].find(p => p.textContent === 'Mittig')?.style.textAlign, ul: ed.querySelectorAll('ul li').length, ol: ed.querySelectorAll('ol li').length }; })()""")
        check(ed['h1'] == 'Hauptueberschrift', f"Überschrift 1 {ed['h1']}")
        check(ed['bold'] and ed['red'] == 'rgb(255, 0, 0)' and 'rgb(255, 255, 0)' in ed['hl'] and ed['big'] == '26.6667px', f"Fett, Farbe, Markierung, Größe 20 pt {ed}")
        check(ed['center'] == 'center' and ed['ul'] == 2 and ed['ol'] == 2, f"Zentriert, Aufzählung, Nummern {ed}")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v740_editor.png'))

        # Einfügen aus Word (mit gefährlichem Inhalt)
        await chef.evaluate("""(() => { const ed = document.getElementById('medEd'), p = document.createElement('p'); p.textContent = 'Ende'; ed.appendChild(p); const r = document.createRange(); r.selectNodeContents(p); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ed.focus();
          const dt = new DataTransfer(); dt.setData('text/html', '<p class=MsoNormal style="mso-list:l0 level1 lfo1"><span style="mso-list:Ignore">·  </span>Wordpunkt</p><p style="color:#0070c0">Aus Word <b>eingefuegt</b><img src=x onerror="window.__x=1"><script>window.__x=2<\\/script></p><a href="javascript:window.__x=3">Link</a>');
          dt.setData('text/plain', 'Aus Word eingefuegt'); ed.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); })()""")
        await chef.wait_for_timeout(200)
        pz = await chef.evaluate("(() => { const ed = document.getElementById('medEd'); return { t: ed.textContent, bad: !!ed.querySelector('script,[onerror],a,[class]'), x: window.__x, li: [...ed.querySelectorAll('li')].some(l => l.textContent.trim() === 'Wordpunkt') }; })()")
        check('Aus Word eingefuegt' in pz['t'] and pz['li'], "Einfügen aus Word: Text und Aufzählung kommen mit")
        check(not pz['bad'] and pz['x'] is None, "Einfügen: kein Code, keine Links, keine Word-Klassen")

        # Entwurf: Fenster schließen → Text bleibt
        await chef.wait_for_timeout(800)
        await chef.evaluate("closeDlg()"); await chef.wait_for_timeout(200)
        await chef.click("#memWriteBtn"); await chef.wait_for_timeout(300)
        check(await chef.locator("#medDraft").count() == 1 and 'Testmemo Kassenschluss' in await chef.inner_text("#medDraft"), "Versehentlich geschlossen: „nicht gespeichertes Memo“ wird angeboten")
        await chef.click("#medDraftGo"); await chef.wait_for_timeout(200)
        check('Fettwort' in await chef.inner_text("#medEd") and await chef.input_value("#medTitle") == 'Testmemo Kassenschluss', "Weiterschreiben holt Text und Überschrift zurück")

        # ===== 4. Speichern → echte Word-Datei =====
        await chef.check("#medImp")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(1200)
        m = await chef.evaluate("MM().items.find(x => x.title === 'Testmemo Kassenschluss')")
        check(m and m['ext'] == 'docx' and m['imp'] and m.get('made') == 'editor' and m['prev'] and m['prev'][0]['t'] == 'Hauptueberschrift', f"Memo gespeichert (Angaben, Vorschau) {m and m['prev'][:1]}")
        names = store_names('Memos__')
        check(m['file'] in names and m['file'].endswith('.docx'), "Word-Datei liegt im Ordner „Memos“")
        raw = stored('Memos__' + m['file'])
        z = zipfile.ZipFile(io.BytesIO(raw)); nm = z.namelist()
        check(all(x in nm for x in ['[Content_Types].xml', 'word/document.xml', 'word/styles.xml', 'word/numbering.xml', 'docProps/core.xml']) and any(x.startswith('word/media/') for x in nm), f"Gültiger Aufbau einer .docx {nm}")
        x = z.read('word/document.xml').decode()
        check('Heading1' in x and '<w:b/>' in x and 'FF0000' in x and 'w:highlight w:val="yellow"' in x and 'w:sz w:val="40"' in x and '<w:jc w:val="center"/>' in x and '<w:numPr>' in x and '<w:tbl>' in x and '<w:drawing>' in x,
              "document.xml: Überschrift, fett, Farbe, Markierung, Größe, zentriert, Listen, Tabelle, Bild")
        check('Testmemo Kassenschluss' in z.read('docProps/core.xml').decode(), "Titel in den Dokument-Eigenschaften")
        check(chef.locator("#memCur .mcard:has-text('Testmemo Kassenschluss')") and await chef.evaluate("lsGet('memoDraft')") in (None, ''), "Nach dem Speichern: Entwurf gelöscht")
        # Prüfen mit Word-Ersatz (LibreOffice), falls vorhanden
        import shutil, subprocess, tempfile
        if shutil.which('soffice'):
            tmp = tempfile.mkdtemp(); src = os.path.join(tmp, 'm.docx'); open(src, 'wb').write(raw)
            pr = subprocess.run(['soffice', '--headless', '--convert-to', 'txt:Text', '--outdir', tmp, src], capture_output=True, text=True, timeout=180)
            txt = open(os.path.join(tmp, 'm.txt'), encoding='utf-8', errors='replace').read() if os.path.exists(os.path.join(tmp, 'm.txt')) else ''
            check('Hauptueberschrift' in txt and 'Schritt zwei' in txt and 'Zelle A' in txt, "Word-Programm (LibreOffice) öffnet die Datei und liest den Text" + ('' if txt else ' ' + (pr.stdout + pr.stderr)[-300:]) + (' ' + txt[:300] if txt and 'Zelle A' not in txt else ''))
            shutil.rmtree(tmp, ignore_errors=True)

        # Anzeigen wie jedes Memo, am anderen PC
        await sync(wawi); await fresh(wawi); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        await wawi.click("#memCur .mcard:has-text('Testmemo Kassenschluss')"); await wawi.wait_for_timeout(1200)
        dv = await wawi.evaluate("(() => { const d = document.getElementById('memDoc'); return { h: d.querySelector('h2')?.textContent, t: d.textContent, img: d.querySelectorAll('img').length, td: d.querySelectorAll('.dtbl td').length, red: [...d.querySelectorAll('span')].some(s => s.textContent.includes('Rotwort') && getComputedStyle(s).color === 'rgb(255, 0, 0)') }; })()")
        check(dv['h'] == 'Hauptueberschrift' and 'Wordpunkt' in dv['t'] and dv['img'] == 1 and dv['td'] == 8 and dv['red'], f"Warenwirtschaft liest das Memo wie eine Word-Datei {dv}")
        check(await wawi.locator("#dlgF >> text=Inhalt bearbeiten").count() == 0, "Mitarbeiter-PC: kein „Inhalt bearbeiten“")
        await wawi.evaluate("closeDlg()")

        # ===== 5. Später bearbeiten (verlustfrei) =====
        await chef.click("#memCur .mcard:has-text('Testmemo Kassenschluss')"); await chef.wait_for_timeout(1000)
        await chef.click("#dlgF >> text=Inhalt bearbeiten"); await chef.wait_for_timeout(800)
        check(await chef.locator("#medConv").count() == 0 and await chef.locator("#medEd h1").count() == 1 and await chef.locator("#medEd ol li").count() == 2, "Bearbeiten öffnet den Editor genau wie gespeichert")
        await sel_text(chef, "Normaler Satz"); await chef.keyboard.type("Geaenderter Satz")
        await chef.click("#dlgF >> text=Änderungen speichern"); await chef.wait_for_timeout(1200)
        m2 = await chef.evaluate("MM().items.find(x => x.id === '%s')" % m['id'])
        raw2 = stored('Memos__' + m2['file'])
        check(m2['file'] == m['file'] and m2['size'] == len(raw2) and m2['size'] != m['size'] and 'Geaenderter Satz' in zipfile.ZipFile(io.BytesIO(raw2)).read('word/document.xml').decode(), "Änderung in derselben Word-Datei gespeichert")
        check(len([x for x in store_names('Memos__')]) == len(names), "Keine zweite Datei angelegt")
        await chef.click("#memCur .mcard:has-text('Testmemo Kassenschluss')"); await chef.wait_for_timeout(1000)
        check('Geaenderter Satz' in await chef.inner_text("#memDoc"), "Geöffnetes Memo zeigt die Änderung (kein alter Zwischenspeicher)")
        await chef.evaluate("closeDlg()")
        await sync(wawi); await fresh(wawi)
        await wawi.evaluate("closeDlg(); memoOpen(MM().items.find(x => x.title === 'Testmemo Kassenschluss').id)"); await wawi.wait_for_timeout(1200)
        check('Geaenderter Satz' in await wawi.inner_text("#memDoc"), "Anderer PC sieht die Änderung")
        await wawi.evaluate("closeDlg()")
        # Suche findet den neuen Text
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
        await chef.fill("#memS", "Geaenderter"); await chef.dispatch_event("#memS", 'input'); await chef.wait_for_timeout(2000)
        check('Testmemo Kassenschluss' in await chef.inner_text("#memSRes"), "Suche findet den geänderten Text")
        await chef.fill("#memS", ""); await chef.dispatch_event("#memS", 'input'); await chef.wait_for_timeout(300)

        # In Word geändert (document.xml anders) → Hinweis, vereinfachte Übernahme
        await chef.evaluate("""(async () => { const m = MM().items.find(x => x.title === 'Testmemo Kassenschluss'), u8 = await memoBytes(m), z = await zipOpen(u8.slice().buffer);
          const files = []; for (const n of Object.keys(z.files)) { let d = await z.get(n); if (n === 'word/document.xml') d = new TextEncoder().encode(new TextDecoder().decode(d).replace('Geaenderter Satz', 'In Word geaendert')); files.push([n, d]); }
          const out = memoW.zipStore(files); await memoWrite(m.file, out); await memoMut(mm => { const x = memoRaw(mm, m.id); x.size = out.length; }); })()""")
        await chef.wait_for_timeout(500)
        await chef.evaluate("memoWriteOpen(MM().items.find(x => x.title === 'Testmemo Kassenschluss').id)"); await chef.wait_for_timeout(1000)
        check(await chef.locator("#medConv").count() == 1 and 'In Word geaendert' in await chef.inner_text("#medEd"), "In Word geändert: Hinweis, Text wird übernommen")
        await chef.evaluate("closeDlg()")

        # ===== 6. Hochgeladene Word-Dateien: kein „Inhalt bearbeiten“; Rechte „alle“ =====
        from test_version79 import docx, upload
        await upload(chef, 'Fremd.docx', docx('Fremdes Memo'), title='Fremdes Memo'); await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(800)
        await chef.click("#memCur .mcard:has-text('Fremdes Memo')"); await chef.wait_for_timeout(1000)
        check(await chef.locator("#dlgF >> text=Inhalt bearbeiten").count() == 0, "Hochgeladene Word-Datei: Ändern nur in Word (kein „Inhalt bearbeiten“)")
        await chef.evaluate("closeDlg()")
        await chef.evaluate("memoMut(m => { m.editAll = true; })"); await chef.wait_for_timeout(400)
        await sync(wawi); await fresh(wawi); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#memWriteBtn").count() == 1, "„Alle Arbeitsplätze dürfen verwalten“ → auch Mitarbeiter-PC schreibt Memos")

        # ===== 7. Leer / ohne Überschrift / HTML-Schutz in der Überschrift =====
        await chef.click("#memWriteBtn"); await chef.wait_for_timeout(300)
        if await chef.locator("#medDraft").count(): await chef.evaluate("memoDraftDrop()")
        n0 = await chef.evaluate("MM().items.length")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("MM().items.length") == n0 and await chef.locator("#medEd").count() == 1, "Ohne Überschrift wird nicht gespeichert")
        await chef.fill("#medTitle", "<img src=x onerror=window.__y=1>")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("MM().items.length") == n0, "Leeres Memo wird nicht gespeichert")
        await chef.click("#medEd"); await chef.keyboard.type("Kurz")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(1200)
        check(await chef.evaluate("MM().items.length") == n0 + 1 and await chef.evaluate("window.__y") is None and await chef.locator("#memCur .mcard img[onerror]").count() == 0, "Überschrift mit spitzen Klammern sicher dargestellt")

        # ===== 8. Anleitung =====
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Memo schreiben' in g and 'Vorlage' in g and 'Inhalt bearbeiten' in g, "Anleitung erklärt „Memo schreiben“")
        check(not errs, f"Keine Programmfehler {errs[:3]}")
        await b.close()
    print("\nERGEBNIS:", "FEHLER" if check.failed else "alles OK")

asyncio.run(main())
