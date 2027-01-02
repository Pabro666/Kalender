"""Test Version 7.75: Bilder im Memo-/Info-Editor wie bei Word – „⬇ Hinter dem Text“ (Voreinstellung), „⬆ Vor dem Text“, „▭ Eigene Zeile“,
mit der Maus frei verschieben, Anfasser zum Vergrößern/Verkleinern (Ecken im Seitenverhältnis, Seiten = strecken/stauchen), Text wird nicht verschoben,
gleiche Lage in der Word-Datei und im fertigen Memo; „☆ Merken“ und „⭐ Meine Infos“. Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, io, zipfile, urllib.request, struct, zlib
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

def png(w=40, h=20):
    def chunk(t, d): c = struct.pack('>I', len(d)) + t + d; return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b''.join(bytes([x % 256, y % 256, 120]) for x in range(w)) for y in range(h))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

PEOPLE = "[{name:'Anna Beispiel', short:'AB', grp:'apo'}, {name:'Bert Muster', short:'BM', grp:'pta'}]"

def fs(name):
    return urllib.request.urlopen('http://localhost:8765/fs/' + urllib.request.quote(name)).read()

async def box(pg, sel):
    return await pg.evaluate(f"(() => {{ const r = document.querySelector({json.dumps(sel)}).getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }})()")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        await chef.set_viewport_size({'width': 1400, 'height': 1000})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.75")
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.memos = {{ items: [] }}; delete d.infos; }})"); await chef.wait_for_timeout(400)
        await sync(wawi)

        # ---------- Memo-Editor: neues Bild steht hinter dem Text ----------
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(300)
        await chef.click("#memWriteBtn"); await chef.wait_for_timeout(300)
        await chef.fill("#medTitle", "Bild frei platziert")
        await chef.click("#medEd"); await chef.keyboard.type("Erste Zeile mit Text.")
        await chef.keyboard.press("Enter"); await chef.keyboard.type("Zweite Zeile mit Text.")
        await chef.keyboard.press("Enter"); await chef.keyboard.type("Dritte Zeile mit Text.")
        t0 = await chef.evaluate("[...document.querySelectorAll('#medEd > p')].map(p => p.offsetTop)")
        await chef.click("#medEd > p:first-child"); await chef.keyboard.press("End")
        await chef.set_input_files("#medImg", files=[{'name': 'a.png', 'mimeType': 'image/png', 'buffer': png(400, 200)}]); await chef.wait_for_timeout(800)
        im = "#medEd img"
        pos = await chef.evaluate(f"document.querySelector('{im}').getAttribute('data-pos')")
        check(pos == 'behind', f"Neues Bild: „Hinter dem Text“ als Grundeinstellung ({pos})")
        t1 = await chef.evaluate("[...document.querySelectorAll('#medEd > p')].map(p => p.offsetTop)")
        check(t0 == t1, f"Das Bild verschiebt den Text nicht ({t0} → {t1})")
        z = await chef.evaluate(f"getComputedStyle(document.querySelector('{im}')).zIndex")
        check(z == '-1' and await chef.locator("#medImgFrame .mh").count() == 8, f"Bild liegt hinter dem Text (z-index {z}), Rahmen mit 8 Anfassern")
        check(await chef.locator("#medImgBar [data-p=behind].on").count() == 1 and 'verschieben' in await chef.inner_text("#medImgBar"), "Leiste: Anordnung „Hinter dem Text“ markiert, Hinweis zum Verschieben")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v775_hinter_text.png'))

        # ---------- mit der Maus verschieben ----------
        x0, y0, w0, h0 = await box(chef, im)
        await chef.mouse.move(x0 + w0 / 2, y0 + h0 / 2); await chef.mouse.down()
        await chef.mouse.move(x0 + w0 / 2 + 60, y0 + h0 / 2 + 45, steps=6); await chef.mouse.up(); await chef.wait_for_timeout(200)
        x1, y1, _, _ = await box(chef, im)
        check(abs(x1 - x0 - 60) <= 2 and abs(y1 - y0 - 45) <= 2, f"Mit der Maus verschoben (+60/+45 → {x1 - x0:.0f}/{y1 - y0:.0f})")
        t2 = await chef.evaluate("[...document.querySelectorAll('#medEd > p')].map(p => p.offsetTop)")
        check(t2 == t0, "Text steht weiter an derselben Stelle")
        check(await chef.locator("#medImgFrame").count() == 1, "Bild bleibt markiert")
        # Bild hinter dem Text anklicken, wo kein Buchstabe steht
        await chef.click("#medImgBar >> text=✕"); await chef.wait_for_timeout(100)
        check(await chef.locator("#medImgFrame").count() == 0, "Leiste geschlossen")
        x1, y1, w1, h1 = await box(chef, im)
        await chef.mouse.click(x1 + w1 - 8, y1 + h1 - 8); await chef.wait_for_timeout(200)
        check(await chef.locator("#medImgFrame").count() == 1, "Bild hinter dem Text lässt sich anklicken (an freier Stelle)")

        # ---------- Anfasser: Ecke im Seitenverhältnis, Seite strecken ----------
        fw = lambda: chef.evaluate(f"[+document.querySelector('{im}').getAttribute('width'), +document.querySelector('{im}').getAttribute('height')]")
        wa, ha = await fw()
        hx, hy, _, _ = await box(chef, "#medImgFrame .mh-se")
        await chef.mouse.move(hx + 6, hy + 6); await chef.mouse.down(); await chef.mouse.move(hx + 6 + 80, hy + 6 + 10, steps=5); await chef.mouse.up(); await chef.wait_for_timeout(150)
        wb, hb = await fw()
        check(abs(wb - wa - 80) <= 2 and abs(wb / hb - wa / ha) < 0.02, f"Ecke: größer im Seitenverhältnis ({wa}×{ha} → {wb}×{hb})")
        hx, hy, _, _ = await box(chef, "#medImgFrame .mh-e")
        await chef.mouse.move(hx + 6, hy + 6); await chef.mouse.down(); await chef.mouse.move(hx + 6 - 120, hy + 6, steps=5); await chef.mouse.up(); await chef.wait_for_timeout(150)
        wc, hc = await fw()
        check(abs(wc - (wb - 120)) <= 2 and hc == hb, f"Seitenmitte: gestaucht (nur schmaler, {wb}×{hb} → {wc}×{hc})")
        hx, hy, _, _ = await box(chef, "#medImgFrame .mh-s")
        await chef.mouse.move(hx + 6, hy + 6); await chef.mouse.down(); await chef.mouse.move(hx + 6, hy + 6 + 70, steps=5); await chef.mouse.up(); await chef.wait_for_timeout(150)
        wd, hd = await fw()
        check(wd == wc and abs(hd - hc - 70) <= 2, f"Untere Mitte: gestreckt ({wc}×{hc} → {wd}×{hd})")
        rb = await box(chef, im)
        check(abs(rb[2] - wd) <= 1 and abs(rb[3] - hd) <= 1, f"Gestreckt wird auch angezeigt ({rb[2]:.0f}×{rb[3]:.0f})")
        hx, hy, _, _ = await box(chef, "#medImgFrame .mh-nw")
        await chef.keyboard.down("Shift"); await chef.mouse.move(hx + 6, hy + 6); await chef.mouse.down(); await chef.mouse.move(hx + 6 - 30, hy + 6 + 20, steps=4); await chef.mouse.up(); await chef.keyboard.up("Shift"); await chef.wait_for_timeout(150)
        we, he = await fw(); re_ = await box(chef, im)
        check(abs(we - wd - 30) <= 2 and abs(he - hd + 20) <= 2 and abs(re_[0] - (rb[0] - 30)) <= 2 and abs(re_[1] - (rb[1] + 20)) <= 2, f"Ecke oben links mit Umschalt-Taste: frei, rechte untere Ecke bleibt ({we}×{he})")
        sz = await chef.inner_text("#medImgSz")
        check(sz == f"{we} × {he}", f"Größe wird am Rahmen angezeigt ({sz})")
        # Pfeiltasten
        bx = (await box(chef, im))[0]; await chef.keyboard.press("ArrowRight"); await chef.keyboard.press("Shift+ArrowRight"); await chef.wait_for_timeout(100)
        check(abs((await box(chef, im))[0] - bx - 11) <= 1, "Pfeiltasten verschieben fein (1 bzw. 10 Pixel)")
        await chef.click("#medImgBar >> text=↺ Verhältnis"); await chef.wait_for_timeout(100)
        wf, hf = await fw()
        check(abs(wf / hf - 2) < 0.03, f"„↺ Verhältnis“ stellt das Seitenverhältnis wieder her ({wf}×{hf})")

        # ---------- Vor dem Text / Eigene Zeile / zurück ----------
        await chef.click("#medImgBar [data-p=front]"); await chef.wait_for_timeout(100)
        check(await chef.evaluate(f"getComputedStyle(document.querySelector('{im}')).zIndex") == '3', "„Vor dem Text“: Bild liegt über dem Text")
        await chef.click("#medImgBar [data-p=inline]"); await chef.wait_for_timeout(150)
        st = await chef.evaluate("[...document.querySelectorAll('#medEd > p')].map(p => p.querySelector('img') ? 'IMG' : p.textContent.trim())")
        check(len(st) == 4 and st.count('IMG') == 1 and st[0] == 'Erste Zeile mit Text.' and [x for x in st if x != 'IMG'] == ['Erste Zeile mit Text.', 'Zweite Zeile mit Text.', 'Dritte Zeile mit Text.'] and await chef.locator("#medImgBar [data-mv=up]").is_visible(), f"„Eigene Zeile“: Bild zwischen den Absätzen, ↑↓ sichtbar {st}")
        await chef.click("#medImgBar [data-p=behind]"); await chef.wait_for_timeout(150)
        st = await chef.evaluate("[...document.querySelectorAll('#medEd > p')].map(p => p.textContent.trim())")
        check(st == ['Erste Zeile mit Text.', 'Zweite Zeile mit Text.', 'Dritte Zeile mit Text.'] and await chef.locator("#medImgBar [data-mv=up]").is_hidden(), "Zurück „Hinter dem Text“: leere Bild-Zeile verschwindet")
        await chef.click("#medImgBar [data-f='0.5']"); await chef.click("#medImgBar [data-a=right]"); await chef.wait_for_timeout(100)
        tw = await chef.evaluate("medTextW(document.getElementById('medEd'))")
        wg, hg = await fw(); xg = await chef.evaluate(f"+document.querySelector('{im}').getAttribute('data-x')")
        check(abs(wg - tw / 2) <= 2 and abs(xg - (tw - wg)) <= 2, f"„Mittel“ + „Rechts“ auch bei frei platzierten Bildern (x {xg}, Breite {wg} von {tw:.0f})")
        # nach unten schieben – hängt sich an den Absatz darunter
        x2, y2, w2, h2 = await box(chef, im)
        await chef.mouse.move(x2 + 20, y2 + 20); await chef.mouse.down(); await chef.mouse.move(x2 + 20, y2 + 20 + 60, steps=5); await chef.mouse.up(); await chef.wait_for_timeout(150)
        anc = await chef.evaluate(f"document.querySelector('{im}').parentNode.textContent.trim()")
        check(anc in ('Zweite Zeile mit Text.', 'Dritte Zeile mit Text.'), f"Verschoben: Bild hängt am Absatz, in dem es jetzt liegt ({anc})")
        rel = await chef.evaluate(f"(() => {{ const ed = document.getElementById('medEd'), i = document.querySelector('{im}'), r = i.getBoundingClientRect(), e = ed.getBoundingClientRect(); return [(r.left - e.left) / e.width, (r.top - e.top) / e.width, r.width / e.width]; }})()")
        # Enter am Ende des Absatzes nimmt das Bild nicht mit
        yb = (await box(chef, im))[1]
        await chef.keyboard.press("Escape"); await chef.evaluate("(() => { const p = document.querySelector('#medEd > p:last-child'), r = document.createRange(); r.selectNodeContents(p); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); document.getElementById('medEd').focus(); })()"); await chef.keyboard.press("Enter"); await chef.keyboard.type("Vierte Zeile.")
        check(abs((await box(chef, im))[1] - yb) <= 1, "Neue Zeile am Ende verschiebt das Bild nicht")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v775_editor.png'))

        # ---------- Speichern: Word-Datei mit frei platziertem Bild ----------
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(1500)
        m = await chef.evaluate("MM().items.find(x => x.title === 'Bild frei platziert')")
        import base64
        b64 = await chef.evaluate(f"memoBytes(MM().items.find(x => x.id === '{m['id']}')).then(u => {{ let s = ''; u.forEach(c => s += String.fromCharCode(c)); return btoa(s); }})")
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(b64)))
        if os.environ.get('DUMP_DOCX'): open(os.environ['DUMP_DOCX'], 'wb').write(base64.b64decode(b64))
        doc = z.read('word/document.xml').decode()
        check('<wp:anchor' in doc and 'behindDoc="1"' in doc and '<wp:wrapNone/>' in doc and 'relativeFrom="paragraph"' in doc, "Word-Datei: Bild „Hinter dem Text“ (wp:anchor, behindDoc, ohne Textumbruch)")
        src = json.loads(z.read('kalender/memo-source.json'))
        check('data-pos="behind"' in src['html'] and 'medsel' not in src['html'], "Quelltext für den Editor behält die Lage")
        await chef.evaluate(f"memoOpen('{m['id']}')"); await chef.wait_for_timeout(1500)
        check(await chef.locator("#memDoc .danc.dbehind img").count() == 1, "Fertiges Memo: Bild hinter dem Text")
        rv = await chef.evaluate("(() => { const d = document.querySelector('#memDoc'), i = d.querySelector('.danc img'), r = i.getBoundingClientRect(), e = d.getBoundingClientRect(); return [(r.left - e.left) / e.width, (r.top - e.top) / e.width, r.width / e.width]; })()")
        check(abs(rv[0] - rel[0]) < 0.01 and abs(rv[2] - rel[2]) < 0.01 and abs(rv[1] - rel[1]) < 0.04, f"… an derselben Stelle und in derselben Größe wie im Editor (Editor {[round(x, 3) for x in rel]}, Memo {[round(x, 3) for x in rv]})")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v775_memo.png'))
        await chef.click("#dlg >> text=Inhalt bearbeiten"); await chef.wait_for_timeout(1200)
        check(await chef.evaluate("document.querySelector('#medEd img')?.getAttribute('data-pos')") == 'behind', "Wieder öffnen: Bild weiter hinter dem Text")
        re2 = await chef.evaluate(f"(() => {{ const ed = document.getElementById('medEd'), i = ed.querySelector('img'), r = i.getBoundingClientRect(), e = ed.getBoundingClientRect(); return [(r.left - e.left) / e.width, (r.top - e.top) / e.width]; }})()")
        check(abs(re2[0] - rel[0]) < 0.005 and abs(re2[1] - rel[1]) < 0.005, "… an derselben Stelle")
        await chef.evaluate("closeDlg()"); await chef.wait_for_timeout(200)

        # ---------- Info mit frei platziertem Bild ----------
        await chef.click("#memModes button[data-m=info]"); await chef.wait_for_timeout(300)
        await chef.click("#infNewBtn"); await chef.wait_for_timeout(300)
        await chef.fill("#medTitle", "Neue Kaffeemaschine"); await chef.click("#medEd"); await chef.keyboard.type("Bitte nur Bohnen einfüllen.")
        await chef.set_input_files("#medImg", files=[{'name': 'k.png', 'mimeType': 'image/png', 'buffer': png(300, 200)}]); await chef.wait_for_timeout(800)
        check(await chef.evaluate("document.querySelector('#medEd img').getAttribute('data-pos')") == 'behind', "Info-Editor: ebenfalls „Hinter dem Text“")
        await chef.click("#dlgF >> text=Info speichern"); await chef.wait_for_timeout(1500)
        x = (await chef.evaluate("IN().items"))[0]
        check('data-pos="behind"' in x['html'] and 'data-f=' in x['html'], "Info gespeichert (Bild als Datei, Lage behalten)")
        await chef.wait_for_timeout(500)
        zi = await chef.evaluate("(() => { const i = document.querySelector('.infb img'); return i ? [getComputedStyle(i).position, getComputedStyle(i).zIndex, i.complete && i.naturalWidth > 0] : null; })()")
        check(zi == ['absolute', '-1', True], f"Info-Anzeige: Bild hinter dem Text {zi}")
        iid = x['id']

        # ---------- ☆ Merken und ⭐ Meine Infos ----------
        check(await chef.locator(f".infc[data-id={iid}] .ifav").count() == 1 and await chef.locator("#mSide").count() == 1, "☆ an jeder Info, rechts die Leiste")
        await chef.click(f".infc[data-id={iid}] .ifav"); await chef.wait_for_timeout(300)
        check(await chef.locator("#mSide .mpbtn").count() == 2 and 'die Info gemerkt' in await chef.inner_text("#mSide"), "Chef-Büro ohne Anmeldung: erst den Namen antippen")
        await chef.click("#mSide .mpbtn[data-n='Anna Beispiel']"); await chef.wait_for_timeout(800)
        fav = await chef.evaluate("readDisk().then(d => d.infos.fav)")
        check(list(fav.get('Anna Beispiel', {}).keys()) == [iid], f"Nach dem Anmelden gemerkt (infos.fav) {fav}")
        check(await chef.locator("#infMine .ifrow").count() == 1 and await chef.locator(f".infc[data-id={iid}] .ifav.on").count() == 1, "„⭐ Meine Infos“ zeigt die Info, ★ gold")
        await sync(wawi); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        await wawi.click("#memPick .mlbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(300)
        await wawi.evaluate("memoModeGo('info')"); await wawi.wait_for_timeout(400)
        check(await wawi.locator("#infMine .ifrow").count() == 0 and 'Noch nichts gemerkt' in await wawi.inner_text("#infMine"), "Für Bert ist noch nichts gemerkt (je Person)")
        await wawi.click(f".infc[data-id={iid}] .ifav"); await wawi.wait_for_timeout(600)
        check(await wawi.locator("#infMine .ifrow").count() == 1, "Bert merkt sich die Info mit einem Klick")
        await wawi.screenshot(path=os.path.join(HERE, 'screenshot_v775_meine_infos.png'))
        # archiviert: bleibt in der Liste, Klick springt ins Archiv
        await wawi.evaluate(f"infoMut(o => {{ o.items.find(x => x.id === '{iid}').arch = {{ at: Date.now(), by: 'X' }}; }})"); await wawi.wait_for_timeout(500); await wawi.evaluate("render()"); await wawi.wait_for_timeout(300)
        check('im Archiv' in await wawi.inner_text("#infMine"), "Archivierte Info bleibt unter „Meine Infos“ („🗄️ im Archiv“)")
        await wawi.click("#infMine .ifrow"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("document.getElementById('infArch').open") and await wawi.locator(f"#infArch .infc[data-id={iid}]").is_visible(), "Klick öffnet das Archiv an der Info")
        await wawi.click("#infMine .mfx"); await wawi.wait_for_timeout(600)
        fav = await wawi.evaluate("readDisk().then(d => d.infos.fav)")
        check('Bert Muster' not in fav and 'Anna Beispiel' in fav, f"✕ nimmt nur aus der eigenen Liste {fav}")
        # Umbenennen und Säubern
        await chef.evaluate("mutate(d => arRename(d.areas, 'Anna Beispiel', 'Anna Neu', d))"); await chef.wait_for_timeout(400)
        fav = await chef.evaluate("readDisk().then(d => d.infos.fav)")
        check('Anna Neu' in fav and 'Anna Beispiel' not in fav, "Umbenennen nimmt „Meine Infos“ mit")
        c = await chef.evaluate("(() => { const d = { infos: { items: [], fav: { A: { i1: 5, i2: 'x' }, B: 3, C: {} } } }; cleanData(d); return d.infos.fav; })()")
        check(c == {'A': {'i1': 5}}, f"Datei wird gesäubert {c}")
        # Sicherheit: Lage-Angaben werden geprüft
        sn = await chef.evaluate("""memoSanitize('<p><img src="data:image/png;base64,AAAA" data-pos="behind" data-x="abc" data-y="99999999" style="position:fixed;left:0" onerror="x()"></p>')""")
        check('data-x="0"' in sn and 'data-y="30000"' in sn and 'fixed' not in sn and 'onerror' not in sn, f"Sanitizer lässt nur Zahlen zu ({sn[:120]})")
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Hinter dem Text' in g and 'Meine Infos' in g, "Anleitung erklärt beides")

        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
        print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
