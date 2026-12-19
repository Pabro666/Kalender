"""Test Version 7.8: Aufgaben im Reiter „Kalender & Aufgaben“ (linke Spalte: „Aufgabe erstellen“, „Anstehende Aufgaben“,
ganz unten aufklappbar „Später fällig“ für alles, was mehr als 1 Monat in der Zukunft liegt), zweite Erinnerung,
Aufgaben aus einer Datei übernehmen (JSON, ICS, Text) mit Vorschau, Duplikaten, einer Sammel-Meldung und Sammel-Löschen.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/). Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

BLUE = {
    "type": "luisen-aufgaben", "version": 1, "title": "Blaue Tonne 2027 (Test)", "hinweis": "Testdatei",
    "defaults": {"title": "🔵 Blaue Tonne – Abholung", "time": "08:40", "remind": 0, "remind2": 1440, "prio": "normal", "desc": "Blaue Tonne rausstellen."},
    "tasks": [{"due": d} for d in ['2027-01-07', '2027-02-04', '2027-03-04', '2027-04-02', '2027-04-29', '2027-05-28', '2027-06-24',
                                   '2027-07-22', '2027-08-19', '2027-09-16', '2027-10-14', '2027-11-11', '2027-12-09']]
}
BLUE['tasks'][3]['desc'] = 'Verschoben wegen Ostermontag'

def iso_add(base, n):
    import datetime
    return (datetime.date.fromisoformat(base) + datetime.timedelta(days=n)).isoformat()

async def sim(pg, when, clear=True):
    """checkReminders zu einer bestimmten Uhrzeit (Ortszeit) ausführen"""
    if clear:
        await pg.evaluate("(() => { const f = JSON.parse(lsGet('fired') || '{}'); Object.keys(f).forEach(k => { if (k.startsWith('t|') || k.startsWith('tu|')) delete f[k]; }); lsSet('fired', JSON.stringify(f)); })()")
    await pg.evaluate(f"(() => {{ const n = Date.now, td = today; Date.now = () => new Date('{when}').getTime(); today = () => '{when[:10]}'; try {{ checkReminders(); }} finally {{ Date.now = n; today = td; }} }})()")
    await pg.wait_for_timeout(150)

async def pick_file(pg, name, content, mime='application/json'):
    await pg.click("button:has-text('Aus Datei')"); await pg.wait_for_timeout(250)
    await pg.set_input_files("#impFile", files=[{'name': name, 'mimeType': mime, 'buffer': content.encode('utf-8')}]); await pg.wait_for_timeout(400)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] != '', "Version in index.html und version.json gleich")
        T = await chef.evaluate("today()")

        # ---------- Kein eigener Reiter „Aufgaben“ mehr ----------
        tabs = await chef.evaluate("[...document.querySelectorAll('.tab')].map(t => t.dataset.view)")
        check('tasks' not in tabs and tabs[0] == 'cal', f"Reiter 'Aufgaben' gibt es nicht mehr {tabs}")
        check('Kalender & Aufgaben' in await chef.inner_text(".tab[data-view=cal]"), "Reiter heißt 'Kalender & Aufgaben'")
        await chef.evaluate("setView('tasks')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view") == 'cal' and await chef.locator("#tCol").count() == 1, "Alte Sprungziele 'Aufgaben' führen zu Kalender & Aufgaben")
        await chef.evaluate("notes.push({id:'nn1', ts: Date.now(), title:'x', text:'', kind:'chg', read:false, target:{view:'tasks', filter:'erledigt'}, cat:'tasks'}); saveNotes(); setView('areas'); openNote('nn1')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("[view, chefFilter]") == ['cal', 'erledigt'], "Meldung 'Ansehen' (alte Ziele) öffnet die Aufgaben im Kalender")
        await chef.evaluate("chefFilter = 'offen'; render()")
        opts = await chef.evaluate("[...document.querySelectorAll('select')].length && (openSettings('cal'), [...document.querySelectorAll('#p_startView option')].map(o => o.value))")
        check(opts == ['cal', 'areas', 'apo', 'memo', 'vac'], f"Startansicht: kein 'Aufgaben' mehr ({opts})")
        await chef.evaluate("lsSet('startView', 'tasks'); entered = false; enterApp()"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("view") == 'cal', "Gespeicherte alte Startansicht 'Aufgaben' → Kalender & Aufgaben")
        await chef.evaluate("lsSet('startView', null); closeDlg && closeDlg(); setView('cal')"); await chef.wait_for_timeout(200)

        # ---------- Aufbau: links Aufgaben, Mitte Kalender, rechts Tag + Chat ----------
        await chef.set_viewport_size({'width': 1900, 'height': 1000}); await chef.wait_for_timeout(200)
        bx = await chef.evaluate("['#tCol', '.cmain', '.cal-side'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width)]; })")
        check(bx[0][0] < bx[1][0] < bx[2][0] and abs(bx[0][1] - bx[1][1]) < 3 and abs(bx[1][1] - bx[2][1]) < 3, f"Breiter Bildschirm: drei Spalten nebeneinander {bx}")
        h2 = await chef.evaluate("[...document.querySelectorAll('#tCol .card h2')].map(h => h.textContent.trim())")
        check(h2[0].startswith('📋 Anstehende Aufgaben') and not any('Aufgabe erstellen' in h for h in h2) and await chef.locator('.cal-side #nNew').count() == 1, f"Leiste links: 'Anstehende Aufgaben'; 'Aufgabe erstellen' steht seit 7.20 rechts neben dem Kalender {h2}")
        await chef.screenshot(path='screenshot_v78_1_breit.png', full_page=True)
        await chef.set_viewport_size({'width': 1280, 'height': 1000}); await chef.wait_for_timeout(200)
        bx = await chef.evaluate("['#tCol', '.cmain', '.cal-side'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width)]; })")
        check(bx[0][0] < bx[1][0] < bx[2][0] and abs(bx[0][1] - bx[1][1]) < 3 and bx[1][2] >= 560, f"1280 px (übliche Bildschirme): drei Spalten, Kalender breit genug {bx}")
        await chef.set_viewport_size({'width': 1000, 'height': 1000}); await chef.wait_for_timeout(200)
        bx = await chef.evaluate("['#tCol', '.cmain', '.cal-side'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.height)]; })")
        check(bx[0][0] < bx[1][0] and bx[2][0] == bx[1][0] and bx[2][1] - (bx[1][1] + bx[1][2]) < 30, f"Schmaler Bildschirm: Aufgaben links, Erstellen + Tag + Chat unter dem Kalender {bx}")
        await chef.set_viewport_size({'width': 700, 'height': 1000}); await chef.wait_for_timeout(200)
        bx = await chef.evaluate("['#tCol', '.cmain', '.cal-side'].map(s => Math.round(document.querySelector(s).getBoundingClientRect().x))")
        check(len(set(bx)) == 1, f"Schmaler Bildschirm: alles untereinander {bx}")
        await chef.set_viewport_size({'width': 1400, 'height': 1000}); await chef.wait_for_timeout(200)

        # ---------- „1 Monat“ richtig berechnet ----------
        ma = await chef.evaluate("""(() => { const t = today, out = {}; for (const d of ['2027-01-31', '2028-01-31', '2026-12-18', '2026-12-31', '2027-03-31', '2027-02-28']) { today = () => d; out[d] = monthAhead(); } today = t; return out; })()""")
        check(ma == {'2027-01-31': '2027-02-28', '2028-01-31': '2028-02-29', '2026-12-18': '2027-01-18', '2026-12-31': '2027-01-31', '2027-03-31': '2027-04-30', '2027-02-28': '2027-03-28'}, f"'1 Monat später' auch am Monatsende/Jahreswechsel/Schaltjahr {ma}")

        # ---------- Aufgabe erstellen (Chef) – mit zweiter Erinnerung ----------
        d2 = iso_add(T, 2)
        await chef.fill("#nTitle", "Retouren vorbereiten"); await chef.fill("#nDue", d2); await chef.fill("#nTime", "08:40")
        await chef.select_option("#nRem", "0"); await chef.select_option("#nRem2", "1440")
        await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        t1 = await chef.evaluate("data.tasks.find(t => t.title === 'Retouren vorbereiten')")
        check(t1 and t1['remind'] == 0 and t1['remind2'] == 1440 and t1['due'] == d2 and t1['dueTime'] == '08:40', "Neue Aufgabe mit zwei Erinnerungen gespeichert")
        check(await chef.input_value("#nRem2") == '-1' and await chef.input_value("#nTitle") == '', "Formular danach wieder leer (zweite Erinnerung: keine)")
        check(await chef.locator("#tOpen .task:has-text('Retouren vorbereiten')").count() == 1, "Erscheint unter 'Anstehende Aufgaben'")
        check('1 Tag vorher und genau zum Aufgabenzeitpunkt' in await chef.text_content("#tOpen .task:has-text('Retouren vorbereiten')"), "Karte zeigt beide Erinnerungen")
        # Bearbeiten behält die zweite Erinnerung
        await chef.click("#tOpen .task:has-text('Retouren vorbereiten') >> text=Bearbeiten"); await chef.wait_for_timeout(200)
        check(await chef.input_value("#eRem2") == '1440', "Bearbeiten-Fenster zeigt die zweite Erinnerung")
        await chef.click("#dlgF >> text=Abbrechen")

        # Erinnerungen an der Warenwirtschaft: am Vortag 08:40 und am Tag 08:40
        await sync(wawi); await fresh(wawi)
        await sim(wawi, f"{iso_add(d2, -1)}T08:39:00")
        check(await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Retouren vorbereiten')).length") == 0, "Vor 08:40 am Vortag: noch keine Erinnerung")
        await sim(wawi, f"{iso_add(d2, -1)}T08:40:30", clear=False)
        rn = await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Retouren vorbereiten')).map(n => n.text)")
        check(len(rn) == 1 and rn[0].startswith('Morgen fällig'), f"Am Vortag um 08:40: 'Morgen fällig' {rn}")
        await sim(wawi, f"{iso_add(d2, -1)}T15:00:00", clear=False)
        check(await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Retouren vorbereiten')).length") == 1, "… nur einmal")
        await sim(wawi, f"{d2}T08:40:30", clear=False)
        rn = await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Retouren vorbereiten')).map(n => n.text)")
        check(len(rn) == 2 and 'Fällig seit 08:40' in rn[-1] or (len(rn) == 2 and 'Heute' in rn[-1]), f"Am Tag selbst um 08:40: zweite Erinnerung {rn}")
        # PC war aus: beide Zeitpunkte vorbei → nur EINE Meldung
        await fresh(wawi)
        await sim(wawi, f"{d2}T09:30:00")
        check(await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Retouren vorbereiten')).length") == 1, "War der PC aus: nur eine Meldung statt zwei")
        # alte Erinnerungs-Merker (bis 7.7) gelten weiter – nichts kommt doppelt
        key = await wawi.evaluate(f"'t|' + data.tasks.find(t => t.title === 'Retouren vorbereiten').id + '|{d2}|08:40|0'")
        check(await wawi.evaluate(f"!!JSON.parse(lsGet('fired'))['{key}']"), "Merker der ersten Erinnerung hat dasselbe Format wie bisher")

        # ---------- Später fällig (> 1 Monat) ----------
        far = iso_add(T, 45)
        await chef.fill("#nTitle", "Inventur planen"); await chef.fill("#nDue", far); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        check(await chef.locator("#tOpen .task:has-text('Inventur planen')").count() == 0 and await chef.locator("#tLater .task:has-text('Inventur planen')").count() == 1, "Mehr als 1 Monat in der Zukunft: nur unter 'Später fällig'")
        check(await chef.evaluate("!document.getElementById('tLater').open") and await chef.evaluate("document.querySelector('#tCol').lastElementChild.id") == 'tLater', "'Später fällig' ist zugeklappt und steht ganz unten")
        check('Später fällig (1)' in await chef.inner_text("#tLater summary"), "Überschrift mit Anzahl")
        cnt = await chef.evaluate("document.getElementById('cntOpen').textContent")
        check(cnt == '1', f"Zahl am Reiter zählt 'Später fällig' nicht mit ({cnt})")
        await chef.click("#tLater summary"); await chef.wait_for_timeout(200)
        check(await chef.locator("#tLater .task:has-text('Inventur planen')").is_visible(), "Aufklappen zeigt die Aufgabe")
        await chef.evaluate("render()"); await chef.wait_for_timeout(100)
        check(await chef.evaluate("document.getElementById('tLater').open"), "Bleibt beim automatischen Aktualisieren aufgeklappt")
        # Warenwirtschaft: zählt nicht in der roten Zahl, gilt erst beim Aufklappen als gesehen
        await sync(wawi); await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(500)
        st = await wawi.evaluate("(() => { const a = data.tasks.find(t => t.title === 'Inventur planen'), r = data.tasks.find(t => t.title === 'Retouren vorbereiten'); return [!!a.seenAt, !!r.seenAt]; })()")
        check(st == [False, True], f"WaWi: Sichtbares gilt als gesehen, 'Später fällig' noch nicht {st}")
        exp = await wawi.evaluate("data.tasks.filter(t => t.status !== 'erledigt' && forMe(t) && !isLater(t)).length + notes.filter(n => !n.read && !n.nobell && !['chat','tasks','apo'].includes(catOf(n))).length")
        check(await wawi.evaluate("attentionCount()") == exp, "Rote Zahl der WaWi ohne 'Später fällig'")
        await wawi.click("#tLater summary"); await wawi.wait_for_timeout(600)
        check(await wawi.evaluate("!!data.tasks.find(t => t.title === 'Inventur planen').seenAt"), "Nach dem Aufklappen: gesehen")
        h2w = await wawi.evaluate("[...document.querySelectorAll('#tCol .card h2, #tCol summary h2')].map(h => h.textContent.trim())")
        check(h2w[0].startswith('📋 Anstehende Aufgaben') and await wawi.locator('.cal-side #wNew').count() == 1 and await wawi.locator('#tOpen #tDoneBtn').count() == 1 and h2w[-1].startswith('📅 Später fällig'), f"WaWi-Spalte vollständig {h2w}")
        check(await wawi.locator("#nNew button:has-text('Wiederkehrend'), #wNew button:has-text('Wiederkehrend')").count() == 0 and await wawi.locator("button:has-text('Aus Datei')").count() == 1, "WaWi: Import ja, Serien wie bisher nur im Chef-Büro")

        # ---------- Import: Aufgaben-Datei (blaue Tonne) ----------
        await sync(wawi); await fresh(wawi)
        await pick_file(chef, 'Blaue-Tonne-2027.json', json.dumps(BLUE, ensure_ascii=False))
        body = await chef.inner_text("#impBody")
        check('13 Termine erkannt' in body and 'Testdatei' in body, f"Vorschau: 13 Termine erkannt, Hinweis aus der Datei")
        vals = await chef.evaluate("['impTitle', 'impTime', 'impRem', 'impRem2'].map(i => document.getElementById(i).value)")
        check(vals == ['🔵 Blaue Tonne – Abholung', '08:40', '0', '1440'], f"Vorgaben aus der Datei übernommen {vals}")
        pv = await chef.inner_text("#impPrev")
        check('Mi, 06.01.2027 um 08:40 Uhr' in pv and 'Do, 07.01.2027 um 08:40 Uhr' in pv, f"Vorschau der Erinnerungen: am Vortag und am Tag um 08:40 ({pv})")
        check(await chef.evaluate("document.querySelectorAll('#impList input:checked').length") == 13, "Alle 13 kommenden Termine sind ausgewählt")
        await chef.screenshot(path='screenshot_v78_2_import.png')
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(600)
        check('13 Aufgaben übernommen' in await chef.evaluate("document.getElementById('dlgH').textContent"), "Bestätigung: 13 Aufgaben übernommen")
        check('06.01.2027 um 08:40' in await chef.inner_text("#dlgB"), "Bestätigung nennt die erste Erinnerung")
        await chef.click("#dlgF >> text=OK")
        bt = await chef.evaluate("data.tasks.filter(t => t.importName === 'Blaue Tonne 2027 (Test)')")
        check(len(bt) == 13 and len({t['importId'] for t in bt}) == 1 and all(t['dueTime'] == '08:40' and t['remind'] == 0 and t['remind2'] == 1440 and t['for'] == [] and t['status'] == 'offen' for t in bt), "13 Aufgaben: 08:40, Erinnerung am Tag und 1 Tag vorher, für alle")
        check(sorted(t['due'] for t in bt) == [x['due'] for x in BLUE['tasks']] and len({t['id'] for t in bt}) == 13, "Alle Daten richtig, keine doppelten Kennungen")
        check(any(t['due'] == '2027-04-02' and 'Ostermontag' in t['desc'] and 'Blaue Tonne rausstellen.' in t['desc'] for t in bt), "Beschreibung: allgemein + je Termin")
        later_n = await chef.evaluate("data.tasks.filter(t => t.importName && isLater(t)).length"); mah = await chef.evaluate("monthAhead()")
        check(later_n == sum(1 for x in BLUE['tasks'] if x['due'] > mah), f"Termine > 1 Monat unter 'Später fällig' ({later_n})")
        check('📥 aus Datei „Blaue Tonne 2027 (Test)“' in await chef.text_content("#tCol"), "Karte zeigt die Herkunft")
        # Noch einmal dieselbe Datei → alles schon eingetragen, nichts doppelt
        await pick_file(chef, 'Blaue-Tonne-2027.json', json.dumps(BLUE, ensure_ascii=False))
        check('13 schon eingetragen' in await chef.inner_text("#impBody") and await chef.evaluate("document.querySelectorAll('#impList input:checked').length") == 0, "Gleiche Datei nochmal: als 'schon eingetragen' erkannt, nichts ausgewählt")
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("data.tasks.filter(t => t.importName === 'Blaue Tonne 2027 (Test)').length") == 13, "Ohne Auswahl wird nichts übernommen")
        await chef.click("#dlgF >> text=Abbrechen")

        # WaWi: EINE Sammel-Meldung statt 13
        await sync(wawi)
        tt = await wawi.evaluate("notes.map(n => n.title)")
        check(tt.count('📥 13 Aufgaben aus Datei übernommen') == 1 and not any('Neue Aufgabe' in x for x in tt), f"WaWi: eine Sammel-Meldung statt 13 einzelner {tt}")
        n13 = await wawi.evaluate("notes.find(n => n.title.startsWith('📥 13'))")
        check('07.01.2027' in n13['text'] and '09.12.2027' in n13['text'], "Sammel-Meldung nennt den Zeitraum")
        # Erinnerung für die blaue Tonne: am Vortag 08:40
        await fresh(wawi)
        await sim(wawi, "2027-01-06T08:40:20")
        bn = await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Blaue Tonne')).map(n => n.text)")
        check(len(bn) == 1 and bn[0].startswith('Morgen fällig') and '07.01.2027, 08:40 Uhr' in bn[0], f"Blaue Tonne: Erinnerung am Vortag um 08:40 {bn}")
        await sim(wawi, "2027-01-07T08:40:20", clear=False)
        bn = await wawi.evaluate("notes.filter(n => n.kind === 'rem' && n.title.includes('Blaue Tonne')).map(n => n.text)")
        check(len(bn) == 2, f"… und am Abholtag um 08:40 ({len(bn)} Erinnerungen)")

        # Sammel-Löschen
        one = bt[5]['id']
        await chef.evaluate(f"deleteTask('{one}')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#dlgF button:has-text('Alle 13 aus dieser Datei löschen')").count() == 1 and await chef.locator("#dlgF button:text-is('Nur diese löschen')").count() == 1, "Löschen bietet 'Nur diese' oder 'Alle 13 aus dieser Datei'")
        await chef.click("#dlgF >> text=Nur diese löschen"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.tasks.filter(t => t.importName === 'Blaue Tonne 2027 (Test)').length") == 12, "'Nur diese löschen' löscht eine")
        await chef.evaluate(f"deleteTask('{bt[0]['id']}')"); await chef.wait_for_timeout(200)
        await chef.click("#dlgF >> text=Alle 12 aus dieser Datei löschen"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.tasks.filter(t => t.importName === 'Blaue Tonne 2027 (Test)').length") == 0, "'Alle aus dieser Datei' löscht alle offenen")

        # ---------- Import: Kalender-Datei (.ics) ----------
        ics = "\r\n".join([
            "BEGIN:VCALENDAR", "VERSION:2.0", "X-WR-CALNAME:Abfuhr Test", "BEGIN:VEVENT", "UID:1", "DTSTART;VALUE=DATE:20270107", "SUMMARY:Altpapier", "DESCRIPTION:Blaue Tonne\\, bitte bis 7 Uhr", "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Reminder", "TRIGGER:-PT12H", "END:VALARM", "END:VEVENT",
            "BEGIN:VEVENT", "UID:2", "DTSTART:20270204T074000Z", "SUMMARY:Altpapier", "END:VEVENT",
            "BEGIN:VEVENT", "UID:3", "DTSTART;TZID=\"(UTC+01:00) Amsterdam, Berlin\":20270114T063000", "SUMMARY:Restabfall", "RRULE:FREQ=WEEKLY;INTERVAL=2", "END:VEVENT",
            "BEGIN:VEVENT", "UID:4", "DTSTART;VALUE=DATE:20270121", "SUMMARY:Restab", " fall", "STATUS:CANCELLED", "END:VEVENT",
            "BEGIN:VEVENT", "UID:5", "DTSTART;VALUE=DATE:20200101", "SUMMARY:Altpapier", "END:VEVENT",
            "BEGIN:VEVENT", "UID:6", "DTSTART;VALUE=DATE:20270230", "SUMMARY:Kaputt", "END:VEVENT", "END:VCALENDAR", ""])
        await pick_file(chef, 'abfuhr.ics', ics, 'text/calendar')
        body = await chef.inner_text("#impBody")
        check('Abfuhr Test' in body and '4 Termine erkannt' in body and '1 schon vorbei' in body, f"ICS: Name, 4 Termine (abgesagter und kaputter übersprungen), 1 vorbei")
        check('wiederholen sich' in body and 'ohne lesbares Datum' in body, "ICS: Hinweis auf Wiederholung und unlesbares Datum")
        rows = await chef.evaluate("[...document.querySelectorAll('#impList .impr')].map(r => r.textContent.replace(/\\s+/g, ' ').trim())")
        check(any('04.02.2027 · 08:40 Uhr · Altpapier' in r for r in rows) and any('14.01.2027 · 06:30 Uhr · Restabfall' in r for r in rows), f"ICS: UTC-Zeit in Ortszeit, Ortszeit bleibt {rows}")
        check(await chef.evaluate("document.getElementById('impTitle').value") == '' and await chef.locator(".impgrp label").count() == 2, "Mehrere Arten: Titel aus der Datei, Auswahl je Art")
        await chef.click(".impgrp label:has-text('Restabfall') input"); await chef.wait_for_timeout(100)
        check(await chef.inner_text("#impN") == '2 ausgewählt', "Art 'Restabfall' abgewählt → 2 ausgewählt")
        await chef.fill("#impTime", ""); await chef.select_option("#impRem2", "-1")
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(500); await chef.click("#dlgF >> text=OK")
        ic = await chef.evaluate("data.tasks.filter(t => t.importName === 'Abfuhr Test').map(t => [t.title, t.due, t.dueTime, t.desc, t.remind2])")
        check(sorted(ic) == [['Altpapier', '2027-01-07', '', 'Blaue Tonne, bitte bis 7 Uhr', -1], ['Altpapier', '2027-02-04', '08:40', '', -1]], f"ICS übernommen: eigene Titel, Uhrzeit aus der Datei, Text entschlüsselt {ic}")

        # ---------- Import: Text mit Datumsangaben ----------
        await sync(wawi); await fresh(wawi)
        await pick_file(chef, 'liste.txt', "Termine: 05.01.2027, 2027-02-02 und 1.2.3 sowie 31.02.2027", 'text/plain')
        body = await chef.inner_text("#impBody")
        check('2 Termine erkannt' in body and '31.02.2027' in body, f"Text: 2 Daten erkannt, falsches gemeldet")
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("document.getElementById('dlg').open") and await chef.evaluate("document.activeElement.id") == 'impTitle', "Ohne Titel: Hinweis, Cursor im Titel-Feld")
        await chef.fill("#impTitle", "Lieferung prüfen"); await chef.click("#impFor label:has-text('HV') input")
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(500); await chef.click("#dlgF >> text=OK")
        lt = await chef.evaluate("data.tasks.filter(t => t.title === 'Lieferung prüfen').map(t => [t.due, t.for])")
        check(sorted(lt) == [['2027-01-05', ['hv']], ['2027-02-02', ['hv']]], f"Text übernommen, nur für HV {lt}")
        # Aufgaben nur für HV: die Warenwirtschaft bekommt dazu keine Meldung
        await sync(wawi)
        tt = await wawi.evaluate("notes.map(n => n.title)")
        check('📥 2 Aufgaben aus Datei übernommen' not in tt and not any('Lieferung' in (n or '') for n in await wawi.evaluate("notes.map(n => n.text)")), f"Für andere Arbeitsplätze: WaWi bekommt dazu keine Meldung {tt}")

        # ---------- Kaputte Dateien ----------
        for name, content, msg in [('x.json', '{ kaputt', 'keine gültige'), ('y.json', '{"title": "x"}', 'keine Liste'), ('leer.txt', 'nichts drin', 'keine Termine'), ('z.json', '[{"due": "2027-13-40"}, 5, null]', 'keine Termine')]:
            await pick_file(chef, name, content)
            t = await chef.inner_text("#impBody")
            check(msg in t, f"Datei '{name}': verständliche Meldung ({t[:60]!r})")
            await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(150)
            await chef.click("#dlgF >> text=Abbrechen")
        # ---------- Sicherheit: Titel aus der Datei werden nicht als HTML ausgeführt ----------
        evil = {"title": "<img src=x onerror=window.__x=1>", "tasks": [{"due": iso_add(T, 3), "title": "<img src=x onerror=window.__x=2>", "desc": "<b>fett</b>"}]}
        await pick_file(chef, 'evil.json', json.dumps(evil))
        check(not await chef.evaluate("window.__x") and await chef.locator("#impBody img").count() == 0, "Vorschau: HTML aus der Datei wird nur als Text gezeigt")
        await chef.click("#dlgF >> text=✓ Aufgaben übernehmen"); await chef.wait_for_timeout(500); await chef.click("#dlgF >> text=OK"); await chef.wait_for_timeout(200)
        check(not await chef.evaluate("window.__x") and await chef.locator("#app img[src=x]").count() == 0, "Liste: HTML aus der Datei wird nur als Text gezeigt")

        # ---------- WaWi kann auch übernehmen ----------
        await wawi.evaluate("setView('cal')"); await wawi.wait_for_timeout(200)
        await pick_file(wawi, 'w.json', json.dumps({"tasks": [{"due": iso_add(T, 5), "title": "WaWi-Datei-Aufgabe"}]}))
        await wawi.click("#dlgF >> text=✓ Aufgaben übernehmen"); await wawi.wait_for_timeout(500); await wawi.click("#dlgF >> text=OK")
        wt = await wawi.evaluate("data.tasks.find(t => t.title === 'WaWi-Datei-Aufgabe')")
        check(wt and wt['createdByRole'] == 'wawi' and wt.get('seenAt'), "WaWi-Import: als eigene Aufgabe, gleich 'gesehen'")
        await sync(chef)
        check(any('WaWi-Datei-Aufgabe' in (n['text'] or '') for n in await chef.evaluate("notes")), "Chef-Büro: einzelne Aufgabe aus Datei wird normal gemeldet")

        # ---------- Funktionen des alten Aufgaben-Reiters bleiben ----------
        await chef.evaluate("setView('cal')"); await chef.wait_for_timeout(200)
        await chef.click("#tOpen .task:has-text('Retouren vorbereiten') >> text=✓ Erledigt"); await chef.fill("#dName", "Test"); await chef.click("#dlgF >> text=Als erledigt markieren"); await chef.wait_for_timeout(400)
        await chef.click("#tOpen button:has-text('Erledigt (')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#tOpen .task.done:has-text('Retouren vorbereiten') >> text=Wieder öffnen").count() == 1, "Erledigt-Filter, Wieder öffnen")
        check(await chef.locator("#tLater").count() == 0, "Im Filter 'Erledigt' kein 'Später fällig'")
        await chef.click("#tOpen button:text-is('Alle')"); await chef.wait_for_timeout(200)
        check(await chef.locator("#tLater").count() == 1, "Im Filter 'Alle' wieder 'Später fällig'")
        await chef.click("#tOpen button:has-text('Offen (')")
        await chef.click("#nNew button:has-text('Wiederkehrend'), #wNew button:has-text('Wiederkehrend')"); await chef.wait_for_timeout(200)
        check('Wiederkehrende Aufgabe' in await chef.evaluate("document.getElementById('dlgH').textContent"), "Wiederkehrende Aufgaben anlegen geht weiter")
        await chef.click("#dlgF >> text=Abbrechen")
        check(await chef.locator(".cal .chip.tk").count() >= 1, "Fällige Aufgaben stehen weiter im Monatskalender")

        # ---------- Datei: alles nur Ergänzung ----------
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(all('remind' in t for t in raw['tasks']) and any('remind2' in t for t in raw['tasks']) and any('importId' in t for t in raw['tasks']), "Datei: remind2/importId nur zusätzlich")

        # ---------- Begrüßung ----------
        await wawi.evaluate("lsSet('welcome78', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("document.getElementById('dlgH').textContent") == 'Neu in Version 7.8', "Bestehende PCs: 'Neu in Version 7.8'")
        await wawi.click("#dlgF >> text=Zu Kalender & Aufgaben"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("view") == 'cal', "Knopf führt zu Kalender & Aufgaben")
        await wawi.screenshot(path='screenshot_v78_3_wawi.png', full_page=True)

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
