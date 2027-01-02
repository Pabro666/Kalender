"""Test Version 7.73: neue Berufsgruppen (PhiP, PTA/PKA in Ausbildung, Praktikant*in), je Berufsgruppe einstellbar „📨 Memos & Infos“
und „📊 zählt zur Mindestbesetzung“ (⚙️ → 👥 → 🧩 Berufsgruppen), Memo-Auswahl ohne Fahrer/Sonstige/Praktikant*in,
Chefkalender-Rollen folgen der Einstellung, rote Zahlen je Mitarbeiter bei „Wer sind Sie?“ im Urlaubskalender, Geschwindigkeit.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json, datetime
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

W = {str(d): [1, 1] for d in range(6)}
PEOPLE = [('Anna Beispiel', 'AB', 'apo'), ('Pia Lernend', 'PL', 'phip'), ('Bert Muster', 'BM', 'pta'), ('Tom Azubi', 'TA', 'ptaa'),
          ('Cleo Probe', 'CP', 'pka'), ('Kai Lehrling', 'KL', 'pkaa'), ('Rita Schnupper', 'RS', 'prakt'), ('Fred Fahrer', 'FF', 'fahrer'), ('Sina Sonst', 'SS', None)]
PJS = json.dumps([dict(name=n, short=k, **({'grp': g} if g else {})) for n, k, g in PEOPLE])
T = datetime.date.today()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.73")
        mon = await chef.evaluate("(() => { let d = new Date(); d.setDate(d.getDate() + 7); for (;;) { const i = isoDate(d); if (wdIdx(i) === 1 && !vacLegalHol(i)) return i; d.setDate(d.getDate() + 1); } })()")
        sched = json.dumps({n: {'sched': W} for n, _, _ in PEOPLE})
        reqs = json.dumps([
            {'id': 'v1', 'who': 'Anna Beispiel', 'short': 'AB', 'kind': 'urlaub', 'from': mon, 'to': mon, 'prio': 'normal', 'ok': [mon], 'no': [], 'decidedAt': 1, 'createdAt': 1},
            {'id': 'v2', 'who': 'Anna Beispiel', 'short': 'AB', 'kind': 'fortb', 'from': mon, 'to': mon, 'prio': 'normal', 'ok': [], 'no': [mon], 'decidedAt': 2, 'createdAt': 2},
            {'id': 'v3', 'who': 'Bert Muster', 'short': 'BM', 'kind': 'urlaub', 'from': mon, 'to': mon, 'prio': 'normal', 'ok': [], 'no': [mon], 'decidedAt': 3, 'createdAt': 3, 'ackAt': 4},
            {'id': 'v4', 'who': 'Tom Azubi', 'short': 'TA', 'kind': 'urlaub', 'from': mon, 'to': mon, 'prio': 'normal', 'ok': [], 'no': [mon], 'decidedAt': 5, 'createdAt': 5}])
        memos = json.dumps([{'id': 'm1', 'file': 'a.docx', 'title': 'Kassenabschluss neu', 'date': T.isoformat()}])
        await chef.evaluate(f"mutate(d => {{ d.areas = d.areas || {{}}; d.areas.people = {PJS}; d.vac = {{ people: {sched}, reqs: {reqs} }}; d.memos = {{ items: {memos} }}; if (d.settings) delete d.settings.grpCfg; }})")
        await chef.wait_for_timeout(400); await sync(wawi)

        # ---------- Berufsgruppen ----------
        g = await chef.evaluate("AR_GRPS.map(x => x[0])")
        check(g == ['apo', 'phip', 'pta', 'ptaa', 'pka', 'pkaa', 'prakt', 'fahrer', 'sonst'], f"Neue Berufsgruppen in sinnvoller Reihenfolge {g}")
        check(await chef.evaluate("grpName('phip')") == 'PhiP (Pharmazeut/in im Praktikum)' and await chef.evaluate("grpName('prakt')") == 'Praktikant*in' and await chef.evaluate("grpName('xyz')") == 'Sonstige', "Namen: PhiP, Praktikant*in; Unbekanntes = Sonstige")
        d = await chef.evaluate("readDisk()")
        check([x.get('grp') for x in d['areas']['people']] == [x[2] for x in PEOPLE], "Neue Berufsgruppen bleiben in der Datei erhalten (nur Ergänzung)")
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(300)
        opts = await chef.locator("#arNewGrp option").all_inner_texts()
        check('PhiP (Pharmazeut/in im Praktikum)' in opts and 'PTA in Ausbildung' in opts and 'PKA in Ausbildung' in opts and 'Praktikant*in' in opts, f"⚙️ → 👥: neue Gruppen beim Hinzufügen wählbar {opts}")
        heads = await chef.locator("#setBody .tmh").all_inner_texts()
        check(any('PhiP' in h for h in heads) and any('Praktikant' in h for h in heads), f"Mitarbeiter-Liste nach Berufsgruppen {heads}")
        check(await chef.locator("#grpCard").count() == 1 and await chef.locator("#grpCard tr[data-g]").count() == 9, "Karte „🧩 Berufsgruppen: Memos & Besetzung“ mit allen 9 Gruppen")
        memo = {x: await chef.locator(f"#grpCard .grpmemo[data-g={x}]").is_checked() for x in g}
        check(memo == {'apo': True, 'phip': True, 'pta': True, 'ptaa': True, 'pka': True, 'pkaa': True, 'prakt': False, 'fahrer': False, 'sonst': False}, f"Ab Werk Memos & Infos: alle außer Praktikant*in, Fahrer, Sonstige {memo}")
        cnt = {x: await chef.locator(f"#grpCard .grpcnt[data-g={x}]").input_value() for x in g}
        check(cnt == {'apo': 'apo', 'phip': 'all', 'pta': 'pta', 'ptaa': 'all', 'pka': 'pta', 'pkaa': 'no', 'prakt': 'no', 'fahrer': 'no', 'sonst': 'no'}, f"Ab Werk Besetzung: PhiP und PTA i. A. zählen (Gesamtzahl), PKA i. A./Praktikant*in/Fahrer/Sonstige nicht {cnt}")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v773_gruppen.png'), full_page=False)
        await chef.locator("#grpCard").scroll_into_view_if_needed(); await chef.locator("#grpCard").screenshot(path=os.path.join(HERE, 'screenshot_v773_gruppen.png'))
        await wawi.evaluate("openSettings('team')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#grpCard").count() == 1 and await wawi.locator("#grpCard input, #grpCard select").count() == 0 and '🔒' in await wawi.inner_text("#grpCard"), "Mitarbeiter-PC: Karte nur zum Ansehen")
        check(await wawi.evaluate("grpSet('fahrer', 'memo', true)") is None, "Mitarbeiter-PC kann nichts umstellen")

        # ---------- Memos: Auswahl nur mit Memo-Gruppen ----------
        await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        names = sorted(await wawi.locator("#memPick .mlbtn b").all_inner_texts())
        check(names == sorted(['Anna Beispiel', 'Pia Lernend', 'Bert Muster', 'Tom Azubi', 'Cleo Probe', 'Kai Lehrling']), f"„Wer sind Sie?“ bei Memos ohne Fahrer, Sonstige, Praktikant*in {names}")
        hs = await wawi.locator("#memPick h3.vpg").all_inner_texts()
        check(hs == ['Apotheker', 'PhiP (Pharmazeut/in im Praktikum)', 'PTA', 'PTA in Ausbildung', 'PKA', 'PKA in Ausbildung'], f"Überschriften nach Berufsgruppe {hs}")
        await wawi.screenshot(path=os.path.join(HERE, 'screenshot_v773_memo_anmelden.png'))
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(300)
        await chef.evaluate("memoOpen('m1')"); await chef.wait_for_timeout(900)
        ri = await chef.evaluate("(() => { const r = memoReadInfo(memoGet('m1')); return [r.total, r.miss.map(p => p.name)]; })()")
        check(ri[0] == 6 and 'Fred Fahrer' not in ri[1] and 'Rita Schnupper' not in ri[1] and 'Sina Sonst' not in ri[1], f"„Gelesen“-Knöpfe und „noch nicht gelesen“ ohne Fahrer/Sonstige/Praktikant*in {ri}")
        kz = await chef.evaluate("[...document.querySelectorAll('#memTop .kzb')].map(b => b.textContent.trim())")
        check(not any(k in ('FF', 'RS', 'SS') for k in kz) and 'PL' in kz, f"Kürzel-Knöpfe im Memo {kz}")
        await chef.evaluate("closeDlg && closeDlg()")
        # umstellen: Fahrer bekommen Memos, PKA i. A. nicht
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(300)
        await chef.locator("#grpCard .grpmemo[data-g=fahrer]").check(); await chef.wait_for_timeout(500)
        await chef.locator("#grpCard .grpmemo[data-g=pkaa]").uncheck(); await chef.wait_for_timeout(500)
        cfg = (await chef.evaluate("readDisk()"))['settings'].get('grpCfg')
        check(cfg == {'fahrer': {'memo': 1}, 'pkaa': {'memo': 0}}, f"Gespeichert werden nur Abweichungen {cfg}")
        await sync(wawi); await wawi.evaluate("setView('cal')"); await wawi.evaluate("setView('memo')"); await wawi.wait_for_timeout(300)
        names = await wawi.locator("#memPick .mlbtn b").all_inner_texts()
        check('Fred Fahrer' in names and 'Kai Lehrling' not in names, f"Umstellung gilt sofort am anderen PC {sorted(names)}")
        await chef.locator("#grpCard .grpmemo[data-g=fahrer]").uncheck(); await chef.wait_for_timeout(400)
        await chef.locator("#grpCard .grpmemo[data-g=pkaa]").check(); await chef.wait_for_timeout(400)
        # niemand mit Berufsgruppe → alle
        await chef.evaluate("mutate(d => { d.areas.people.forEach(p => delete p.grp); })"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("memoReaders().length") == 9, "Ohne eingetragene Berufsgruppen bekommen alle Memos & Infos (sonst wäre die Liste leer)")
        await chef.evaluate(f"mutate(d => {{ d.areas.people = {PJS}; }})"); await chef.wait_for_timeout(400); await sync(wawi)

        # ---------- Mindestbesetzung ----------
        st = await chef.evaluate(f"(() => {{ const s = vacStaff('{mon}', ''); return {{ pres: s.pres, grp: s.grp, cnt: Object.fromEntries(s.who.map(w => [w.name, w.cnt])) }}; }})()")
        # Anna hat an dem Tag genehmigten Urlaub (v1) → nicht da
        check(st['cnt'] == {'Anna Beispiel': True, 'Pia Lernend': True, 'Bert Muster': True, 'Tom Azubi': True, 'Cleo Probe': True, 'Kai Lehrling': False, 'Rita Schnupper': False, 'Fred Fahrer': False, 'Sina Sonst': False}, f"Wer zählt (ab Werk) {st['cnt']}")
        check(st['pres'] == [4, 4] and st['grp'][0] == {'pta': 2, 'apo': 0}, f"Gesamt 4 (Pia, Bert, Tom, Cleo), PTA/PKA 2 (Bert, Cleo), Apotheker 0 (Anna im Urlaub, PhiP zählt nicht als Apotheker) {st['pres']} {st['grp']}")
        await chef.select_option("#grpCard .grpcnt[data-g=phip]", 'apo'); await chef.wait_for_timeout(400)
        await chef.select_option("#grpCard .grpcnt[data-g=prakt]", 'pta'); await chef.wait_for_timeout(400)
        await chef.select_option("#grpCard .grpcnt[data-g=ptaa]", 'no'); await chef.wait_for_timeout(400)
        st = await chef.evaluate(f"(() => {{ const s = vacStaff('{mon}', ''); return {{ pres: s.pres, grp: s.grp }}; }})()")
        check(st['pres'] == [4, 4] and st['grp'][0] == {'pta': 3, 'apo': 1}, f"Umgestellt: PhiP als Apotheker, Praktikant*in als PTA/PKA, PTA i. A. zählt nicht {st}")
        await chef.evaluate(f"vacWhoDlg('{mon}')"); await chef.wait_for_timeout(300)
        wt = await chef.inner_text("#dlg")
        check('Tom Azubi' in wt and 'PTA in Ausbildung' in wt and 'Ebenfalls da' in wt, "„Wer ist da?“ zeigt die neuen Gruppen (Tom unter „Ebenfalls da“)")
        await chef.evaluate("closeDlg()")
        await sync(wawi)
        check(await wawi.evaluate(f"vacStaff('{mon}', '').grp[0].apo") == 1, "Einstellung gilt auch am anderen PC")
        for x in ('phip', 'prakt', 'ptaa'):
            await chef.select_option(f"#grpCard .grpcnt[data-g={x}]", {'phip': 'all', 'prakt': 'no', 'ptaa': 'all'}[x]); await chef.wait_for_timeout(350)

        # ---------- Chefkalender: Rollen folgen der Einstellung ----------
        r = await chef.evaluate("""(async () => {
          const SH = await import('/chef/js/core/shared.js'), M = await import('/chef/js/core/model.js');
          const roles = M.DEFAULT_ROLES.map(r => ({ ...r })), state = { roles };
          const snap = chefSharedSnap();
          SH.syncRoles(state, snap);
          const by = id => roles.find(r => r.id === id);
          const out = { ids: roles.map(r => r.id), phip: [by('phip').staffing, by('phip').inTotal], ptaa: [by('ptaa').staffing, by('ptaa').inTotal], pkaa: [by('pkaa').staffing, by('pkaa').inTotal], prakt: [by('prakt').staffing, by('prakt').inTotal],
            rf: ['phip', 'ptaa', 'pkaa', 'prakt', 'pta', 'fahrer'].map(g => SH.roleFor(state, g, 'sonst', true)), grp: snap.people.map(p => p.grp) };
          by('pta').staffing = 'pta';
          const s2 = JSON.parse(JSON.stringify(snap)); s2.grpCnt.pta = 'no'; s2.grpSet = ['pta']; SH.syncRoles(state, s2); out.ptaOff = [by('pta').staffing, by('pta').inTotal];
          const s3 = JSON.parse(JSON.stringify(snap)); s3.grpCnt.pka = 'no'; s3.grpSet = []; by('pka').staffing = 'pta'; SH.syncRoles(state, s3); out.pkaKeep = by('pka').staffing;
          return out; })()""")
        check(all(x in r['ids'] for x in ('phip', 'ptaa', 'pkaa', 'prakt')), "Chefkalender kennt die neuen Rollen")
        check(r['phip'] == [None, True] and r['ptaa'] == [None, True] and r['pkaa'] == [None, False] and r['prakt'] == [None, False], f"Rollen zählen wie eingestellt (PhiP/PTA i. A. Gesamt, PKA i. A./Praktikant*in nicht) {r}")
        check(r['rf'] == ['phip', 'ptaa', 'pkaa', 'prakt', 'pta', 'fahrer'], f"Berufsgruppe → gleichnamige Rolle im Chefkalender {r['rf']}")
        check(r['grp'] == ['apo', 'phip', 'pta', 'ptaa', 'pka', 'pkaa', 'prakt', 'fahrer', ''], f"Gemeinsame Liste schickt alle Berufsgruppen {r['grp']}")
        check(r['ptaOff'] == [None, False] and r['pkaKeep'] == 'pta', "Bisherige Gruppen folgen nur, wenn unter 👥 umgestellt wurde (eigene Rollen-Einstellung im Chefkalender bleibt sonst)")
        rev1 = await chef.evaluate("chefSharedSnap().rev")
        await chef.select_option("#grpCard .grpcnt[data-g=pkaa]", 'all'); await chef.wait_for_timeout(1700)
        check(await chef.evaluate("chefSharedSnap().rev") != rev1, "Umstellen ändert den Stand für den Chefkalender (gleicht sofort ab)")
        await chef.select_option("#grpCard .grpcnt[data-g=pkaa]", 'no'); await chef.wait_for_timeout(400)

        # ---------- Urlaubskalender: rote Zahl je Person ----------
        await wawi.evaluate("setView('vac')"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#vPick").count() == 1, "Urlaubskalender: „Wer sind Sie?“")
        nums = {n: (await wawi.locator(f"#vPick .vlbtn[data-n='{n}'] .mlnew").all_inner_texts()) for n, _, _ in PEOPLE}
        check(nums['Anna Beispiel'] == ['2 neu'] and nums['Tom Azubi'] == ['1 neu'] and nums['Bert Muster'] == [] and nums['Cleo Probe'] == [], f"Rote Zahl je Person (Anna 2 Entscheidungen, Tom 1, Bert schon gelesen) {nums}")
        check(await wawi.locator("#vPick .vlbtn").count() == 9, "Im Urlaubskalender stehen weiter alle Mitarbeiter (auch Fahrer, Praktikant*in, Sonstige)")
        await wawi.screenshot(path=os.path.join(HERE, 'screenshot_v773_urlaub_anmelden.png'))
        await wawi.click("#vPick .vlbtn[data-n='Anna Beispiel']"); await wawi.wait_for_timeout(300)
        mine = await wawi.inner_text("#vsMine h2")
        check('(2)' in mine, f"Zahl stimmt mit „📬 Meine Meldungen“ überein ({mine})")
        await wawi.evaluate("vacAck('v1')"); await wawi.wait_for_timeout(500); await wawi.evaluate("vacLogout()"); await wawi.wait_for_timeout(300)
        check(await wawi.locator("#vPick .vlbtn[data-n='Anna Beispiel'] .mlnew").inner_text() == '1 neu', "Nach „✓ Gelesen“ wird die Zahl kleiner")

        # ---------- Geschwindigkeit ----------
        await chef.evaluate("""mutate(d => { const ppl = d.areas.people; for (let i = 0; i < 31; i++) ppl.push({ name: 'Person ' + i, short: 'P' + i, grp: ['apo','pta','pka','phip','ptaa'][i % 5] });
          const r = d.vac.reqs; const t = Date.now(); for (let i = 0; i < 800; i++) { const dd = new Date(t + (i % 200) * 864e5).toISOString().slice(0, 10); r.push({ id: 'vx' + i, who: 'Person ' + (i % 31), short: 'P', kind: 'urlaub', from: dd, to: dd, prio: 'normal', ok: [dd], no: [], decidedAt: 1, createdAt: 1, ackAt: i % 3 ? 2 : undefined }); }
          const m = d.memos.items; for (let i = 0; i < 150; i++) m.push({ id: 'mx' + i, file: 'x' + i + '.docx', title: 'Memo ' + i, date: new Date(t - i * 864e5).toISOString().slice(0, 10) }); })""")
        await chef.wait_for_timeout(800); await sync(wawi, chef)
        async def ms(pg, js, n=5):
            return await pg.evaluate(f"(() => {{ const t = performance.now(); for (let i = 0; i < {n}; i++) {{ {js} }} return (performance.now() - t) / {n}; }})()")
        res = {}
        await wawi.evaluate("vacLogout(); setView('vac')"); res['Urlaub: Wer sind Sie?'] = await ms(wawi, "render()")
        await wawi.evaluate("vacLogin('Person 1')"); res['Urlaub: Kalender'] = await ms(wawi, "render()")
        await wawi.evaluate("setView('memo')"); res['Memos: Wer sind Sie?'] = await ms(wawi, "render()")
        await wawi.evaluate("memoLogin('Person 1')"); res['Memos: Liste'] = await ms(wawi, "render()")
        await chef.evaluate("setView('vac')"); res['Urlaub Chef-Büro'] = await ms(chef, "render()")
        await chef.evaluate("setView('cal')"); res['Kalender'] = await ms(chef, "render()")
        await chef.evaluate("openSettings('team')"); res['⚙️ → 👥'] = await ms(chef, "render()")
        print('     Zeiten je Neuzeichnen (ms):', {k: round(v, 1) for k, v in res.items()})
        check(all(v < 150 for v in res.values()), f"Neuzeichnen schnell (alle unter 150 ms, mit 40 Mitarbeitern, 800 Anträgen, 150 Memos)")
        check(await chef.evaluate("(() => { const a = [], t = '2027-03-01'; for (let i = 0; i < 800; i++) { const d = isoFromDnum(dnum(t) + i); a.push(wdIdx(d) === (new Date(d + 'T12:00').getDay() + 6) % 7 && dnum(isoFromDnum(dnum(d))) === dnum(d)); } return a.every(Boolean); })()"), "Schnellere Datumsrechnung liefert dieselben Wochentage wie vorher (800 Tage geprüft)")
        check(await chef.evaluate("(() => { const t = performance.now(); for (let i = 0; i < 2000; i++) vacGrpOf('phip'); return performance.now() - t; })()") < 20, "Berufsgruppen-Einstellung wird zwischengespeichert (2000 Abfragen < 20 ms)")

        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
        print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
