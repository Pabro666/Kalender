"""Test Version 7.9: „Anstehende Aufgaben“ oben (dunkelroter Rahmen) mit Knopf „✓ Erledigt“ (letzte 7 Tage), darunter „Aufgabe erstellen“;
Apothekenaufgaben auch bei den Aufgaben (nur EINE Meldung); Datum mit zweistelliger Jahreszahl (020327 → 2027);
neuer Reiter „🗒️ Memos“ (Word-Dateien hochladen, Vorschaubild, Öffnen mit einem Klick, Lesebestätigung mit Kürzel, dauerhafte Memos,
automatisches Archiv nach 2 Monaten, Archiv-Listen, zurückholen, löschen, eigene Benachrichtigungen, alte Memos als archiviert übernehmen).
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/). Nur erfundene Namen."""
import asyncio, os, json, io, zipfile, zlib, struct, base64, datetime, urllib.request
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

def png1():
    def chunk(t, d): c = struct.pack('>I', len(d)) + t + d; return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 2, 2, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00\xff\x00\x00' * 2)) + chunk(b'IEND', b'')

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ' \
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" ' \
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'

def docx(heading, body='Bitte alle lesen.', title='', created='2026-11-02T08:00:00Z'):
    doc = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>
<w:p><w:pPr><w:pStyle w:val="berschrift1"/></w:pPr><w:r><w:t>{heading}</w:t></w:r></w:p>
<w:p><w:r><w:t xml:space="preserve">Normaler Text und </w:t></w:r><w:r><w:rPr><w:b/><w:color w:val="C00000"/></w:rPr><w:t>fett rot</w:t></w:r><w:r><w:t>. {body}</w:t></w:r></w:p>
<w:p><w:r><w:t>&lt;img src=x onerror="window.__x=1"&gt;&lt;script&gt;window.__x=2&lt;/script&gt;</w:t></w:r></w:p>
<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>Erster Punkt</w:t></w:r></w:p>
<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>Zweiter Punkt</w:t></w:r></w:p>
<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr></w:pPr><w:r><w:t>Aufzählung</w:t></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Zelle A1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Zelle B1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
<w:p><w:hyperlink r:id="rIdL"><w:r><w:t>Beispiel-Link</w:t></w:r></w:hyperlink><w:hyperlink r:id="rIdJ"><w:r><w:t>Böser Link</w:t></w:r></w:hyperlink></w:p>
<w:p><w:r><w:drawing><wp:inline><wp:extent cx="952500" cy="952500"/><a:graphic><a:graphicData><pic:pic><pic:blipFill><a:blip r:embed="rIdI"/></pic:blipFill></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>
</w:body></w:document>'''
    num = f'''<?xml version="1.0" encoding="UTF-8"?><w:numbering {W}>
<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl></w:abstractNum>
<w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/></w:lvl></w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num></w:numbering>'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rIdN" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>
<Relationship Id="rIdI" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>
<Relationship Id="rIdL" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.org/" TargetMode="External"/>
<Relationship Id="rIdJ" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="javascript:window.__x=3" TargetMode="External"/></Relationships>'''
    root = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>'''
    core = f'''<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"><dc:title>{title}</dc:title><dcterms:created>{created}</dcterms:created></cp:coreProperties>'''
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr('_rels/.rels', root); z.writestr('word/document.xml', doc); z.writestr('word/_rels/document.xml.rels', rels)
        z.writestr('word/numbering.xml', num); z.writestr('docProps/core.xml', core)
        z.writestr('word/media/image1.png', png1(), compress_type=zipfile.ZIP_STORED)
    return b.getvalue()

DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
def store_names(prefix):
    return json.loads(urllib.request.urlopen('http://localhost:8765/fs/?list=' + urllib.parse.quote(prefix)).read())
import urllib.parse

async def sim(pg, when, pre=('apo',)):
    await pg.evaluate("(pre) => { const f = JSON.parse(lsGet('fired') || '{}'); Object.keys(f).forEach(k => { if (pre.some(p => k.startsWith(p))) delete f[k]; }); lsSet('fired', JSON.stringify(f)); }", list(pre))
    await pg.evaluate(f"(() => {{ const n = Date.now, td = today; Date.now = () => new Date('{when}').getTime(); today = () => '{when[:10]}'; try {{ checkReminders(); }} finally {{ Date.now = n; today = td; }} }})()")
    await pg.wait_for_timeout(150)

async def upload(pg, name, data, title=None, date=None, perm=False, imp=False, mime=DOCX_MIME):
    await pg.evaluate("setView('memo')"); await pg.wait_for_timeout(150)
    await pg.click("#memUpBtn"); await pg.wait_for_timeout(150)
    await pg.set_input_files("#memFile", files=[{'name': name, 'mimeType': mime, 'buffer': data}]); await pg.wait_for_timeout(400)
    if title is not None: await pg.fill("#memTitle", title)
    if date: await pg.fill("#memDate", date); await pg.dispatch_event("#memDate", 'change')
    if perm: await pg.check("#memUpPerm")
    if imp: await pg.check("#memUpImp")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        await wawi.evaluate("memoNeedLogin = () => false")   # ab 7.72 Pflicht-Anmeldung an Mitarbeiter-PCs – hier geht es um die Memos selbst (Anmeldung prüft test_version772.py)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'], "Gleiche Version in index.html und version.json")
        T = await chef.evaluate("today()")
        tdate = datetime.date.fromisoformat(T)
        # Mitarbeiter mit Kürzel (aus ⚙️ → 🧹)
        await chef.evaluate("arMut(a => { a.people = [{name:'Anna Beispiel', short:'AB'}, {name:'Bert Muster', short:'BM'}, {name:'Cleo Probe', short:''}]; })"); await chef.wait_for_timeout(300)
        await sync(wawi)

        # ================= 1. Aufgaben-Spalte: „Anstehende Aufgaben“ oben, dunkelroter Rahmen, „✓ Erledigt“ =================
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200)
        h2 = await chef.evaluate("[...document.querySelectorAll('#tCol > .card > h2, #tCol > details summary h2')].map(h => h.textContent.trim())")
        check(h2[0].startswith('📋 Anstehende Aufgaben') and h2[1].startswith('➕ Aufgabe erstellen'), f"Chef: zuerst 'Anstehende Aufgaben', darunter 'Aufgabe erstellen' {h2}")
        bd = await chef.evaluate("(() => { const s = getComputedStyle(document.getElementById('tOpen')); return [s.borderTopWidth, s.borderTopColor, s.borderLeftColor]; })()")
        check(bd == ['3px', 'rgb(139, 26, 26)', 'rgb(139, 26, 26)'], f"Rahmen dunkelrot und dicker {bd}")
        await chef.fill("#nTitle", "Kasse zählen"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await chef.fill("#nTitle", "Alte Sache"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await chef.evaluate("mutate(d => { const t = d.tasks.find(x => x.title === 'Alte Sache'); t.status = 'erledigt'; t.doneAt = Date.now() - 10 * 864e5; t.doneBy = 'Test'; t.updatedAt = Date.now(); })"); await chef.wait_for_timeout(300)
        await chef.click("#tOpen .task:has-text('Kasse zählen') >> text=✓ Erledigt"); await chef.fill("#dName", "Chef"); await chef.click("#dlgF >> text=Als erledigt markieren"); await chef.wait_for_timeout(400)
        btn = await chef.inner_text("#tDoneBtn")
        check(btn.strip() == '✓ Erledigt (1)', f"Knopf 'Erledigt' in 'Anstehende Aufgaben' zählt die letzten 7 Tage ({btn})")
        await chef.click("#tDoneBtn"); await chef.wait_for_timeout(200)
        check(await chef.locator("#tOpen .task.done:has-text('Kasse zählen')").count() == 1 and await chef.locator("#tOpen > .task:has-text('Alte Sache')").count() == 0, "Erledigt: nur die letzten 7 Tage")
        check('In den letzten 7 Tagen erledigt' in await chef.inner_text("#tOpen"), "… mit Hinweis 'In den letzten 7 Tagen erledigt'")
        check(await chef.locator("#tDoneOld .task:has-text('Alte Sache')").count() == 1, "Chef: ältere Erledigte aufklappbar darunter")
        await chef.click("#tOpen button:has-text('Offen (')"); await chef.wait_for_timeout(150)
        await sync(wawi); await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(200)
        h2w = await wawi.evaluate("[...document.querySelectorAll('#tCol .card h2')].map(h => h.textContent.trim())")
        check(h2w[0].startswith('📋 Anstehende Aufgaben') and not any('In den letzten 7 Tagen' in h for h in h2w), f"WaWi: gleiche Reihenfolge, keine eigene Erledigt-Karte mehr {h2w}")
        await wawi.click("#tDoneBtn"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#tOpen .task.done:has-text('Kasse zählen')").count() == 1 and await wawi.locator("#tOpen .task:has-text('Alte Sache')").count() == 0, "WaWi: 'Erledigt' zeigt die letzten 7 Tage")
        await wawi.click("#tOpen button:has-text('Offen (')"); await wawi.wait_for_timeout(150)

        # ================= 2. Apothekenaufgaben auch bei den Aufgaben – nur EINE Meldung =================
        await chef.evaluate(f"apoMut(a => {{ a.items.push({{ id: 'aKuehl', kind: 'custom', title: 'Kühlschrank prüfen', dates: ['{T}'], time: '10:00', remind: 0, createdAt: Date.now() - 2 * 864e5, updatedAt: Date.now(), updatedByPc: PC }}); }})"); await chef.wait_for_timeout(300)
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(150)
        check(await chef.locator("#tOpen .ai:has-text('Kühlschrank prüfen')").count() == 0, "Ohne Haken: nicht bei den Aufgaben")
        n0 = int(await chef.evaluate("document.getElementById('cntOpen').textContent || '0'")); a0 = await chef.evaluate("attentionCount()")
        await chef.evaluate("openSettings('apo')"); await chef.wait_for_timeout(250)
        box = chef.locator(".ai:has-text('Kühlschrank prüfen') .apoint input").first
        await box.check(); await chef.wait_for_timeout(400)
        check(await chef.evaluate("AP().items.find(x => x.id === 'aKuehl').inTasks") is True, "Kästchen '📝 Auch bei den Aufgaben anzeigen' in der Liste (⚙️ → 💊)")
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#tOpen .ai:has-text('Kühlschrank prüfen') .badge:has-text('Apothekenaufgabe')").count() == 1, "Steht jetzt unter 'Anstehende Aufgaben' (mit Abzeichen 💊)")
        check(int(await chef.evaluate("document.getElementById('cntOpen').textContent || '0'")) == n0 + 1, "Zählt am Reiter 'Kalender & Aufgaben' mit")
        check(await chef.evaluate("attentionCount()") == a0, "Rote Zahl: nicht doppelt gezählt")
        # Notdienstbestellung über das Bearbeiten-Fenster
        nd = (tdate + datetime.timedelta(days=9)).isoformat()
        await chef.evaluate("apoEdit('notdienst')"); await chef.wait_for_timeout(250)
        await chef.fill("#apoAddD", nd); await chef.click("#dlgB button:has-text('+ Datum hinzufügen')")
        check(await chef.locator("#apoInTasks").count() == 1 and await chef.locator("#apoBstInTasks").count() == 1, "Bearbeiten-Fenster: Kästchen für Aufgabe und Notdienstbestellung")
        await chef.check("#apoBstInTasks"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        nt = await chef.evaluate("[AP().items.find(x => x.id === 'notdienst').inTasks, AP().items.find(x => x.id === 'notdienst').bst.inTasks]")
        check(nt == [False, True], f"Gespeichert: nur die Bestellung bei den Aufgaben {nt}")
        txt = await chef.inner_text("#tOpen") + await chef.inner_text("#tNext")   # ab 7.31: noch nicht fällige unter „Kommende Aufgaben“
        check('Notdienstbestellung' in txt and '🚑 Notdienst' not in txt, "Bestellung steht bei den Aufgaben, der Notdienst selbst nicht")
        # Meldung nur einmal (WaWi, zum Zeitpunkt)
        await sync(wawi); await fresh(wawi)
        await sim(wawi, T + 'T10:00:20', ('apo', 't|', 'tu|'))
        ms = await wawi.evaluate("notes.filter(n => (n.title + n.text).includes('Kühlschrank prüfen')).map(n => [n.title, n.cat])")
        check(len(ms) == 1 and ms[0][1] == 'apo', f"Nur EINE Meldung (aus dem Bereich 💊) {ms}")
        check(await wawi.evaluate("window.__notifs.filter(n => n.title.includes('Kühlschrank')).length") <= 1, "Auch nur eine Windows-Meldung")
        # Abhaken in der Aufgaben-Spalte
        await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(200)
        await wawi.click("#tOpen .ai:has-text('Kühlschrank prüfen') .ckbtn"); await wawi.wait_for_timeout(200)
        await wawi.click("#dlgB .kz button:has-text('AB')"); await wawi.wait_for_timeout(500)
        k = 'aKuehl|' + T + '|m'
        check(await wawi.evaluate(f"(AP().done['{k}'] || {{}}).by") == 'AB', "Abhaken in der Aufgaben-Spalte = abgehakt bei den Apothekenaufgaben")
        check(await wawi.locator("#tOpen .ai:has-text('Kühlschrank prüfen')").count() == 0, "Verschwindet aus 'Offen'")
        check(await wawi.evaluate("notes.filter(n => !n.read && n.ref && n.ref.key === 'aKuehl|" + T + "|m').length") == 0, "Meldung erledigt sich mit")
        await wawi.click("#tDoneBtn"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#tOpen .ai.done:has-text('Kühlschrank prüfen')").count() == 1, "Steht unter '✓ Erledigt'")
        await wawi.click("#tOpen button:has-text('Offen (')")
        await wawi.evaluate("setView('apo')"); await wawi.wait_for_timeout(200)
        await sync(chef)
        check(await chef.evaluate(f"apoState(apoOccByKey('{k}')).st") == 'done', "Chef sieht es abgehakt")

        # Tägliche Apothekenaufgabe: nicht 30-mal, sondern heute + nur die nächste
        await chef.evaluate(f"apoMut(a => {{ a.items.push({{ id: 'aTemp', kind: 'custom', title: 'Temperatur notieren', dates: [], start: '{T}', rec: {{ freq: 'day', interval: 1, endType: 'never' }}, time: '09:00', remind: -1, inTasks: true, createdAt: Date.now() - 2 * 864e5, updatedAt: Date.now(), updatedByPc: PC }}); }})"); await chef.wait_for_timeout(400)
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(150)
        nT = await chef.locator("#tOpen .ai:has-text('Temperatur notieren'), #tNext .ai:has-text('Temperatur notieren')").count()
        check(nT == 2, f"Tägliche Apothekenaufgabe: heute + nur die nächste ({nT})")
        await chef.evaluate("apoMut(a => { a.items = a.items.filter(x => x.id !== 'aTemp'); })"); await chef.wait_for_timeout(300)
        # 'Erledigt' bleibt nicht hängen; dabei gilt nichts als 'gesehen'
        await wawi.evaluate("setView('cal')"); await wawi.click("#tDoneBtn"); await wawi.wait_for_timeout(150)
        await chef.evaluate("setView('cal')"); await chef.fill("#nTitle", "Neu während Erledigt"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await sync(wawi); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("!data.tasks.find(t => t.title === 'Neu während Erledigt').seenAt"), "Ansicht 'Erledigt': neue Aufgabe gilt noch nicht als gesehen")
        await wawi.evaluate("setView('areas'); setView('cal')"); await wawi.wait_for_timeout(600)
        check(await wawi.evaluate("[chefFilter, !!data.tasks.find(t => t.title === 'Neu während Erledigt').seenAt]") == ['offen', True], "Zurück im Reiter: wieder 'Offen' – jetzt gesehen")
        await wawi.evaluate("tFiltAt = 0; chefFilter = 'erledigt'; render()")
        await wawi.wait_for_timeout(31500)
        check(await wawi.evaluate("chefFilter") == 'offen', "Nach 5 Minuten springt 'Erledigt' von selbst auf 'Offen' zurück")

        # ================= 3. Datum mit zweistelliger Jahreszahl =================
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200)
        await chef.fill("#nDue", ""); await chef.click("#nDue", position={'x': 8, 'y': 8}); await chef.keyboard.type("020327")
        v = await chef.evaluate("document.getElementById('nDue').value")
        check(v.startswith('2027-'), f"Beim Lesen sofort 2027 (statt 0027): {v}")
        await chef.click("#nTitle"); await chef.wait_for_timeout(100)
        raw = await chef.evaluate("Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value') && (() => { const i = document.getElementById('nDue'); return i.valueAsNumber; })()")
        check(datetime.datetime.fromtimestamp(raw / 1000, datetime.timezone.utc).year == 2027, "Nach dem Verlassen des Feldes steht dort sichtbar 2027")
        await chef.fill("#nTitle", "Kurzes Datum"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        due = await chef.evaluate("data.tasks.find(t => t.title === 'Kurzes Datum').due")
        check(due.startswith('2027-') and sorted(due[5:].split('-')) == ['02', '03'], f"Gespeichert mit 2027 ({due})")
        await chef.click("#nDue", position={'x': 8, 'y': 8}); await chef.keyboard.type("05012027"); await chef.click("#nTitle")
        check((await chef.evaluate("document.getElementById('nDue').value")).startswith('2027-'), "Vierstellige Jahreszahl geht weiter")
        pd = await chef.evaluate("apoParseDates('020327 und 05.01.27 und 01022028', true).ok")
        check(pd == ['2027-01-05', '2027-03-02', '2028-02-01'], f"'Viele Daten auf einmal': 020327 = 02.03.2027 {pd}")
        check(await chef.evaluate("apoParseDates('Tel. 020327', false).ok.length") == 0, "Beim Datei-Import keine Zahlen als Datum")
        check(await chef.evaluate("DATE_FIX('0027-03-02') === '2027-03-02' && DATE_FIX('2026-12-31') === '2026-12-31' && DATE_FIX('') === ''"), "Korrektur nur für Jahre 00xx")

        # ================= 4. Memos =================
        tabs = await chef.evaluate("[...document.querySelectorAll('.tab')].map(t => t.dataset.view)")
        check(tabs == ['cal', 'areas', 'apo', 'memo', 'vac', 'chefcal'], f"Neuer Reiter '🗒️ Memos' {tabs}")
        check(await chef.evaluate("[!!ncat('memo'), typeCat('memoNew').k, typeCat('memoRead').k, TONE_SLOTS.some(t => t[0] === 'tonMemo')]") == [True, 'memo', 'memo', True], "Eigene Benachrichtigungs-Einstellungen (Bereich 🗒️, Ton)")
        await wawi.evaluate("openSettings('nc_memo')"); await wawi.wait_for_timeout(200)
        have = [s for s in ['Level', 'ImpLoud', 'Vol', 'Popup', 'ToastSec', 'Win', 'WinStay', 'Bell', 'Badge'] if await wawi.locator(f"#p_memo{s}").count() == 1]
        check(len(have) == 9 and await wawi.locator("#p_n_memoNew").count() == 1 and await wawi.locator("#p_n_memoRead").count() == 1, f"Seite ⚙️ → 🔔 → 🗒️ Memos mit allen Einstellungen {have}")
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(150)
        check(await wawi.locator("#memUpBtn").count() == 0, "Mitarbeiter-PC: kein Hochladen (nur Chef-Büro)")
        await sync(wawi); await fresh(wawi)

        # Hochladen
        d1 = docx('Hygieneplan Kühlschrank', title='Titel aus Word')
        await upload(chef, 'Hygieneplan_Kuehlschrank.docx', d1)
        check(await chef.input_value("#memTitle") == 'Hygieneplan Kuehlschrank', "Überschrift wird aus dem Dateinamen vorgeschlagen")
        check('Hygieneplan Kühlschrank' in await chef.inner_text("#memUpBody .mpg"), "Vorschaubild schon beim Hochladen")
        hint = await chef.inner_text("#memUpHint")
        check('automatisch ins Archiv' in hint, f"Hinweis, wann archiviert wird ({hint})")
        await chef.fill("#memTitle", "Hygieneplan <b>Test</b>"); await chef.check("#memUpImp")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(700)
        m1 = await chef.evaluate("MM().items[0]")
        check(m1 and m1['title'] == 'Hygieneplan <b>Test</b>' and m1['ext'] == 'docx' and m1['date'] == T and m1['imp'] and not m1['perm'] and m1['size'] == len(d1), "Memo gespeichert (Angaben)")
        names = store_names('Memos__')
        check(m1['file'] in names and all(c.isascii() for c in m1['file']), f"Word-Datei liegt im Ordner 'Memos' {names}")
        check(m1['prev'] and m1['prev'][0] == {'h': 1, 't': 'Hygieneplan Kühlschrank'}, f"Vorschau-Text gespeichert {m1['prev'][:2]}")
        check(await chef.locator("#memCur .mcard").count() == 1 and await chef.locator("#memCur .mcard b").count() == 0, "Karte unter 'Aktuelle Memos' – Überschrift sicher dargestellt")
        check('Hygieneplan <b>Test</b>' in await chef.inner_text("#memCur .mtitle"), "Überschrift wie eingegeben")
        check(await chef.evaluate("memoArchDay(MM().items[0])") == await chef.evaluate(f"memoAddMonths('{T}', 2)"), "Wird 2 Monate nach dem Erstellungsdatum archiviert")
        check(await chef.evaluate("[memoAddMonths('2026-12-31', 2), memoAddMonths('2027-08-31', 2), memoAddMonths('2027-01-15', 2)]") == ['2027-02-28', '2027-10-31', '2027-03-15'], "Monatsrechnung (Monatsende)")

        # WaWi: Meldung, Zahl am Reiter, Öffnen mit einem Klick
        await sync(wawi)
        nm = await wawi.evaluate("notes.filter(n => n.cat === 'memo').map(n => n.title)")
        check(len(nm) == 1 and 'Neues Memo' in nm[0] and '❗' in nm[0], f"WaWi: Meldung 'Neues Memo' (wichtig) {nm}")
        check(await wawi.evaluate("document.getElementById('cntMemo').textContent") == '1', "Zahl am Reiter: 1 neues Memo")
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#memCur .mcard .mnew").count() == 1, "Karte mit 'Neu'")
        await wawi.evaluate("window.__x = 0")
        await wawi.click("#memCur .mcard"); await wawi.wait_for_timeout(900)
        doc = await wawi.evaluate("(() => { const d = document.getElementById('memDoc'); return { h: d.querySelector('h2')?.textContent, b: d.querySelector('b')?.textContent, col: d.querySelector('span[style*=color]')?.getAttribute('style'), li: [...d.querySelectorAll('.dnum')].map(x => x.textContent), td: d.querySelectorAll('.dtbl td').length, img: d.querySelector('img')?.getAttribute('src') || '', a: [...d.querySelectorAll('a')].map(a => a.getAttribute('href')), t: d.textContent }; })()")
        check(doc['h'] == 'Hygieneplan Kühlschrank' and doc['b'] == 'fett rot' and 'C00000' in (doc['col'] or ''), f"Ein Klick öffnet das Memo: Überschrift, fett, Farbe {doc['h']}, {doc['b']}")
        check(doc['li'] == ['1.', '2.', '•'] and doc['td'] == 2 and doc['img'].startswith('blob:'), f"Nummerierung, Aufzählung, Tabelle, Bild {doc['li']}, {doc['td']}, {doc['img'][:8]}")
        check(doc['a'] == ['https://example.org/'] and 'Böser Link' in doc['t'], f"Nur sichere Links {doc['a']}")
        check(await wawi.evaluate("window.__x") == 0 and '<script>' in doc['t'], "Text aus Word wird nie als Programm ausgeführt")
        await wawi.screenshot(path='screenshot_v79_2_memo_offen.png')
        check(await wawi.evaluate("document.getElementById('cntMemo').textContent") == '', "Geöffnet → Zahl am Reiter weg")
        # Lesebestätigung mit Kürzel
        kz = await wawi.evaluate("[...document.querySelectorAll('#memTop .kzb')].map(b => b.textContent.trim())")
        check(kz == ['AB', 'BM', 'Cleo Probe'], f"Kürzel-Knöpfe aus der Mitarbeiter-Liste {kz}")
        await wawi.click("#memTop .kzb:has-text('AB')"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("Object.keys(MM().items[0].reads)") == ['AB'], "Gelesen bestätigt (AB)")
        check('1 von 3' in await wawi.inner_text("#memTop") and 'noch nicht: BM, Cleo Probe' in await wawi.inner_text("#memTop"), "Anzeige: 1 von 3, wer noch fehlt")
        await wawi.click("#memTop .kzb:has-text('AB')"); await wawi.wait_for_timeout(200)
        check('zurücknehmen' in await wawi.inner_text("#memTop .kzb.on"), "Nochmal klicken: fragt 'zurücknehmen?'")
        await wawi.click("#memTop .kzb.undo"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("Object.keys(MM().items[0].reads)") == [], "Zurückgenommen")
        await wawi.click("#memTop .kzb:has-text('AB')"); await wawi.click("#memTop .kzb:has-text('BM')"); await wawi.wait_for_timeout(700)
        check(sorted(await wawi.evaluate("Object.keys(MM().items[0].reads)")) == ['AB', 'BM'], "Zwei Mitarbeiter bestätigt")
        # In Word öffnen (Datei)
        async with wawi.expect_download() as dl:
            await wawi.click("#dlgF >> text=In Word öffnen")
        d = await dl.value
        pth = await d.path()
        check(d.suggested_filename == 'Hygieneplan_Kuehlschrank.docx' and os.path.getsize(pth) == len(d1), f"'In Word öffnen' gibt die echte Word-Datei ({d.suggested_filename})")
        await wawi.click("#dlgF >> text=Schließen")
        check('✓ 2 / 3 gelesen' in await wawi.inner_text("#memCur .mcard"), "Karte zeigt '2 / 3 gelesen'")
        await sync(chef)
        rm = await chef.evaluate("notes.filter(n => n.cat === 'memo').map(n => n.title + '|' + n.text)")
        check(any('Memo gelesen' in x and 'AB' in x for x in rm), f"Chef: Meldung 'Memo gelesen' {rm}")
        check(await chef.evaluate("notes.filter(n => n.cat === 'memo' && n.title.includes('gelesen')).every(n => !n.imp)"), "Lesebestätigung kommt nie als lauter 'Wichtig'-Alarm")

        # Dauerhaftes Memo, .doc, keine Word-Datei
        await upload(chef, 'Notfallplan.docx', docx('Notfallplan'), title='Notfallplan Apotheke', perm=True)
        check('nie' in await chef.inner_text("#memUpHint"), "Hinweis: dauerhaft = nie archivieren")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(600)
        check(await chef.locator("#memPerm .mcard:has-text('Notfallplan Apotheke')").count() == 1 and await chef.locator("#memCur .mcard:has-text('Notfallplan')").count() == 0, "Dauerhafte Memos im eigenen Feld '📌 Dauerhafte Memos'")
        ole = bytes([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]) + b'\0' * 600
        await upload(chef, 'Altes Memo.doc', ole, title='Altes Format', mime='application/msword')
        check(await chef.locator("#memUpBody .mpg.wicon").count() == 1, ".doc: Vorschau mit Word-Symbol")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(600)
        await chef.click("#memCur .mcard:has-text('Altes Format')"); await chef.wait_for_timeout(600)
        check('Ältere Word-Datei (.doc)' in await chef.inner_text("#memDoc"), ".doc öffnet mit Hinweis und 'In Word öffnen'")
        await chef.click("#dlgF >> text=Schließen")
        await upload(chef, 'liste.txt', b'Hallo', mime='text/plain')
        check('keine Word-Datei' in await chef.inner_text("#memUpBody"), "Keine Word-Datei → klare Meldung")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(200)
        await chef.click("#dlgF >> text=Abbrechen")
        check(await chef.evaluate("MM().items.length") == 3, "Nichts Falsches gespeichert")

        # Automatisch archiviert (älter als 2 Monate)
        old = (tdate - datetime.timedelta(days=75)).isoformat()
        await upload(chef, 'Alt.docx', docx('Altes Memo Inhalt'), title='Hinweis Inventur', date=old)
        check('sofort ins Archiv' in await chef.inner_text("#memUpHint"), "Warnung: dieses Datum kommt sofort ins Archiv")
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(600)
        check(await chef.locator("#memCur .mcard:has-text('Hinweis Inventur')").count() == 0 and await chef.locator("#memArch .mrow:has-text('Hinweis Inventur')").count() == 1, "Älter als 2 Monate: automatisch im Archiv")
        check('automatisch archiviert am' in await chef.text_content("#memArch .mrow:has-text('Hinweis Inventur')"), "Archiv zeigt Erstellungsdatum und 'automatisch archiviert'")
        # Archiv: Dropdown ganz unten, ein Klick öffnet auch archivierte
        last = await chef.evaluate("[...document.querySelector('.memo-page .mmain').children].map(e => e.id)")
        check(last[-2:] == ['memArchP', 'memArch'] and await chef.evaluate("!document.getElementById('memArch').open"), f"Archive als Dropdowns ganz unten {last}")
        await chef.click("#memArch summary"); await chef.wait_for_timeout(150)
        await chef.click("#memArch .mrow:has-text('Hinweis Inventur')"); await chef.wait_for_timeout(700)
        check('Altes Memo Inhalt' in await chef.inner_text("#memDoc"), "Archiviertes Memo öffnet mit einem Klick")
        await chef.click("#dlgF >> text=Schließen")
        # Zurückholen
        await chef.click("#memArch .mrow:has-text('Hinweis Inventur') >> text=Aus dem Archiv holen"); await chef.wait_for_timeout(500)
        mi = await chef.evaluate("(() => { const m = MM().items.find(x => x.title === 'Hinweis Inventur'); return [memoArchived(m), m.back, memoArchDay(m)]; })()")
        check(mi[0] is False and mi[1] == T and mi[2] == await chef.evaluate(f"memoAddMonths('{T}', 2)"), f"Aus dem Archiv geholt: wieder 2 Monate aktuell {mi}")
        # Dauerhaftes Memo archivieren → in beiden Listen
        await chef.click("#memPerm .mcard:has-text('Notfallplan') button[title='Ins Archiv']"); await chef.wait_for_timeout(500)
        check(await chef.locator("#memArchP .mrow:has-text('Notfallplan')").count() == 1 and await chef.locator("#memArch .mrow:has-text('Notfallplan')").count() == 1, "Archiviertes dauerhaftes Memo: im eigenen Dropdown UND im normalen Archiv")
        check(await chef.locator("#memPerm .mcard").count() == 0, "… und nicht mehr oben")
        await chef.select_option("#memSM", "title"); await chef.fill("#memS", "notfall"); await chef.wait_for_timeout(500)
        check(await chef.locator("#memSRes .msrow").count() == 1 and 'Archiv' in await chef.inner_text("#memSRes .msrow"), "Suche findet auch archivierte Memos")
        await chef.click("#memSX"); await chef.select_option("#memSM", "all"); await chef.wait_for_timeout(150)
        await chef.click("#memArchP summary"); await chef.wait_for_timeout(100)
        await chef.click("#memArchP .mrow:has-text('Notfallplan') >> text=Aus dem Archiv holen"); await chef.wait_for_timeout(500)
        check(await chef.locator("#memPerm .mcard:has-text('Notfallplan')").count() == 1, "Dauerhaftes Memo zurückgeholt")
        # Bearbeiten (Überschrift, dauerhaft)
        await chef.click("#memCur .mcard:has-text('Altes Format') button[title^='Überschrift']"); await chef.wait_for_timeout(200)
        await chef.fill("#memETitle", "Altes Format (Word 97)"); await chef.check("#memEPerm"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.locator("#memPerm .mcard:has-text('Altes Format (Word 97)')").count() == 1, "Bearbeiten: Überschrift geändert und dauerhaft")
        # Löschen (auch die Datei)
        f3 = await chef.evaluate("MM().items.find(x => x.title === 'Hinweis Inventur').file")
        await chef.click("#memCur .mcard:has-text('Hinweis Inventur') button[title='Löschen']"); await chef.wait_for_timeout(150)
        await chef.click("#dlgF >> text=Ja, löschen"); await chef.wait_for_timeout(700)
        check(await chef.evaluate("MM().items.some(x => x.title === 'Hinweis Inventur')") is False and f3 not in store_names('Memos__'), "Löschen: Memo und Word-Datei weg")

        # ================= 5. Alte Memos übernehmen (Einstellungen → 🗒️) =================
        await sync(wawi); await fresh(wawi)
        imp = {"type": "luisen-memos", "version": 1, "memos": [
            {"title": "Altes Memo 1", "date": "2025-03-04", "file": "memo1.docx", "data": base64.b64encode(docx('Inhalt alt 1')).decode()},
            {"title": "Dauer-Regel", "date": "04.05.2024", "file": "regel.docx", "perm": True, "data": base64.b64encode(docx('Regel')).decode()},
            {"title": "Hygieneplan <b>Test</b>", "date": T, "file": "dup.docx", "data": base64.b64encode(docx('Doppelt')).decode()},
            {"title": "Kaputt", "date": "2025-01-01", "file": "kaputt.docx", "data": base64.b64encode(b'nicht word').decode()}]}
        await chef.evaluate("openSettings('memo')"); await chef.wait_for_timeout(250)
        check('Alte Memos übernehmen' in await chef.inner_text("#setBody"), "Einstellungen → 🗒️ Memos: 'Alte Memos übernehmen'")
        await chef.set_input_files("#memImpFile", files=[{'name': 'Memos-Import.json', 'mimeType': 'application/json', 'buffer': json.dumps(imp).encode()},
                                                         {'name': 'Rundschreiben_Mai.docx', 'mimeType': DOCX_MIME, 'buffer': docx('Rundschreiben', created='2024-05-20T10:00:00Z')}])
        await chef.wait_for_timeout(900)
        rows = await chef.evaluate("memoImp.rows.map(r => [r.title, r.date, r.sel, !!r.dup, r.perm])")
        check(len(rows) == 4 and any(r[0] == 'Rundschreiben Mai' and r[1] == '2024-05-20' for r in rows), f"JSON + Word-Datei gelesen, Datum aus Word {rows}")
        check(any(r[0] == 'Dauer-Regel' and r[1] == '2024-05-04' and r[4] for r in rows), "Datum '04.05.2024' erkannt, dauerhaft übernommen")
        check(any(r[0].startswith('Hygieneplan') and r[3] and not r[2] for r in rows), "Schon vorhanden: nicht ausgewählt")
        check('Kaputt' in await chef.inner_text("#dlgB .warn"), "Kaputte Einträge werden genannt")
        check(await chef.evaluate("document.getElementById('memImpFile').value") == '', "Dateiauswahl wird gleich geleert (kein Fehler beim Neuzeichnen)")
        await chef.evaluate("render()")
        await chef.click("#dlgF >> text=Als archivierte Memos übernehmen"); await chef.wait_for_timeout(1200)
        check('3 Memos übernommen' in await chef.evaluate("document.getElementById('dlgH').textContent"), "3 Memos übernommen")
        await chef.click("#dlgF >> text=OK")
        st = await chef.evaluate("MM().items.filter(m => m.arch && m.arch.imp).map(m => [m.title, memoArchived(m), m.perm])")
        check(len(st) == 3 and all(x[1] for x in st), f"Alle als archiviert hinterlegt {st}")
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#memArchP .mrow:has-text('Dauer-Regel')").count() == 1 and await chef.locator("#memArch .mrow:has-text('Dauer-Regel')").count() == 1, "Dauerhaftes altes Memo in beiden Archiv-Listen")
        await chef.click("#memArch summary"); await chef.click("#memArch .mrow:has-text('Altes Memo 1')"); await chef.wait_for_timeout(700)
        check('Inhalt alt 1' in await chef.inner_text("#memDoc"), "Übernommenes altes Memo öffnet mit einem Klick")
        await chef.click("#dlgF >> text=Schließen")
        await chef.screenshot(path='screenshot_v79_3_memos.png', full_page=True)
        await sync(wawi)
        check(await wawi.evaluate("notes.filter(n => n.cat === 'memo').length") == 0, "Als archiviert übernommene Memos melden sich nicht")

        # ================= 6. Rechte, Einstellungen, Datei =================
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator(".mact").count() == 0, "WaWi: keine Archivieren/Löschen-Knöpfe")
        await wawi.evaluate("memoNew()"); await wawi.wait_for_timeout(150)
        check('Chef-Büro' in await wawi.inner_text("#dlgB"), "WaWi: Hochladen nur im Chef-Büro")
        await wawi.click("#dlgF >> text=OK")
        await chef.evaluate("openSettings('rights')"); await chef.wait_for_timeout(200)
        await chef.select_option("#memEditAll", "1"); await chef.wait_for_timeout(500)
        await sync(wawi); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#memUpBtn").count() == 1, "'Alle Arbeitsplätze' → WaWi darf hochladen")
        await chef.select_option("#memEditAll", "0"); await chef.wait_for_timeout(400)
        # Meldungen abschaltbar
        await wawi.evaluate("openSettings('nc_memo')"); await wawi.wait_for_timeout(150)
        await wawi.select_option("#p_memoLevel", "aus"); await wawi.wait_for_timeout(300)
        await fresh(wawi)
        await upload(chef, 'Ohne.docx', docx('Ohne Meldung'), title='Leise')
        await chef.click("#dlgF >> text=Memo speichern"); await chef.wait_for_timeout(600)
        await sync(wawi)
        check(await wawi.evaluate("notes.filter(n => n.cat === 'memo').length") == 0, "Memos: 'Gar keine' Meldungen → keine Meldung")
        await wawi.select_option("#p_memoLevel", "alle"); await wawi.wait_for_timeout(300)
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(isinstance(raw.get('memos', {}).get('items'), list) and all('tasks' in raw and 'events' in raw for _ in [0]) and not any('data' in m for m in raw['memos']['items']), "Datendatei: nur Angaben, Word-Dateien liegen getrennt im Ordner")
        check(any(t.get('title') == 'Kasse zählen' for t in raw['tasks']), "Alles andere bleibt unverändert")

        # ================= 7. Begrüßung, Bild =================
        await wawi.evaluate("lsSet('welcome79', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!document.getElementById('dlg').open"), "Ab 7.21: bestehende PCs bekommen kein Fenster 'Neu in Version …' mehr")
        await chef.evaluate("setView('cal')"); await chef.set_viewport_size({'width': 1900, 'height': 1000}); await chef.wait_for_timeout(300)
        await chef.screenshot(path='screenshot_v79_1_kalender.png')

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
