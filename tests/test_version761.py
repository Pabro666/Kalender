"""Version 7.61 – 🧭 Zuständigkeiten als eigenes System nach Wochentagen (vormittags/nachmittags, Vertretung, Rhythmus
jeden Monat / gerade-ungerade / 3 / 4 Monate, Excel einlesen mit Zuordnung der Buchstaben), getrennt von den Arbeitsbereichen;
alte „Nur Zuständigkeit“-Bereiche ziehen um. Zwei PCs: Chef-Büro, HV. Nur erfundene Namen."""
import asyncio, json, os, sys, tempfile
from playwright.async_api import async_playwright
import openpyxl
from openpyxl.styles import PatternFill
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v761_{}.png')
PPL = [('Mona Muster', 'MM'), ('Berta Beispiel', 'BB'), ('Rosa Rot', 'RR'), ('Sina Sommer', 'SS')]

def make_xlsx(path):
    """Aufbau wie die Excel des Nutzers (zwei Blöcke „Gerader/Ungerader Monat“, verbundene Zellen, Buchstaben ≠ Anfangsbuchstabe, Legende über Farben)."""
    wb = openpyxl.Workbook(); ws = wb.active
    F = {k: PatternFill('solid', fgColor=c) for k, c in {'K': 'FFFF99CC', 'B': 'FFFFFF66', 'R': 'FF99FF99', 'S': 'FF99CCFF', 'Y': 'FFFFFF00'}.items()}
    ws['E2'] = 'Berta'; ws['E2'].fill = F['B']; ws['G2'] = 'Mona'; ws['G2'].fill = F['K']
    ws['E3'] = 'Sina'; ws['E3'].fill = F['S']; ws['G3'] = 'Rosa'; ws['G3'].fill = F['R']
    ws['B3'] = 'Arbeitsbereiche Täglich:'
    def block(r0, label, rows):
        ws.cell(r0, 2, label).fill = F['Y']
        for c, t in zip('CDEFGHIJK', ['8:30-13', '13-18:30', '8:30-13', '13-18:30', '8:30-13', '8:30-13', '13-18:30', '8:30-13', '13-18:30']): ws[f'{c}{r0}'] = t
        ws.cell(r0 + 1, 2, 'Tägliche Aufgaben')
        for c, d in [('C', 'Mo'), ('E', 'Di'), ('G', 'Mi'), ('H', 'Do'), ('J', 'Fr')]: ws[f'{c}{r0 + 1}'] = d
        for a, b in [('C', 'D'), ('E', 'F'), ('H', 'I'), ('J', 'K')]: ws.merge_cells(f'{a}{r0 + 1}:{b}{r0 + 1}')
        for i, (title, vals, merges) in enumerate(rows):
            r = r0 + 2 + i; ws.cell(r, 2, title)
            for c, v in vals.items():
                ws[f'{c}{r}'] = v
                if v in F: ws[f'{c}{r}'].fill = F[v]
            for m in merges: ws.merge_cells(m.format(r=r, r1=r + 1))
    block(5, 'Gerader Monat', [
        ('Schicker', {'C': 'K', 'E': 'K', 'G': 'S', 'H': 'K', 'J': 'S'}, ['C{r}:D{r}', 'E{r}:F{r}', 'H{r}:I{r}', 'J{r}:K{r}']),
        ('Rezeptur', {'C': 'R', 'D': 'B', 'E': 'B', 'G': 'R', 'H': 'B', 'J': 'R', 'K': 'R/B'}, ['E{r}:F{r}']),
        ('Kühlschrankdoku', {'C': 'R', 'D': '-', 'E': 'B', 'F': '-', 'G': 'R', 'H': 'B', 'I': '-', 'J': 'R', 'K': '-'}, ['C{r}:C{r1}', 'E{r}:E{r1}', 'G{r}:G{r1}', 'H{r}:H{r1}', 'J{r}:J{r1}']),
        ('Rezepturdesinfektion', {'D': '-', 'F': '-', 'I': '-', 'K': '-'}, [])])
    block(14, 'Ungerader Monat', [
        ('Schicker', {'C': 'B', 'E': 'B', 'G': 'S', 'H': 'B', 'J': 'S'}, ['C{r}:D{r}', 'E{r}:F{r}', 'H{r}:I{r}', 'J{r}:K{r}']),
        ('Rezeptur', {'C': 'R', 'D': 'K', 'E': 'B', 'F': 'K', 'G': 'R', 'H': 'K', 'J': 'R', 'K': 'K'}, []),
        ('Kühlschrankdoku', {'C': 'R', 'E': 'B', 'G': 'R', 'H': 'K', 'J': 'R'}, ['C{r}:C{r1}', 'E{r}:E{r1}', 'G{r}:G{r1}', 'H{r}:H{r1}', 'J{r}:J{r1}']),
        ('Rezepturdesinfektion', {}, [])])
    wb.save(path)

async def main():
    tmp = tempfile.mkdtemp(); XLS = os.path.join(tmp, 'Zustaendigkeiten-Test.xlsx'); make_xlsx(XLS)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        await chef.set_viewport_size({'width': 1500, 'height': 1000})
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.61")

        # Montag einer Woche ohne Feiertag (Mo–Fr) in einem GERADEN Monat, mindestens 7 Tage voraus
        MON = await chef.evaluate("""(() => { for (let i = 7; i < 200; i++) { const d = isoFromDnum(dnum(today()) + i); if (wdIdx(d) !== 0 || +d.slice(5, 7) % 2) continue;
            let ok = true; for (let k = 0; k < 5; k++) { const x = isoFromDnum(dnum(d) + k); if (vacLegalHol(x) || x.slice(5, 7) !== d.slice(5, 7)) ok = false; } if (ok) return d; } })()""")
        TUE = await chef.evaluate(f"isoFromDnum(dnum('{MON}') + 1)")
        await chef.evaluate("""(async a => { const [ppl, TUE] = a; await mutate(x => {
          x.areas ||= {}; x.areas.people = ppl.map(([name, short], i) => ({ name, short, grp: i < 2 ? 'pta' : 'apo' }));
          x.vac ||= {}; const all = {}, vm = {}; for (let i = 0; i < 6; i++) { all[i] = i < 5 ? [1, 1] : [0, 0]; vm[i] = i < 5 ? [1, 0] : [0, 0]; }
          x.vac.people = { 'Mona Muster': { sched: all }, 'Berta Beispiel': { sched: all }, 'Rosa Rot': { sched: vm }, 'Sina Sommer': { sched: all } };
          const n = Date.now();
          x.vac.reqs = [{ id: 'k1', who: 'Mona Muster', short: 'MM', kind: 'krank', from: TUE, to: TUE, prio: 'normal', ok: [TUE], no: [], decidedAt: n, createdAt: n }];
          // alter Bereich „Nur Zuständigkeit“ (7.56) und eine normale Aufgabe
          x.areas.items = [{ id: 'old1', title: 'Wawi-Pflege', short: 'Bestellungen prüfen', freq: 'need', resp: true, assign: 'group', group: 'A', col: 'gruen', days: [] },
                           { id: 'n1', title: 'Kühlschrank putzen', freq: 'weekly', assign: 'person', person: 'Rosa Rot', days: [] }];
          x.areas.done = { 'old1|N': { by: 'MM', at: n } };
        }); })""", [PPL, TUE])

        # ============ 1. Umzug der alten Zuständigkeiten ============
        await chef.evaluate("zuMigrate()"); await chef.wait_for_timeout(600)
        r = await chef.evaluate("[ZU().items.map(x => [x.id, x.title, x.desc, x.col]), A().items.map(x => x.id), Object.keys(A().done)]")
        check(r[0] == [['zold1', 'Wawi-Pflege', 'Bestellungen prüfen', 'gruen']] and r[1] == ['n1'] and r[2] == [], f"Alter Bereich „Nur Zuständigkeit“ ist umgezogen (Name, Beschreibung, Farbe), aus den Arbeitsbereichen weg {r}")
        await chef.evaluate("zuMigrate()"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("ZU().items.length") == 1, "Umzug läuft nur einmal (nichts doppelt)")

        # ============ 2. Einrichten im Chef-Büro ============
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(500)
        check(await chef.locator('#zuCard').count() == 1 and await chef.locator('#arNewResp').count() == 0, "⚙️ → 🧹: eigene Karte „🧭 Zuständigkeiten“, alter Knopf „Neue Zuständigkeit“ (Arbeitsbereich) ist weg")
        await chef.click('#zuNew'); await chef.wait_for_timeout(250)
        await chef.fill('#zuT', 'Botendienst'); await chef.fill('#zuDesc', 'Touren planen'); await chef.click('#dlgF >> text=Speichern'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("ZU().items.map(x => x.title)") == ['Wawi-Pflege', 'Botendienst'], "＋ Neue Zuständigkeit angelegt")
        await chef.click('.zu-l[data-zl] >> nth=1 >> .zu-up'); await chef.wait_for_timeout(500)
        check(await chef.evaluate("ZU().items.map(x => x.title)") == ['Botendienst', 'Wawi-Pflege'], "▲ ändert die Reihenfolge")
        bid = await chef.evaluate("ZU().items[0].id")
        await chef.click(f'.zu-c[data-id="{bid}"][data-k="0|0|0"]'); await chef.wait_for_timeout(250)
        await chef.select_option('#zuW', 'Rosa Rot'); await chef.select_option('#zuD', 'Berta Beispiel'); await chef.check('#zuBoth')
        await chef.click('#dlgF >> text=Speichern'); await chef.wait_for_timeout(500)
        r = await chef.evaluate(f"ZU().items[0].a")
        check(r == {'0|0|0': {'w': 'Rosa Rot', 'd': 'Berta Beispiel'}, '0|0|1': {'w': 'Rosa Rot', 'd': 'Berta Beispiel'}}, f"Feld anklicken: Montag ganzer Tag Rosa, Vertretung Berta {r}")
        await chef.click(f'.zu-c[data-id="{bid}"][data-k="0|1|0"]'); await chef.wait_for_timeout(250)
        await chef.select_option('#zuW', 'Mona Muster'); await chef.click('#dlgF >> text=Speichern'); await chef.wait_for_timeout(500)

        # ============ 3. Ansicht: Woche auf einen Blick mit Vertretung ============
        await chef.evaluate(f"(() => {{ lsSet('arWho', null); setView('areas'); arMode = 'resp'; zuWeek = '{MON}'; render(); }})()"); await chef.wait_for_timeout(500)
        cell = lambda d, h: chef.evaluate(f"(() => {{ const td = document.querySelector('#zuTab tr[data-id=\"{bid}\"] td[data-d=\"{d}\"][data-h=\"{h}\"]'); return td ? td.innerText.replace(/\\s+/g, ' ').trim() : null; }})()")
        r = [await cell(MON, 0), await cell(MON, 1), await cell(TUE, 0)]
        check(r[0] == 'Rosa Rot', f"Mo vormittags: Rosa ({r[0]})")
        check(r[1] and '🔁 Berta Beispiel' in r[1] and 'für Rosa Rot' in r[1], f"Mo nachmittags hat Rosa frei (Wochenplan) → Vertretung Berta ({r[1]})")
        check(r[2] and '⚠️ offen' in r[2] and 'Mona' in r[2] and 'Krank' not in (await chef.inner_text('#zuWeek')), f"Di: Mona krank, keine Vertretung → „⚠️ offen“, ohne Grund ({r[2]})")
        check(await chef.locator('#zuOpen').count() == 1, "Hinweis „Halbtage ohne Zuständige(n)“")
        hd = await chef.evaluate("[...document.querySelectorAll('#zuTab thead tr:last-child th')].map(t => t.textContent)")
        check('vorm.' in hd and 'nachm.' in hd, f"Spalten vormittags / nachmittags {hd[:4]}")
        await chef.click(f'#zuTab th.zu-it >> text=Botendienst'); await chef.wait_for_timeout(250)
        t = await chef.inner_text('#dlg')
        check('Touren planen' in t and 'Rosa Rot' in t and 'Berta Beispiel' in t, "Zuständigkeit anklicken: was zu tun ist und wer eingeteilt ist")
        await chef.keyboard.press('Escape')
        # Arbeitsbereiche (Abhaken) zeigen keine Zuständigkeiten
        await chef.evaluate("arModeGo('')"); await chef.wait_for_timeout(300)
        page = await chef.inner_text('#app')
        check('Botendienst' not in page and 'Wawi-Pflege' not in page and 'Kühlschrank putzen' in page, "Abhak-Liste zeigt nur die normalen Arbeitsbereiche")
        await chef.evaluate("arModeGo('resp')"); await chef.wait_for_timeout(300)
        page = await chef.inner_text('#zuWeek')
        check('Kühlschrank putzen' not in page, "Zuständigkeiten zeigen keine normalen Arbeitsbereiche")

        # ============ 4. Rhythmus gerade/ungerade ============
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(400)
        await chef.select_option('#zuCyc', '2'); await chef.wait_for_timeout(600)
        r = await chef.evaluate(f"[ZU().cyc, ZU().items[0].a['1|0|0'], zuPlanName(0, 2), zuPlanName(1, 2)]")
        check(r[0] == 2 and r[1] == {'w': 'Rosa Rot', 'd': 'Berta Beispiel'}, f"Gerade/ungerade: neuer Plan mit dem ersten vorbelegt {r[:2]}")
        check(r[2].startswith('Ungerade Monate (Jan, Mär') and r[3].startswith('Gerade Monate (Feb, Apr'), f"Pläne heißen nach den Monaten {r[2:]}")
        check(await chef.locator('#zuPt button').count() == 2, "Zwei Knöpfe zum Wechseln des Plans")
        await chef.click('#zuPt button[data-p="1"]'); await chef.wait_for_timeout(300)
        await chef.click(f'.zu-c[data-id="{bid}"][data-k="1|0|0"]'); await chef.wait_for_timeout(250)
        await chef.select_option('#zuW', 'Sina Sommer'); await chef.click('#dlgF >> text=Speichern'); await chef.wait_for_timeout(500)
        await chef.evaluate(f"(() => {{ setView('areas'); arMode = 'resp'; zuWeek = '{MON}'; render(); }})()"); await chef.wait_for_timeout(400)
        check(await cell(MON, 0) == 'Sina Sommer', "Gerader Monat → Plan „Gerade Monate“ gilt")
        for n, k in [(3, 'Plan 3 (Mär, Jun, Sep, Dez)'), (4, 'Plan 4 (Apr, Aug, Dez)')]:
            check(await chef.evaluate(f"zuPlanName({n - 1}, {n})") == k, f"Alle {n} Monate: {k}")
        check(await chef.evaluate(f"[zuPlanOf('2027-01-05', 4), zuPlanOf('2027-05-05', 4), zuPlanOf('2027-04-05', 3)]") == [0, 0, 0], "Plan je Monat richtig (Jan = Mai bei 4, Jan = Apr bei 3)")

        # ============ 5. Excel einlesen ============
        await chef.evaluate("openSettings('areas')"); await chef.wait_for_timeout(400)
        async with chef.expect_file_chooser() as fc: await chef.click('#zuXls')
        await (await fc.value).set_files(XLS); await chef.wait_for_timeout(800)
        check('Zuständigkeiten aus Excel' in await chef.inner_text('#dlgH'), "Fenster „Zuständigkeiten aus Excel übernehmen“")
        r = await chef.evaluate("[zx.cyc, zx.bp, zx.blocks.map(b => b.label), zx.titles, zx.map]")
        check(r[0] == 2 and r[1] == [1, 0] and r[2] == ['Gerader Monat', 'Ungerader Monat'], f"Zwei Tabellen erkannt: Gerader → gerade Monate, Ungerader → ungerade {r[:3]}")
        check(r[3] == ['Schicker', 'Rezeptur', 'Kühlschrankdoku', 'Rezepturdesinfektion'], f"Zuständigkeiten erkannt {r[3]}")
        check(r[4] == {'B': 'Berta Beispiel', 'K': 'Mona Muster', 'R': 'Rosa Rot', 'S': 'Sina Sommer'}, f"Buchstaben über die Farben der Legende zugeordnet (K = Mona) {r[4]}")
        await chef.screenshot(path=SHOT.format('excel'))
        await chef.click('#dlgF >> text=Übernehmen'); await chef.wait_for_timeout(900)
        A_ = await chef.evaluate("Object.fromEntries(ZU().items.map(x => [x.title, x.a]))")
        sch, rez, kue, des = A_['Schicker'], A_['Rezeptur'], A_['Kühlschrankdoku'], A_['Rezepturdesinfektion']
        check(sch['1|0|0'] == sch['1|0|1'] == {'w': 'Mona Muster'} and sch['1|2|0'] == {'w': 'Sina Sommer'} and '1|2|1' not in sch, f"Verbundene Zelle über V und N = ganzer Tag, Mittwoch nur vormittags {sch}")
        check(rez['1|0|0'] == {'w': 'Rosa Rot'} and rez['1|0|1'] == {'w': 'Berta Beispiel'} and rez['1|4|1'] == {'w': 'Rosa Rot', 'd': 'Berta Beispiel'}, "Rezeptur je Halbtag, „R/B“ = Rosa mit Vertretung Berta")
        check(kue['1|0|0'] == des['1|0|0'] == {'w': 'Rosa Rot'} and '1|0|1' not in kue and '1|0|1' not in des, "Verbundene Zelle über zwei Zeilen = beide Zuständigkeiten, „-“ = niemand")
        check(sch['0|0|0'] == {'w': 'Berta Beispiel'} and rez['0|3|0'] == {'w': 'Mona Muster'}, "Ungerader Monat → Plan „Ungerade Monate“")
        check(len(A_) == 6 and A_['Botendienst']['1|0|0'] == {'w': 'Sina Sommer', 'd': 'Berta Beispiel'}, f"Vorhandene, nicht in der Excel stehende Zuständigkeiten bleiben unverändert {list(A_)} {A_.get('Botendienst')}")
        bk = await chef.evaluate("(async () => { const l = []; for await (const [n] of (await dirHandle.getDirectoryHandle(BACKUP_DIR)).entries()) l.push(n); return l.filter(n => n.includes('vor-import')).length; })()")
        check(bk >= 1, "Vorher Sicherungskopie angelegt")
        # noch einmal einlesen → nichts doppelt
        async with chef.expect_file_chooser() as fc: await chef.click('#zuXls')
        await (await fc.value).set_files(XLS); await chef.wait_for_timeout(700)
        check('vorhanden' in await chef.inner_text('#dlgB'), "Beim zweiten Mal: „vorhanden – Einteilung wird ersetzt“")
        await chef.click('#dlgF >> text=Übernehmen'); await chef.wait_for_timeout(800)
        check(await chef.evaluate("ZU().items.length") == 6, "Nichts doppelt angelegt")

        # ============ 6. Mitarbeiter-PC sieht alles auf einen Blick ============
        await sync(hv)
        await hv.evaluate(f"(() => {{ lsSet('arWho', 'Rosa Rot'); setView('areas'); arMode = 'resp'; zuWeek = '{MON}'; render(); }})()"); await hv.wait_for_timeout(500)
        check(await hv.locator('#zuTab').count() == 1 and await hv.locator('#zuSetBtn').count() == 0, "HV sieht die Wochentabelle (ohne Einrichten-Knopf)")
        n_me = await hv.locator('#zuTab .zu-n.me').count()
        mine = await hv.inner_text('#zuMine')
        check(n_me >= 3 and 'Rezeptur' in mine and 'vormittags' in mine, f"Eigener Name gold umrandet ({n_me}) und „meine Zuständigkeiten diese Woche“")
        await hv.screenshot(path=SHOT.format('woche'), full_page=False)
        await hv.evaluate("zuCellDlg(ZU().items[0].id, 0, 0, 0)")
        check(not await hv.evaluate("dlgIsOpen()"), "HV kann nichts einrichten")
        await hv.evaluate("lsSet('arWho', null)")

        # ============ 7. Umbenennen, Säubern ============
        await chef.evaluate("arMut((a, d) => { const p = a.people.find(x => x.name === 'Rosa Rot'); p.name = 'Rosa Rose'; arRename(a, 'Rosa Rot', 'Rosa Rose', d); })"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("JSON.stringify(data.zust).includes('Rosa Rose') && !JSON.stringify(data.zust).includes('Rosa Rot')"), "Umbenennen unter 👥 ändert auch die Zuständigkeiten")
        r = await chef.evaluate("""(() => { const d = { zust: { cyc: 9, items: [{ id: 'a"<b', title: 'X', a: { '0|0|0': { w: 'A' }, '7|0|0': { w: 'B' }, '0|0|1': { w: '__proto__' } } }, null, { id: 'q' }] } }; zuClean(d); return d.zust; })()""")
        check(r['cyc'] == 1 and len(r['items']) == 1 and r['items'][0]['a'] == {'0|0|0': {'w': 'A'}} and '"' not in r['items'][0]['id'], f"Säubern: nur gültige Felder {r}")
        await chef.evaluate("(() => { setView('areas'); arMode = ''; render(); arEdit('n1'); })()"); await chef.wait_for_timeout(300)
        check(await chef.locator('#arF option[value="resp"]').count() == 0, "Arbeitsbereich bearbeiten: keine Auswahl „Nur Zuständigkeit“ mehr")
        await chef.keyboard.press('Escape')

        # ============ 8. Anleitung ============
        g = await chef.evaluate("GUIDE().find(t => t.k === 'areas').s.map(x => x[0])")
        for t in ['🧭 Zuständigkeiten – wer ist wann wofür verantwortlich?', '🧭 Zuständigkeiten einrichten ', '📥 Zuständigkeiten aus Excel übernehmen ']:
            check(any(x.startswith(t) for x in g), f"Anleitung: „{t.strip()}“")
        check(not any('Bereiche, die nicht abgehakt werden' in x or 'Einen Bereich genau ansehen' in x for x in g), "Alte Abschnitte entfernt")
        bad = [e for e in errs if 'favicon' not in e]
        check(not bad, f"Keine JS-Fehler {bad[:3]}")
        await b.close()
    print('ERGEBNIS: alles OK' if not check.failed else 'ERGEBNIS: FEHLER gefunden')

asyncio.run(main())
