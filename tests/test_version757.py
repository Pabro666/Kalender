"""Version 7.57 – Arbeitsbereiche: Reihenfolge innerhalb einer Gruppe (Ziehen, ▲▼, Anklicken), Bereich genauer ansehen,
Farbe je Bereich, Knopf „🧭 Neue Zuständigkeit“; Chefkalender: Excel zusammenführen mit Namens-Zuordnung.
Nur erfundene Namen, die Excel-Datei wird im Test selbst erzeugt."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v757_{}.png')

STORE = "(await import('./js/core/store.js'))"

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
    return fr[0] if fr else None

def eframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' in f.url]
    return fr[0] if fr else None

async def wait_fr(pg, getf, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = getf(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

async def until(pg, js, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await pg.wait_for_timeout(250)
    return False

def col(m, d):   # Spalte eines Tages im Monatsraster der Excel (Standardlage)
    return 21 + 65 * (m - 1) + 2 * (d - 1)

def make_xlsx(path):
    """Erfundene Excel im Aufbau des Chef-Kalenders: zwei Jahres-Blätter, Nachnamen, ein Name nur bei den Notdiensten."""
    import openpyxl, datetime
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    for year, ents in ((2030, True), (2031, False)):
        ws = wb.create_sheet(str(year))
        ws['C1'] = year; ws['B2'] = 'Wochenplan'
        for i, w in enumerate(['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']): ws.cell(3, 4 + i, w)
        for r, (g, n) in enumerate([('Apo', 'Kaiser'), ('PTA', 'Lindner'), ('PKA', 'Maus')], start=4):
            ws.cell(r, 2, g); ws.cell(r, 3, n)
            for i in range(6): ws.cell(r, 4 + i, 't')
        ws['B19'] = 'Soll-Besetzung'
        for k, n in enumerate(['Kaiser', 'Lindner', 'Maus']): ws.cell(28 + k, 20, n)
        if ents:
            ws.cell(28, col(3, 4), 'u'); ws.cell(28, col(3, 5), 'u'); ws.cell(28, col(3, 6), 'k')
            ws.cell(29, col(3, 4) + 1, 2)
            ws.cell(30, col(3, 4), 'u')
            ws['E40'] = 'Urlaubsanspruch'; ws['E42'] = 'Kaiser'; ws['F42'] = 28; ws['E43'] = 'Lindner'; ws['F43'] = 30
            ws['E60'] = 'Notdienste'; ws['E62'] = datetime.datetime(2030, 3, 9); ws['F62'] = 'Kaiser'; ws['G62'] = 'Petra'
        else:
            ws.cell(28, col(1, 2), 'u')
    wb.save(path)

ORDER = "[...document.querySelectorAll('#arDnd .dnd-col[data-g=\"A\"] .dnd-it')].map(x => x.dataset.id)"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1500, 'height': 1000})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.57', "Version 7.57")
        await chef.evaluate("""async () => { await mutate(x => {
          x.areas = { people: [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}],
            groups: ['A', 'B'], rotCycle: 12, rot: { A: Array(12).fill('Anna Apo'), B: Array(12).fill('Pia Pta') },
            items: [
              {id: 'g1', title: 'Erster Bereich', freq: 'weekly', assign: 'group', group: 'A', days: [], order: 1},
              {id: 'g2', title: 'Zweiter Bereich', freq: 'need', resp: true, assign: 'group', group: 'A', days: [], order: 2, desc: 'Schritt 1: Liste holen.\\nSchritt 2: <b>prüfen</b>', short: 'Kurz gesagt'},
              {id: 'g3', title: 'Dritter Bereich', freq: 'weekly', assign: 'group', group: 'A', days: [], order: 3},
              {id: 'g4', title: 'Vierter Bereich', freq: 'weekly', assign: 'group', group: 'B', days: [], order: 4},
              {id: 'g5', title: 'Ohne Gruppe', freq: 'monthly', assign: 'none', days: [], order: 5} ] };
        }); }""")
        await sync(chef)

        # ================= 1. Reihenfolge innerhalb einer Gruppe =================
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(700)
        check(await chef.evaluate(ORDER) == ['g1', 'g2', 'g3'], "Gruppe A zuerst in der alten Reihenfolge")
        nums0 = await chef.evaluate("JSON.stringify(arNums())")
        # Ziehen: „Dritter“ vor „Erster“
        box = await chef.locator('#arDnd .dnd-it[data-id="g1"]').bounding_box()
        await chef.locator('#arDnd .dnd-it[data-id="g3"]').drag_to(chef.locator('#arDnd .dnd-it[data-id="g1"]'), target_position={'x': 20, 'y': 3})
        await chef.wait_for_timeout(900)
        check(await chef.evaluate(ORDER) == ['g3', 'g1', 'g2'], f"Ziehen innerhalb der Gruppe: Dritter steht oben {await chef.evaluate(ORDER)}")
        check(await chef.evaluate("arItem('g3').group") == 'A', "Gruppe bleibt gleich")
        check(await chef.evaluate("JSON.stringify(arNums())") == nums0, "Nummern der Abhak-Liste bleiben unverändert")
        # Ziehen ans Ende der Spalte (untere Hälfte des letzten)
        await chef.locator('#arDnd .dnd-it[data-id="g3"]').drag_to(chef.locator('#arDnd .dnd-it[data-id="g2"]'), target_position={'x': 20, 'y': 30})
        await chef.wait_for_timeout(900)
        check(await chef.evaluate(ORDER) == ['g1', 'g2', 'g3'], f"Ziehen ans Ende {await chef.evaluate(ORDER)}")
        # ▲ ▼
        await chef.click('#arDnd .dnd-it[data-id="g3"] .dnd-up'); await chef.wait_for_timeout(900)
        check(await chef.evaluate(ORDER) == ['g1', 'g3', 'g2'], f"▲ eine Stelle nach oben {await chef.evaluate(ORDER)}")
        check(await chef.locator('#arDnd .dnd-it.picked').count() == 0, "▲ markiert den Bereich nicht")
        await chef.click('#arDnd .dnd-it[data-id="g1"] .dnd-dn'); await chef.wait_for_timeout(900)
        check(await chef.evaluate(ORDER) == ['g3', 'g1', 'g2'], f"▼ eine Stelle nach unten {await chef.evaluate(ORDER)}")
        await chef.click('#arDnd .dnd-it[data-id="g3"] .dnd-up'); await chef.wait_for_timeout(500)
        check(await chef.evaluate(ORDER) == ['g3', 'g1', 'g2'], "▲ ganz oben: bleibt")
        # Anklicken, dann anderen Bereich anklicken
        await chef.click('#arDnd .dnd-it[data-id="g2"]'); await chef.wait_for_timeout(300)
        await chef.click('#arDnd .dnd-it[data-id="g3"]'); await chef.wait_for_timeout(900)
        check(await chef.evaluate(ORDER) == ['g2', 'g3', 'g1'], f"Anklicken + Ziel anklicken setzt davor {await chef.evaluate(ORDER)}")
        # in andere Gruppe an bestimmte Stelle ziehen
        await chef.locator('#arDnd .dnd-it[data-id="g1"]').drag_to(chef.locator('#arDnd .dnd-it[data-id="g4"]'), target_position={'x': 20, 'y': 3})
        await chef.wait_for_timeout(900)
        r = await chef.evaluate("[arItem('g1').group, [...document.querySelectorAll('#arDnd .dnd-col[data-g=\"B\"] .dnd-it')].map(x => x.dataset.id)]")
        check(r == ['B', ['g1', 'g4']], f"In andere Gruppe an eine Stelle ziehen {r}")
        # Zuständigkeiten folgen der Reihenfolge
        await chef.evaluate("setView('areas'); arModeGo('resp')"); await chef.wait_for_timeout(600)
        t = await chef.inner_text('.rsp-p[data-n="Anna Apo"]')
        check(t.index('Zweiter') < t.index('Dritter'), "Zuständigkeiten zeigen die neue Reihenfolge")
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(600)
        await chef.locator('#arDnd').screenshot(path=SHOT.format('reihenfolge'))
        # Datei: gpos sauber
        g = await chef.evaluate("async () => { const d = await readDisk(); return d.areas.items.map(x => [x.id, x.gpos]); }")
        check(all(isinstance(x[1], int) for x in g if x[0] != 'g5'), f"gpos gespeichert {g}")

        # ================= 2. Farbe je Bereich =================
        await chef.click('#arDnd .dnd-it[data-id="g2"] .dnd-col-b'); await chef.wait_for_timeout(400)
        check(await chef.locator('#dlg .arsw').count() == 11, "🎨 Farbwahl: 10 Farben + keine")
        await chef.click('#dlg .arsw[title="Rot"]'); await chef.click('#dlg .btn:has-text("Übernehmen")'); await chef.wait_for_timeout(900)
        check(await chef.evaluate("arItem('g2').col") == 'rot', "Farbe gespeichert")
        bg = await chef.evaluate("getComputedStyle(document.querySelector('#arDnd .dnd-it[data-id=\"g2\"]')).backgroundColor")
        check(bg == 'rgb(198, 40, 40)', f"Karte unter 🧲 rot ausgefüllt {bg}")
        check(await chef.locator('#arDnd .dnd-it.picked').count() == 0, "🎨 markiert den Bereich nicht")
        await chef.evaluate("setView('areas'); arModeGo('resp')"); await chef.wait_for_timeout(600)
        bg = await chef.evaluate("getComputedStyle(document.querySelector('.rsp-p .rsp-it[data-id=\"g2\"]')).backgroundColor")
        check(bg == 'rgb(198, 40, 40)', f"Zuständigkeiten: Bereich rot ausgefüllt {bg}")
        check(await chef.evaluate("getComputedStyle(document.querySelector('.rsp-p .rsp-it[data-id=\"g2\"]')).color") == 'rgb(255, 255, 255)', "Schrift weiß, gut lesbar")
        check(await chef.locator('.rsp-tab .rsp-li.arcol[data-id="g2"]').count() == 1, "Monatstabelle: Bereich mit Farbe")
        await chef.evaluate("setView('areas'); arModeGo('')"); await chef.wait_for_timeout(500)
        check(await chef.locator('[data-id="g2"].arcol, .arcol').count() == 0, "Abhak-Liste bleibt ohne Farbe")
        # Bearbeiten-Fenster: Farbe ändern / entfernen
        await chef.evaluate("arEdit('g2')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.querySelector('input[name=arCol]:checked').value") == 'rot', "Bearbeiten zeigt die Farbe")
        await chef.click('#dlg .arsw[title="Blau"]'); await chef.click('#dlg .btn:has-text("Speichern")'); await chef.wait_for_timeout(900)
        check(await chef.evaluate("arItem('g2').col") == 'blau', "Farbe im Bearbeiten-Fenster geändert")
        h0 = await chef.evaluate("arItemHash(arItem('g1'))")
        check('col' not in h0, "Prüfsumme ohne Farbe unverändert")
        # ungültige Farbe wird entfernt
        await chef.evaluate("async () => { await mutate(d => { d.areas.items.find(x => x.id === 'g3').col = 'red;}<x>'; }); }"); await sync(chef)
        check(await chef.evaluate("arItem('g3').col") is None, "Ungültige Farbe fällt weg")

        # ================= 3. Bereich genau ansehen =================
        await chef.evaluate("setView('areas'); arModeGo('resp')"); await chef.wait_for_timeout(600)
        await chef.click('.rsp-p .rsp-it[data-id="g2"]'); await chef.wait_for_timeout(400)
        t = await chef.inner_text('#dlg')
        check('Zweiter Bereich' in t and 'Kurz gesagt' in t and 'Schritt 2' in t, "Fenster zeigt Titel, Kurztext, Anleitung")
        check(await chef.locator('#arShowD b').count() == 0 and '<b>prüfen</b>' in t, "Anleitung sicher als Text (kein HTML)")
        check(await chef.locator('#arShowD br').count() >= 1, "Zeilenumbrüche der Anleitung bleiben")
        check('Anna Apo' in t and 'Die nächsten Monate' in t, "Wer zuständig ist + nächste Monate")
        check(await chef.locator('#dlg .btn:has-text("Bearbeiten")').count() == 1, "Chef: Knopf Bearbeiten")
        await chef.screenshot(path=SHOT.format('ansehen'))
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)
        await chef.locator('.rsp-gl').first.locator('summary').click(); await chef.wait_for_timeout(200)
        await chef.locator('.rsp-gl .rsp-li[data-id="g3"]').click(); await chef.wait_for_timeout(400)
        check('Dritter Bereich' in await chef.inner_text('#dlg') and 'Noch keine genaue Anleitung' in await chef.inner_text('#dlg'), "Monatstabelle: Bereich anklicken öffnet ihn")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)
        await chef.screenshot(path=SHOT.format('farben'), full_page=False)

        # ================= 4. Knopf „🧭 Neue Zuständigkeit“ =================
        check(await chef.locator('#rspNewBtn').count() == 1, "Zuständigkeiten: Knopf „Neue Zuständigkeit“")
        await chef.click('#rspNewBtn'); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.getElementById('arF').value") == 'resp', "Neue Zuständigkeit: „Nur Zuständigkeit“ vorgewählt")
        check('Neue Zuständigkeit' in await chef.inner_text('#dlgH'), "Fenstertitel „Neue Zuständigkeit“")
        await chef.fill('#arT', 'Rezeptur Testbereich'); await chef.click('#dlg .arsw[title="Grün"]')
        await chef.click('#dlg .btn:has-text("Speichern")'); await chef.wait_for_timeout(900)
        r = await chef.evaluate("(() => { const x = A().items.find(i => i.title === 'Rezeptur Testbereich'); return x && [x.resp, x.freq, x.col]; })()")
        check(r == [True, 'need', 'gruen'], f"Neue Zuständigkeit gespeichert {r}")
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(600)
        check(await chef.locator('#arNewResp').count() == 1, "⚙️ → 🧹: Knopf „🧭 Neue Zuständigkeit“")
        await chef.click('#arNewResp'); await chef.wait_for_timeout(400)
        check(await chef.evaluate("document.getElementById('arF').value") == 'resp', "Auch dort vorgewählt")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)

        # ================= 4b. Rhythmus alle 4 Monate =================
        await chef.evaluate("async () => { await mutate(d => { d.areas.groups = ['A', 'B', 'C', 'D']; d.areas.rotCycle = 3; const P = ['Anna Apo', 'Pia Pta', 'Tim Test']; ['A', 'B', 'C', 'D'].forEach((g, k) => { d.areas.rot[g] = Array.from({length: 12}, (_, i) => P[(i + k) % 3]); }); }); }"); await sync(chef)
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(600)
        opts = await chef.evaluate("[...document.querySelectorAll('#arCycSel option')].map(o => o.value)")
        check(opts == ['3', '4', '12'], f"Rhythmus: 3, 4, 12 Monate {opts}")
        await chef.select_option('#arCycSel', '4'); await chef.wait_for_timeout(400)
        check('Rhythmus ändern' in await chef.inner_text('#dlgH'), "Wechsel fragt nach, wenn sich die Einteilung ändert")
        await chef.click('#dlg .btn:has-text("Rhythmus ändern")'); await chef.wait_for_timeout(900)
        check(await chef.evaluate("A().rotCycle") == 4, "Rhythmus 4 gespeichert")
        check(await chef.locator('#arRotCard .rot-dnd tr').count() == 5, "Tabelle mit 4 Zeilen (plus Kopf)")
        check('Jan / Mai / Sep' in await chef.inner_text('#arRotCard'), "Zeilen Jan / Mai / Sep …")
        rot = await chef.evaluate("A().rot.A")
        check(all(rot[i] == rot[i % 4] for i in range(12)), f"Jeder Monat hat den Namen seiner Zeile {rot}")
        await chef.select_option('#arRotCard td.dnd-cell[data-gi="3"][data-r="1"] select', 'Pia Pta'); await chef.wait_for_timeout(900)
        rot = await chef.evaluate("A().rot.D")
        check(rot[1] == rot[5] == rot[9] == 'Pia Pta', f"Zeile 2 setzt Feb, Jun, Okt {rot}")
        cm = await chef.evaluate("new Date().getMonth()")
        check(await chef.evaluate(f"document.querySelectorAll('#arRotCard .rot-dnd tr')[{cm % 4 + 1}].classList.contains('cur')"), "Aktuelle Zeile gelb")
        await chef.select_option('#arCycSel', '12'); await chef.wait_for_timeout(900)
        check(await chef.evaluate("A().rotCycle") == 12 and await chef.evaluate("A().rot.D[5]") == 'Pia Pta', "Auf „jeden Monat einzeln“: Einteilung bleibt")
        c = await chef.evaluate("arClean({rotCycle: 4, groups: ['A'], items: [], people: []}).rotCycle")
        check(c == 4, "Import kennt den Rhythmus 4")

        # ================= 5. Excel zusammenführen (Chefkalender) =================
        XL = os.path.join(HERE, '_tmp_v757.xlsx'); make_xlsx(XL)
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true;
          s.staff = [M.newStaff({ name: 'Anna Kaiser', short: 'AK', roleId: 'apo' }), M.newStaff({ name: 'Lena', short: 'LE', roleId: 'pta' }), M.newStaff({ name: 'Otto', short: 'OT', roleId: 'pka' })];
          s.staff[0].id = 'stA'; s.staff[1].id = 'stL'; s.staff[2].id = 'stO';
          s.entries = { stA: { '2030-03-04': { code: 'k' }, '2030-03-20': { code: 'u' } } };
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await chef.click('#tabChef')
        f = await wait_fr(chef, cframe, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(chef, cframe, '.topbar .back-personal')
        check(f is not None, "Chefkalender entsperrt")
        await f.click('.topbar .back-personal'); await chef.wait_for_timeout(500)
        await chef.evaluate("goSec('c_daten')"); await chef.wait_for_timeout(500)
        e = await wait_fr(chef, eframe, '.xm-start', 15000)
        check(e is not None, "⚙️ → Daten: Knopf „Excel-Datei auswählen“")
        check(await e.locator('details.xm-replace').count() == 1 and not await e.evaluate("document.querySelector('details.xm-replace').open"), "„Alles ersetzen“ nur zugeklappt darunter")
        async with chef.expect_file_chooser() as fc:
            await e.click('.xm-start')
        await (await fc.value).set_files(XL)
        e = await wait_fr(chef, eframe, '.xm-tab', 15000)
        check(e is not None, "Zuordnungs-Fenster erscheint")
        check(await e.locator('.xm-years input[type=checkbox]').count() == 2, "Beide Jahres-Blätter (2030, 2031) zur Auswahl")
        rows = await e.evaluate("[...document.querySelectorAll('.xm-tab select')].map(s => [s.dataset.xname, s.value])")
        rd = dict(rows)
        check(set(rd) == {'kaiser', 'lindner', 'maus', 'petra'}, f"Alle Namen der Excel, auch nur bei Notdiensten {sorted(rd)}")
        check(rd['kaiser'] == 'stA', "Vorschlag: „Kaiser“ → „Anna Kaiser“")
        check(rd['lindner'] == '' and rd['maus'] == '', "Unbekannte Nachnamen: erst „nicht übernehmen“")
        check('nur in Sondereintragungen' in await e.inner_text('.xm-tab'), "„Petra“ als Name nur bei den Notdiensten gekennzeichnet")
        await e.select_option('select[data-xname="lindner"]', 'stL'); await chef.wait_for_timeout(200)
        await e.select_option('select[data-xname="petra"]', 'stL'); await chef.wait_for_timeout(300)
        sm = await e.inner_text('.xm-sum')
        check('2 Mitarbeiter' in sm and 'ersetzen einen anderen Eintrag' in sm, f"Vorschau: 2 Personen, Hinweis auf ersetzte Tage ({sm[:160]})")
        check('Maus' in sm, "Vorschau: „Maus“ wird nicht übernommen")
        check('Lindner und Petra' in await e.inner_text('.xm-dup'), "Hinweis: zwei Excel-Namen bei derselben Person")
        await chef.screenshot(path=SHOT.format('excel'))
        await e.click('.modal-actions .btn-primary'); await chef.wait_for_timeout(1500)
        st = await f.evaluate(f"(async () => {{ const s = {STORE}; await s.flushPending(); const x = s.get(); return {{ e: x.entries, vac: x.staff.map(y => [y.id, y.vacation.override]), duty: x.duties.map(d => [d.date, d.apoId, d.ptaId]), map: x.settings.xlsMap, staff: x.staff.map(y => y.name) }}; }})()")
        check(st['e']['stA'].get('2030-03-04', {}).get('code') == 'u', "Excel gewinnt am selben Tag (k → u)")
        check(st['e']['stA'].get('2030-03-20', {}).get('code') == 'u', "Vorhandener Eintrag ohne Excel-Wert bleibt")
        check(st['e']['stA'].get('2030-03-06', {}).get('code') == 'k', "Krank übernommen")
        check(st['e']['stL'].get('2030-03-04', {}).get('hours') == 2, "Stunden übernommen")
        check(st['e']['stA'].get('2031-01-02', {}).get('code') == 'u', "Zweites Jahr (2031) übernommen")
        check('stO' not in st['e'], "Nicht zugeordnete Person bekommt nichts")
        check(st['staff'] == ['Anna Kaiser', 'Lena', 'Otto'], "Mitarbeiter unverändert (keine neuen, keine gelöschten)")
        vac = dict(st['vac'])
        check(vac['stA'].get('2030') == 28 and vac['stL'].get('2030') == 30, f"Urlaubsanspruch übernommen {vac}")
        check(['2030-03-09', 'stA', 'stL'] in st['duty'], f"Notdienst mit Apotheker und PTA („Petra“ → Lena) {st['duty']}")
        check(st['map'].get('lindner') == 'stL' and st['map'].get('maus') == '', "Zuordnung gemerkt")
        files = await chef.evaluate("async () => (await (await fetch('/fs/?list=Chef-Kalender__Sicherungen__')).text())")
        check('vor-excel' in files, "Vorher automatisch gesichert")
        # zweites Mal: Zuordnung vorgeschlagen, nichts doppelt
        async with chef.expect_file_chooser() as fc:
            await e.click('.xm-start')
        await (await fc.value).set_files(XL)
        e = await wait_fr(chef, eframe, '.xm-tab', 15000)
        rd = dict(await e.evaluate("[...document.querySelectorAll('.xm-tab select')].map(s => [s.dataset.xname, s.value])"))
        check(rd['lindner'] == 'stL' and rd['petra'] == 'stL', "Beim zweiten Mal: gemerkte Zuordnung vorgeschlagen")
        await e.click('.xm-years input[data-year="2031"]'); await chef.wait_for_timeout(200)
        await e.click('.modal-actions .btn-primary'); await chef.wait_for_timeout(1500)
        n2 = await f.evaluate(f"(async () => {{ const s = {STORE}; await s.flushPending(); const x = s.get(); return [x.duties.length, x.events.length, x.overtimeExtra.length]; }})()")
        check(n2[0] == 1, f"Zweites Einlesen: Notdienst nicht doppelt {n2}")
        os.remove(XL)

        check(not errs, f"Keine JS-Fehler {errs[:3]}")
        await b.close()

asyncio.run(main())
print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')
