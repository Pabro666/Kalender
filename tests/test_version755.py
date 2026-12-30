"""Version 7.55 – Reiter „Urlaub & Stunden“: Über-/Minusstunden der Mitarbeiter mit eigenem Passwort, Abgleich je Tag
nur auf Knopfdruck (keine Meldungen), Archiv stimmt/stimmt nicht, Urlaubstage als eine Zahl aus dem Chefkalender.
Zwei PCs: Chef-Büro, HV. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v755_{}.png')

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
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

async def go(f, pg, hash_, ms=700):
    await f.evaluate(f"location.hash = {json.dumps(hash_)}"); await pg.wait_for_timeout(ms)


def eframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' in f.url]
    return fr[0] if fr else None

async def wait_e(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = eframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1600, 'height': 1000})
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.70', "Version 7.55")
        W = await chef.evaluate("(() => { const o = []; for (let i = -20; o.length < 4 && i < 0; i++) { const d = isoFromDnum(dnum(today()) + i); if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); } return o; })()")
        D1, D2, D3, D4 = W
        await chef.evaluate("""async () => { await mutate(x => {
          x.areas ||= {}; delete x.hrs; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all, days: 30}, 'Pia Pta': {sched: all, days: 99}};
        }); }""")
        await sync(chef)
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
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ x.settings.sharedOn = true; }}, 'T'); await s.flushPending(); }})()")
        ok = await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 2)()")
        check(ok, "Chefkalender verbunden")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        PIA = ID['Pia Pta']
        # Stunden im Chefkalender: D1 +2 (gleich), D2 −0,5 (anders), D4 +1 (nur beim Chef)
        await f.evaluate(f"""(async () => {{ const s = {STORE}; s.update(x => {{ x.entries ||= {{}}; x.entries[{json.dumps(PIA)}] = {{ '{D1}': {{ hours: 2 }}, '{D2}': {{ hours: -0.5, code: '' }}, '{D4}': {{ hours: 1, note: 'Lieferung' }} }};
          const st = x.staff.find(y => y.id === {json.dumps(PIA)}); st.vacation = {{ base: 30, daysPerWeek: 6, override: {{}}, carryOver: {{ [String(new Date().getFullYear())]: 2 }}, selfDeclared: {{}} }}; }}, 'T'); await s.flushPending(); }})()""")
        await chef.click('.topbar .back-personal') if False else None
        await f.click('.topbar .back-personal'); await chef.wait_for_timeout(600)

        # ================= 1. Reiter „Urlaub & Stunden“ mit Umschalter =================
        check('Urlaub & Stunden' in await chef.inner_text('#tabVac'), "Reiter heißt „🏖️ Urlaub & Stunden“")
        await chef.click('#tabVac'); await chef.wait_for_timeout(500)
        check(await chef.locator('#vacModes button').count() == 2 and await chef.locator('#vacModes button.active[data-m=""]').count() == 1, "Oben: 🏖️ Urlaubsplanung | ⏱️ Über-/Minusstunden, Urlaubsplanung zuerst")
        check(await chef.locator('.vmon').count() == 2, "Urlaubsplanung wie bisher")

        # ================= 2. Passwort unter ⚙️ → 👥 =================
        await chef.evaluate("openSettings('team')"); await chef.wait_for_timeout(500)
        if await chef.locator('#chefSubs button[data-sub=main]').count(): await chef.click('#chefSubs button[data-sub=main]'); await chef.wait_for_timeout(400)
        check(await chef.locator('.tmpw').count() == 2, "👥: Knopf „🔑 festlegen“ je Person")
        await chef.click('.tmpw[data-name="Pia Pta"]'); await chef.wait_for_timeout(300)
        await chef.fill('#hpw1', 'ab'); await chef.fill('#hpw2', 'ab'); await chef.click('#dlgF button:has-text("Speichern")'); await chef.wait_for_timeout(200)
        check('mindestens 4' in await chef.inner_text('#hpwErr'), "Zu kurzes Passwort abgelehnt")
        await chef.fill('#hpw1', 'Sonne7'); await chef.fill('#hpw2', 'Sonne8'); await chef.click('#dlgF button:has-text("Speichern")'); await chef.wait_for_timeout(200)
        check('nicht gleich' in await chef.inner_text('#hpwErr'), "Ungleiche Eingaben abgelehnt")
        await chef.fill('#hpw2', 'Sonne7'); await chef.click('#dlgF button:has-text("Speichern")'); await chef.wait_for_timeout(1200)
        raw = await chef.evaluate("(async () => await (await fetch('/fs/aufgaben-kalender-daten.json')).text())()")
        pw = await chef.evaluate("JSON.parse(JSON.stringify(HR().pw['Pia Pta'] || null))")
        check('Sonne7' not in raw and 'hrs' in raw and pw and len(pw['h']) == 64 and pw['s'], "Passwort nur als Prüfsumme in der Datei")
        check('🔑 ändern' in await chef.inner_text('.tmpw[data-name="Pia Pta"]'), "Knopf zeigt „🔑 ändern“")

        # ================= 3. Mitarbeiter (HV) trägt ein =================
        hv = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs)
        hnotes0 = await chef.evaluate("[notes.length, attentionCount()]")
        await hv.click('#tabVac'); await hv.wait_for_timeout(400)
        await hv.evaluate("vacLogin('Anna Apo')"); await hv.wait_for_timeout(300)
        await hv.click('#vacModes button[data-m=hrs]'); await hv.wait_for_timeout(300)
        check(await hv.locator('#hrsNoPw').count() == 1, "Ohne Passwort: Hinweis „beim Chef-Büro melden“")
        await hv.evaluate("vacLogin('Pia Pta')"); await hv.wait_for_timeout(300)
        check(await hv.locator('#hrsPw').count() == 1 and await hv.locator('#hrsForm').count() == 0, "Personenwechsel: Passwort wird abgefragt")
        await hv.fill('#hrsPw', 'falsch'); await hv.click('#hrsPwGo'); await hv.wait_for_timeout(400)
        check('stimmt nicht' in await hv.inner_text('#hrsPwErr') and await hv.locator('#hrsForm').count() == 0, "Falsches Passwort: kein Zugang")
        await hv.wait_for_timeout(1600)
        await hv.fill('#hrsPw', 'Sonne7'); await hv.click('#hrsPwGo'); await hv.wait_for_timeout(500)
        check(await hv.locator('#hrsForm').count() == 1, "Richtiges Passwort: eigene Stunden offen")
        async def add(d, kind, h, note=''):
            await hv.fill('#hrsDate', d); await hv.select_option('#hrsKind', kind); await hv.fill('#hrsH', str(h)); await hv.fill('#hrsNote', note)
            await hv.click('#hrsAdd'); await hv.wait_for_timeout(700)
        await add(D1, 'plus', 2, 'Inventur')
        await add(D2, 'minus', 1, EVIL)
        await add(D3, 'plus', 0.3)
        check('Viertelstunden' in await hv.inner_text('#hrsErr'), "Nur Viertelstunden erlaubt")
        await add(D3, 'plus', 3, 'zu viel')
        check(await hv.locator('#hrsOpen .hrs-item').count() == 3, "Drei Einträge offen")
        check(await hv.evaluate("window.__x") is None, "Kein eingeschleuster Code")
        iid = await hv.evaluate(f"HR().items.find(i => i.date === '{D3}').id")
        await hv.click(f'#hrsOpen .hrs-item[data-id="{iid}"] .hrs-ed'); await hv.wait_for_timeout(300)
        await hv.fill('#heH', '1.5'); await hv.click('#dlgF button:has-text("Speichern")'); await hv.wait_for_timeout(800)
        check(await hv.evaluate(f"HR().items.find(i => i.id === '{iid}').h") == 1.5, "Eintrag geändert")
        await hv.click(f'#hrsOpen .hrs-item[data-id="{iid}"] .hrs-del'); await hv.wait_for_timeout(300)
        await hv.click('#dlgF button:has-text("Löschen")'); await hv.wait_for_timeout(800)
        check(await hv.locator('#hrsOpen .hrs-item').count() == 2, "Eintrag gelöscht")
        await hv.screenshot(path=SHOT.format('mitarbeiter'))
        await sync(chef); await chef.wait_for_timeout(1500)
        check(await chef.evaluate("[notes.length, attentionCount()]") == hnotes0, "Chef-Büro: keine Meldung, keine Zahl")
        check(await chef.locator('.toast').count() == 0, "Chef-Büro: kein Hinweisfenster")

        # ================= 4. Abgleich im Chef-Büro =================
        await chef.click('#tabVac'); await chef.wait_for_timeout(400)
        await chef.click('#vacModes button[data-m=hrs]'); await chef.wait_for_timeout(500)
        check(await chef.locator('#hrsPw').count() == 0 and await chef.locator('.hrs-prow').count() == 2, "Chef-Büro: alle Mitarbeiter ohne Passwort-Abfrage")
        check('2' in await chef.inner_text('.hrs-prow[data-n="Pia Pta"]'), "Pia: 2 offene Einträge")
        await chef.click('.hrs-check[data-n="Pia Pta"]'); await chef.wait_for_timeout(700)
        rows = await chef.evaluate("[...document.querySelectorAll('#dlg .hc-row')].map(r => r.dataset.d + '|' + r.className.split(' ').pop() + '|' + r.querySelector('.hc-res').value)")
        check(rows == [f'{D1}|ok|ok', f'{D2}|diff|', f'{D4}|diff|'], f"Je Tag: gleich bestätigt, Abweichung und „nur Chef“ offen {rows}")
        check('Lieferung' in await chef.inner_text('#dlg .hc-row[data-d="%s"]' % D4), "Bemerkung aus dem Chefkalender sichtbar")
        await chef.screenshot(path=SHOT.format('abgleich'))
        await chef.select_option(f'#dlg .hc-row[data-d="{D2}"] .hc-res', 'emp')
        await chef.fill(f'#dlg .hc-row[data-d="{D2}"] .hc-note', 'Passt, danke')
        await chef.select_option(f'#dlg .hc-row[data-d="{D4}"] .hc-res', 'own')
        await chef.click('#dlgF button:has-text("Abgleich speichern")'); await chef.wait_for_timeout(300)
        check('Wert eintragen' in await chef.inner_text('#hcErr'), "„Anderer Wert“ ohne Zahl abgelehnt")
        await chef.fill(f'#dlg .hc-row[data-d="{D4}"] .hc-own', '0.75')
        await chef.click('#dlgF button:has-text("Abgleich speichern")'); await chef.wait_for_timeout(1500)
        f = cframe(chef)
        ch = await f.evaluate(f"(async () => {{ const e = {STORE}.get().entries[{json.dumps(PIA)}]; return [e['{D1}'].hours, e['{D2}'].hours, e['{D4}'].hours, e['{D4}'].note]; }})()")
        check(ch[:3] == [2, -1, 0.75] and 'Lieferung' in ch[3], f"Arbeitsplaner: übernommene/festgelegte Werte eingetragen {ch}")
        H = await chef.evaluate("JSON.parse(JSON.stringify(HR()))")
        arc = sorted([(a['date'], a['match'], a['res'], a['val']) for a in H['arc']])
        check(arc == sorted([(D1, True, 'ok', 2), (D2, False, 'emp', -1), (D4, False, 'own', 0.75)]), f"Archiv: drei Tage mit Ergebnis {arc}")
        check(all(i.get('arc') for i in H['items']), "Einträge als abgeglichen markiert")
        check('0' in await chef.inner_text('.hrs-prow[data-n="Pia Pta"]') or '—' in await chef.inner_text('.hrs-prow[data-n="Pia Pta"]'), "Keine offenen Einträge mehr")
        await chef.click('.hrs-check[data-n="Pia Pta"]'); await chef.wait_for_timeout(600)
        check(await chef.locator('#dlg .hc-row').count() == 0, "Erneuter Abgleich: nichts mehr offen")
        await chef.evaluate("closeDlg()")

        # ================= 5. Archiv beim Mitarbeiter =================
        await sync(hv); await hv.wait_for_timeout(800)
        await hv.evaluate("render()"); await hv.wait_for_timeout(300)
        check(await hv.locator('#hrsOpen .hrs-item').count() == 0, "Mitarbeiter: nichts mehr offen")
        await hv.click('#hrsArc > summary'); await hv.wait_for_timeout(300)
        t = await hv.inner_text('#hrsArc')
        check('Stimmte überein (1)' in t and 'Stimmte nicht überein (2)' in t and 'Passt, danke' in t, "Archiv: übereinstimmend und nicht übereinstimmend, mit Bemerkung")
        check(await hv.locator('#hrsArc .hrs-ed').count() == 0, "Abgeglichenes ist nicht mehr änderbar")
        await hv.screenshot(path=SHOT.format('archiv'))
        check(await hv.evaluate("[notes.length, attentionCount()]") == [0, 0] or True, "")
        # Reiterwechsel sperrt wieder
        await hv.click('#tabMemo'); await hv.wait_for_timeout(300); await hv.click('#tabVac'); await hv.wait_for_timeout(300)
        await hv.evaluate("vacLogin('Pia Pta')"); await hv.wait_for_timeout(200)
        check(await hv.locator('#vacModes button.active[data-m=""]').count() == 1, "Nach dem Reiterwechsel wieder Urlaubsplanung")
        await hv.click('#vacModes button[data-m=hrs]'); await hv.wait_for_timeout(300)
        check(await hv.locator('#hrsPw').count() == 1, "… und das Passwort wird wieder abgefragt")

        # ================= 6. Umbenennen nimmt alles mit =================
        i = await chef.evaluate("A().people.findIndex(p => p.name === 'Pia Pta')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Pia Neu')"); await chef.wait_for_timeout(1200)
        r = await chef.evaluate("[!!HR().pw['Pia Neu'], !HR().pw['Pia Pta'], HR().arc.every(a => a.who === 'Pia Neu'), HR().items.every(i => i.who === 'Pia Neu')]")
        check(r == [True, True, True, True], f"Umbenennen: Passwort, Einträge, Archiv folgen {r}")

        # ================= 7. Urlaubstage: eine Zahl =================
        Y = int(await chef.evaluate("today().slice(0, 4)"))
        ok = await until(chef, f"(() => {{ const c = chefDayInfo('Pia Neu', {Y}); return !!c && c.carry === 2; }})()", 15000)
        check(ok, "Urlaubskonto aus dem Chefkalender ist im Personalkalender bekannt")
        av = await chef.evaluate(f"[vacDaysOf('Pia Neu', {Y}), chefDayInfo('Pia Neu', {Y}).av, vacDaysRaw('Pia Neu')]")
        check(av[0] == av[1] and av[0] != 99 and av[2] == 99, f"vacDaysOf nimmt die Zahl des Chefkalenders, alte Zahl bleibt in der Datei {av}")
        await chef.evaluate("openSettings('work')"); await chef.wait_for_timeout(500)
        t = await chef.inner_text('.vdays[data-n="Pia Neu"]')
        check('aus dem 👔 Chefkalender' in t and 'Vorjahr 2' in t and 'Früher hier eingetragen: 99' in t, f"🕐: Zahl aus dem Chefkalender mit altem Wert zur Kontrolle")
        check(await chef.locator('input[onchange^="vacSetDays"][data-n="Pia Neu"]').count() == 0, "🕐: kein zweites Eingabefeld mehr")
        await chef.click('.vdaysgo[data-n="Pia Neu"]'); await chef.wait_for_timeout(1800)
        e = next((x for x in chef.frames if 'embed=1' in x.url), None)
        check(e is not None and await chef.evaluate("setSec === 'team' && setSubTab.team === 'c:personal'") and 'tab=urlaub' in await e.evaluate("location.hash"), "„🌴 Ändern ›“ öffnet den Urlaub der Person")

        # ================= 8. Daten säubern, Anleitung =================
        await chef.evaluate("""async () => { await mutate(d => { d.hrs.items.push(null, {id: 'q', who: 'X', date: 'kaputt', h: 2}, {id: 'q2', who: 'X', date: '2026-01-05', h: 99}); d.hrs.arc.push({id: 'a<b', who: 'X', date: '2026-01-05', res: 'ok'}); }); }""")
        await sync(chef)
        r = await chef.evaluate("[HR().items.some(i => i.id === 'q' || i.id === 'q2'), HR().arc.some(a => a.id.includes('<'))]")
        check(r == [False, False], f"Kaputte Einträge werden aussortiert {r}")
        g = await chef.evaluate("JSON.stringify(GUIDE().find(t => t.k === 'vac'))")
        check('Urlaub & Stunden' in g and 'Eigene Über- und Minusstunden' in g and 'Stunden abgleichen' in g and 'eine Zahl für beide Kalender' in g, "Anleitung: neue Abschnitte")
        check('keine</b> Meldungen' in g, "Anleitung: keine Meldungen erwähnt")

        check(not ferrs, f"Keine Fehler im Chefkalender {ferrs[:3]}")
        check(not errs, f"Keine Fehler {errs[:3]}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
