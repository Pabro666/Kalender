"""Test Version 5: Aufgaben-Erinnerungen, Aufgaben der Warenwirtschaft, Termine abhaken, Töne.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os, datetime
from playwright.async_api import async_playwright

CHROME = os.environ.get('CHROME') or None
FAKE = """
(()=>{ function fh(path){ return { async getFile(){ const r=await fetch('/fs/'+path); const t=await r.text(); return {lastModified:+r.headers.get('X-Mod'), text:async()=>t}; },
  async createWritable(){ let buf=''; return { async write(x){buf+=x}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:buf}); } }; } }; }
 function dh(prefix){ return { name:'Kalender Büro Wawi', async getFileHandle(n){ return fh(prefix+n); }, async getDirectoryHandle(n){ return dh(prefix+n+'__'); } }; }
 window.__fake = dh(''); })();
"""

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

async def open_pc(b, origin, roleName, errs):
    c = await b.new_context(viewport={'width': 1300, 'height': 950}, locale='de-DE', timezone_id='Europe/Berlin')
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(400)
    if await pg.evaluate("document.getElementById('dlg').open"): await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('notifHintOff','1'); updateNotifHint(); window.__plays=[]; const _p=playSound; playSound=(k,t)=>{window.__plays.push([k,t||null]); _p(k,t);}; 0")
    return pg

async def sync(*pgs):
    for pg in pgs:
        await pg.evaluate("reload(true)"); await pg.wait_for_timeout(450)

TIME_IN = "(m=>{const d=new Date(Date.now()+m*60000);return pad(d.getHours())+':'+pad(d.getMinutes())})"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        today = await chef.evaluate("today()")

        # ---------- 5. Töne ----------
        tones = await chef.evaluate("Object.keys(TONES)")
        check(len(tones) == 7, f"7 Töne zur Auswahl: {tones}")
        for t in tones: await chef.evaluate(f"playSound('rem','{t}')")
        await wawi.click("#lnkSettings"); await wawi.click(".set-nav button[data-sec=tone]")
        for slot in ('tonTermin', 'tonAufgabe', 'tonWichtig', 'tonHinweis'):
            check(await wawi.is_visible(f"#p_{slot}"), f"Einstellung {slot} vorhanden")
        await wawi.select_option("#p_tonAufgabe", "marimba"); await wawi.select_option("#p_tonTermin", "glocke")
        await wawi.click(".srow:has(#p_tonAufgabe) >> text=Anhören")
        check(await wawi.evaluate("window.__plays.at(-1)") == ['rem', 'marimba'], "▶ Anhören spielt den gewählten Ton")
        await wawi.screenshot(path='screenshot_v5_1.png')
        await wawi.click("text=← Zurück")
        check(await wawi.evaluate("[toneFor('tonTermin'),toneFor('tonAufgabe'),toneFor('tonWichtig')]") == ['glocke', 'marimba', 'signal'], "Töne gespeichert (Glocke / Marimba / Signal)")

        # ---------- 4. WaWi legt eigene Aufgabe an, bearbeitet sie; Chef sieht es ----------
        await wawi.click("#wNew summary")
        await wawi.fill("#wTitle", "Lieferschein Phoenix prüfen"); await wawi.fill("#wDue", today)
        await wawi.click("#wNew button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(500)
        t = await wawi.evaluate("data.tasks.find(t=>t.title.startsWith('Lieferschein'))")
        check(t and t['createdByRole'] == 'wawi' and t['seenAt'], "WaWi-Aufgabe gespeichert (von Warenwirtschaft, gleich 'gesehen')")
        check(await wawi.input_value("#wTitle") == '', "Formular nach dem Anlegen leer")
        await sync(chef)
        check('Neue Aufgabe von der Warenwirtschaft' in await chef.evaluate("notes.map(n=>n.title)"), "Chef: 'Neue Aufgabe von der Warenwirtschaft'")
        check(await chef.locator(".task:has-text('Lieferschein') .b-wawi").count() == 1, "Chef sieht Kennzeichen 'von Warenwirtschaft'")
        await wawi.click(".task:has-text('Lieferschein') >> text=Bearbeiten")
        await wawi.fill("#eTitle", "Lieferschein Phoenix prüfen und abzeichnen"); await wawi.click("#dlgF >> text=Speichern"); await wawi.wait_for_timeout(500)
        await sync(chef)
        ch = [n['title'] for n in await chef.evaluate("notes")]
        check('Aufgabe geändert (Warenwirtschaft)' in ch, f"Chef: 'Aufgabe geändert (Warenwirtschaft)'")
        check('Geändert von Warenwirtschaft' in await chef.inner_text(".task:has-text('abzeichnen')"), "Chef sieht 'Geändert von Warenwirtschaft' an der Aufgabe")

        # Chef-Aufgabe: WaWi darf abhaken, aber nicht bearbeiten
        await chef.fill("#nTitle", "Kühlschrank-Temperatur eintragen"); await chef.fill("#nDue", today)
        await chef.fill("#nTime", await chef.evaluate(TIME_IN + "(10)")); await chef.select_option("#nRem", "15"); await chef.select_option("#nPrio", "hoch")
        await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        await sync(wawi)
        nt = [n for n in await wawi.evaluate("notes") if n['title'] == 'Neue Aufgabe vom Chef-Büro']
        check(len(nt) == 1 and nt[0]['snd'] == 'signal', f"WaWi: neue wichtige Aufgabe mit Wichtig-Ton ({nt[0]['snd'] if nt else None})")
        check(await wawi.locator(".task:has-text('Kühlschrank') >> text=Bearbeiten").count() == 0, "WaWi kann Chef-Aufgaben nicht bearbeiten")
        check(await wawi.locator(".task:has-text('abzeichnen') >> text=Bearbeiten").count() == 1, "WaWi kann eigene Aufgaben bearbeiten")
        await wawi.screenshot(path='screenshot_v5_2.png', full_page=True)

        # ---------- 1./2. Erinnerung für Aufgaben; weg erst nach 'Erledigt' ----------
        await chef.evaluate("mutate(d=>{const x=d.tasks.find(t=>t.title.startsWith('Kühl')); x.createdAt-=3600000;})"); await chef.wait_for_timeout(300)
        await sync(wawi, chef)
        await wawi.evaluate("lsSet('fired','{}'); window.__plays=[]; checkReminders()"); await chef.evaluate("checkReminders()")
        rem = [n for n in await wawi.evaluate("notes") if n['title'].startswith('❗ Aufgabe: Kühl')]
        check(len(rem) == 1 and rem[0]['snd'] == 'signal', f"WaWi: Aufgaben-Erinnerung 15 Min. vorher mit Wichtig-Ton ({len(rem)})")
        check(not any(n['title'].startswith('❗ Aufgabe') for n in await chef.evaluate("notes")), "Chef-Büro bekommt keine Aufgaben-Erinnerung")
        before = await wawi.evaluate("attentionCount()")
        await wawi.click(".toast:has-text('Aufgabe: Kühl') >> text=Später"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate(f"notes.find(n=>n.id==='{rem[0]['id']}').read") is False, "'Später': Meldung bleibt offen")
        check(await wawi.evaluate("attentionCount()") == before and before == 2, f"Rote Zahl bleibt ({before} offene Aufgaben)")
        await wawi.evaluate(f"window.__plays=[]; notes.find(n=>n.id==='{rem[0]['id']}').ts -= 61000; ringAgain()")
        check(['rem', 'signal'] in await wawi.evaluate("window.__plays"), "Klingelt nach 1 Minute erneut (Wichtig-Ton)")
        await wawi.click("button:text-is('Alle gelesen')") if await wawi.is_visible("button:text-is('Alle gelesen')") else None
        await wawi.evaluate("toggleNotes(); document.querySelector('#npanel button').click(); toggleNotes()")
        check(await wawi.evaluate(f"notes.find(n=>n.id==='{rem[0]['id']}').read") is False, "'Alle gelesen' lässt offene Aufgaben stehen")
        await wawi.click(".task:has-text('Kühl') >> text=✓ Erledigt"); await wawi.fill("#dName", "MK")
        await wawi.click("text=Als erledigt markieren"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"notes.filter(n=>n.ref&&n.ref.id==='{rem[0]['ref']['id']}').every(n=>n.read)"), "Nach 'Erledigt': alle Meldungen zur Aufgabe weg")
        check(await wawi.locator(".toast:has-text('Kühl')").count() == 0, "… auch das Hinweisfenster")
        check(await wawi.evaluate("attentionCount()") == 1, "Rote Zahl sinkt auf 1")
        await sync(chef)
        check('Aufgabe erledigt ✓' in await chef.evaluate("notes.map(n=>n.title)"), "Chef: 'Aufgabe erledigt ✓'")

        # Überfällige Aufgabe: jeden Morgen erneut (nur prüfbar ab 8 Uhr)
        await chef.evaluate("mutate(d=>{d.tasks.push({id:'ueber1',title:'Rechnung ablegen',due:isoFromDnum(dnum(today())-2),status:'offen',prio:'normal',createdAt:Date.now()-5*864e5,createdBy:'Chef-Büro',createdByRole:'chef',updatedAt:Date.now()-5*864e5})})")
        await chef.wait_for_timeout(300); await sync(wawi)
        await wawi.evaluate("checkReminders()")
        hour = await wawi.evaluate("new Date().getHours()")
        if hour >= 8:
            ov = [n for n in await wawi.evaluate("notes") if 'Rechnung ablegen' in n['title'] and n['kind'] == 'rem']
            check(len(ov) == 1 and 'Überfällig' in ov[0]['text'] and ov[0]['snd'] == 'marimba', "Überfällige Aufgabe: Erinnerung mit Aufgaben-Ton")
            await wawi.evaluate("checkReminders()")
            check(len([n for n in await wawi.evaluate("notes") if 'Rechnung ablegen' in n['title'] and n['kind'] == 'rem']) == 1, "… nur einmal pro Tag")
        else:
            print('(übersprungen: Überfällig-Erinnerung erst ab 8 Uhr)')

        # ---------- 3. Termine abhaken ----------
        await chef.click(".tab[data-view=cal]"); await chef.evaluate(f"selDay='{today}'; render()")
        async def new_event(title, mins, rem='15', rec=None, prio=False):
            await chef.dispatch_event("text=+ Termin eintragen", "click"); await chef.fill("#evTitle", title)  # dispatch: die Erinnerung des vorigen Termins (seit 7.1 sofort da) darf davor liegen
            await chef.fill("#evStart", await chef.evaluate(TIME_IN + f"({mins})")); await chef.select_option("#evRem", rem)
            if rec: await chef.select_option("#rType", rec)
            if prio: await chef.check("#evPrio")
            await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(450)
        await new_event("Außendienst Firma X", 10)
        await new_event("Botendienst-Tour", 12)
        await new_event("Teambesprechung", 10, rec='day', prio=True)
        # 'Botendienst-Tour' schon VOR der Erinnerung abhaken (am Chef-PC)
        await chef.dispatch_event(".ev:has-text('Botendienst-Tour') .evdone input", "click"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("!!evDone(data.events.find(e=>e.title==='Botendienst-Tour'), today())"), "Termin vor Beginn abgehakt")
        check('✓ Erledigt – Chef-Büro' in await chef.inner_text(".ev:has-text('Botendienst-Tour')"), "Karte zeigt 'Erledigt – Chef-Büro'")
        await sync(wawi)
        await wawi.evaluate("window.__plays=[]"); await wawi.evaluate("checkReminders()")
        wt = [n['title'] for n in await wawi.evaluate("notes") if n['kind'] == 'rem']
        check('Außendienst Firma X' in wt and not any('Botendienst' in x for x in wt), f"Abgehakter Termin: keine Erinnerung ({wt})")
        aus = [n for n in await wawi.evaluate("notes") if n['title'] == 'Außendienst Firma X'][0]
        tb = [n for n in await wawi.evaluate("notes") if n['title'] == '❗ Teambesprechung'][0]
        check(aus['snd'] == 'glocke' and tb['snd'] == 'signal', f"Termin-Ton Glocke, wichtiger Termin Wecker ({aus['snd']}, {tb['snd']})")
        await wawi.screenshot(path='screenshot_v5_3.png')
        # Während der Erinnerung im Hinweisfenster abhaken
        await wawi.click(".toast:has-text('Außendienst') >> text=Abhaken"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate(f"notes.find(n=>n.id==='{aus['id']}').read") and await wawi.locator(".toast:has-text('Außendienst')").count() == 0, "Abhaken im Hinweisfenster: Meldung weg")
        await chef.evaluate("checkReminders()"); await sync(chef)
        cn = [n for n in await chef.evaluate("notes") if n['title'] == 'Außendienst Firma X']
        check(cn and all(n['read'] for n in cn), "Am anderen PC verschwindet die Erinnerung ebenfalls")
        await wawi.evaluate(f"window.__plays=[]; notes.forEach(n=>{{ if(!n.read && n.kind==='rem') n.ts-=61000 }}); ringAgain()")
        check(not any(x[1] == 'glocke' for x in await wawi.evaluate("window.__plays")), "Abgehakter Termin klingelt nicht nach")
        # Serie: nur der heutige Tag ist abgehakt
        await wawi.click(".tab[data-view=cal]"); await wawi.evaluate(f"selDay='{today}'; render()")
        await wawi.click(".ev:has-text('Teambesprechung') .evdone input"); await wawi.wait_for_timeout(500)
        tm = await wawi.evaluate("isoFromDnum(dnum(today())+1)")
        check(await wawi.evaluate(f"(()=>{{const e=data.events.find(e=>e.title==='Teambesprechung');return [!!evDone(e,today()), !!evDone(e,'{tm}'), occursOn(e,'{tm}')]}})()") == [True, False, True], "Täglicher Termin: nur heute abgehakt, morgen wieder offen")
        # Haken wieder entfernen
        await wawi.click(".ev:has-text('Teambesprechung') .evdone input"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("!evDone(data.events.find(e=>e.title==='Teambesprechung'), today())"), "Haken lässt sich wieder entfernen")
        check(await wawi.locator(".chip.done").count() >= 1, "Kalender zeigt abgehakte Termine durchgestrichen")
        await wawi.screenshot(path='screenshot_v5_4.png', full_page=True)

        # ---------- Eingaben gehen beim automatischen Neuzeichnen nicht verloren ----------
        await wawi.click(".tab[data-view=tasks]"); await wawi.wait_for_timeout(200)
        await wawi.click("#wNew summary"); await wawi.fill("#wTitle", "halb getippt")
        await chef.click(".tab[data-view=tasks]"); await chef.fill("#nTitle", "Noch eine"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await sync(wawi)
        check(await wawi.input_value("#wTitle") == 'halb getippt' and await wawi.evaluate("document.getElementById('wNew').open"), "Getippter Text bleibt beim Aktualisieren stehen")

        # ---------- Ältere Daten (ohne neue Felder) funktionieren ----------
        await chef.evaluate("mutate(d=>{d.tasks.push({id:'alt1',title:'Alte Aufgabe',due:'',status:'offen',prio:'normal',createdAt:Date.now(),createdBy:'Chef-Büro',updatedAt:Date.now()})})"); await chef.wait_for_timeout(300)
        await sync(wawi)
        check(await wawi.locator(".task:has-text('Alte Aufgabe')").count() == 1, "Aufgaben aus älteren Versionen werden angezeigt")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
