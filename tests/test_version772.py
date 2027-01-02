"""Test Version 7.72: Reiter „💡 Infos“ bei den Memos (schreiben mit Fett/Farbe/Bild, aufklappen bei langen Infos, Warnung vor Ändern/Löschen,
Verlauf, Anheften, Archiv mit Suche, Archivzeit im Chef-Büro), Pflicht-Anmeldung an den Mitarbeiter-PCs mit „Neu“ je Person,
Benachrichtigungen für Infos (ab Werk aus) und Bilder im Memo-Editor (eigene Zeile, Größe/Lage, gleiche Anzeige im fertigen Memo).
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime, struct, zlib, urllib.request
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

PEOPLE = "[{name:'Anna Beispiel', short:'AB', grp:'apo'}, {name:'Bert Muster', short:'BM', grp:'pta'}, {name:'Cleo Probe', short:'CP', grp:'pta'}]"
T = datetime.date.today()
MEMOS = json.dumps([
    {'id': 'm1', 'file': 'a.docx', 'title': 'Kassenabschluss neu', 'date': T.isoformat()},
    {'id': 'm2', 'file': 'b.docx', 'title': 'Kühlschrank-Kontrolle', 'date': (T - datetime.timedelta(days=3)).isoformat(), 'perm': True, 'reads': {'CP': {'at': 1}}},
])

def png(w=40, h=20):
    def chunk(t, d): c = struct.pack('>I', len(d)) + t + d; return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b''.join(bytes([x % 256, y % 256, 120]) for x in range(w)) for y in range(h))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')

def fs(name):
    return urllib.request.urlopen('http://localhost:8765/fs/' + name).read()

async def items(pg):
    return await pg.evaluate("IN().items")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.72")
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PEOPLE}; d.memos = {{ items: {MEMOS} }}; delete d.infos; }})"); await chef.wait_for_timeout(400)
        await sync(wawi)

        # ---------- Benachrichtigungen: eigener Bereich, ab Werk „Gar keine“ ----------
        check(await chef.evaluate("!!ncat('info') && pref('infoLevel') === 'aus'") and await wawi.evaluate("pref('infoLevel') === 'aus'"), "🔔 Bereich „💡 Infos“ – ab Werk an allen Arbeitsplätzen „Gar keine“")
        await chef.evaluate("openSettings('nc_info')"); await chef.wait_for_timeout(300)
        t = await chef.inner_text("#app")
        check('Infos' in t and 'Neue Infos' in t and 'Info geändert' in t, "Eigene Einstellungsseite für Infos (mit Arten „Neue Infos“, „Info geändert“)")

        # ---------- Mitarbeiter-PC: zuerst „Wer sind Sie?“ ----------
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#memPick").count() == 1 and await wawi.locator("#memCur").count() == 0, "Mitarbeiter-PC: vor den Memos kommt „Wer sind Sie?“ (Pflicht)")
        names = await wawi.locator("#memPick .mlbtn b").all_inner_texts()
        check(sorted(names) == ['Anna Beispiel', 'Bert Muster', 'Cleo Probe'], f"Alle Mitarbeiter zur Auswahl {names}")
        nb = await wawi.locator("#memPick .mlbtn[data-n='Bert Muster'] .mlnew").inner_text()
        nc = await wawi.locator("#memPick .mlbtn[data-n='Cleo Probe'] .mlnew").inner_text()
        check(nb == '2 neu' and nc == '1 neu', f"Am Namen steht, wie viel für die Person neu ist (Bert {nb}, Cleo {nc} – Cleo hat ein Memo schon bestätigt)")
        await wawi.screenshot(path='screenshot_v772_anmelden.png')
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#memPick").count() == 0 and await chef.locator("#memCur").count() == 1 and await chef.locator("#memModes").count() == 1, "Chef-Büro: alles ohne Anmeldung, mit Umschalter Memos | Infos")

        await wawi.click("#memPick .mlbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(300)
        h = await wawi.inner_text("#memHello")
        check('Hallo Bert Muster' in h and '2 Memos' in h, f"Nach der Anmeldung: „Neu für Sie: 2 Memos“ ({h!r})")
        check(await wawi.locator(".mcard .mnew").count() == 2, "Beide Memos tragen „Neu“")
        await wawi.evaluate("memoMarkOpened('m1')"); await wawi.wait_for_timeout(500); await wawi.evaluate("render()")
        check(await wawi.locator(".mcard[data-id=m1] .mnew").count() == 0 and await wawi.locator(".mcard[data-id=m2] .mnew").count() == 1, "Geöffnetes Memo ist für Bert nicht mehr neu")
        sp = await wawi.evaluate("data.memos.seenP")
        check(sp.get('Bert Muster') == ['m1'], f"Gemerkt je Person in memos.seenP {sp}")
        await wawi.evaluate("memoLogout()"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#memPick").count() == 1, "„Wechseln“ führt zurück zu „Wer sind Sie?“")
        await wawi.click("#memPick .mlbtn[data-n='Anna Beispiel']"); await wawi.wait_for_timeout(300)
        check(await wawi.locator(".mcard .mnew").count() == 2, "Für Anna sind weiter beide Memos neu (je Person)")
        await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(200); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#memPick").count() == 1, "Reiter verlassen = abgemeldet")

        # ---------- Chef-Büro schreibt eine Info mit Fett, Farbe und Bild ----------
        await chef.click("#memModes button[data-m=info]"); await chef.wait_for_timeout(300)
        check(await chef.locator("#infNewBtn").count() == 1 and 'Noch keine Infos' in await chef.inner_text("#app"), "Reiter „💡 Infos“ (leer)")
        await chef.click("#infNewBtn"); await chef.wait_for_timeout(300)
        check(await chef.locator("#medBar button[data-c=bold]").count() == 1 and await chef.locator("#medCol").count() == 1 and await chef.locator("#medEd.medinfo").count() == 1, "Editor mit Fett, Farbe, Bild …")
        await chef.fill("#medTitle", "Neue Kaffeemaschine")
        await chef.click("#medEd"); await chef.keyboard.press("Control+b"); await chef.keyboard.type("Bitte entkalken"); await chef.keyboard.press("Control+b")
        await chef.keyboard.type(" – jeden Freitag."); await chef.keyboard.press("Enter")
        await chef.set_input_files("#medImg", files=[{'name': 'k.png', 'mimeType': 'image/png', 'buffer': png(300, 200)}]); await chef.wait_for_timeout(800)
        check(await chef.locator("#medImgBar").count() == 1, "Bild eingefügt – Leiste für Größe und Lage erscheint")
        await chef.click("#medImgBar [data-f='0.25']"); await chef.wait_for_timeout(100)
        await chef.click("#dlgF >> text=Info speichern"); await chef.wait_for_timeout(900)
        it = await items(chef)
        check(len(it) == 1 and it[0]['title'] == 'Neue Kaffeemaschine' and 'font-weight:bold">Bitte entkalken</span>' in it[0]['html'] and it[0]['by'] == 'Chef-Büro', f"Info gespeichert (mit Fett) {it and it[0]['html'][:120]}")
        f = await chef.evaluate("infoFiles(IN().items[0].html)")
        check(len(f) == 1 and 'data:image' not in it[0]['html'] and fs('Infos__' + f[0])[:4] == b'\x89PNG', f"Bild liegt als Datei im Ordner „Infos“, nicht in der Datendatei {f}")
        check(it[0]['hist'][0]['act'] == 'neu', "Verlauf: „geschrieben“")
        await chef.wait_for_timeout(300)
        check(await chef.locator(".infc .infb span[style*=bold]").inner_text() == 'Bitte entkalken' and await chef.locator(".infc .infb img[src^='blob:']").count() == 1, "Info zeigt Text (fett) und Bild sofort")
        check(not await chef.locator(".infc .infmore").is_visible(), "Kurze Info: kein Aufklappen nötig")
        fid = it[0]['id']

        # lange Info → zugeklappt mit „▾ Ganze Info anzeigen“
        long_html = ''.join(f'<p>Zeile {i}: Hinweis zur Bestellung beim Großhandel, bitte beachten.</p>' for i in range(1, 25))
        await chef.evaluate(f"""infoMut(o => o.items.push({{ id: 'ilang', title: 'Bestellzeiten Großhandel', html: {json.dumps(long_html)}, at: Date.now() - 5000, by: 'Anna Beispiel', role: 'hv', pc: 'x', upd: Date.now() - 5000, hist: [{{ at: Date.now() - 5000, by: 'Anna Beispiel', role: 'hv', act: 'neu' }}] }}))""")
        await chef.wait_for_timeout(500); await chef.evaluate("render()"); await chef.wait_for_timeout(200)
        lang = chef.locator("#inf_ilang")
        h1 = await lang.locator(".infb").evaluate("e => e.clientHeight")
        check(await lang.locator(".infb.clip").count() == 1 and await lang.locator(".infmore").is_visible() and h1 < 300, f"Lange Info zugeklappt mit „▾ Ganze Info anzeigen“ (Höhe {h1})")
        check('Zeile 1:' in await lang.inner_text(), "Anfang des Textes ist trotzdem sofort zu sehen")
        await lang.locator(".infmore").click(); await chef.wait_for_timeout(200)
        h2 = await chef.locator("#inf_ilang .infb").evaluate("e => e.clientHeight")
        check(h2 > h1 + 200 and 'Weniger' in await chef.locator("#inf_ilang .infmore").inner_text(), f"Aufgeklappt: ganze Info ({h2})")
        await chef.screenshot(path='screenshot_v772_infos.png', full_page=True)

        # ---------- Mitarbeiter sieht die Infos als neu ----------
        await sync(wawi)
        await wawi.click("#memPick .mlbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(300)
        h = await wawi.inner_text("#memHello")
        check('2 Infos' in h and '1 Memo' in h, f"Nach der Anmeldung: neue Memos UND Infos auf einen Blick ({h!r})")
        check(await wawi.locator("#memModes button[data-m=info] .count").inner_text() == '2', "Zahl am Knopf „💡 Infos“")
        await wawi.click("#memModes button[data-m=info]"); await wawi.wait_for_timeout(900)
        check(await wawi.locator(".infc .infnew").count() == 2, "Beide Infos tragen „Neu“")
        check(await wawi.locator(f"#inf_{fid} .infb img[src^='blob:']").count() == 1, "Bild wird am anderen PC aus dem Ordner „Infos“ geladen")
        seen = await wawi.evaluate("IN().seen")
        check(fid in seen.get('Bert Muster', {}) and fid in seen.get('@wawi', {}), f"Gesehen gemerkt (je Person und Arbeitsplatz) {list(seen)}")
        check(await wawi.locator(".infc .infnew").count() == 2, "„Neu“ bleibt sichtbar, solange man auf der Seite ist")
        await wawi.evaluate("memoModeGo(''); memoModeGo('info')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator(".infc .infnew").count() == 2, "… auch beim Hin- und Herschalten")
        await wawi.evaluate("setView('cal'); setView('memo')"); await wawi.wait_for_timeout(200)
        await wawi.click("#memPick .mlbtn[data-n='Bert Muster']"); await wawi.wait_for_timeout(200)
        check('Info' not in await wawi.inner_text("#memHello"), "Beim nächsten Mal sind die Infos nicht mehr neu")
        await wawi.click("#memPick .mlbtn[data-n='Bert Muster']") if await wawi.locator("#memPick").count() else None
        await wawi.click("#memModes button[data-m=info]"); await wawi.wait_for_timeout(300)

        # ---------- Ändern mit deutlicher Warnung, Verlauf ----------
        await wawi.click(f"#inf_{fid} .infed"); await wawi.wait_for_timeout(300)
        w = await wawi.inner_text("#infWarn")
        check('dauerhaft für alle' in w and await wawi.locator("#medEd").count() == 0, f"Vor dem Ändern: deutliche Warnung ({w[:60]!r})")
        await wawi.click("#dlgF >> text=Ja, dauerhaft ändern"); await wawi.wait_for_timeout(600)
        check(await wawi.locator("#medEd .infb, #medEd img").count() >= 1 and 'Bitte entkalken' in await wawi.inner_text("#medEd"), "Editor zeigt die bisherige Info (mit Bild)")
        await wawi.click("#medEd span[style*=bold]"); await wawi.keyboard.press("End"); await wawi.keyboard.type(" und Wasser nachfüllen")
        await wawi.click("#dlgF >> text=Änderung speichern"); await wawi.wait_for_timeout(900)
        it = [x for x in await items(wawi) if x['id'] == fid][0]
        check('Wasser nachfüllen' in it['html'] and it['updBy'] == 'Bert Muster' and [h['act'] for h in it['hist']] == ['neu', 'chg'], f"Geändert von Bert, im Verlauf {[h['act'] for h in it['hist']]}")
        check(infiles := await wawi.evaluate(f"infoFiles(IN().items.find(x => x.id === '{fid}').html)"), "Bild bleibt beim Ändern erhalten")
        check(infiles == f, "… mit derselben Datei (kein Doppeltes)")
        await wawi.click(f"#inf_{fid} .infhist"); await wawi.wait_for_timeout(300)
        rows = await wawi.locator("#infHistTab tr").all_inner_texts()
        check(len(rows) == 3 and 'Bert Muster' in rows[1] and 'geändert' in rows[1] and 'Chef-Büro' in rows[2], f"🕘 Verlauf zeigt, wer wann geändert hat {rows}")
        await wawi.evaluate("closeDlg()")
        await sync(chef); await chef.wait_for_timeout(300)
        check('zuletzt geändert von Bert Muster' in await chef.inner_text(f"#inf_{fid} .infmeta"), "Chef-Büro sieht „zuletzt geändert von Bert Muster“")
        notes = await chef.evaluate("notes.filter(n => n.cat === 'info').length")
        check(notes == 0, "Keine Meldung im Chef-Büro (Infos ab Werk aus)")

        # Benachrichtigung einschalten → nächste Änderung meldet sich
        await chef.evaluate("setNp('chef', 'infoLevel', 'alle')"); await chef.wait_for_timeout(500)
        await wawi.evaluate(f"""infoMut(o => {{ const x = o.items.find(r => r.id === 'ilang'); x.html += '<p>Neu: Samstag geschlossen</p>'; x.upd = Date.now(); x.updBy = 'Bert Muster'; x.updPc = PC; x.updRole = 'wawi'; x.hist.push({{at: Date.now(), by: 'Bert Muster', role: 'wawi', act: 'chg'}}); }})""")
        await wawi.wait_for_timeout(400); await sync(chef); await chef.wait_for_timeout(300)
        n = await chef.evaluate("notes.filter(n => n.cat === 'info').map(n => n.title)")
        check(any('Info geändert: Bestellzeiten Großhandel' in x for x in n), f"Eingeschaltet: Meldung „💡 Info geändert“ {n}")

        # ---------- Anheften, Archiv, Suche ----------
        await wawi.evaluate("render()"); await wawi.wait_for_timeout(200)
        await wawi.click("#inf_ilang .infpin"); await wawi.wait_for_timeout(600)
        check(await wawi.locator("#infPin #inf_ilang").count() == 1, "📌 Angeheftete Info steht oben")
        await wawi.click(f"#inf_{fid} .infarc"); await wawi.wait_for_timeout(200)
        check('für alle' in await wawi.inner_text("#dlgB"), "Archivieren fragt nach")
        await wawi.click("#dlgF >> text=Ja, archivieren"); await wawi.wait_for_timeout(600)
        check(await wawi.locator(f"#infCur #inf_{fid}").count() == 0 and await wawi.locator(f"#infArch #inf_{fid}").count() == 1, "Archivierte Info steht unten im Archiv")
        await wawi.click("#infArch summary"); await wawi.fill("#infQ", "wasser"); await wawi.wait_for_timeout(200)
        check(await wawi.locator(f"#infArchList #inf_{fid}").count() == 1, "Archiv-Suche findet Text in der Info")
        await wawi.fill("#infQ", "gibtsnicht"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#infNoHit").count() == 1, "… und meldet „Nichts gefunden“")
        await wawi.fill("#infQ", ""); await wawi.wait_for_timeout(100)
        # automatisch archiviert nach der eingestellten Zeit (nicht angeheftet)
        await wawi.evaluate("infoMut(o => o.items.push({ id: 'ialt', title: 'Uralte Info', html: '<p>alt</p>', at: Date.now() - 40 * 864e5, upd: Date.now() - 40 * 864e5, by: 'Cleo Probe', hist: [] }))"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("infoArchived(infoGet('ialt')) && !infoArchived(infoGet('ilang'))"), "Nach 1 Monat automatisch im Archiv, angeheftete nie")

        # ---------- Archivzeit nur im Chef-Büro einstellbar ----------
        await chef.evaluate("openSettings('memo')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#infoSetCard #infoArchD").count() == 1, "Chef-Büro: ⚙️ → 🗒️ „Infos automatisch archivieren nach“")
        await chef.select_option("#infoArchD", "60"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.infos.archD") == 60 and await chef.evaluate("!infoArchived(infoGet('ialt'))"), "Zeit geändert (2 Monate) – gilt sofort")
        await wawi.evaluate("openSettings('memo')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#infoSetCard").count() == 1 and await wawi.locator("#infoArchD").count() == 0, "Mitarbeiter-PC sieht die Zeit nur")
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        await wawi.click("#memPick .mlbtn[data-n='Cleo Probe']"); await wawi.wait_for_timeout(200)
        await wawi.click("#memModes button[data-m=info]"); await wawi.wait_for_timeout(300)

        # ---------- Löschen mit deutlicher Warnung (Bild wird mitgelöscht) ----------
        await wawi.click("#infArch summary")
        await wawi.click(f"#inf_{fid} .infdel"); await wawi.wait_for_timeout(200)
        check('endgültig gelöscht' in await wawi.inner_text("#infDelWarn"), "Vor dem Löschen: deutliche Warnung")
        await wawi.click("#dlgF >> text=Ja, endgültig löschen"); await wawi.wait_for_timeout(800)
        check(not any(x['id'] == fid for x in await items(wawi)) and fs('Infos__' + f[0]) == b'', "Info und Bild-Datei gelöscht")

        # ---------- „Neue Info“-Meldung führt zur Info (nach Anmeldung) ----------
        await chef.evaluate("setView('memo'); memoModeGo('info')"); await chef.wait_for_timeout(200)
        await chef.click("#infNewBtn"); await chef.wait_for_timeout(300)
        await chef.fill("#medTitle", "Parkplatz gesperrt"); await chef.click("#medEd"); await chef.keyboard.type("Morgen ist der Hof gesperrt.")
        await chef.click("#dlgF >> text=Info speichern"); await chef.wait_for_timeout(800)
        await wawi.evaluate("setNp('wawi', 'infoLevel', 'alle')"); await wawi.wait_for_timeout(300)
        await sync(wawi); await wawi.wait_for_timeout(300)
        n = await wawi.evaluate("notes.filter(n => n.cat === 'info')")
        check(any('Neue Info: Parkplatz gesperrt' in x['title'] for x in n), f"Meldung „💡 Neue Info“ am Mitarbeiter-PC {[x['title'] for x in n]}")

        # ---------- Datenschutz / Sicherheit: Skripte werden entfernt ----------
        await chef.evaluate("""infoMut(o => o.items.push({ id: 'ixss', title: 'Test <b>x</b>', html: '<p>Hallo<img src=x onerror="window.__xss=1"><script>window.__xss=2</script></p>', at: Date.now(), upd: Date.now(), by: 'X', hist: [] }))""")
        await chef.wait_for_timeout(500); await chef.evaluate("render()"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("window.__xss") and await chef.locator("#inf_ixss h3").inner_text() == 'Test <b>x</b>', "Fremder Code in einer Info läuft nicht")

        # ---------- Memo-Editor: Bilder in eigener Zeile, Größe und Lage, gleiche Anzeige im fertigen Memo ----------
        await chef.evaluate("memoModeGo('')"); await chef.wait_for_timeout(200)
        await chef.click("#memWriteBtn"); await chef.wait_for_timeout(300)
        await chef.fill("#medTitle", "Bildtest Memo")
        await chef.click("#medEd"); await chef.keyboard.type("Text vor dem Bild.")
        await chef.set_input_files("#medImg", files=[{'name': 'a.png', 'mimeType': 'image/png', 'buffer': png(800, 500)}]); await chef.wait_for_timeout(800)
        await chef.click("#medImgBar [data-p=inline]"); await chef.click("#medImgBar [data-f='0.75']"); await chef.wait_for_timeout(100)   # ab 7.75: neue Bilder stehen hinter dem Text – hier „Eigene Zeile“
        st = await chef.evaluate("[...document.querySelectorAll('#medEd > *')].map(e => e.nodeName + (e.querySelector('img') ? ':img:' + e.style.textAlign + ':' + e.textContent.trim() : ''))")
        check(st[:2] == ['P', 'P:img:center:'], f"Bild steht in einer eigenen Zeile (Mitte), nicht im Text {st}")
        w75 = await chef.evaluate("+document.querySelector('#medEd img').getAttribute('width')")
        await chef.click("#medImgBar [data-f='0.5']"); await chef.click("#medImgBar [data-a='right']"); await chef.wait_for_timeout(100)
        w50 = await chef.evaluate("+document.querySelector('#medEd img').getAttribute('width')")
        check(abs(w50 * 1.5 - w75) <= 2 and await chef.evaluate("document.querySelector('#medEd img').parentNode.style.textAlign") == 'right', f"Größe „Mittel“ und Lage „Rechts“ ({w75} → {w50})")
        await chef.click("#medImgBar >> text=↑"); await chef.wait_for_timeout(100)
        check(await chef.evaluate("!!document.querySelector('#medEd > p:first-child img')"), "Bild eine Zeile nach oben geschoben")
        # Bild mitten im Text (z. B. aus Word kopiert) wird beim Speichern in eine eigene Zeile geholt
        await chef.evaluate("""(() => { const p = document.createElement('p'); p.innerHTML = 'Vorne <img src="' + document.querySelector('#medEd img').src + '" width="80" height="50"> hinten'; document.getElementById('medEd').appendChild(p); })()""")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(1500)
        mid = await chef.evaluate("MM().items.find(x => x.title === 'Bildtest Memo').id")
        await chef.evaluate(f"memoOpen('{mid}')"); await chef.wait_for_timeout(1500)
        info = await chef.evaluate("""[...document.querySelectorAll('#memDoc .dp')].map(d => (d.querySelector('img') ? 'IMG:' + (d.style.textAlign || 'left') + ':' + d.textContent.trim() : 'T:' + d.textContent.trim()))""")
        check(info[0] == 'IMG:right:' and 'T:Text vor dem Bild.' in info and 'T:Vorne' in info and 'T:hinten' in info and 'IMG:left:' in info, f"Fertiges Memo: Bilder in eigener Zeile mit derselben Lage {info}")
        pw = await chef.evaluate("document.querySelector('#memDoc img').getBoundingClientRect().width / document.querySelector('#memDoc').getBoundingClientRect().width")
        check(0.4 < pw < 0.5, f"… und derselben Größe (halbe Textbreite ≈ {pw:.2f} der Seite)")
        await chef.screenshot(path='screenshot_v772_memo_bild.png')
        await chef.evaluate("closeDlg()")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nFEHLER gefunden' if check.failed else '\nalles OK')

asyncio.run(main())
