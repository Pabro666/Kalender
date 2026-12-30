"""Version 7.53 – Chefkalender Schritt 2: „Überstunden & Urlaube“ mit zwei Reitern.
Über-/Minusstunden: eintragen (wirkt im Arbeitsplaner), Kacheln grün/rot, zugeklappte Auflistung je Mitarbeiter mit Sprung in den
Planer (Tag und Person markiert). Urlaube: eintragen (wirkt im Urlaubskalender des Personals), Rest grün/gelb/rot, Vorjahr/Anspruch
ändern, Tausch Urlaub ↔ Überstunden in beide Richtungen mit Vorschlag „Stunden je Urlaubstag“ (änderbar), Rechner.
Ein PC: Chef-Büro (localhost). Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v753_{}.png')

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

ACC = "(async () => { const s = (await import('./js/core/store.js')).get(), E = (await import('./js/core/engine.js')); const st = s.staff.find(x => x.id === ID); return {a: E.accounts(s, st, Y), L: E.ledger(s, st, Y)}; })()"

def acc(id_, y):
    return ACC.replace('ID', json.dumps(id_)).replace('Y', str(y))

async def modal_ok(f, pg, ms=500):
    await f.click('.modal-backdrop .modal-actions .btn-primary'); await pg.wait_for_timeout(ms)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await chef.set_viewport_size({'width': 1600, 'height': 1000})
        ferrs = []
        chef.on('console', lambda m: ferrs.append(m.text) if m.type == 'error' and 'chef/' in (m.location or {}).get('url', '') else None)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.71', "Version 7.53")
        Y = int(await chef.evaluate("today().slice(0, 4)"))
        W = await chef.evaluate("(() => { const o = []; for (let i = 1; o.length < 12 && i < 120; i++) { const d = isoFromDnum(dnum(today()) + i); if (d.startsWith(today().slice(0, 4)) && wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); } return o; })()")
        if len(W) < 6:  # kurz vor Jahresende: Tage am Jahresanfang nehmen (gleiches Jahr)
            W = await chef.evaluate("(() => { const o = []; const y = today().slice(0, 4); for (let i = 2; o.length < 12; i++) { const d = isoFromDnum(dnum(y + '-01-01') + i); if (wdIdx(d) < 5 && !vacLegalHol(d)) o.push(d); } return o; })()")
        D1 = W[0]
        await chef.evaluate("""async () => { await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Apo', short: 'AA', grp: 'apo'}, {name: 'Pia Pta', short: 'PP', grp: 'pta'},
            {name: 'Karl Pka', short: 'KP', grp: 'pka'}, {name: 'Tom Pta', short: 'TP', grp: 'pta'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Apo': {sched: all, days: 30}, 'Pia Pta': {sched: all, days: 30}, 'Karl Pka': {sched: all, days: 30}, 'Tom Pta': {sched: all, days: 30}};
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
        check(await until(f, f"(async () => {STORE}.get().staff.filter(x => x.shared).length === 4)()"), "Verbunden: vier Mitarbeiter")
        ID = await f.evaluate(f"(async () => Object.fromEntries({STORE}.get().staff.filter(x => x.shared).map(x => [x.shared, x.id])))()")
        PIA, TOM, ANNA, KARL = ID['Pia Pta'], ID['Tom Pta'], ID['Anna Apo'], ID['Karl Pka']
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ for (const st of x.staff) {{ st.vacation = {{ ...(st.vacation || {{}}), base: 36, override: {{ {Y}: 30 }} }}; }} x.staff.find(st => st.id === {json.dumps(PIA)}).weeklyHours = 39; }}, 'T'); await s.flushPending(); }})()")

        # ================= 1. Zwei Reiter =================
        await go(f, chef, '#/konten', 900)
        check(await f.locator('.acc-tabs [data-tab]').count() == 2, "Zwei Reiter")
        check(await f.inner_text('.acc-tabs [data-tab=stunden]') == '⏱️ Über-/Minusstunden' and await f.inner_text('.acc-tabs [data-tab=urlaub]') == '🏖️ Urlaube', "Reiter-Namen")
        check('active' in (await f.get_attribute('.acc-tabs [data-tab=stunden]', 'class')), "Ab Werk: Über-/Minusstunden")
        check(await f.locator('details.acc-calc').count() == 0, "Rechner nicht im Stunden-Reiter")
        check(await f.locator('.ot-tile').count() == 4 and await f.locator('.ot-tile.ot-zero').count() == 4, "Vier Kacheln, alle 0 (grau)")
        check(await f.locator('details.acc-person').count() == 4 and await f.evaluate("[...document.querySelectorAll('details.acc-person')].every(d => !d.open)"), "Auflistung je Mitarbeiter – zugeklappt")
        await go(f, chef, '#/konten?show=urlaub', 700)
        check('active' in (await f.get_attribute('.acc-tabs [data-tab=urlaub]', 'class')), "Alter Link show=urlaub → Reiter Urlaube")
        await f.click('.acc-tabs [data-tab=stunden]'); await chef.wait_for_timeout(500)
        check('tab=stunden' in await f.evaluate("location.hash"), "Reiter wechselt (Adresse)")

        # ================= 2. Über-/Minusstunden eintragen =================
        await f.click('.acc-add-hours'); await chef.wait_for_timeout(300)
        check(await f.locator('.modal .hd-person').count() == 1, "Fenster „Über-/Minusstunden eintragen“")
        await f.select_option('.modal .hd-person', PIA)
        await f.fill('.modal .hd-date', D1); await f.fill('.modal .hd-hours', '1,5h'); await f.fill('.modal .hd-note', 'Inventur')
        await chef.wait_for_timeout(150)
        check('+1 h 30 min' in await f.inner_text('.modal .acc-preview'), f"Vorschau „Wirkung +1 h 30 min“ ({await f.inner_text('.modal .acc-preview')})")
        await modal_ok(f, chef)
        e = await f.evaluate(f"(async () => {ENGINE}.entryFor({STORE}.get(), {json.dumps(PIA)}, {json.dumps(D1)}))()")
        check(e and e.get('hours') == 1.5 and e.get('note') == 'Inventur', f"Steht im Planer am Tag ({e})")
        check(await f.locator(f'.ot-tile.ot-pos[data-st="{PIA}"]').count() == 1, "Kachel grün")
        # noch einmal 30 min dazu
        await f.click('.acc-add-hours'); await chef.wait_for_timeout(300)
        await f.select_option('.modal .hd-person', PIA); await f.fill('.modal .hd-date', D1); await f.fill('.modal .hd-hours', '30 min'); await chef.wait_for_timeout(150)
        check('1 h 30 min' in await f.inner_text('.modal .hd-exist') and await f.is_visible('.modal .hd-add'), "Hinweis: am Tag steht schon etwas, „dazuzählen“")
        await modal_ok(f, chef)
        e = await f.evaluate(f"(async () => {ENGINE}.entryFor({STORE}.get(), {json.dumps(PIA)}, {json.dumps(D1)}))()")
        check(e.get('hours') == 2, f"Dazugezählt: 2 h ({e})")
        # Minusstunden für Tom
        await f.click('.acc-add-hours'); await chef.wait_for_timeout(300)
        await f.select_option('.modal .hd-person', TOM); await f.select_option('.modal .hd-kind', 'minus')
        await f.fill('.modal .hd-date', W[1]); await f.fill('.modal .hd-hours', '2h'); await f.fill('.modal .hd-note', EVIL)
        await modal_ok(f, chef)
        e = await f.evaluate(f"(async () => {ENGINE}.entryFor({STORE}.get(), {json.dumps(TOM)}, {json.dumps(W[1])}))()")
        check(e.get('hours') == -2, "Minusstunden als −2 h gespeichert")
        check(await f.locator(f'.ot-tile.ot-neg[data-st="{TOM}"]').count() == 1, "Kachel rot")
        # Auszahlung (ohne Planer-Tag)
        await f.click('.acc-add-hours'); await chef.wait_for_timeout(300)
        await f.select_option('.modal .hd-person', PIA); await f.select_option('.modal .hd-kind', 'auszahlung'); await f.fill('.modal .hd-hours', '1h')
        await modal_ok(f, chef)
        ox = await f.evaluate(f"(async () => {STORE}.get().overtimeExtra.filter(x => x.staffId === {json.dumps(PIA)}))()")
        check(len(ox) == 1 and ox[0]['kind'] == 'auszahlung' and ox[0]['hours'] == -1, f"Auszahlung −1 h gebucht ({ox})")
        r = await f.evaluate(acc(PIA, Y))
        check(abs(r['L']['balance'] - 1) < 1e-6, f"Saldo Pia 1 h ({r['L']['balance']})")
        # leer/unlesbar
        await f.click('.acc-add-hours'); await chef.wait_for_timeout(300)
        await f.fill('.modal .hd-hours', 'viel'); await modal_ok(f, chef, 300)
        check(await f.locator('.modal .hd-hours').count() == 1 and 'Stundenzahl' in await f.inner_text('.modal .danger-text'), "Unlesbare Stunden → Hinweis, Fenster bleibt offen")
        await chef.keyboard.press('Escape'); await chef.wait_for_timeout(300)
        check(await f.evaluate("!window.__x"), "HTML-Schutz (Notiz)")

        # ================= 3. Auflistung + Sprung in den Planer =================
        await f.click(f'details[data-slide="h|{PIA}"] > summary'); await chef.wait_for_timeout(300)
        rows = await f.locator(f'details[data-slide="h|{PIA}"] .acc-ledger tbody tr').count()
        check(rows == 2, f"Pia: zwei Einträge (Tag + Auszahlung) ({rows})")
        check(await f.locator(f'details[data-slide="h|{PIA}"] .acc-row-plus').count() == 1 and await f.locator(f'details[data-slide="h|{PIA}"] .acc-row-minus').count() == 1, "Plus grün, Minus rot markiert")
        href = await f.get_attribute(f'details[data-slide="h|{PIA}"] a.acc-plink', 'href')
        check(f'd={D1}' in href and f'fs={PIA}' in href, f"Planer-Link mit Tag und Person ({href})")
        # bleibt nach dem Speichern offen
        await f.click(f'details[data-slide="h|{PIA}"] .acc-slide-tools .btn-primary'); await chef.wait_for_timeout(300)
        check(await f.evaluate("document.querySelector('.modal .hd-person').value") == PIA, "＋ Eintragen im Bereich: Person vorgewählt")
        await f.fill('.modal .hd-date', W[2]); await f.fill('.modal .hd-hours', '15 min'); await modal_ok(f, chef)
        check(await f.evaluate(f"document.querySelector('details[data-slide=\"h|{PIA}\"]').open"), "Aufgeklappter Bereich bleibt nach dem Speichern offen")
        check(await f.locator(f'details[data-slide="h|{PIA}"] .acc-ledger tbody tr').count() == 3, "Neuer Eintrag sofort in der Liste")
        # Kachel klappt auf
        await f.click(f'.ot-tile[data-st="{TOM}"]'); await chef.wait_for_timeout(500)
        check(await f.evaluate(f"document.querySelector('details[data-slide=\"h|{TOM}\"]').open"), "Klick auf Kachel klappt die Auflistung auf")
        await f.click(f'details[data-slide="h|{PIA}"] a.acc-plink'); await chef.wait_for_timeout(1200)
        check(await f.evaluate("location.hash.startsWith('#/planer')") and 'd=' not in await f.evaluate("location.hash"), "Planer geöffnet, Sprung-Angaben danach aus der Adresse")
        cell = await f.evaluate(f"""(() => {{ const td = document.querySelector('td.c.kf'); if (!td) return null; const tr = td.closest('tr'); return {{ jump: td.classList.contains('pl-jump'), sid: tr.dataset.sid || tr.dataset.id || '', idx: td.cellIndex }}; }})()""")
        dIdx = int(D1[8:10])
        check(cell and cell['jump'] and cell['idx'] == dIdx, f"Tag im Planer markiert ({cell}, erwartet Spalte {dIdx})")
        check(await f.evaluate(f"(() => {{ const td = document.querySelector('td.c.kf'); const rows = [...document.querySelectorAll('tr.srow')]; return rows.indexOf(td.closest('tr')); }})()") == await f.evaluate(f"[...document.querySelectorAll('tr.srow')].findIndex(r => r.textContent.includes('Pia'))"), "Richtige Person markiert")
        await chef.screenshot(path=SHOT.format('planer'))

        # ================= 4. Urlaube =================
        await go(f, chef, '#/konten?tab=urlaub', 900)
        check(await f.locator('details.acc-vperson').count() == 4 and await f.locator('.acc-vhead').count() == 1, "Urlaubskonten: Kopfzeile + 4 Zeilen")
        check(await f.locator('details.acc-calc').count() == 1, "Rechner im Reiter Urlaube")
        check(await f.locator(f'details[data-slide="u|{ANNA}"] > summary .acc-rest-pos').count() == 1, "Rest grün")
        # Urlaub eintragen (2 Tage Anna) → wirkt im Urlaubskalender des Personals
        await f.click('.acc-add-vac'); await chef.wait_for_timeout(300)
        await f.select_option('.modal select[name=staffId]', ANNA)
        await f.fill('.modal input[name=from]', W[3]); await f.fill('.modal input[name=to]', W[4]); await chef.wait_for_timeout(150)
        await modal_ok(f, chef, 800)
        r = await f.evaluate(acc(ANNA, Y))
        check(r['a']['vacPlanned'] + r['a']['vacTaken'] == 2, f"Anna: 2 Urlaubstage ({r['a']['vacPlanned']})")
        ok = await until(chef, "VC().reqs.some(r => r.fromChef && r.who === 'Anna Apo')", 15000)
        check(ok, "Urlaub steht sofort im Urlaubskalender des Personalkalenders")
        e = await f.evaluate(f"(async () => {ENGINE}.entryFor({STORE}.get(), {json.dumps(ANNA)}, {json.dumps(W[3])}))()")
        check(e and e.get('code') == 'u', "Urlaub steht im Arbeitsplaner")
        await f.click(f'details[data-slide="u|{ANNA}"] > summary'); await chef.wait_for_timeout(300)
        check(await f.locator(f'details[data-slide="u|{ANNA}"] .acc-vac tbody tr').count() == 1, "Zeitraum in der Liste")
        href = await f.get_attribute(f'details[data-slide="u|{ANNA}"] .acc-vac a.acc-plink', 'href')
        check(f'd={W[3]}' in href and f'fs={ANNA}' in href, "Planer-Link beim Urlaub")
        # Vorjahr eintragen
        await f.fill(f'details[data-slide="u|{ANNA}"] input[data-k=carryOver]', '3'); await f.press(f'details[data-slide="u|{ANNA}"] input[data-k=carryOver]', 'Tab'); await chef.wait_for_timeout(600)
        r = await f.evaluate(acc(ANNA, Y))
        check(r['a']['carryOver'] == 3 and r['a']['vacAvailable'] == 33, f"Resturlaub Vorjahr 3 → verfügbar 33 ({r['a']['vacAvailable']})")
        check(await f.evaluate(f"document.querySelector('details[data-slide=\"u|{ANNA}\"]').open"), "Bereich bleibt offen")
        # Rot: Karl mehr eingetragen als verfügbar
        await f.fill(f'details[data-slide="u|{KARL}"] input[data-k=override]', '1') if await f.evaluate(f"document.querySelector('details[data-slide=\"u|{KARL}\"]').open") else None
        await f.evaluate(f"(async () => {{ const s = {STORE}; s.update(x => {{ const st = x.staff.find(q => q.id === {json.dumps(KARL)}); st.vacation.override = {{ {Y}: 1 }}; x.entries[{json.dumps(KARL)}] = {{ {json.dumps(W[5])}: {{ code: 'u' }}, {json.dumps(W[6])}: {{ code: 'u' }} }}; }}, 'T'); await s.flushPending(); }})()")
        await chef.wait_for_timeout(700)
        check(await f.locator(f'details[data-slide="u|{KARL}"] > summary .acc-rest-neg').count() == 1, "Rest rot, wenn zu viel eingetragen")
        check(await f.locator('details.acc-warnings').count() == 1 and 'Karl' in await f.evaluate("document.querySelector('details.acc-warnings').textContent"), "Hinweis (zum Aufklappen) nennt Karl")

        # ================= 5. Tausch Urlaub ↔ Überstunden =================
        await f.click('.acc-swap-btn'); await chef.wait_for_timeout(300)
        await f.select_option('.modal .sw-person', PIA); await chef.wait_for_timeout(150)
        sug = await f.evaluate(f"(async () => {{ const A = await import('./js/views/accounts.js'); const s = {STORE}.get(); return A.suggestHoursPerDay(s.staff.find(x => x.id === {json.dumps(PIA)}), {json.dumps(D1)}).hpd; }})()")
        hpd = await f.input_value('.modal .sw-hpd')
        check(hpd == str(sug).replace('.', ',') and sug != 8, f"Vorschlag Stunden je Tag aus Wochenstunden ({hpd}, {sug})")
        check('39 Std./Woche' in await f.inner_text('.modal .sw-sugg'), "Vorschlag wird erklärt")
        await f.fill('.modal .sw-hpd', '2,5'); await f.fill('.modal .sw-days', '0,5'); await chef.wait_for_timeout(150)
        pv = await f.inner_text('.modal .sw-preview')
        check('1 h 15 min Überstunden werden zu 0,5 Urlaubstag' in pv, f"Vorschau Tausch ({pv[:80]})")
        await f.click('.modal .sw-reset'); await chef.wait_for_timeout(100)
        check(await f.input_value('.modal .sw-hpd') == str(sug).replace('.', ','), "↺ Vorschlag stellt den Wert zurück")
        await f.fill('.modal .sw-hpd', '2,5')
        await f.fill('.modal .sw-days', '0,3'); await modal_ok(f, chef, 300)
        check(await f.locator('.modal .sw-days').count() == 1 and 'halben Schritten' in await f.inner_text('.modal .danger-text'), "0,3 Tage → Hinweis, nichts gespeichert")
        await f.fill('.modal .sw-days', '0,5'); await modal_ok(f, chef)
        sw = await f.evaluate(f"(async () => {STORE}.get().overtimeExtra.filter(x => x.kind === 'tausch'))()")
        check(len(sw) == 1 and sw[0]['vacDays'] == 0.5 and sw[0]['hours'] == -1.25 and sw[0]['hpd'] == 2.5, f"Tausch gespeichert ({sw})")
        r = await f.evaluate(acc(PIA, Y))
        check(r['a']['vacSwap'] == 0.5 and r['a']['vacAvailable'] == 30.5, f"Pia: +0,5 Urlaubstag ({r['a']['vacAvailable']})")
        check(abs(r['L']['balance'] - 0) < 1e-6, f"Pia: Saldo 0 ({r['L']['balance']})")
        # andere Richtung für Tom
        await f.click('.acc-swap-btn'); await chef.wait_for_timeout(300)
        await f.select_option('.modal .sw-person', TOM); await f.click('.modal .sw-dir [data-dir=u2o]')
        await f.fill('.modal .sw-hpd', '8'); await f.fill('.modal .sw-days', '1'); await chef.wait_for_timeout(150)
        check('1 Urlaubstag(e) werden zu 8 h Überstunden' in await f.inner_text('.modal .sw-preview'), "Vorschau andere Richtung")
        await modal_ok(f, chef)
        r = await f.evaluate(acc(TOM, Y))
        check(r['a']['vacSwap'] == -1 and r['a']['vacAvailable'] == 29 and abs(r['L']['balance'] - 6) < 1e-6, f"Tom: −1 Urlaubstag, Saldo +6 h ({r['a']['vacAvailable']}, {r['L']['balance']})")
        await f.click(f'details[data-slide="u|{TOM}"] > summary'); await chef.wait_for_timeout(300)
        check(await f.locator(f'details[data-slide="u|{TOM}"] .acc-swaps tbody tr').count() == 1, "Tausch in der Liste beim Urlaub")
        check('−1' in await f.inner_text(f'details[data-slide="u|{TOM}"] .acc-vsum'), "Spalte Tausch zeigt −1")
        # bearbeiten
        await f.click(f'details[data-slide="u|{TOM}"] .acc-swaps button[title=Bearbeiten]'); await chef.wait_for_timeout(300)
        check(await f.input_value('.modal .sw-days') == '1' and await f.input_value('.modal .sw-hpd') == '8' and 'on' in await f.get_attribute('.modal .sw-dir [data-dir=u2o]', 'class'), "Tausch bearbeiten: Werte vorausgefüllt")
        await f.fill('.modal .sw-days', '2'); await chef.wait_for_timeout(150)
        check('29' in await f.inner_text('.modal .sw-table') and '28' in await f.inner_text('.modal .sw-table'), "Vorschau beim Bearbeiten rechnet den alten Tausch heraus")
        await modal_ok(f, chef)
        r = await f.evaluate(acc(TOM, Y))
        check(r['a']['vacSwap'] == -2 and abs(r['L']['balance'] - 14) < 1e-6, f"Tom nach Bearbeiten: −2 Tage, +14 h ({r['L']['balance']})")
        await chef.screenshot(path=SHOT.format('urlaube'))
        # löschen
        await f.click(f'details[data-slide="u|{TOM}"] .acc-swaps button[title=Löschen]'); await chef.wait_for_timeout(300)
        await f.click('.modal-backdrop .modal-actions .btn-danger'); await chef.wait_for_timeout(500)
        r = await f.evaluate(acc(TOM, Y))
        check(r['a']['vacSwap'] == 0 and abs(r['L']['balance'] + 2) < 1e-6, "Tausch gelöscht → alles wie vorher")
        # Stunden-Reiter zeigt den Tausch
        await go(f, chef, '#/konten?tab=stunden', 800)
        await f.click(f'details[data-slide="h|{PIA}"] > summary') if not await f.evaluate(f"document.querySelector('details[data-slide=\"h|{PIA}\"]').open") else None
        await chef.wait_for_timeout(300)
        check('Tausch Urlaub' in await f.inner_text(f'details[data-slide="h|{PIA}"] .acc-ledger'), "Tausch steht auch im Stundenkonto")
        await chef.screenshot(path=SHOT.format('stunden'))
        # Detailseite zurück zum Reiter
        await go(f, chef, f'#/konten?id={PIA}&tab=urlaub', 700)
        await f.click('.acc-detail-nav .btn-ghost'); await chef.wait_for_timeout(500)
        check('tab=urlaub' in await f.evaluate("location.hash"), "Genaue Seite → „Alle Mitarbeiter“ zurück zum Reiter")
        await go(f, chef, f'#/konten?staff={PIA}', 700)
        check(await f.locator('.acc-detail-nav').count() == 1, "Alter Link ?staff= öffnet die Person")

        # ================= 6. Anleitung =================
        g = await chef.evaluate("(() => { const t = GUIDE().find(t => t.k === 'chefcal'); return t.s.map(s => s[0] + ' ' + s[1] + ' ' + s[2]).join(' | '); })()")
        for w in ['Über-/Minusstunden', 'Tausch', 'Stunden je Urlaubstag', 'Planer →', 'Resturlaub']:
            check(w in g, f"Anleitung erklärt „{w}“")

        check(not ferrs and not errs, f"Keine Fehler {ferrs[:3]} {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
