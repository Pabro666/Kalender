"""Test Version 7.31: Aufgaben melden sich erst, wenn sie fällig sind. Noch nicht fällige stehen ruhig unter „🗓️ Kommende Aufgaben“,
zählen nicht in der roten Zahl / am Reiter, kein Ton, kein Hinweisfenster; „Neue Aufgabe“ nur still unter der Glocke.
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

async def add(pg, title, due_js, time_js="''", rem=0):
    await pg.evaluate(f"""(() => {{ toggleNt(true); }})()"""); await pg.wait_for_timeout(150)
    await pg.evaluate(f"""(() => {{ const s = (i, v) => {{ const el = document.getElementById(i); el.value = v; el.dispatchEvent(new Event('input', {{bubbles:true}})); el.dispatchEvent(new Event('change', {{bubbles:true}})); }};
      s('nTitle', {json.dumps(title)}); s('nDue', {due_js}); s('nTime', {time_js}); s('nRem', '{rem}'); autoEdited && autoEdited.add && autoEdited.add('nDue'); addTask('n'); }})()""")
    await pg.wait_for_timeout(500)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=1000)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=1000)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.33', "Version 7.33 in index.html und version.json")
        await wawi.evaluate("notes.length = 0; saveNotes(); document.getElementById('toasts').innerHTML=''")
        await add(chef, 'Inventur Lager vorbereiten', "isoFromDnum(dnum(today())+10)")
        await add(chef, 'Kasse heute zählen', "today()")
        # morgen fällig, Erinnerung „1 Tag vorher“, Uhrzeit kurz vor jetzt → Erinnerung schon erreicht → aktuell
        await add(chef, 'Vorbestellung prüfen', "isoFromDnum(dnum(today())+1)", "(() => { const d = new Date(Date.now() - 120000); return String(d.getHours()).padStart(2,'0') + ':' + String(d.getMinutes()).padStart(2,'0'); })()", 1440)
        await add(chef, 'Kühlschrank abtauen', "isoFromDnum(dnum(today())+2)", "''", -1)
        ts = await chef.evaluate("Object.fromEntries(data.tasks.map(t => [t.title, t.due + ' ' + (t.dueTime||'') + ' ' + t.remind]))")
        check(len(ts) == 4, f"Vier Aufgaben angelegt {ts}")
        await sync(wawi); await wawi.wait_for_timeout(600)
        cur = await wawi.evaluate("data.tasks.filter(isCurrent).map(t => t.title).sort()")
        check(cur == ['Kasse heute zählen', 'Vorbestellung prüfen'], f"Aktuell: heute fällig und „1 Tag vorher“ erreicht {cur}")
        top = await wawi.inner_text('#tOpen'); nxt = await wawi.inner_text('#tNext')
        check('Kasse heute zählen' in top and 'Vorbestellung prüfen' in top and 'Inventur' not in top and 'Kühlschrank' not in top, "„Anstehende Aufgaben“ zeigt nur fällige")
        check('Inventur Lager vorbereiten' in nxt and 'Kühlschrank abtauen' in nxt and 'Kommende Aufgaben (2)' in nxt and 'Noch nicht fällig' in nxt, "„🗓️ Kommende Aufgaben“ zeigt die anderen ruhig")
        check(await wawi.evaluate("getComputedStyle(document.querySelector('#tNext .task')).backgroundColor") != 'rgb(254, 226, 226)' and await wawi.locator('#tNext .overdue').count() == 0, "Kommende nicht rot markiert")
        check(await wawi.evaluate("attentionCount()") == 2 + await wawi.evaluate("attentionCount() - data.tasks.filter(t => isCurrent(t) && forMe(t)).length") and await wawi.evaluate("data.tasks.filter(t => isCurrent(t) && forMe(t)).length") == 2, "Rote Zahl zählt nur die 2 fälligen")
        check(await wawi.inner_text('#cntOpen') == '2' and await wawi.evaluate("openTaskCount()") == 2, "Zahl am Reiter: 2")
        nt = await wawi.evaluate("notes.map(n => [n.title, n.text, n.read])")
        inv = [n for n in nt if 'Inventur' in n[1]]; kas = [n for n in nt if 'Kasse heute' in n[1]]
        check(inv and all(n[2] for n in inv) and 'meldet sich ab' in inv[0][1], f"„Neue Aufgabe“ für kommende: nur still (gelesen) mit Hinweis {inv}")
        check(kas and not kas[0][2], "Fällige Aufgabe: Meldung wie gewohnt (neu)")
        toasts = await wawi.inner_text('#toasts')
        check('Inventur' not in toasts and 'Kühlschrank' not in toasts, "Kein Hinweisfenster für kommende Aufgaben")
        check(await wawi.evaluate("notes.filter(n => !n.read && /Inventur|Kühlschrank/.test(n.text)).length") == 0, "Kommende nicht unter „Neu“ in der Glocke")
        await wawi.evaluate("document.getElementById('toasts').innerHTML=''; toggleNt(false)"); await wawi.wait_for_timeout(200)
        await wawi.screenshot(path='screenshot_v731_aufgaben.png', clip={'x': 0, 'y': 0, 'width': 560, 'height': 1000})
        # Chef-Büro sieht dieselbe Aufteilung
        check('Inventur' not in await chef.inner_text('#tOpen') and 'Inventur' in await chef.inner_text('#tNext'), "Chef-Büro: gleiche Aufteilung")
        # Wird die Aufgabe fällig (hier: Datum auf heute geändert), rückt sie nach oben und meldet sich
        await chef.evaluate("mutate(d => { const t = d.tasks.find(x => x.title.startsWith('Inventur')); t.due = today(); t.updatedAt = Date.now(); t.lastEditBy = 'Test'; t.updatedByPc = 'x'; })"); await chef.wait_for_timeout(400)
        await sync(wawi); await wawi.wait_for_timeout(600)
        check('Inventur Lager vorbereiten' in await wawi.inner_text('#tOpen') and await wawi.inner_text('#cntOpen') == '3', "Fällig geworden: oben bei „Anstehende“, zählt mit")
        check(await wawi.evaluate("notes.some(n => !n.read && /Inventur/.test(n.text))"), "Fällig geworden: Meldung kommt")
        # Ohne Neuladen: Aufgabe wird von selbst aktuell (Zeit läuft weiter)
        await wawi.evaluate("mutate(d => { const t = d.tasks.find(x => x.title.startsWith('Kühlschrank')); t.due = isoFromDnum(dnum(today())+1); t.dueTime = '23:59'; t.remind = 1440; t.updatedAt = Date.now(); })"); await wawi.wait_for_timeout(400)
        await wawi.evaluate("curSig = data.tasks.filter(isCurrent).map(t => t.id).join(',')")
        before = await wawi.evaluate("isCurrent(data.tasks.find(x => x.title.startsWith('Kühlschrank')))")
        await wawi.evaluate("(() => { const real = Date.now; const t = data.tasks.find(x => x.title.startsWith('Kühlschrank')); const at = taskCurAt(t); Date.now = () => Math.max(real(), at + 1000); })()")
        await wawi.wait_for_timeout(31500)
        check(not before and 'Kühlschrank abtauen' in await wawi.inner_text('#tOpen'), f"Ohne Neuladen nach oben gerückt, sobald fällig (vorher aktuell: {before})")
        # Später fällig (> 1 Monat) bleibt wie bisher unten
        await chef.evaluate("mutate(d => { d.tasks.push({id:'tl1', title:'Jahresabschluss', due: isoFromDnum(dnum(today())+60), status:'offen', prio:'normal', createdAt:Date.now(), createdByRole:'chef', for:[], updatedAt:Date.now()}); })"); await chef.wait_for_timeout(300)
        await sync(chef); check(await chef.locator('#tNext').count() == 1 and 'Jahresabschluss' not in await chef.inner_text('#tNext') and await chef.locator('#tLater').count() == 1, "„Später fällig“ bleibt für > 1 Monat")
        # Anleitung
        g = await chef.evaluate("GUIDE().find(x => x.k === 'tasks').s.map(s => s[0])")
        check('Kommende Aufgaben (noch nicht fällig)' in g, "Anleitung: neuer Abschnitt")
        await chef.evaluate("openGuide()"); await chef.fill('#guideQ', 'rote zahl noch nicht fällig'); await chef.wait_for_timeout(400)
        check('Kommende Aufgaben' in await chef.inner_text('#gBody'), "Anleitung: Suche findet es")
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
