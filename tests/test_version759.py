"""Version 7.59 – Chefkalender-Arbeitsplaner: Spalten U / K / Ü entfernt; Feld „🏖️ Urlaubsanträge aus dem Urlaubskalender“ unter dem
Planer mit denselben Listen, Filtern und demselben Fenster wie in der Urlaubsplanung (genehmigen, einzelne Tage, ablehnen, angesehen,
zurücknehmen, E-Mail), „📅 Im Planer zeigen“. Nur erfundene Namen."""
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, CHROME, HERE

SHOT = os.path.join(HERE, '..', 'screenshot_v759_{}.png')

def cframe(pg):
    fr = [f for f in pg.frames if '/chef/index.html' in f.url and 'embed=1' not in f.url]
    return fr[0] if fr else None

async def wait_fr(pg, sel, ms=10000):
    t = time.time()
    while time.time() - t < ms / 1000:
        f = cframe(pg)
        if f:
            try:
                if await f.locator(sel).count(): return f
            except Exception: pass
        await pg.wait_for_timeout(150)
    return None

async def until(fn, ms=5000):
    t = time.time()
    while time.time() - t < ms / 1000:
        try:
            if await fn(): return True
        except Exception: pass
        await asyncio.sleep(0.15)
    return False

SECS = "(() => Object.fromEntries([...document.querySelectorAll('.pl-vac .plv-sec')].map(s => [s.dataset.sec, [...s.querySelectorAll('.plv-row')].map(r => r.querySelector('b').textContent)])))()"
REQ = "id => { const r = VC().reqs.find(x => x.id === id); return r ? [vacStatus(r), r.ok.length, r.no.length, r.noteMa || ''] : null; }"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        pg = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        await pg.set_viewport_size({'width': 1600, 'height': 1000})
        check(await pg.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.75', "Version 7.59")
        await pg.evaluate("""async () => { const now = Date.now(); await mutate(x => {
          x.areas ||= {}; x.areas.people = [{name: 'Anna Beispiel', short: 'AB', grp: 'apo', mail: 'anna@example.org'}, {name: 'Paula Muster', short: 'PM', grp: 'apo'}, {name: 'Clara Quelle', short: 'CQ', grp: 'pta'}];
          x.vac ||= {}; const all = {}; for (let i = 0; i < 6; i++) all[i] = [1, 1];
          x.vac.people = {'Anna Beispiel': {sched: all}, 'Paula Muster': {sched: all}, 'Clara Quelle': {sched: all}};
          x.vac.reqs = [
            {id: 'va', who: 'Anna Beispiel', short: 'AB', kind: 'urlaub', from: '2027-01-11', to: '2027-01-15', prio: 'wichtig', note: 'Hochzeit', ok: [], no: [], createdAt: now - 5000},
            {id: 'vp', who: 'Paula Muster', short: 'PM', kind: 'urlaub', from: '2027-01-20', to: '2027-01-21', prio: 'normal', seenAt: now - 1000, ok: [], no: [], createdAt: now - 9000},
            {id: 'vc', who: 'Clara Quelle', short: 'CQ', kind: 'urlaub', from: '2027-02-01', to: '2027-02-02', prio: 'normal', seenAt: now, decidedAt: now, ok: ['2027-02-01', '2027-02-02'], no: [], createdAt: now - 20000}];
        }); }""")
        await pg.evaluate("""async () => {
          const C = await import('/chef/js/core/crypto.js'), Dm = await import('/chef/js/core/demo.js');
          const s = Dm.demoState(2026); s.settings.onboarded = true;
          const { vault } = await C.createVault(JSON.stringify(s), { adminPw: '4711', iterations: 1000 });
          await fetch('/fs/Chef-Kalender__chef-kalender-daten.json', { method: 'PUT', body: JSON.stringify({ ...vault, saveId: 'alt1', savedAt: new Date().toISOString() }) });
        }""")
        await pg.click('#tabChef')
        f = await wait_fr(pg, '#lock-secret')
        await f.fill('#lock-secret', '4711'); await f.click('.lock-form button[type=submit]')
        f = await wait_fr(pg, '.topbar .back-personal')
        await f.evaluate("location.hash = '#/planer?m=2027-01'"); await pg.wait_for_timeout(800)
        await f.select_option('.topbar select[aria-label="Jahr"]', '2027'); await pg.wait_for_timeout(1200)
        check('Januar 2027' in await f.locator('.pl-title').text_content(), "Planer zeigt Januar 2027")

        # 1. Spalten U / K / Ü weg, Raster breiter
        check(await f.locator('.pl-table .sum').count() == 0, "Spalten U / K / Ü entfernt")
        g = await f.evaluate("(() => { const w = document.querySelector('.pl-wrap'); return { scroll: w.scrollWidth > w.clientWidth + 2, z: +w.dataset.zoom, cols: document.querySelectorAll('.pl-table colgroup col').length }; })()")
        check(not g['scroll'] and g['cols'] == 32, f"Ganzer Monat sichtbar, nur Name + 31 Tage {g}")

        # 2. Feld unter dem Planer, zugeklappt, Zahlen
        box = f.locator('.pl-vac')
        check(await box.count() == 1, "Feld „Urlaubsanträge“ unter dem Planer")
        order = await f.evaluate("(() => { const v = document.querySelector('.planner-view'), a = v.querySelector('.pl-split'), b = v.querySelector('.pl-vac'); return a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? 1 : 0; })()")
        check(order == 1, "… steht direkt unter dem Planer")
        check(not await box.evaluate("e => e.open"), "Ab Werk zugeklappt")
        cnt = await f.locator('.pl-vac .plv-cnt').inner_text()
        check('1 neu' in cnt and '1 angesehen' in cnt, f"Zusammenfassung zeigt offene Anträge: {' '.join(cnt.split())}")
        await f.click('.pl-vac > summary'); await pg.wait_for_timeout(300)
        sec = await f.evaluate(SECS)
        check(sec.get('neu') == ['Anna Beispiel'] and sec.get('seen') == ['Paula Muster'] and sec.get('dec') == ['Clara Quelle'], f"Listen wie in der Urlaubsplanung {sec}")
        row = await f.locator('.plv-row[data-id="va"]').inner_text()
        check('wichtig' in row and '11.01.' in row and '5 Tage' in row, f"Zeile: Wichtigkeit, Zeitraum, Tage ({' '.join(row.split())[:120]})")
        check(await f.locator('.plv-row[data-id="va"].plv-imp').count() == 1, "Wichtiger offener Antrag rot hervorgehoben")
        check('Hochzeit' not in await f.locator('.pl-vac').inner_text(), "Grund des Mitarbeiters steht nicht in der Liste")
        await pg.screenshot(path=SHOT.format('liste'), full_page=False)

        # 3. Filter
        await f.select_option('.plv-who', 'Paula Muster'); await pg.wait_for_timeout(300)
        sec = await f.evaluate(SECS)
        check(sec == {'neu': [], 'seen': ['Paula Muster'], 'dec': [], 'old': []}, f"Filter Mitarbeiter {sec}")
        check(await f.locator('.plv-on').count() == 1, "Hinweis „Gefiltert“")
        await f.click('.plv-reset'); await pg.wait_for_timeout(300)
        check(len((await f.evaluate(SECS))['dec']) == 1, "„Alle zeigen“ setzt zurück")
        await f.select_option('.plv-range', 'view'); await pg.wait_for_timeout(300)
        sec = await f.evaluate(SECS)
        check(sec['dec'] == [] and sec['neu'] == ['Anna Beispiel'], f"Nur im angezeigten Zeitraum (Januar) {sec}")
        await f.select_option('.plv-range', ''); await pg.wait_for_timeout(200)
        await f.select_option('.plv-sort', 'imp'); await pg.wait_for_timeout(300)
        sec = await f.evaluate(SECS)
        check(sec['neu'] == ['Anna Beispiel'] and sec['seen'] == [] and sec['dec'] == [], f"Nur wichtige {sec}")
        check(await pg.evaluate("lsGet('vacSort')") == 'imp', "Gleiche Einstellung wie in der Urlaubsplanung (vacSort)")
        await f.select_option('.plv-sort', 'prio'); await pg.wait_for_timeout(300)
        check(await pg.evaluate("lsGet('vacSort')") in (None, ''), "Zurück auf „Wichtigste zuerst“")

        # 4. Im Planer zeigen (auch aus einem anderen Jahr heraus)
        await f.select_option('.topbar select[aria-label="Jahr"]', '2026'); await pg.wait_for_timeout(1200)
        check('2026' in await f.locator('.pl-title').text_content(), "Planer auf 2026 umgestellt")
        await f.click('.plv-row[data-id="va"] .plv-jump'); await pg.wait_for_timeout(1200)
        kf = await f.evaluate("(() => { const td = document.querySelector('td.c.kf'); if (!td) return null; return [td.closest('tr').querySelector('th.pn').textContent, td.cellIndex]; })()")
        check(kf and 'Anna Beispiel' in kf[0] and kf[1] == 11, f"„Im Planer zeigen“ springt zu Person und Tag {kf}")
        check('Januar 2027' in await f.locator('.pl-title').text_content(), "… und stellt dabei das Jahr um")
        check(await f.locator('.pl-vac').evaluate("e => e.open"), "Feld bleibt aufgeklappt")

        # 5. Öffnen → dasselbe Fenster des Urlaubskalenders, einzelne Tage, Genehmigen, E-Mail
        await pg.evaluate("window.__mail = ''; vacOpenMail = u => { window.__mail = u; }")
        await f.click('.plv-row[data-id="va"]'); await pg.wait_for_timeout(400)
        check(await pg.evaluate("document.getElementById('dlg').open"), "Klick öffnet das Antragsfenster")
        t = await pg.locator('#dlg').inner_text()
        check('Anna Beispiel' in t and 'Hochzeit' in t and 'Welche Tage genehmigen' in t, "Fenster wie in der Urlaubsplanung (Grund, einzelne Tage)")
        check(await pg.locator('#dlg').is_visible(), "Fenster liegt sichtbar über dem Chefkalender")
        check(await pg.evaluate("document.body.classList.contains('dlgon') && getComputedStyle(document.getElementById('chefFrame')).pointerEvents === 'none'"), "Chefkalender dahinter gesperrt")
        await pg.screenshot(path=SHOT.format('fenster'))
        await pg.locator('#vDays input').nth(4).uncheck()
        await pg.fill('#vNoteMa', 'Freitag bitte da sein')
        await pg.locator('#dlgF button', has_text='Genehmigen').click(); await pg.wait_for_timeout(600)
        check(await pg.evaluate(REQ, 'va') == ['teils', 4, 1, 'Freitag bitte da sein'], f"Teilweise genehmigt gespeichert {await pg.evaluate(REQ, 'va')}")
        await pg.locator('#dlgF button', has_text='E-Mail').click(); await pg.wait_for_timeout(300)
        mail = await pg.evaluate("window.__mail")
        check(mail.startswith('mailto:anna@example.org') and 'teilweise' in mail, "E-Mail vorbereitet")
        check(await until(lambda: f.evaluate(SECS + ".dec.includes('Anna Beispiel')")), "Liste im Planer aktualisiert sich (Anna → Entschieden)")
        check(not await pg.evaluate("document.body.classList.contains('dlgon')"), "Nach dem Schließen wieder bedienbar")

        # 6. Ablehnen, Zurücknehmen, Angesehen
        await f.click('.plv-row[data-id="vp"]'); await pg.wait_for_timeout(400)
        await pg.locator('#dlgF button', has_text='Ablehnen').click(); await pg.wait_for_timeout(600)
        check((await pg.evaluate(REQ, 'vp'))[0] == 'no', "Abgelehnt")
        await pg.locator('#dlgF button', has_text='OK').click(); await pg.wait_for_timeout(300)
        await until(lambda: f.evaluate(SECS + ".dec.includes('Paula Muster')"))
        await f.click('.plv-row[data-id="vc"]'); await pg.wait_for_timeout(400)
        await pg.locator('#dlgF button', has_text='Zurücknehmen').click(); await pg.wait_for_timeout(600)
        check((await pg.evaluate(REQ, 'vc'))[0] == 'gesehen', "Zurückgenommen → wieder offen")
        check(await until(lambda: f.evaluate(SECS + ".seen.includes('Clara Quelle')")), "… erscheint wieder bei „Angesehen“")
        cnt = await f.locator('.pl-vac .plv-cnt').inner_text()
        check('neu' not in cnt and '1 angesehen' in cnt, f"Zahlen aktualisiert: {' '.join(cnt.split())}")
        # Esc schließt
        await f.click('.plv-row[data-id="vc"]'); await pg.wait_for_timeout(400)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
        check(not await pg.evaluate("document.getElementById('dlg').open"), "Esc schließt das Fenster")
        # Tastatur: Enter öffnet
        await f.focus('.plv-row[data-id="vc"]'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        check(await pg.evaluate("document.getElementById('dlg').open"), "Enter auf einem Antrag öffnet ihn")
        await pg.evaluate("closeDlg()")

        # 7. Anleitung
        gd = await pg.evaluate("JSON.stringify(GUIDE().find(t => t.k === 'chefcal').s.map(x => x[0]))")
        check('Urlaubsanträge im Arbeitsplaner prüfen' in gd, "Anleitung: neuer Abschnitt")
        check(not errs, f"Keine JS-Fehler {errs[:3]}")
        await b.close()

asyncio.run(main())
print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')
