"""Version 7.46 – Urlaub aus dem Urlaubskalender im Chefkalender (Krankmeldungen des Chefs bleiben privat), Notdienste gemeinsam
(Apothekenaufgaben ↔ Notdienste des Chefkalenders, in beide Richtungen), Termine zwischen den Kalendern kopieren/verschieben
(mit Verknüpfung und Rückfrage beim Ändern/Löschen). Zwei PCs: Chef-Büro (localhost) und HV (pc3.localhost). Nur erfundene Namen."""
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

async def until(pg, js, ms=10000, arg=None):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await (pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)): return True
        except Exception: pass
        await pg.wait_for_timeout(250)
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
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.69', "Version 7.46")

        # Arbeitstage ab morgen (Mo–Fr, kein Feiertag)
        W = await chef.evaluate("(() => { const o = []; for (let i = 1; o.length < 12 && i < 90; i++) { const d = isoFromDnum(dnum(today()) + i); if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); } return o; })()")
        D1, D2, N1, N2, N3 = W[0], W[1], W[5], W[6], W[7]
        # ab 7.68: D3/D4 immer NACH D2 (zum Jahreswechsel fiel D3 sonst auf denselben Tag wie D2 – Testfehler, nicht im Programm)
        D3, D4 = await chef.evaluate("(d2 => { for (let i = 3; i < 60; i++) { const a = isoFromDnum(dnum(today()) + i), b = isoFromDnum(dnum(today()) + i + 1); if (a > d2 && wdIdx(a) < 5 && wdIdx(b) < 5 && !vacLegalHol(a) && !vacLegalHol(b)) return [a, b]; } })", W[1])
        await chef.evaluate("""(async a => { const [D1, D2] = a; await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Bert Apo', short: 'BA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}, {name: 'Karl Pka', short: 'KP', grp: 'pka'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all}, 'Bert Apo': {sched: all}, 'Pia Pta': {sched: all}, 'Karl Pka': {sched: all}};
          const n = Date.now();
          x.vac.reqs = [{id: 'v1', who: 'Pia Pta', short: 'PP', kind: 'urlaub', from: D1, to: D2, prio: 'normal', decidedAt: n, ok: [D1, D2], no: [], createdAt: n},
                        {id: 'v2', who: 'Anna Apo', short: 'AA', kind: 'krank', from: D1, to: D1, prio: 'normal', decidedAt: n, seenAt: n, ok: [D1], no: [], createdAt: n},
                        {id: 'v3', who: 'Karl Pka', short: 'KP', kind: 'urlaub', from: D2, to: D2, prio: 'normal', createdAt: n},
                        {id: 'v4', who: 'Bert Apo', short: 'BA', kind: 'urlaub', from: D1, to: D1, half: 'v', prio: 'normal', decidedAt: n, ok: [D1], no: [], createdAt: n}];
        }); })""", [D1, D2])
        await sync(chef, hv)

        # ---------- Chefkalender anlegen (Passwort 4711) und mit den gemeinsamen Einstellungen verbinden ----------
        await chef.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), M = await import('/chef/js/core/model.js');
          const s = M.emptyState(); s.settings.onboarded = true; s.staff = [];
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await chef.click('#tabChef')
        f = await wait_frame(chef, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_frame(chef, '.topbar .back-personal')
        check(f is not None, "Chefkalender entsperrt")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.settings.sharedOn = true; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 4)()")
        check(ok, "Verbunden: die vier Mitarbeiter aus 👥 sind im Chefkalender")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")

        # ================= 1. Urlaub aus dem Urlaubskalender im Chefkalender =================
        q = f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; const c = (n, d) => {{ const e = E.entryFor(s, {json.dumps(ID)}[n], d); return e ? e.code + (e.shared ? '*' : '') : ''; }}; return [c('Pia Pta', '{D1}'), c('Pia Pta', '{D2}'), c('Anna Apo', '{D1}'), c('Karl Pka', '{D2}'), c('Bert Apo', '{D1}'), c('Pia Pta', '{D3}')]; }})()"
        r = await f.evaluate(q)
        check(r == ['u*', 'u*', 'k*', '?*', 'uv*', ''], f"Genehmigter Urlaub, Krank, offener Antrag (?) und halber Tag (uv) erscheinen im Chefkalender {r}")
        r = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; return [E.dayStatus(s, s.staff.find(x => x.shared === 'Pia Pta'), '{D1}').code, E.entriesOf(s, {json.dumps(ID['Pia Pta'])})['{D1}'].code]; }})()")
        check(r == ['u', 'u'], f"Zählt in Planer/Besetzung (dayStatus) und Urlaubskonto (entriesOf) mit {r}")
        raw = fs_get(DATA) or '{}'
        check('sharedVac' not in raw and not any(json.loads(raw).get('state', {}).get('entries', {}).values()), "Der übernommene Urlaub wird NICHT in die Chefkalender-Datei geschrieben")
        if D1[:4] == (await f.evaluate("(async () => (await import('./js/core/dates.js')).today().slice(0, 4))()")):
            await f.evaluate(f"location.hash = '#/planer?m={D1[:7]}'"); await chef.wait_for_timeout(700)
            n = await f.locator('td.shv').count()
            need = 4 if D2[:7] == D1[:7] else 3   # liegt D2 schon im nächsten Monat (Jahreswechsel), steht im Monat von D1 ein Feld weniger
            check(n >= need, f"Planer: Felder aus dem Urlaubskalender gold umrandet ({n})")
            tip = await f.evaluate("(document.querySelector('td.shv') || {}).title || ''")
            check('aus dem Urlaubskalender' in tip, f"Hinweistext „aus dem Urlaubskalender“ ({tip[:80]})")
        # eigenes Kürzel des Chefs geht vor
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.entries[{json.dumps(ID['Pia Pta'])}] = {{ '{D1}': {{ code: 't' }} }}; }}, 'T'); await s.flushPending(); }})()")
        r = await f.evaluate(q)
        check(r[0] == 't' and r[1] == 'u*', f"Eigenes Kürzel im Chefkalender geht vor {r[:2]}")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ delete x.entries[{json.dumps(ID['Pia Pta'])}]; }}, 'T'); await s.flushPending(); }})()")
        # Änderung im Urlaubskalender kommt an
        await chef.evaluate("mutate(x => { x.vac.reqs = x.vac.reqs.filter(r => r.id !== 'v1'); })")
        ok = await until(f, f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; return !E.entryFor(s, {json.dumps(ID['Pia Pta'])}, '{D1}'); }})()")
        check(ok, "Urlaub im Urlaubskalender gelöscht → verschwindet im Chefkalender")

        # ================= 2. Urlaub im Chefkalender → Urlaubskalender (Krank bleibt privat) =================
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{
          x.entries[{json.dumps(ID['Pia Pta'])}] = {{ '{D3}': {{ code: 'u' }}, '{D4}': {{ code: 'u' }} }};
          x.entries[{json.dumps(ID['Karl Pka'])}] = {{ '{D3}': {{ code: 'k', note: 'Grippe' }}, '{D4}': {{ code: 'un' }} }};
          x.entries[{json.dumps(ID['Anna Apo'])}] = {{ '{D3}': {{ code: 's' }} }};
        }}, 'T'); await s.flushPending(); }})()""")
        ok = await until(chef, "a => VC().reqs.some(r => r.fromChef && r.who === 'Pia Pta' && r.from === a[0] && r.to === a[1])", 10000, [D3, D4])
        check(ok, "Urlaub aus dem Chefkalender steht im Urlaubskalender (zusammenhängend)")
        r = await chef.evaluate("VC().reqs.filter(r => r.fromChef).map(r => [r.who, r.kind, r.half || '', vacStatus(r)]).sort()")
        check(r == [['Anna Apo', 'fortb', '', 'ok'], ['Karl Pka', 'urlaub', 'n', 'ok'], ['Pia Pta', 'urlaub', '', 'ok']], f"Genehmigt, Fortbildung, halber Tag – Krank fehlt (privat) {r}")
        check('Grippe' not in json.dumps(await chef.evaluate("data")), "Krankmeldung/Notiz aus dem Chefkalender steht nirgends im Personalkalender")
        await sync(hv); await hv.evaluate("setView('vac')"); await hv.wait_for_timeout(300)
        if await hv.locator("#vPick button:has-text('Pia Pta')").count(): await hv.click("#vPick button:has-text('Pia Pta')"); await hv.wait_for_timeout(200)
        check(await hv.evaluate("a => vacStaff(a).pres", D3) is not None, "HV sieht den Urlaub (Besetzung wird berechnet)")
        rid = await chef.evaluate("VC().reqs.find(r => r.fromChef && r.who === 'Pia Pta').id")
        await chef.evaluate("setView('vac')"); await chef.evaluate("id => vacOpen(id)", rid); await chef.wait_for_timeout(300)
        txt = await chef.inner_text('#dlg')
        check('Chefkalender' in txt, "Antragsfenster: Hinweis „aus dem Chefkalender“")
        check(await chef.locator('#dlg button:has-text("Genehmigen"), #dlg button:has-text("Ablehnen")').count() == 0, "Nicht im Urlaubskalender entscheidbar")
        await chef.evaluate("closeDlg()")
        await chef.evaluate("id => { try { vacDelete(id); } catch(e) {} }", rid); await chef.wait_for_timeout(300)
        await chef.evaluate("closeDlg()"); await sync(chef)
        check(await chef.evaluate("id => VC().reqs.some(r => r.id === id)", rid), "Löschen im Urlaubskalender geht nicht (nur im Chefkalender)")
        r = await f.evaluate(f"(async () => {{ const s = {STORE}.get(), E = {ENGINE}; const e = E.entryFor(s, {json.dumps(ID['Pia Pta'])}, '{D3}'); return [e.code, !!e.shared]; }})()")
        check(r == ['u', False], f"Kein Hin-und-Her: im Chefkalender bleibt es der eigene Eintrag {r}")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ delete x.entries[{json.dumps(ID['Pia Pta'])}]; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(chef, "!VC().reqs.some(r => r.fromChef && r.who === 'Pia Pta')")
        check(ok, "Im Chefkalender gelöscht → verschwindet im Urlaubskalender")

        # ================= 3. Notdienste gemeinsam =================
        await chef.evaluate("""a => apoMut(x => { const it = apoStored(x, 'notdienst'); it.dates = [a[0]]; it.ndPh = {[a[0]]: 'Anna Apo'}; })""", [N1])
        DUT = f"(async () => {STORE}.get().duties.map(d => [d.date, d.apoId]).sort())()"
        ok = await until(f, f"(async () => {STORE}.get().duties.some(d => d.date === '{N1}'))()", 12000)
        check(ok, "Notdienst in den Apothekenaufgaben → erscheint im Chefkalender")
        r = await f.evaluate(DUT)
        check(r == [[N1, ID['Anna Apo']]], f"… mit dem Apotheker im Notdienst {r}")
        tp = await f.evaluate(f"(async () => {STORE}.get().duties[0].typeId)()")
        check(bool(tp), "… mit vorgeschlagener Art des Dienstes")
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.duties.push({{ id: 'du_t2', date: '{N2}', pharmacyId: x.pharmacies[0].id, typeId: x.settings.dutyTypes[0].id, apoId: {json.dumps(ID['Bert Apo'])}, ptaId: {json.dumps(ID['Pia Pta'])}, driverId: '', note: '' }}); }}, 'T'); await s.flushPending(); }})()""")
        ok = await until(chef, "a => apoItem('notdienst').dates.includes(a[0]) && apoItem('notdienst').ndPh[a[0]] === 'Bert Apo'", 10000, [N2])
        check(ok, "Notdienst im Chefkalender → in den Apothekenaufgaben (mit Apotheker)")
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.duties.find(d => d.date === '{N1}').apoId = {json.dumps(ID['Bert Apo'])}; }}, 'T'); await s.flushPending(); }})()""")
        ok = await until(chef, "a => apoItem('notdienst').ndPh[a[0]] === 'Bert Apo'", 10000, [N1])
        check(ok, "Apotheker im Chefkalender geändert → auch in den Apothekenaufgaben")
        await chef.evaluate("a => apoMut(x => { const it = apoStored(x, 'notdienst'); it.ndPh[a[0]] = 'Anna Apo'; })", [N2])
        ok = await until(f, f"(async () => {STORE}.get().duties.find(d => d.date === '{N2}')?.apoId === {json.dumps(ID['Anna Apo'])})()", 12000)
        check(ok, "Apotheker in den Apothekenaufgaben geändert → auch im Chefkalender")
        r = await f.evaluate(f"(async () => {STORE}.get().duties.find(d => d.date === '{N2}').ptaId)()")
        check(r == ID['Pia Pta'], "PTA bleibt im Chefkalender erhalten")
        await chef.evaluate("a => apoMut(x => { const it = apoStored(x, 'notdienst'); it.dates = it.dates.filter(d => d !== a[0]); delete it.ndPh[a[0]]; })", [N2])
        ok = await until(f, f"(async () => !{STORE}.get().duties.some(d => d.date === '{N2}'))()", 12000)
        check(ok, "In den Apothekenaufgaben gelöscht → im Chefkalender gelöscht")
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.duties.find(d => d.date === '{N1}').date = '{N3}'; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(chef, "a => !apoItem('notdienst').dates.includes(a[0]) && apoItem('notdienst').dates.includes(a[1]) && apoItem('notdienst').ndPh[a[1]] === 'Bert Apo'", 10000, [N1, N3])
        check(ok, "Im Chefkalender verschoben → in den Apothekenaufgaben verschoben")
        await chef.wait_for_timeout(1500)
        r = [await chef.evaluate("apoItem('notdienst').dates"), await f.evaluate(DUT)]
        check(r[0] == [N3] and r[1] == [[N3, ID['Bert Apo']]], f"Beide Seiten gleich, nichts doppelt {r}")
        await f.evaluate("location.hash = '#/notdienste'"); await chef.wait_for_timeout(500)
        check(await f.locator('.dut-shared').count() == 1, "Hinweis „Gemeinsam mit den Apothekenaufgaben“ in den Notdiensten")
        await chef.evaluate("KCHEF.back()"); await chef.wait_for_timeout(300)
        await chef.evaluate("apoEdit('notdienst')"); await chef.wait_for_timeout(300)
        check(await chef.locator('#apoNdShared').count() == 1, "Hinweis im Notdienst-Fenster der Apothekenaufgaben")
        await chef.evaluate("closeDlg()")
        check(await hv.evaluate("chefDutySync([{date: '2099-01-01', apo: 'x'}])") is None, "HV-PC gleicht nichts ab (kein Chefkalender)")

        # ================= 4. Termine Chefkalender → Personalkalender kopieren =================
        await chef.click('#tabChef'); await chef.wait_for_timeout(300)
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.events.push({{ id: 'ev_c1', date: '{D1}', time: '09:30', endTime: '10:00', title: {json.dumps(EVIL)}, category: 'apotheke', repeat: 'weekly', repeatUntil: '{W[10]}', note: 'Raum 2' }},
          {{ id: 'ev_c2', date: '{D2}', title: 'Zum Verschieben', category: 'apotheke', repeat: 'none' }}, {{ id: 'ev_p', date: '{D2}', title: 'Privat', category: 'privat', private: true, repeat: 'none' }}); }}, 'T'); await s.flushPending(); }})()""")
        OPEN = "(async id => { const s = (await import('./js/core/store.js')); const C = await import('./js/views/calendar.js'); C.openEventDialog({ store: s, state: s.get(), pharmacyId: 'all' }, s.get().events.find(e => e.id === id)); })"
        await f.evaluate(OPEN, 'ev_p'); await chef.wait_for_timeout(300)
        check(await f.locator('.copy-main, .move-main').count() == 0, "Private Termine: keine Kopier-Knöpfe")
        await f.locator('.modal-head .icon-btn').last.click(); await chef.wait_for_timeout(300)
        await f.evaluate(OPEN, 'ev_c1'); await chef.wait_for_timeout(300)
        check(await f.locator('.copy-main').count() == 1 and await f.locator('.move-main').count() == 1, "Termin-Fenster: „📋 In den Personalkalender kopieren“ und „➡️ verschieben“")
        await f.click('.copy-main')
        ok = await until(chef, "data.events.some(e => e.chefCopy === 'ev_c1')")
        check(ok, "Kopie im Personalkalender angelegt")
        e = await chef.evaluate("(() => { const e = data.events.find(e => e.chefCopy === 'ev_c1'); return [e.title, e.date, e.start, e.end, e.note, e.rec && e.rec.freq, e.rec && e.rec.until, !!e.chefId, e.for]; })()")
        check(e[:7] == [EVIL, D1, '09:30', '10:00', 'Raum 2', 'week', W[10]] and not e[7], f"Titel, Zeit, Notiz, Wiederholung übernommen; normaler (bearbeitbarer) Termin {e}")
        fd = await chef.evaluate("forDefault()")
        check(e[8] == fd, f"Arbeitsplätze wie bei neuen Terminen vorgeschlagen (forDefault) {e[8]}")
        mid = await chef.evaluate("data.events.find(e => e.chefCopy === 'ev_c1').id")
        ok = await until(f, f"(async () => {STORE}.get().events.find(e => e.id === 'ev_c1').mainCopy === '{mid}')()")
        check(ok, "Chefkalender merkt sich die Verknüpfung")
        await chef.wait_for_timeout(300)
        check(await f.locator('.copy-linked').count() == 1 and await f.locator('.copy-main').count() == 0, "Fenster zeigt 🔗 „Es gibt eine Kopie“, kein zweites Kopieren")
        await f.locator('.modal-head .icon-btn').last.click(); await chef.wait_for_timeout(300)
        await sync(hv)
        check(await hv.evaluate("id => data.events.some(e => e.id === id)", mid), "HV sieht die Kopie")
        check(await hv.evaluate("window.__x") is None and await chef.evaluate("window.__x") is None, "HTML-Schutz (Titel mit <img onerror>)")
        # ändern im Chefkalender → Rückfrage
        await f.evaluate(OPEN, 'ev_c1'); await chef.wait_for_timeout(300)
        await f.fill('.cal-evform [name=title]', 'Teamsitzung neu')
        await f.click('.modal-actions button:has-text("Speichern")'); await chef.wait_for_timeout(700)
        check(await f.locator('.modal-head h2:has-text("Kopie im Personalkalender")').count() == 1, "Ändern im Chefkalender: Rückfrage „Dort auch ändern?“")
        await f.click('.modal-actions button:has-text("Auch dort ändern")')
        ok = await until(chef, "id => data.events.find(e => e.id === id)?.title === 'Teamsitzung neu'", 8000, mid)
        check(ok, "„Auch dort ändern“ → Kopie im Personalkalender geändert")
        # löschen im Chefkalender → Rückfrage, „Abbrechen“ lässt die Kopie stehen
        await f.evaluate(OPEN, 'ev_c1'); await chef.wait_for_timeout(300)
        await f.click('.modal-actions button:has-text("Löschen")'); await chef.wait_for_timeout(300)
        await f.locator('.modal-actions button:has-text("Löschen")').last.click(); await chef.wait_for_timeout(800)
        check(await f.locator('.modal-head h2:has-text("Kopie im Personalkalender")').count() == 1, "Löschen im Chefkalender: Rückfrage „Auch dort löschen?“")
        await f.locator('.modal-actions button:has-text("Abbrechen")').last.click(); await chef.wait_for_timeout(500)
        check(await chef.evaluate("id => data.events.some(e => e.id === id)", mid), "„Abbrechen“ → Kopie bleibt stehen")
        # verschieben
        await f.evaluate(OPEN, 'ev_c2'); await chef.wait_for_timeout(300)
        await f.click('.move-main'); await chef.wait_for_timeout(300)
        await f.click('.modal-actions button:has-text("Verschieben")')
        ok = await until(chef, "data.events.some(e => e.title === 'Zum Verschieben' && !e.chefCopy && !e.chefId)")
        check(ok, "„➡️ Verschieben“ → steht im Personalkalender (ohne Verknüpfung)")
        ok = await until(f, f"(async () => !{STORE}.get().events.some(e => e.id === 'ev_c2'))()")
        check(ok, "… und ist im Chefkalender gelöscht")
        await chef.wait_for_timeout(400)
        check(await f.locator('.modal-backdrop:not(.closing)').count() == 0, "Fenster danach geschlossen")

        # ================= 5. Termine Personalkalender → Chefkalender =================
        await chef.evaluate("KCHEF.back()"); await chef.wait_for_timeout(300)
        await chef.evaluate("""d => mutate(x => { x.events.push({ id: 'em1', title: 'Lieferant kommt', date: d, allDay: false, start: '14:00', end: '15:00', note: 'Tor 3', color: 'blau', remind: 15, for: [],
          rec: { freq: 'week', interval: 2, days: [wdIdx(d)], endType: 'never' } }); })""", D2)
        await sync(chef)
        await chef.evaluate("d => evShow('em1', d)", D2); await chef.wait_for_timeout(300)
        check(await chef.locator('#evCopyChef').count() == 1 and await chef.locator('#evMoveChef').count() == 1, "Termin-Fenster (Chef-Büro): „📋 In den Chefkalender kopieren“ / „➡️ verschieben“")
        await chef.click('#evCopyChef')
        ok = await until(f, f"(async () => {STORE}.get().events.some(e => e.mainCopy === 'em1'))()")
        check(ok, "Kopie im Chefkalender angelegt")
        r = await f.evaluate(f"(async () => {{ const e = {STORE}.get().events.find(e => e.mainCopy === 'em1'); return [e.title, e.date, e.time, e.endTime, e.repeat, e.note.includes('Tor 3'), e.note.includes('2. Woche') || e.note.includes('Wiederholung')]; }})()")
        check(r[:5] == ['Lieferant kommt', D2, '14:00', '15:00', 'none'] and r[5] and r[6], f"Felder übernommen; unbekannte Wiederholung nur als Hinweis in der Notiz {r}")
        ok = await until(chef, "!!data.events.find(e => e.id === 'em1').chefCopy")
        check(ok, "Personalkalender merkt sich die Verknüpfung")
        await chef.evaluate("d => evShow('em1', d)", D2); await chef.wait_for_timeout(300)
        check(await chef.locator('#evCopyChef').count() == 0 and 'Kopie im Chefkalender' in await chef.inner_text('#dlg'), "Danach: 🔗 Hinweis statt Kopieren")
        await chef.evaluate("closeDlg(); editEvent('em1')"); await chef.wait_for_timeout(300)
        await chef.fill('#evTitle', 'Lieferant kommt später')
        await chef.click('#dlg button:has-text("Speichern")'); await chef.wait_for_timeout(800)
        check('Dort auch ändern' in await chef.inner_text('#dlg'), "Ändern im Personalkalender: Rückfrage „Dort auch ändern?“")
        await chef.click('#dlg button:has-text("Auch im Chefkalender ändern")')
        ok = await until(f, f"(async () => {STORE}.get().events.find(e => e.mainCopy === 'em1')?.title === 'Lieferant kommt später')()")
        check(ok, "→ Kopie im Chefkalender geändert")
        await chef.evaluate("d => deleteEvent('em1', d)", D2); await chef.wait_for_timeout(300)
        await chef.click('#dlg button:has-text("Ganze Serie")'); await chef.wait_for_timeout(900)
        check('auch löschen' in await chef.inner_text('#dlg'), "Löschen im Personalkalender: Rückfrage „Auch löschen?“")
        await chef.click('#dlg button:has-text("Auch dort löschen")')
        ok = await until(f, f"(async () => !{STORE}.get().events.some(e => e.mainCopy === 'em1'))()")
        check(ok, "→ Kopie im Chefkalender gelöscht")
        # verschieben
        await chef.evaluate("d => mutate(x => { x.events.push({ id: 'em2', title: 'Nur für den Chef', date: d, allDay: true, start: '', end: '', color: 'blau', remind: -1, for: [] }); })", D3)
        await sync(chef)
        await chef.evaluate("d => evShow('em2', d)", D3); await chef.wait_for_timeout(300)
        await chef.click('#evMoveChef'); await chef.wait_for_timeout(300)
        await chef.click('#dlg button:has-text("Verschieben")')
        ok = await until(chef, "!data.events.some(e => e.id === 'em2')")
        check(ok, "„➡️ In den Chefkalender verschieben“ → im Personalkalender gelöscht")
        check(await f.evaluate(f"(async () => {STORE}.get().events.some(e => e.title === 'Nur für den Chef' && !e.mainCopy))()"), "… und im Chefkalender vorhanden (ohne Verknüpfung)")
        # HV hat keine Knöpfe; Chefkalender gesperrt → Hinweis
        await sync(hv)
        await hv.evaluate("d => evShow(data.events.find(e => e.title === 'Zum Verschieben').id, d)", D2); await hv.wait_for_timeout(300)
        check(await hv.locator('#evCopyChef, #evMoveChef').count() == 0, "HV: keine Knöpfe zum Chefkalender")
        await hv.evaluate("closeDlg()")
        await f.evaluate(f"(async () => {STORE}.security.lock())()"); await chef.wait_for_timeout(500)
        await chef.evaluate("d => evShow(data.events.find(e => e.title === 'Zum Verschieben').id, d)", D2); await chef.wait_for_timeout(300)
        await chef.click('#evCopyChef'); await chef.wait_for_timeout(300)
        check('Chefkalender nicht offen' in await chef.inner_text('#dlg'), "Chefkalender gesperrt → Hinweis „erst entsperren“")
        await chef.evaluate("closeDlg()")

        # ================= 6. Anleitung =================
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        for w in ['📋 Termine kopieren oder verschieben', '🏖️ Urlaub aus dem Urlaubskalender', '🚑 Notdienste gemeinsam', '🤝 Notdienste gemeinsam mit dem Chefkalender', '👔 Urlaub aus dem Chefkalender', '📋 Termin in den Chefkalender kopieren', 'bleiben privat']:
            check(w in g, f"Anleitung: {w}")
        res = await chef.evaluate("guideSearch('termin kopieren chefkalender').hits.length")
        check(res > 0, f"Anleitung-Suche findet „Termin kopieren“ ({res})")

        check(not [e for e in errs if 'favicon' not in e], f"Keine Fehler im Hauptprogramm {errs[:3]}")
        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
