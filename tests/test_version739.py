# Test Version 7.39: Word-Anzeige wie in Word (Seite, Kopf-/Fußzeile, Textfelder, Tabstopps, Zoom) und ältere .doc-Dateien.
# Alle Inhalte sind erfunden. Die Test-Dateien entstehen beim Lauf (python-docx, .doc über LibreOffice) und werden nicht gespeichert.
import asyncio, os, io, re, zipfile, shutil, subprocess, tempfile, base64
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE
from test_version79 import upload, DOCX_MIME
import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_TAB_ALIGNMENT, WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH

ANCHOR = ('<w:r><w:drawing><wp:anchor xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
  '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>3810000</wp:posOffset></wp:positionH><wp:positionV relativeFrom="page"><wp:posOffset>635000</wp:posOffset></wp:positionV>'
  '<wp:extent cx="1905000" cy="381000"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/><wp:docPr id="5" name="Textfeld 5"/><wp:cNvGraphicFramePr/>'
  '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1905000" cy="381000"/></a:xfrm>'
  '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="000000"/></a:solidFill></wps:spPr><wps:txbx><w:txbxContent><w:p><w:r><w:rPr><w:color w:val="FFFFFF"/></w:rPr><w:t>MUSTER-APOTHEKE</w:t></w:r></w:p></w:txbxContent></wps:txbx><wps:bodyPr/></wps:wsp>'
  '</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')

def make_docx(evil=False):
    d = docx.Document(); s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7); s.left_margin = s.right_margin = Cm(2.5); s.top_margin = Cm(2.5); s.bottom_margin = Cm(2)
    s.header.paragraphs[0].text = 'Kopfzeile Musterhaus'; s.footer.paragraphs[0].text = 'Fußzeile Seite eins'
    d.add_paragraph('ANKERHIER')
    h = d.add_heading('Neue Regelung Testwaren', level=1)
    for r in h.runs: r.font.name = 'Arial'; r.font.color.rgb = RGBColor(0xFF, 0, 0)
    p = d.add_paragraph(); r = p.add_run('Fett und blau'); r.bold = True; r.font.color.rgb = RGBColor(0, 0x70, 0xC0); r.font.size = Pt(14)
    r = p.add_run(' markiert'); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    p = d.add_paragraph('Links\tRechtsbündig'); p.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    d.add_paragraph('Erster Punkt', style='List Number'); d.add_paragraph('Zweiter Punkt', style='List Number')
    d.add_paragraph('Ein Aufzählungspunkt', style='List Bullet')
    t = d.add_table(rows=2, cols=3); t.style = 'Table Grid'
    for i, c in enumerate(t.rows[0].cells): c.text = ['Name', 'Datum', 'Zeichen'][i]
    c = d.add_paragraph('Zentrierter Schluss'); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if evil:
        r = d.add_paragraph().add_run('<script>window.__x=1</script><img src=x onerror="window.__x=2">'); r.font.name = 'Ari"al><img src=x onerror=window.__x=3>'
    b = io.BytesIO(); d.save(b)
    zin = zipfile.ZipFile(io.BytesIO(b.getvalue())); out = io.BytesIO(); zo = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED)
    for it in zin.infolist():
        data = zin.read(it.filename)
        if it.filename == 'word/document.xml':
            x = data.decode(); x = re.sub(r'<w:r>(?:(?!<w:r>).)*?ANKERHIER</w:t></w:r>', ANCHOR, x, count=1, flags=re.S); data = x.encode()
        zo.writestr(it, data)
    zo.close(); return out.getvalue()

def make_doc(tmp, data):
    src = os.path.join(tmp, 'muster.docx'); open(src, 'wb').write(data)
    subprocess.run(['soffice', '--headless', '--convert-to', 'doc', '--outdir', tmp, src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    p = os.path.join(tmp, 'muster.doc'); return open(p, 'rb').read() if os.path.exists(p) else None

async def save_memo(pg):
    await pg.click("#dlgF >> text=Memo speichern"); await pg.wait_for_timeout(800)

async def open_memo(pg, title):
    await pg.evaluate("setView('memo')"); await pg.wait_for_timeout(200)
    await pg.click(f"#memCur .mcard:has-text('{title}')"); await pg.wait_for_timeout(1200)

async def main():
    tmp = tempfile.mkdtemp()
    try:
        dx = make_docx(); dv = make_docx(evil=True); dc = make_doc(tmp, make_docx())
        check(dc is not None and dc[:4] == b'\xd0\xcf\x11\xe0', "Test-Datei .doc erzeugt (LibreOffice)")
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME); errs = []
            chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
            await chef.set_viewport_size({'width': 1500, 'height': 1000})
            await chef.evaluate("lsSet('memoZoom', null)")

            # ===== 1. .docx wie in Word =====
            await upload(chef, 'Muster.docx', dx, title='Musterseite'); await save_memo(chef)
            await open_memo(chef, 'Musterseite')
            info = await chef.evaluate("""(() => { const d = document.getElementById('memDoc'), R = d.getBoundingClientRect(), k = R.width / d.offsetWidth;
              const rel = e => { const b = e.getBoundingClientRect(); return [(b.left - R.left) / k, (b.top - R.top) / k, b.width / k, b.right / k]; };
              const an = d.querySelector('.danc'), tb = d.querySelector('.dtab'), last = tb && tb.nextSibling, h = d.querySelector('h2');
              const sp = [...d.querySelectorAll('span')];
              return { dw: d.classList.contains('dw'), w: d.offsetWidth, zoom: +d.dataset.zoom, zb: !document.getElementById('memZoom').hidden,
                hdr: d.querySelector('.dhdr')?.textContent || '', ftr: d.querySelector('.dftr')?.textContent || '',
                an: an ? rel(an) : null, anTxt: an ? an.textContent : '', anBg: an ? getComputedStyle(an.querySelector('.dshp') || an).backgroundColor : '',
                h: h ? [h.textContent, getComputedStyle(h.querySelector('span') || h).color, getComputedStyle(h.querySelector('span') || h).fontFamily] : null,
                blue: sp.some(s => /fett und blau/i.test(s.textContent) && getComputedStyle(s).color === 'rgb(0, 112, 192)' && parseFloat(getComputedStyle(s).fontSize) > 18),
                bold: [...d.querySelectorAll('b')].some(x => x.textContent.includes('Fett und blau')),
                mark: sp.some(s => s.textContent.includes('markiert') && /255, 255, 0/.test(getComputedStyle(s).backgroundColor)),
                tabEnd: (() => { const p = tb && tb.closest('.dp'); if (!p) return null; const r = document.createRange(); r.selectNodeContents(p); const rs = [...r.getClientRects()]; return Math.max(...rs.map(x => x.right)) / k - R.left / k; })(),
                tabLine: (() => { const p = tb && tb.closest('.dp'); if (!p) return 0; const r = document.createRange(); r.selectNodeContents(p); return new Set([...r.getClientRects()].filter(x => x.width > 1 && x.height > 1).map(x => Math.round(x.bottom))).size; })(),
                nums: [...d.querySelectorAll('.dnum')].map(x => x.textContent.trim()), td: d.querySelectorAll('.dtbl td').length,
                center: [...d.querySelectorAll('.dp')].find(x => x.textContent.includes('Zentrierter'))?.style.textAlign || getComputedStyle([...d.querySelectorAll('.dp')].find(x => x.textContent.includes('Zentrierter'))).textAlign }; })()""")
            check(info['dw'] and abs(info['w'] - 21 / 2.54 * 96) < 3, f"Seite in echter A4-Breite ({info['w']} px)")
            check(info['zb'] and 0.3 <= info['zoom'] <= 1, f"Ansicht-Leiste sichtbar, passt in die Breite ({info['zoom']})")
            check('Kopfzeile Musterhaus' in info['hdr'] and 'Fußzeile Seite eins' in info['ftr'], f"Kopf- und Fußzeile ({info['hdr']!r} / {info['ftr']!r})")
            a = info['an']
            check(a and abs(a[0] - 400) < 3 and abs(a[1] - 66.7) < 3 and abs(a[2] - 200) < 3, f"Frei platziertes Textfeld an der richtigen Stelle {a}")
            check('MUSTER-APOTHEKE' in info['anTxt'] and info['anBg'] == 'rgb(0, 0, 0)', f"Textfeld mit Text und schwarzer Füllung ({info['anBg']})")
            check(info['h'] and info['h'][0] == 'Neue Regelung Testwaren' and info['h'][1] == 'rgb(255, 0, 0)' and 'Arial' in info['h'][2], f"Überschrift mit Farbe und Schrift {info['h']}")
            check(info['blue'] and info['bold'], "Fett, Farbe und Größe")
            check(info['mark'], "Gelbe Markierung")
            right = 21 / 2.54 * 96 - 2.5 / 2.54 * 96
            check(info['tabEnd'] is not None and abs(info['tabEnd'] - (2.5 / 2.54 * 96 + 16 / 2.54 * 96)) < 6, f"Rechtsbündiger Tabstopp bei 16 cm ({info['tabEnd']:.1f})")
            check(info['tabLine'] == 1, f"Text vor und nach dem Tabstopp in einer Zeile ({info['tabLine']} Zeilen)")
            check(info['nums'] == ['1.', '2.', '•'], f"Nummern und Aufzählung {info['nums']}")
            check(info['td'] == 6, f"Tabelle 2 × 3 ({info['td']})")
            check(info['center'] == 'center', "Zentrierter Absatz")

            # Zoom
            z0 = await chef.evaluate("+document.getElementById('memDoc').dataset.zoom")
            await chef.click("#memZoom button[title='Größer']"); await chef.wait_for_timeout(150)
            z1 = await chef.evaluate("+document.getElementById('memDoc').dataset.zoom")
            check(z1 > z0 and bool(await chef.evaluate("lsGet('memoZoom')")), f"＋ vergrößert ({z0} → {z1})")
            check(f"{round(z1 * 100)} %" in await chef.inner_text("#memZv"), "Anzeige der Prozent")
            await chef.click("#memZoom button[title='Kleiner']"); await chef.click("#memZoom button[title='Kleiner']"); await chef.wait_for_timeout(150)
            check(await chef.evaluate("+document.getElementById('memDoc').dataset.zoom") < z1, "− verkleinert")
            await chef.click("#memZfit"); await chef.wait_for_timeout(150)
            check(await chef.evaluate("lsGet('memoZoom')") in (None, '') and abs(await chef.evaluate("+document.getElementById('memDoc').dataset.zoom") - z0) < 0.01, "„Ganze Breite“ stellt wieder ein")
            await chef.click("#memZoom button[title='Größer']"); await chef.wait_for_timeout(150); zz = await chef.evaluate("+document.getElementById('memDoc').dataset.zoom")
            await chef.evaluate("closeDlg()"); await open_memo(chef, 'Musterseite')
            check(abs(await chef.evaluate("+document.getElementById('memDoc').dataset.zoom") - zz) < 0.01, "Gewählte Größe bleibt beim nächsten Öffnen (je PC)")
            await chef.click("#memZfit"); await chef.wait_for_timeout(100)
            await chef.set_viewport_size({'width': 900, 'height': 900}); await chef.wait_for_timeout(500)
            fit = await chef.evaluate("(() => { const d = document.getElementById('memDoc'), v = d.parentElement; return d.getBoundingClientRect().width <= v.clientWidth + 1; })()")
            check(fit, "Schmales Fenster: die Seite passt ganz in die Breite")
            await chef.screenshot(path=os.path.join(HERE, 'screenshot_v739_schmal.png'))
            await chef.set_viewport_size({'width': 1500, 'height': 1000}); await chef.wait_for_timeout(400)
            await chef.screenshot(path=os.path.join(HERE, 'screenshot_v739_docx.png'))
            # Suche markiert weiterhin im neuen Layout
            await chef.evaluate("closeDlg()"); await chef.evaluate("memoOpen(MM().items.find(m => m.title === 'Musterseite').id, 'Rechtsbündig')"); await chef.wait_for_timeout(1200)
            check(await chef.locator("#memDoc mark.mhit").count() >= 1, "Suchwort im geöffneten Memo markiert")
            await chef.evaluate("closeDlg()")

            # ===== 2. HTML-Schutz =====
            await upload(chef, 'Boese.docx', dv, title='Schutztest'); await save_memo(chef)
            await open_memo(chef, 'Schutztest')
            check(await chef.evaluate("window.__x === undefined && !document.querySelector('#memDoc script, #memDoc img[onerror]')"), "Kein eingeschleuster Code (Text und Schriftname)")
            check('<script>' in await chef.inner_text("#memDoc"), "Spitze Klammern erscheinen als Text")
            await chef.evaluate("closeDlg()")

            # ===== 3. Ältere .doc =====
            await upload(chef, 'Muster-alt.doc', dc, title='Altdatei', mime='application/msword')
            check(await chef.locator("#memUpBody .mpg.wicon").count() == 0 and 'Neue Regelung Testwaren' in await chef.inner_text("#memUpBody .mpg"), "Vorschaubild mit Text schon beim Hochladen")
            check('Bilder und Textfelder' in await chef.inner_text("#memUpBody"), "Hinweis: was bei .doc fehlt")
            await save_memo(chef)
            m = await chef.evaluate("MM().items.find(x => x.title === 'Altdatei')")
            check(m and m['ext'] == 'doc' and m['prev'] and any('Neue Regelung' in x['t'] for x in m['prev']), "Vorschau-Text gespeichert")
            await open_memo(chef, 'Altdatei')
            dd = await chef.evaluate("""(() => { const d = document.getElementById('memDoc'); const sp = [...d.querySelectorAll('span')];
              return { dw: d.classList.contains('dw') && d.classList.contains('ddoc'), note: document.getElementById('memNote').textContent, t: d.textContent,
                red: sp.some(s => s.textContent.includes('Neue Regelung') && getComputedStyle(s).color === 'rgb(255, 0, 0)'),
                bold: [...d.querySelectorAll('b')].some(x => x.textContent.includes('Fett und blau')),
                blue: sp.some(s => s.textContent.includes('Fett und blau') && getComputedStyle(s).color === 'rgb(0, 112, 192)'),
                li: d.querySelectorAll('li').length, td: d.querySelectorAll('.dtbl td').length, msg: !!d.querySelector('.mdocmsg') }; })()""")
            check(dd['dw'] and not dd['msg'], ".doc wird selbst angezeigt (Seite)")
            check('vereinfachte Ansicht' in dd['note'], "Gelber Hinweis „vereinfachte Ansicht“")
            for w in ['Neue Regelung Testwaren', 'Rechtsbündig', 'Erster Punkt', 'Ein Aufzählungspunkt', 'Zentrierter Schluss', 'Zeichen']:
                check(w in dd['t'], f".doc: Text „{w}“")
            check(dd['red'] and dd['bold'] and dd['blue'], f".doc: Farben und fett (rot {dd['red']}, fett {dd['bold']}, blau {dd['blue']})")
            check(dd['li'] >= 3, f".doc: Liste ({dd['li']})")
            check(dd['td'] == 6, f".doc: Tabelle ({dd['td']})")
            await chef.screenshot(path=os.path.join(HERE, 'screenshot_v739_doc.png'))
            await chef.evaluate("closeDlg()")
            # Suche im .doc-Text
            txt = await chef.evaluate("(async () => memoExtract(await memoBytes(MM().items.find(x => x.title === 'Altdatei'))))()") if await chef.evaluate("typeof memoBytes === 'function'") else None
            if txt is not None: check('Zweiter Punkt' in txt and 'Rechtsbündig' in txt, "Suche liest den .doc-Text sauber")
            await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
            await chef.fill("#memS", "Zweiter Punkt"); await chef.dispatch_event("#memS", 'input'); await chef.wait_for_timeout(2500)
            res = await chef.inner_text("#memSRes")
            check('Altdatei' in res and 'In Word öffnen' not in res, f"Suche findet Text in der .doc ohne alten Hinweis")
            # kaputte .doc
            fake = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + bytes(600)
            await upload(chef, 'Kaputt.doc', fake, title='Kaputtdatei', mime='application/msword')
            check(await chef.locator("#memUpBody .mpg.wicon").count() == 1, "Kaputte .doc: Word-Symbol als Vorschau")
            await save_memo(chef); await open_memo(chef, 'Kaputtdatei')
            check('Ältere Word-Datei (.doc)' in await chef.inner_text("#memDoc") and 'In Word öffnen' in await chef.inner_text("#memDoc"), "Kaputte .doc: klare Meldung, kein Absturz")
            await chef.evaluate("closeDlg()")

            # ===== 4. Anleitung =====
            g = await chef.evaluate("JSON.stringify(GUIDE())")
            check('Ganze Breite' in g and '.doc' in g and 'vereinfachte Ansicht' in g, "Anleitung erklärt Ansicht/Zoom und .doc")
            check(not errs, f"Keine Programmfehler {errs[:3]}")
            await b.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ERGEBNIS:", "alles OK" if not check.failed else "FEHLER")

asyncio.run(main())
