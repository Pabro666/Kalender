"""Version 7.44 – Besetzung anklicken (V/N/T), Mindestbesetzung gesamt/PTA-PKA/Apotheker, Chefkalender-Datei unverschlüsselt
(alte verschlüsselte Datei wird umgewandelt), Termine aus dem Chefkalender im Personalkalender, EIN gemeinsames Einstellungsmenü
mit Liste zum Abhaken. Zwei PCs: Chef-Büro (localhost) und HV (pc3.localhost). Nur erfundene Namen."""
import asyncio, json, os, sys, time, urllib.request
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

FS = 'http://localhost:8765/fs/'
DATA = 'Chef-Kalender__chef-kalender-daten.json'

def fs_get(name):
    try:
        with urllib.request.urlopen(FS + urllib.request.quote(name)) as r: return r.read().decode('utf-8') or None
    except Exception: return None

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url]
    return fr[0] if fr else None

async def wait_frame(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = cframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

async def until(pg, js, ms=8000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await pg.evaluate(js): return True
        except Exception: pass
        await pg.wait_for_timeout(200)
    return False

STORE = "(await import('./js/core/store.js'))"
ENGINE = "(await import('./js/core/engine.js'))"
EVIL = 'Ida <img src=x onerror="window.__x=1">'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)

        # ---------- Testdaten im Personalkalender ----------
        D = await chef.evaluate("(() => { for (let i = 1; i < 60; i++) { const d = isoFromDnum(dnum(today()) + i); if (wdIdx(d) === 0 && !vacLegalHol(d)) return d; } })()")
        await chef.evaluate("""(async d => { await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Karl Pka', short: 'KP', grp: 'pka'},
            {name: 'Sonja Sonst', short: 'SS', grp: 'sonst'}, {name: %s, short: 'IX'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Karl Pka': {sched: {0: [1, 0], 1: [1, 1], 2: [1, 1], 3: [1, 1], 4: [1, 1], 5: [1, 1]}}, 'Sonja Sonst': {sched: all}, %s: {sched: all}};
          const m = {}, r = {}; for (let i = 0; i < 6; i++) { m[i] = [3, 2]; r[i] = {pta: [2, 1], apo: [1, 1]}; }
          x.vac.min = {winter: m, sommer: JSON.parse(JSON.stringify(m))}; x.vac.minR = {winter: r, sommer: JSON.parse(JSON.stringify(r))};
          x.vac.reqs = [{id: 'v1', who: 'Anna Apo', short: 'AA', kind: 'urlaub', from: d, to: d, prio: 'normal', decidedAt: Date.now(), ok: [d], no: [], createdAt: Date.now()}];
        }); })""" % (json.dumps(EVIL), json.dumps(EVIL)), D)
        await sync(chef, hv)

        # ================= 1. Besetzung: wer zählt, gesamt/PTA/Apotheker =================
        st = await chef.evaluate("d => { const s = vacStaff(d); return {pres: s.pres, st: s.st, lack: s.lack, grp: s.grp}; }", D)
        check(st['pres'] == [2, 1], f"Gezählt werden nur Apotheker, PTA, PKA (Sonstige und ohne Berufsgruppe nicht), Anna im Urlaub {st['pres']}")
        check(st['st'] == ['rot', 'rot'], f"Rot, weil kein Apotheker da ist (gesamt wäre vormittags noch knapp) {st['st']}")
        check('Apotheker' in ' '.join(st['lack'][0]) if isinstance(st['lack'][0], list) else 'Apotheker' in st['lack'][0], f"Fehlende Gruppe wird genannt {st['lack']}")
        await chef.evaluate("d => mutate(x => { x.vac.reqs = []; })", D); await sync(chef)
        st = await chef.evaluate("d => vacStaff(d).st", D)
        check(st[0] in ('gelb', 'gruen') and st[1] in ('gelb', 'gruen'), f"Ohne Urlaub: alle Vorgaben erfüllt {st}")
        await chef.evaluate("d => mutate(x => { x.vac.reqs = [{id: 'v1', who: 'Anna Apo', short: 'AA', kind: 'urlaub', from: d, to: d, prio: 'normal', decidedAt: Date.now(), ok: [d], no: [], createdAt: Date.now()}]; })", D)
        await sync(chef, hv)

        # ================= 2. Auf die Besetzung klicken → wer ist da (V/N/T) =================
        for pg, nm in ((chef, 'Chef-Büro'), (hv, 'HV')):
            await pg.evaluate("setView('vac')"); await pg.wait_for_timeout(300)
            if nm == 'HV' and await pg.locator("#vPick button:has-text('Pia Pta')").count(): await pg.click("#vPick button:has-text('Pia Pta')"); await pg.wait_for_timeout(200)
            await pg.evaluate(f"vacMonth = firstOfMonth(new Date('{D}T12:00')); render()")
            await pg.wait_for_timeout(300)
            badge = pg.locator(f'.vs[data-d="{D}"]').first
            check(await badge.count() == 1, f"{nm}: Besetzungs-Zahl am Tag sichtbar")
            await badge.click(); await pg.wait_for_timeout(300)
            ok = await pg.locator('#vWhoDlg').count() == 1
            check(ok, f"{nm}: Klick auf die Besetzung öffnet „Wer ist da?“")
            if not ok: continue
            txt = await pg.inner_text('#vWhoDlg')
            rows = await pg.evaluate("[...document.querySelectorAll('#vWhoDlg .vwrow')].map(r => r.querySelector('.vwtag').textContent + ' ' + r.querySelector('b').textContent)")
            check('T Pia Pta' in rows and 'V Karl Pka' in rows, f"{nm}: Anwesende mit V / N / T (Karl nur vormittags) {rows}")
            check('Eingeplant, aber nicht da' in txt and 'Anna Apo' in txt, f"{nm}: Anna steht unter „Eingeplant, aber nicht da“")
            check('zählen nicht zur Besetzung' in txt and 'Sonja Sonst' in txt, f"{nm}: Sonstige stehen getrennt („zählen nicht“)")
            check(EVIL in txt and not await pg.evaluate("window.__x === 1"), f"{nm}: Namen sicher angezeigt (kein eingeschleuster Code)")
            check(await pg.evaluate(f"vacSel === '{D}'"), f"{nm}: Der Tag ist danach auch ausgewählt")
            if nm == 'Chef-Büro': await pg.screenshot(path=os.path.join(HERE, 'screenshot_v744_werdaist.png'))
            await pg.evaluate("closeDlg()")
        await chef.wait_for_timeout(200)
        check(await chef.locator('#vpWho').count() == 1, "Tagesansicht: Knopf „👥 Wer ist da? (V / N / T)“")
        await chef.click('#vpWho'); await chef.wait_for_timeout(250)
        check(await chef.locator('#vWhoDlg').count() == 1, "Knopf in der Tagesansicht öffnet dasselbe Fenster"); await chef.evaluate("closeDlg()")

        # ================= 3. Einstellungen: Tabelle gesamt / davon PTA/PKA / davon Apotheker =================
        await chef.evaluate("openSettings('min')"); await chef.wait_for_timeout(400)
        check(await chef.locator('.vmintab[data-season=winter]').count() == 1 and await chef.locator('.vmintab[data-season=sommer]').count() == 1, "Winter- und Sommer-Tabelle")
        hd = await chef.inner_text('.vmintab[data-season=winter] thead')
        check('Gesamt' in hd and 'PTA/PKA' in hd and 'Apotheker' in hd, f"Spalten Gesamt / davon PTA/PKA / davon Apotheker")
        check(await chef.locator('.vmintab[data-season=winter] .vnum').count() == 36, "Je Tabelle 6 Tage × 6 Felder")

        # ================= 4. Alte verschlüsselte Chefkalender-Datei → unverschlüsselt =================
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(), ph = s.pharmacies[0].id, wk = M.emptyWeek(); for (let i = 0; i < 5; i++) wk[i] = {code: 't', every: 1, anchor: null};
          const wk2 = M.emptyWeek(); wk2[0] = {code: 'v', every: 1, anchor: null};
          s.staff = [M.newStaff({id: 'st_p', name: 'Pia Pta', short: 'PP', roleId: 'pta', birthday: '1990-04-04', schedules: [{id: 'sc1', validFrom: '', week: wk, note: ''}]}),
                     M.newStaff({id: 'st_b', name: 'Bodo Chefonly', short: 'BO', roleId: 'apo', schedules: [{id: 'sc2', validFrom: '', week: wk2, note: ''}]})];
          s.targets = {[ph]: {vm: [4, 4, 4, 4, 4, 2, null], nm: [2, 2, null, 2, 2, null, null], vPta: [2, 2, 2, 2, 2, 1, null], nPta: [1, 1, null, 1, 1, null, null], vApo: [1, 1, 1, 1, 1, 1, null], nApo: [1, 1, null, 1, 1, null, null]}};
          s.schoolHolidays = [{id: 'sf_x', name: 'Eigene Testferien', start: '2031-03-01', end: '2031-03-05'}];
          s.settings.onboarded = true;
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        raw = fs_get(DATA) or ''
        check('"vault"' in raw and 'Pia' not in raw, "Vorbereitung: alte Datei (7.42/7.43) ist verschlüsselt")
        await chef.evaluate("setView('cal')"); await chef.click('#tabChef')
        f = await wait_frame(chef, '#lock-secret')
        check(f is not None, "Alte verschlüsselte Datei: Passwort wird gefragt")
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal')
        check(f is not None, "Mit dem alten Passwort entsperrt")
        ok = False
        for _ in range(40):
            raw = fs_get(DATA) or ''
            if '"plain":1' in raw.replace(' ', ''): ok = True; break
            await chef.wait_for_timeout(250)
        check(ok and '"vault"' not in raw and 'Pia Pta' in raw and '"wraps"' in raw, "Datei danach unverschlüsselt (lesbar, nur das Programm hat ein Passwort)")
        check(await f.evaluate(f"(async () => {STORE}.get().staff.length)()") == 2, "Alle Daten erhalten")

        # ================= 5. 🤝 Gemeinsame Einstellungen: Liste zum Abhaken =================
        # ab 7.47: die Seite steht im EINEN Einstellungsmenü (👔 Chef → Chefkalender → 🤝 Verbindung)
        await f.evaluate("location.hash = '#/einstellungen?tab=gemeinsam'"); await chef.wait_for_timeout(2500)
        check(await chef.locator('#chefSubs button[data-sub="c:gemeinsam"].active').count() == 1, "⚙️ im Chefkalender: „🤝 Verbindung mit dem Personalkalender“ im gemeinsamen Menü")
        f5 = [x for x in chef.frames if 'embed=1' in x.url][0]
        await f5.click('#sharedSetupBtn'); await chef.wait_for_timeout(400)
        txt = await f5.inner_text('.shared-setup')
        check('Pia Pta' in txt and 'Bodo Chefonly' in txt and 'Anna Apo' in txt and 'Karl Pka' in txt, "Liste: beide, nur Chefkalender, nur Personalkalender")
        check(await f5.locator('.shared-row[data-name="Pia Pta"] input[type=radio]').count() == 2, "Pia: unterschiedliche Arbeitszeiten → Auswahl, welche gelten")
        check(await f5.locator('.shared-row[data-add=st_b] input.sh-add').is_checked(), "Bodo (nur Chefkalender) ist zum Übernehmen angehakt")
        check(await f5.locator('.shared-min td.diff').count() > 0, "Mindestbesetzung: Unterschiede rot markiert")
        check('Eigene Testferien' in txt, "Ferien, die nur im Chefkalender stehen, werden angeboten")
        await chef.screenshot(path=os.path.join(HERE, 'screenshot_v744_abgleich.png'))
        await f5.check('input[name=shmin][value=chef]')
        await f5.click('.modal-actions button:has-text("Übernehmen und verbinden")')
        ok = await until(chef, "A().people.some(p => p.name === 'Bodo Chefonly' && p.grp === 'apo')")
        check(ok, "Bodo ist jetzt in der gemeinsamen Mitarbeiter-Liste (👥) als Apotheker")
        await chef.wait_for_timeout(500)
        r = await chef.evaluate("[VC().min.winter[0], VC().minR.winter[0].pta, VC().minR.winter[0].apo, VC().min.sommer[5], vacSched('Bodo Chefonly')[0], vacSched('Pia Pta')[5], vacFerienAll().some(x => x.name === 'Eigene Testferien')]")
        check(r == [[4, 2], [2, 1], [1, 1], [2, 0], [1, 0], [1, 1], True], f"Übernommen: Mindestbesetzung aus dem Chefkalender, Bodos Arbeitszeit, Pia behält ihre, Ferien {r}")
        for _ in range(30):
            if await f.evaluate(f"(async () => !!{STORE}.get().settings.sharedOn)()"): break
            await chef.wait_for_timeout(300)
        r = await f.evaluate(f"(async () => {{ const s = {STORE}.get(); return [!!s.settings.sharedOn, s.staff.filter(x => x.active !== false).map(x => x.name).sort(), (s.staff.find(x => x.name === 'Pia Pta').schedules[0].week[5] || {{}}).code, s.staff.find(x => x.name === 'Pia Pta').birthday]; }})()")
        check(r[0] and 'Anna Apo' in r[1] and 'Karl Pka' in r[1] and 'Bodo Chefonly' in r[1], f"Chefkalender: verbunden, Mitarbeiter aus der gemeinsamen Liste {r[1]}")
        check(r[2] == 't' and r[3] == '1990-04-04', f"Pia: Arbeitszeit aus den gemeinsamen Einstellungen (Samstag), Geburtstag bleibt im Chefkalender {r[2:]}")
        soll = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; const d = E.staffingDay(s, '{D}', s.pharmacies[0].id); return [d.metrics.vm.soll, d.metrics.vApo.soll, d.metrics.vPta.soll]; }})()")
        check(soll == [4, 1, 2], f"Chefkalender-Besetzung rechnet mit der gemeinsamen Mindestbesetzung {soll}")

        # ================= 6. Dieselbe Seite: aus dem Chefkalender öffnen, ändern, zurück =================
        await f.evaluate("location.hash = '#/einstellungen?tab=gemeinsam'"); await chef.wait_for_timeout(2500)   # ab 7.47: im EINEN Einstellungsmenü
        ef = [x for x in chef.frames if 'embed=1' in x.url][0]
        await ef.click('.shared-open[data-sec=min]'); await chef.wait_for_timeout(500)
        r = await chef.evaluate("[view, setSec, !!document.getElementById('chefBackBar'), document.body.classList.contains('chefv')]")
        check(r == ['settings', 'min', True, False], f"„📊 Mindestbesetzung“ öffnet genau die Einstellungen des Personalkalenders {r}")
        check('Chefkalender' in await chef.inner_text('.sharednote'), "Hinweis: gilt für Personal- und Chefkalender")
        await chef.evaluate("vacSetMin('winter', 0, 0, '5', 'apo'); vacSetMin('sommer', 0, 0, '5', 'apo')"); await chef.wait_for_timeout(600)
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(300)
        check(await chef.evaluate("view") == 'chefcal', "„← Zurück zum Chefkalender“")
        soll = None
        for _ in range(30):
            soll = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; return E.staffingDay(s, '{D}', s.pharmacies[0].id).metrics.vApo.soll; }})()")
            if soll == 5: break
            await chef.wait_for_timeout(300)
        check(soll == 5, f"Änderung im gemeinsamen Menü gilt sofort auch im Chefkalender ({soll})")
        # ab 7.52: kein eigener Reiter „Soll-Besetzung“/„Schulferien“ mehr im Chefkalender – nur der Weg ins gemeinsame Menü
        await f.evaluate("location.hash = '#/besetzung?tab=soll'"); await chef.wait_for_timeout(400)
        check(await f.locator('.sf-target-card, .sf-target-table').count() == 0 and await f.locator('.sf-minbtn').count() == 1, "Chefkalender: keine eigene Soll-Tabelle, Knopf zur gemeinsamen Mindestbesetzung")
        await f.evaluate("location.hash = '#/termine?tab=ferien'"); await chef.wait_for_timeout(900)
        check(await chef.evaluate("view === 'settings' && setSec === 'ferien'"), "Chefkalender: alter Link Schulferien öffnet die gemeinsamen Ferien-Einstellungen")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800)
        f = cframe(chef)
        await f.evaluate("location.hash = '#/personal?id=st_p&tab=plan'"); await chef.wait_for_timeout(1800)
        # ab 7.54: die Mitarbeiter-Seite des Chefkalenders steht nur noch eingebettet unter ⚙️ → 👥
        ef = next((x for x in chef.frames if 'embed=1' in x.url and '#/personal' in x.url), None)
        n = 0
        if ef:
            try: n = await ef.locator('.shared-note').count()
            except Exception: n = 0
        check(n >= 1, "Chefkalender: Arbeitszeit eines verbundenen Mitarbeiters → Hinweis")
        await chef.click('#chefBackBtn'); await chef.wait_for_timeout(800); f = cframe(chef)

        # ================= 7. Termin „📅 Auch im Personalkalender anzeigen“ =================
        await f.evaluate("location.hash = '#/kalender?tab=termine'"); await chef.wait_for_timeout(400)
        await f.click('button:has-text("Neuer Termin")'); await chef.wait_for_timeout(300)
        check(await f.locator('.modal input.share-main').count() == 1, "Termin-Fenster: Kästchen „📅 Auch im Personalkalender anzeigen“")
        await f.check('.modal input.share-main'); await chef.wait_for_timeout(100)
        check(await f.locator('.modal input.share-role').count() == 4, "Arbeitsplätze auswählbar")
        await f.evaluate("document.querySelector('.modal-backdrop .icon-btn').click()"); await chef.wait_for_timeout(300)
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_s1', date: '{D}', time: '09:30', endTime: '10:00', title: 'Teamsitzung <b>wichtig</b>', category: 'apotheke', repeat: 'none', note: 'Raum 2', toMain: true, mainFor: ['hv'] }},
          {{ id: 'ev_s2', date: '{D}', title: 'Nur für den Chef', category: 'apotheke', repeat: 'none' }}, {{ id: 'ev_s3', date: '{D}', title: 'Privat geteilt', category: 'apotheke', repeat: 'none', toMain: true, private: true }},
          {{ id: 'ev_s4', date: '{D}', title: 'Jede Woche', category: 'apotheke', repeat: 'weekly', toMain: true }}); }}, 'Test'); await s.flushPending(); }})()""")
        ok = await until(chef, "data.events.filter(e => e.chefId).length === 2", 12000)
        check(ok, "Nur angehakte, nicht private Termine kommen in den Personalkalender")
        e = await chef.evaluate("data.events.find(e => e.chefId === 'ev_s1')")
        check(e and e['start'] == '09:30' and e['end'] == '10:00' and not e['allDay'] and e['for'] == ['hv'] and e['note'] == 'Raum 2' and e['remind'] == -1, f"Zeit, Notiz, Arbeitsplatz übernommen {e and [e['start'], e['for']]}")
        w = await chef.evaluate("(() => { const e = data.events.find(e => e.chefId === 'ev_s4'); return [e.rec && e.rec.freq, e.rec && e.rec.days]; })()")
        check(w[0] == 'week' and w[1] == [0], f"Wiederholung wird übernommen {w}")
        await sync(hv)
        check(await hv.evaluate(f"eventsOn('{D}').some(e => e.chefId === 'ev_s1')"), "HV sieht den Termin im normalen Kalender")
        await hv.evaluate(f"setView('cal'); calMode = 'month'; selDay = '{D}'; calMonth = firstOfMonth(new Date('{D}T12:00')); render()"); await hv.wait_for_timeout(300)
        ch = hv.locator('.chip', has_text='Teamsitzung').first
        check(await ch.count() == 1 and '👔' in await ch.inner_text(), "Kalender-Eintrag mit 👔")
        await hv.evaluate("evShow(data.events.find(e => e.chefId === 'ev_s1').id, %s)" % json.dumps(D)); await hv.wait_for_timeout(300)
        t = await hv.inner_text('#dlg')
        check('aus dem Chefkalender' in t and 'Teamsitzung <b>wichtig</b>' in t, "Fenster: „👔 aus dem Chefkalender“, Titel sicher angezeigt")
        btns = await hv.evaluate("[...document.querySelectorAll('#dlgF button')].map(b => b.textContent)")
        check(not any('Bearbeiten' in x or 'Löschen' in x for x in btns) and any('Abhaken' in x for x in btns), f"Nur abhaken, nicht bearbeiten/löschen {btns}")
        await hv.evaluate("closeDlg()")
        await hv.evaluate("editEvent(data.events.find(e => e.chefId === 'ev_s1').id)"); await hv.wait_for_timeout(200)
        check('Chefkalender' in await hv.inner_text('#dlg') and await hv.locator('#evTitle').count() == 0, "Bearbeiten wird abgelehnt (Hinweis)"); await hv.evaluate("closeDlg()")
        # ändern / ausschalten / löschen im Chefkalender
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ const e = x.events.find(e => e.id === 'ev_s1'); e.title = 'Teamsitzung verschoben'; e.time = '11:00'; e.endTime = ''; x.events = x.events.filter(e => e.id !== 'ev_s4'); }}, 'T'); await s.flushPending(); }})()")
        ok = await until(chef, "(() => { const e = data.events.find(e => e.chefId === 'ev_s1'); return e && e.title === 'Teamsitzung verschoben' && e.start === '11:00' && !data.events.some(e => e.chefId === 'ev_s4'); })()", 12000)
        check(ok, "Ändern und Löschen im Chefkalender ändert/löscht automatisch im Personalkalender")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.find(e => e.id === 'ev_s1').toMain = false; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(chef, "!data.events.some(e => e.chefId)", 12000)
        check(ok, "Häkchen weg → verschwindet aus dem Personalkalender")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.events.find(e => e.id === 'ev_s1').toMain = true; }}, 'T'); await s.flushPending(); }})()")
        await until(chef, "data.events.some(e => e.chefId === 'ev_s1')", 12000)
        await chef.evaluate("mutate(d => { d.settings.chefCal = {off: true, at: Date.now(), by: 'Test'}; })"); await sync(hv)
        check(not await hv.evaluate(f"eventsOn('{D}').some(e => e.chefId)"), "Chefkalender ausgeschaltet → solche Termine nicht mehr sichtbar")
        await chef.evaluate("mutate(d => { d.settings.chefCal = {off: false, at: Date.now(), by: 'Test'}; })"); await sync(hv)
        check(await hv.evaluate(f"eventsOn('{D}').some(e => e.chefId)"), "Wieder eingeschaltet → wieder sichtbar")
        raw = json.dumps(json.loads(fs_get('aufgaben-kalender-daten.json') or '{}'))
        check('Nur für den Chef' not in raw and 'Privat geteilt' not in raw, "Nicht angehakte und private Chef-Termine stehen nie in der gemeinsamen Datei")

        # ================= 8. Anleitung =================
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        for w in ('Wer ist da', 'davon PTA/PKA', 'Auch im Personalkalender anzeigen', 'Gemeinsame Einstellungen', 'nicht mehr verschlüsselt'):
            check(w in g, f"Anleitung erklärt „{w}“")

        check(not [x for x in errs if 'ResizeObserver' not in x], f"Keine Programmfehler {errs[:3]}")
        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        await b.close()
    print("ERGEBNIS:", "FEHLER gefunden" if check.failed else "alles OK")

asyncio.run(main())
