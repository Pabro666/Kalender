"""Test Version 7: Kalenderwochen, „Wichtig“ automatisch, Arbeitsplätze HV/Backoffice, Ziel-Arbeitsplatz (for),
Reiter „Arbeitsbereiche“ (Zeiträume, Abhaken mit Kürzel, im Voraus, Monats-Zuteilung, Tagesplan, Import).
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/).
Die Testdaten enthalten bewusst nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright

# Simulierter Ordner X: – derselbe wie in test_version6.py
FAKE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_version6.py'), encoding='utf-8').read().split('FAKE = """')[1].split('"""')[0]

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

CHROME = os.environ.get('CHROME') or None

IMPORT = {
  "type": "luisen-arbeitsbereiche", "version": 1, "name": "Arbeitsbereiche", "hour": 8,
  "people": [{"name": "Anna", "short": "AN"}, {"name": "Bert", "short": "BE"}, {"name": "Cleo", "short": "CL"}, {"name": "Dora", "short": "DO"}],
  "groups": ["A", "B", "C"], "rotCycle": 3,
  "rot": {"A": ["Anna", "Bert", "Cleo"] * 4, "B": ["Bert", "Cleo", "Anna"] * 4, "C": ["Cleo", "Anna", "Bert"] * 4},
  "notes": "Bei Abwesenheit: Retouren bearbeiten.",
  "items": [
    {"id": "t-woche", "title": "Ordner prüfen", "short": "Einmal pro Woche den Ordner prüfen.", "desc": "Genaue Anleitung: Schritt 1 … Schritt 2 …", "freq": "weekly", "assign": "group", "group": "A", "mins": "10 min", "no": "4"},
    {"id": "t-schild", "title": "Schild wechseln", "short": "Montags.", "freq": "weekly", "day": 0, "assign": "group", "group": "C"},
    {"id": "t-miSa", "title": "Anzeigen checken", "freq": "wdays", "days": [2, 5], "assign": "group", "group": "C"},
    {"id": "t-monat", "title": "Vermietung checken", "freq": "monthly", "win": "w3", "assign": "group", "group": "B"},
    {"id": "t-ende", "title": "Rezepte einfordern", "freq": "monthly", "win": "end", "assign": "person", "person": "Dora"},
    {"id": "t-halb", "title": "Zeitungen", "freq": "half", "assign": "none"},
    {"id": "t-taeglich", "title": "Tagesdienst", "freq": "daily", "days": [0, 1, 2, 3, 4], "assign": "plan",
     "plan": {"odd": [["Anna", "Bert"]] * 5, "even": [["Cleo", "Cleo"], ["Dora", "-"], ["Bert", "Anna"], ["Cleo", ""], ["Anna", "Anna"]]}},
    {"id": "t-bedarf", "title": "Substanzen prüfen", "freq": "need", "assign": "group", "group": "B"},
    {"id": "t-<böse>", "title": "<b>Fett?</b>", "freq": "quatsch", "assign": "group", "group": "A"}
  ]
}

async def open_pc(b, origin, roleName, errs, perm=True):
    c = await b.new_context(viewport={'width': 1300, 'height': 950}, locale='de-DE', timezone_id='Europe/Berlin', accept_downloads=True)
    if perm: await c.grant_permissions(['notifications'], origin=origin)
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.add_init_script("""window.__notifs=[]; const N=window.Notification; if (N) { window.Notification=function(t,o){ window.__notifs.push({title:t}); return {close(){}}; };
      Object.defineProperty(window.Notification,'permission',{get:()=>N.permission}); window.Notification.requestPermission=N.requestPermission.bind(N); }""")
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    n = await pg.locator(".choice button").count()
    if roleName == 'Chef-Büro': check(n == 4, f"Auswahl zeigt 4 Arbeitsplätze ({n})")
    await pg.click(f".choice button:has-text('{roleName}')"); await pg.wait_for_timeout(450)
    check(await pg.evaluate("document.getElementById('dlg').open && document.getElementById('dlgH').textContent") == 'Willkommen!', f"{roleName}: Begrüßung")
    await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('notifHintOff','1'); updateNotifHint(); 0")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ntOpen','1')")
    return pg

async def sync(*pgs):
    for pg in pgs:
        await pg.evaluate("reload(true)"); await pg.wait_for_timeout(450)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)

        # ---------- Arbeitsplätze ----------
        check(await hv.evaluate("[role, worker(), ROLES[role]]") == ['hv', True, 'HV'], "Dritter PC ist 'HV' und verhält sich wie ein Mitarbeiter-Arbeitsplatz")
        check(await hv.inner_text("#roleLbl") == 'HV', "Kopfzeile zeigt 'HV'")
        check(await hv.evaluate("NTYPES.map(t=>pref('n_'+t[0])).join()") == await wawi.evaluate("NTYPES.map(t=>pref('n_'+t[0])).join()"), "HV hat dieselben Meldungs-Voreinstellungen wie die Warenwirtschaft")
        check(await hv.evaluate("pref('allTasks')") == 'aus' and await chef.evaluate("pref('allTasks')") == 'aus', "'Aufgaben für andere melden': ab Werk überall aus (auch Chef-Büro)")

        # ---------- Kalenderwochen ----------
        kw = await chef.evaluate("isoWeek(today())")
        check(await chef.inner_text("#kwLbl") == f"KW {kw}", f"Kopfzeile zeigt die aktuelle KW ({kw})")
        await chef.click(".tab[data-view=cal]"); await chef.evaluate("calMonth=new Date(2026,11,1); selDay='2026-12-16'; calMode='month'; render()")
        kws = await chef.locator(".cal .kwcell").all_inner_texts()
        check(kws == ['KW 49', 'KW 50', 'KW 51', 'KW 52', 'KW 53'], f"Monat Dezember 2026: KW-Spalte {kws}")
        check('KW 49–53' in await chef.inner_text(".cal-head h2"), "Monatsüberschrift zeigt KW 49–53")
        check('KW 51' in await chef.inner_text("#dayCard h2"), "Tagesansicht zeigt 'KW 51'")
        await chef.evaluate("lsSet('kw','aus'); render()")
        check(await chef.locator(".cal .kwcell").count() == 0, "KW-Spalte abschaltbar")
        await chef.evaluate("lsSet('kw',null); calMode='list'; render()")
        await chef.evaluate("holiday=(()=>({n:'X',spec:false})); render()")  # jeder Tag sichtbar
        agkw = await chef.locator(".agkw").count()
        check(agkw >= 5, f"Liste 'Nächste 30 Tage' mit KW-Überschriften ({agkw})")
        await chef.evaluate("calMode='month'; render()")

        # ---------- „Wichtig“ automatisch ----------
        await chef.click(".tab[data-view=cal]")
        await chef.fill("#nTitle", "Lieferung WICHTIG prüfen"); await chef.dispatch_event("#nTitle", "input")
        check(await chef.input_value("#nPrio") == 'hoch', "Beim Tippen von 'WICHTIG' springt die Wichtigkeit sofort auf ❗ Wichtig")
        await chef.select_option("#nPrio", "normal")
        await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.tasks.find(t=>t.title==='Lieferung WICHTIG prüfen').prio") == 'hoch', "Gespeichert als wichtig (auch wenn die Auswahl zurückgestellt wurde)")
        await chef.fill("#nTitle", "Das ist unwichtig"); await chef.fill("#nDesc", "sehr wichtige Sache"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.tasks.find(t=>t.title==='Das ist unwichtig').prio") == 'hoch', "'wichtige' in der Beschreibung zählt")
        await chef.fill("#nTitle", "Ganz unwichtig"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.tasks.find(t=>t.title==='Ganz unwichtig').prio") == 'normal', "'unwichtig' zählt nicht")
        check(await chef.evaluate("isHigh({title:'Wichtig: alter Eintrag', prio:'normal'})"), "Auch vorhandene Einträge mit 'Wichtig' gelten als wichtig")
        check(await chef.locator(".task.hoch:has-text('Lieferung WICHTIG prüfen')").count() == 1, "Aufgabe ist rot markiert")
        await chef.evaluate("setShared('autoWichtigOff', true)"); await chef.wait_for_timeout(300)
        check(not await chef.evaluate("isHigh({title:'Wichtig: x', prio:'normal'})"), "Automatik in den Einstellungen abschaltbar")
        await chef.evaluate("setShared('autoWichtigOff', false)"); await chef.wait_for_timeout(300)
        await chef.click(".tab[data-view=cal]"); await chef.click("text=+ Termin eintragen")
        await chef.fill("#evTitle", "Besprechung"); await chef.fill("#evNote", "Wichtig: Unterlagen mitbringen"); await chef.dispatch_event("#evNote", "input")
        check(await chef.is_checked("#evPrio"), "Termin: Notiz mit 'Wichtig' hakt ❗ Wichtig an")
        await chef.click("#dlgF >> text=Abbrechen")

        # ---------- Ziel-Arbeitsplatz ----------
        await chef.click(".tab[data-view=cal]")
        await chef.fill("#nTitle", "Nur für HV")
        await chef.click("#nFor label:has-text('HV')")
        check(not await chef.is_checked("#nFor input[value='']"), "Arbeitsplatz anklicken nimmt 'Alle' weg")
        await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("JSON.stringify(data.tasks.find(t=>t.title==='Nur für HV').for)") == '["hv"]', "Aufgabe gespeichert mit for = ['hv']")
        check(await chef.is_checked("#nFor input[value='']"), "Formular steht danach wieder auf 'Alle Arbeitsplätze'")
        check(await chef.locator(".task:has-text('Nur für HV') .b-for").count() == 1, "Chef sieht 'für HV' an der Aufgabe")
        await wawi.evaluate("window.__notifs=[]; 0"); await hv.evaluate("window.__notifs=[]; 0")
        await sync(wawi, hv)
        wn = [n['title'] for n in await wawi.evaluate("notes")]
        check(not any('Nur für HV' in (n.get('text') or '') for n in await wawi.evaluate("notes")), f"Warenwirtschaft wird zur HV-Aufgabe NICHT benachrichtigt")
        check(any('Nur für HV' in (n.get('text') or '') for n in await hv.evaluate("notes")), "HV wird benachrichtigt")
        await wawi.click(".tab[data-view=cal]")
        check(await wawi.locator(".card:has(h2:has-text('Für andere Arbeitsplätze')) .task.notme:has-text('Nur für HV')").count() == 1, "Warenwirtschaft sieht die HV-Aufgabe ausgegraut unter 'Für andere Arbeitsplätze'")
        check(await wawi.evaluate("data.tasks.find(t=>t.title==='Nur für HV').seenAt") in (None, 0), "Nicht als 'gesehen' markiert, nur weil die WaWi sie sieht")
        await hv.click(".tab[data-view=cal]"); await hv.wait_for_timeout(300)
        check(await hv.locator(".task:not(.notme):has-text('Nur für HV')").count() == 1, "HV sieht sie normal in den offenen Aufgaben")
        cw = await wawi.inner_text("#cntOpen"); ch = await hv.inner_text("#cntOpen")
        check(int(ch) == int(cw) + 1, f"Zähler am Reiter: HV {ch}, WaWi {cw}")
        # Termin nur für die Warenwirtschaft, mit Erinnerung
        today = await chef.evaluate("today()")
        await chef.evaluate(f"""mutate(d=>d.events.push({{id:'evw', title:'Außendienst WaWi', date:'{today}', allDay:false, start:'23:58', end:'', remind:1440, rec:{{freq:'none'}}, color:'blau', prio:'normal', for:['wawi'], createdBy:'Chef-Büro', createdAt:Date.now(), updatedAt:Date.now()}}))"""); await chef.wait_for_timeout(300)
        await sync(wawi, hv)
        await wawi.evaluate("checkReminders()"); await hv.evaluate("checkReminders()")
        check(any(n['title'] == 'Außendienst WaWi' for n in await wawi.evaluate("notes")), "Termin für WaWi: WaWi bekommt die Erinnerung")
        check(not any('Außendienst WaWi' in n['title'] + (n.get('text') or '') for n in await hv.evaluate("notes")), "HV bekommt weder Meldung noch Erinnerung")
        await hv.click(".tab[data-view=cal]"); await hv.evaluate(f"selDay='{today}'; calMonth=firstOfMonth(new Date()); calMode='month'; render()")
        check(await hv.locator(".chip.notme:has-text('Außendienst WaWi')").count() == 1 and await hv.locator(".ev.notme:has-text('Außendienst WaWi')").count() == 1, "HV sieht den Termin ausgegraut im Kalender")
        await hv.screenshot(path='screenshot_v7_1_kalender_hv.png')

        # ---------- Arbeitsbereiche: Einlesen ----------
        await chef.click(".tab[data-view=areas]")
        check('Noch keine Aufgaben' in await chef.inner_text("#app"), "Leere Arbeitsbereiche erklären, was zu tun ist")
        await chef.evaluate(f"arImportData({json.dumps(IMPORT)}, 'test.json')")
        check('9 Aufgaben' in await chef.inner_text("#dlgB"), "Einlese-Dialog zeigt die Anzahl")
        await chef.click("#dlgF >> text=Einlesen"); await chef.wait_for_timeout(800)
        a = await chef.evaluate("A()")
        check(len(a['items']) == 9 and len(a['people']) == 4, f"Eingelesen: {len(a['items'])} Aufgaben, {len(a['people'])} Mitarbeiter")
        bad = [x for x in a['items'] if x['title'] == '<b>Fett?</b>'][0]
        check(bad['id'] == 't-bse' and bad['freq'] == 'weekly', f"Unsaubere Werte werden bereinigt ({bad['id']}, {bad['freq']})")
        check(await chef.locator(".ai b:text('Fett?')").count() == 0, "HTML in Titeln wird nicht ausgeführt")
        bk = await chef.evaluate("(async()=> (await listBackups()).map(b=>b.kind))()")
        check('Stand vor einem Import' in bk, "Vor dem Einlesen wurde eine Sicherungskopie angelegt")

        # ---------- Zeiträume ----------
        P = lambda it, iso: chef.evaluate(f"(()=>{{const p=arPeriod(arItem('{it}'),'{iso}'); return [p.key,p.start,p.end];}})()")
        check(await P('t-woche', '2026-12-17') == ['W2026-51', '2026-12-14', '2026-12-20'], "Wöchentlich: Zeitraum = KW (Mo–So)")
        check(await P('t-woche', '2027-01-01') == ['W2026-53', '2026-12-28', '2027-01-03'], "KW 53 über den Jahreswechsel")
        check(await P('t-halb', '2026-12-14') == ['H2026-12-1', '2026-12-01', '2026-12-14'] and await P('t-halb', '2026-12-15') == ['H2026-12-2', '2026-12-15', '2026-12-31'], "Halbmonatlich: 1.–14. und 15.–Monatsende")
        check(await P('t-monat', '2027-02-10') == ['M2027-02', '2027-02-01', '2027-02-28'], "Monatlich: ganzer Monat")
        check(await P('t-miSa', '2026-12-19') == ['D2026-12-19', '2026-12-19', '2026-12-22'] and await P('t-miSa', '2026-12-21') == ['D2026-12-19', '2026-12-19', '2026-12-22'], "Mi + Sa: Samstag gilt bis Dienstag")
        check(await P('t-taeglich', '2026-12-20') == ['D2026-12-18', '2026-12-18', '2026-12-20'], "Täglich Mo–Fr: am Sonntag gilt noch der Freitag")
        check(await chef.evaluate("[arRef(new Date('2026-12-21T07:59').getTime()), arRef(new Date('2026-12-21T08:00').getTime())]") == ['2026-12-20', '2026-12-21'], "Neuer Zeitraum beginnt um 8 Uhr (vorher gilt noch der alte)")
        S = lambda it, iso: chef.evaluate(f"arState(arItem('{it}'),'{iso}').st")
        check(await chef.evaluate("(()=>{const it={...arItem('t-monat'), createdAt:new Date('2026-12-23T12:00').getTime()}; return arState(it,'2026-12-25').st;})()") == 'now', "Erst nach dem Zeitfenster eingelesen: nicht gleich 'überfällig'")
        await chef.evaluate("arMut(a=>a.items.forEach(x=>x.createdAt=0))"); await chef.wait_for_timeout(300)
        check([await S('t-monat', d) for d in ('2026-12-05', '2026-12-16', '2026-12-25')] == ['later', 'now', 'late'], "'3. Woche': vorher 'ab …', dann 'jetzt dran', danach 'überfällig'")
        check([await S('t-ende', d) for d in ('2026-12-28', '2026-12-29')] == ['later', 'now'], "'Monatsende' = letzte 3 Tage")
        check([await S('t-schild', d) for d in ('2026-12-14', '2026-12-18')] == ['now', 'now'], "Wöchentlich 'am Montag': ab Montag dran")

        # ---------- Wer ist zuständig? ----------
        W = lambda it, iso: chef.evaluate(f"arWho(arItem('{it}'), arPeriod(arItem('{it}'),'{iso}'))")
        check([await W('t-woche', d) for d in ('2026-01-10', '2026-02-10', '2026-03-10', '2026-04-10', '2026-12-10')] == ['Anna', 'Bert', 'Cleo', 'Anna', 'Cleo'], "Gruppe A wechselt monatlich wie in der Excel (3-Monats-Rhythmus)")
        check(await W('t-ende', '2026-12-10') == 'Dora', "Feste Person")
        check(await W('t-taeglich', '2026-12-14') == 'Cleo' and await W('t-taeglich', '2026-12-15') == 'Dora (vormittags)' and await W('t-taeglich', '2026-12-16') == 'Bert (vormittags), Anna (nachmittags)', "Tagesplan gerader Monat (Dezember)")
        check(await W('t-taeglich', '2027-01-13') == 'Anna (vormittags), Bert (nachmittags)', "Tagesplan ungerader Monat (Januar)")

        # ---------- Anzeige & Abhaken ----------
        await chef.evaluate("arMut(a=>{ a.hour = 0; })"); await chef.wait_for_timeout(300)   # Test unabhängig von der Uhrzeit
        await sync(wawi)
        await wawi.click(".tab[data-view=areas]"); await wawi.wait_for_timeout(300)
        check(await wawi.inner_text("#tabAreasN") == 'Arbeitsbereiche', "Reiter 'Arbeitsbereiche' neben dem Kalender")
        check(await wawi.locator(".ar-sumc").count() >= 3 and await wawi.locator(".ar-sec").count() >= 5, "Übersicht mit Fortschritt je Zeitraum und Abschnitten")
        card = ".ai[data-ar='t-woche']"
        check('Zu bearbeiten durch:' in await wawi.inner_text(card), "Karte zeigt 'Zu bearbeiten durch'")
        check(await wawi.locator(card + " .more").count() == 0, "Volle Anleitung zuerst verborgen")
        await wawi.click(card + " >> text=Genauere Informationen")
        check('Schritt 2' in await wawi.inner_text(card + " .more"), "Klick auf 'Genauere Informationen' zeigt die volle Anleitung")
        check(await wawi.locator(".ai button:has-text('Bearbeiten')").count() == 0, "Mitarbeiter-PC: keine Bearbeiten-Knöpfe")
        await wawi.click(card + " .ckbtn"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#dlgB .kz button").count() == 4, "Abhaken: Kürzel-Knöpfe aller Mitarbeiter")
        await wawi.click("#dlgB .kz button:has-text('BE')"); await wawi.wait_for_timeout(500)
        key = await wawi.evaluate("'t-woche|'+arPeriod(arItem('t-woche'), arRef()).key")
        d = await wawi.evaluate(f"A().done['{key}']")
        check(d and d['by'] == 'BE', f"Abgehakt mit Kürzel BE ({key})")
        check(await wawi.locator(card + ".done").count() == 0 and await wawi.locator(card).count() == 0, "Ansicht 'Noch offen': erledigte Aufgabe verschwindet")
        await wawi.click(".sub button:has-text('Erledigt')")
        check(await wawi.locator(card + ".done").count() == 1 and 'BE' in await wawi.inner_text(card), "… und steht unter 'Erledigt' mit Kürzel")
        nxt = await wawi.evaluate("(()=>{const it=arItem('t-woche'), p=arPeriod(it, arRef()); return arState(it, arNext(it,p).start).st;})()")
        check(nxt != 'done', "Im nächsten Zeitraum ist sie wieder offen")
        # Zurücknehmen
        await wawi.click(card + " .ckbtn"); await wawi.click("#dlgF >> text=Ja, wieder öffnen"); await wawi.wait_for_timeout(500)
        check(not await wawi.evaluate(f"A().done['{key}']"), "Abhaken lässt sich zurücknehmen")
        # Ohne Kürzel
        await wawi.click(".sub button:has-text('Noch offen')")
        await wawi.click(".ai[data-ar='t-halb'] .ckbtn"); await wawi.click("#dlgF >> text=Ohne Kürzel abhaken"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("arState(arItem('t-halb')).st") == 'done', "Abhaken ohne Kürzel geht auch")
        # Im Voraus
        await wawi.click(".ai[data-ar='t-woche'] >> text=Im Voraus abhaken")
        await wawi.check("#ah0"); await wawi.fill("#kzIn", "AN"); await wawi.click("#dlgF >> text=Speichern"); await wawi.wait_for_timeout(500)
        nk = await wawi.evaluate("(()=>{const it=arItem('t-woche'); return arNext(it, arPeriod(it, arRef()));})()")
        nd = await wawi.evaluate(f"A().done['t-woche|{nk['key']}']")
        check(nd and nd['by'] == 'AN' and nd.get('ahead') == 1, f"Im Voraus für {nk['label']} abgehakt")
        check(await wawi.evaluate(f"arState(arItem('t-woche'), '{nk['start']}').st") == 'done', "… erscheint dort gleich als erledigt")
        check('schon erledigt' in await wawi.inner_text(".ai[data-ar='t-woche']"), "Karte zeigt '⏭ … schon erledigt'")
        # Bei Bedarf
        await wawi.click(".ai[data-ar='t-bedarf'] .ckbtn"); await wawi.fill("#kzIn", "CL"); await wawi.click("#dlgF >> text=✓ Abhaken"); await wawi.wait_for_timeout(500)
        check('Zuletzt erledigt von CL' in await wawi.inner_text(".ai[data-ar='t-bedarf']"), "'Bei Bedarf': zeigt, wann zuletzt erledigt")
        # Person-Filter
        await wawi.select_option("#arWhoSel", "Dora"); await wawi.wait_for_timeout(300)
        ids = await wawi.evaluate("[...document.querySelectorAll('.ai')].map(e=>e.dataset.ar)")
        check('t-ende' in ids and 't-woche' not in ids, f"Filter 'Nur Dora' zeigt nur Doras Aufgaben {ids}")
        await wawi.select_option("#arWhoSel", ""); await wawi.wait_for_timeout(200)
        cnt = await wawi.inner_text("#cntAreas")
        check(cnt.isdigit() and int(cnt) == await wawi.evaluate("arDueCount()"), f"Zahl am Reiter = offene, fällige Aufgaben ({cnt})")
        await wawi.click(".sub button:has-text('Alle')"); await wawi.wait_for_timeout(200)
        await wawi.screenshot(path='screenshot_v7_2_arbeitsbereiche.png', full_page=True)

        # Andere PCs sehen das Abhaken
        await sync(hv)
        check(await hv.evaluate("arState(arItem('t-halb')).st") == 'done', "HV sieht das Abhaken der Warenwirtschaft")

        # ---------- Meldung zu Beginn eines Zeitraums ----------
        await hv.evaluate("lsSet('fired','{}'); notes=[]; saveNotes(); checkReminders()")
        hn = [n for n in await hv.evaluate("notes") if 'Arbeitsbereiche' in n['title']]
        check(len(hn) == 1 and 'Tagesdienst' in hn[0]['text'], f"Mitarbeiter-PC: Meldung 'Aufgaben stehen an' ({hn[0]['title'] if hn else '-'})")
        await chef.evaluate("lsSet('fired','{}'); notes=[]; saveNotes(); checkReminders()")
        check(not any('Arbeitsbereiche' in n['title'] for n in await chef.evaluate("notes")), "Chef-Büro: standardmäßig keine Arbeitsbereich-Meldung")

        # ---------- Einrichten (Chef) ----------
        await chef.click("#gearBtn"); await chef.click(".set-nav button[data-sec=areas]"); await chef.wait_for_timeout(200)
        check(await chef.locator("#setBody table.rot tr").count() >= 4, "Einstellungen: Monats-Zuteilung als Tabelle")
        await chef.screenshot(path='screenshot_v7_3_einrichten.png', full_page=True)
        # Zuteilung ändern: Zeile 3 (Mär/Jun/Sep/Dez), Gruppe A
        await chef.evaluate("arRot(0, 2, 'Dora')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[0,1,2,3,4,5,6,7,8,9,10,11].map(i=>A().rot.A[i]).join()") == 'Anna,Bert,Dora,Anna,Bert,Dora,Anna,Bert,Dora,Anna,Bert,Dora', "Zuteilung im 3-Monats-Rhythmus ändert alle 4 Monate der Zeile")
        await chef.evaluate("arMut(a=>{a.rotCycle=12})"); await chef.wait_for_timeout(300)
        await chef.evaluate("arRot(0, 11, 'Cleo')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("A().rot.A[11] + A().rot.A[8]") == 'CleoDora', "Rhythmus 'jeden Monat einzeln' ändert nur einen Monat")
        # Name ändern -> auch Zuteilung & Tagesplan
        i = await chef.evaluate("A().people.findIndex(p=>p.name==='Dora')")
        await chef.evaluate(f"arPerson({i}, 'name', 'Doris')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("A().rot.A.includes('Doris') && !A().rot.A.includes('Dora') && arItem('t-ende').person==='Doris' && arItem('t-taeglich').plan.even[1][0]==='Doris'"), "Umbenennen ändert Zuteilung, feste Person und Tagesplan mit")
        # Neue Aufgabe anlegen
        await chef.click("#setBody >> text=+ Neue Aufgabe")
        await chef.fill("#arT", "Kühlschränke sortieren"); await chef.fill("#arS", "Einmal pro Woche."); await chef.select_option("#arF", "weekly"); await chef.select_option("#arA", "person"); await chef.fill("#arP", "Bert")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        try: await chef.wait_for_function("A().items.some(x=>x.title==='Kühlschränke sortieren')", timeout=5000)
        except Exception: pass
        check(await chef.evaluate("A().items.some(x=>x.title==='Kühlschränke sortieren' && x.assign==='person' && x.person==='Bert' && x.freq==='weekly')"), "Chef legt eine neue Arbeitsbereich-Aufgabe an")
        # Reihenfolge
        first = await chef.evaluate("Object.entries(arNums()).find(([id,n]) => n===1 && A().items.filter(x=>!x.off && arSecKey(x)===arSecKey(arItem(id))).length>1)[0]")
        await chef.evaluate(f"arMove('{first}', 1)"); await chef.wait_for_timeout(400)
        check(await chef.evaluate(f"arNums()['{first}']") == 2, "Reihenfolge mit ▲▼ änderbar")
        # Reiter umbenennen
        await chef.fill("#arNameIn", "Daueraufgaben"); await chef.click("#arNameIn + button"); await chef.wait_for_timeout(400)
        await sync(wawi)
        check(await wawi.inner_text("#tabAreasN") == 'Daueraufgaben', "Chef benennt den Reiter um – gilt an allen PCs")
        # Pausieren
        await chef.evaluate("arMut(a=>{ a.items.find(x=>x.id==='t-halb').off = true; })"); await chef.wait_for_timeout(300)
        await sync(wawi); await wawi.click(".tab[data-view=areas]")
        check(await wawi.locator(".ai[data-ar='t-halb']").count() == 0, "Pausierte Aufgabe erscheint nicht")
        # Nicht-Chef kann nicht einrichten
        await wawi.click("#gearBtn"); await wawi.click(".set-nav button[data-sec=areas]")
        check('richtet das Chef-Büro ein' in await wawi.inner_text("#setBody") and await wawi.locator("#setBody table.rot").count() == 0, "Mitarbeiter-PC: Einrichten nur im Chef-Büro")
        # Erneutes Einlesen (Ersetzen) behält Abgehaktes
        await chef.evaluate(f"arImportData({json.dumps(IMPORT)}, 'test.json')"); await chef.click("#dlgF >> text=Alles ersetzen"); await chef.wait_for_timeout(800)
        check(await chef.evaluate(f"!!A().done['t-woche|{nk['key']}'] && !A().items.some(x=>x.title==='Kühlschränke sortieren')"), "Erneutes Einlesen (Ersetzen) behält Abgehaktes")
        await chef.evaluate(f"arImportData({{...{json.dumps(IMPORT)}, items:[{{id:'neu1', title:'Ganz neu', freq:'monthly'}}]}}, 'x.json')"); await chef.click("#dlgF >> text=Nur ergänzen"); await chef.wait_for_timeout(800)
        check(await chef.evaluate("A().items.length") == 10, "'Nur ergänzen' fügt hinzu, ohne zu löschen")

        # ---------- Termin-Erinnerung (7.1): sofort nach dem Speichern, und neu nach Verschieben ----------
        await chef.click(".tab[data-view=cal]")
        hm = lambda m: chef.evaluate(f"(()=>{{const d=new Date(Date.now()+{m}*60000); return pad(d.getHours())+':'+pad(d.getMinutes());}})()")
        cnt = "notes.filter(n=>JSON.stringify(n).includes('Probetermin')).length"
        if await chef.evaluate("new Date(Date.now()+20*60000).getDate()===new Date().getDate()"):
            await chef.evaluate("addEvent(today())"); await chef.fill("#evTitle", "Probetermin"); await chef.fill("#evStart", await hm(10)); await chef.select_option("#evRem", "15")
            await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(700)   # KEIN checkReminders() von Hand
            check(await chef.evaluate(cnt) == 1, "Termin in 10 Min. (Erinnerung 15 Min. vorher): Erinnerung kommt sofort nach dem Speichern")
            check('Erinnerung kommt sofort' in await chef.inner_text("#flash"), "Nach dem Speichern steht da, wann die Erinnerung kommt")
            await chef.evaluate("editEvent(data.events.find(e=>e.title==='Probetermin').id)"); await chef.fill("#evStart", await hm(1))
            await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(700)
            check(await chef.evaluate(cnt) == 2, "Termin auf 'in 1 Minute' verschoben: Erinnerung kommt erneut")
            await chef.evaluate("checkReminders()"); await chef.wait_for_timeout(200)
            check(await chef.evaluate(cnt) == 2, "…aber nicht doppelt")
            await chef.evaluate("addEvent(today())"); await chef.fill("#evTitle", "Probe spät"); await chef.fill("#evStart", await hm(120)); await chef.select_option("#evRem", "15")
            await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(700)
            check('Erinnerung kommt heute um' in await chef.inner_text("#flash"), f"Späterer Termin: Uhrzeit der Erinnerung wird genannt ({await chef.inner_text('#flash')})")
            # alter Schlüssel (Version 7.0) verhindert keine Erinnerung, wenn der Termin danach geändert wurde
            check(await chef.evaluate("(()=>{const e=data.events.find(e=>e.title==='Probetermin'); const f=JSON.parse(lsGet('fired')||'{}'); return Object.keys(f).some(k=>k.startsWith(e.id+'|'+today()+'|'));})()"), "Erinnerungs-Merker enthält die Uhrzeit")
        else:
            print('  (Erinnerungs-Test übersprungen: kurz vor Mitternacht)')

        # ---------- Version 7.2: Vorschlag Datum/Uhrzeit, „genau zum Zeitpunkt“, Chef hakt ab, Arbeitsplatz schnell wechseln ----------
        await chef.click(".tab[data-view=cal]")
        exp = await chef.evaluate("autoDue()")
        check(await chef.input_value("#nDue") == exp['Due'] and await chef.input_value("#nTime") == exp['Time'], f"Neue Aufgabe: Datum heute und Uhrzeit in 15 Minuten vorausgefüllt ({exp})")
        check(await chef.input_value("#nRem") == '0' and 'Genau zum Aufgabenzeitpunkt' in await chef.inner_text("#nRem option[value='0']"), "Erinnerung: 'Genau zum Aufgabenzeitpunkt' ist vorgewählt")
        await chef.fill("#nTime", "17:45"); await chef.evaluate("render()")
        check(await chef.input_value("#nTime") == '17:45' and await chef.input_value("#nDue") == exp['Due'], "Selbst geänderte Uhrzeit bleibt beim Neuzeichnen erhalten")
        await chef.evaluate("window.__ad=autoDue; autoDue=(()=>({Due:'2031-01-02', Time:'09:09'})); refreshAutoDue()")
        check(await chef.input_value("#nTime") == '17:45' and await chef.input_value("#nDue") == '2031-01-02', "Nicht geänderte Vorschläge bleiben aktuell, geänderte nicht")
        await chef.fill("#nTitle", "Vorschlag-Aufgabe"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("(()=>{const t=data.tasks.find(t=>t.title==='Vorschlag-Aufgabe'); return [t.due,t.dueTime,t.remind]})()") == ['2031-01-02', '17:45', 0], "Aufgabe mit Datum, Uhrzeit und Erinnerung zum Zeitpunkt gespeichert")
        check(await chef.input_value("#nTime") == '09:09', "Nach dem Anlegen: Formular wieder mit aktuellem Vorschlag")
        check('Erinnerung' in await chef.inner_text("#flash"), f"Nach dem Speichern: Hinweis zur Erinnerung ({await chef.inner_text('#flash')})")
        await chef.evaluate("autoDue=window.__ad; resetAutoDue('n')")
        check('Genau zum Terminzeitpunkt' in await chef.evaluate("REMINDERS.find(r=>r[0]===0)[1]"), "Termine: Auswahl 'Genau zum Terminzeitpunkt'")
        # Chef-Büro hakt ab
        await chef.click(".tab[data-view=cal]")
        await chef.click("#tLater summary")   # ab 7.8: fällig 2031 → steht unter „Später fällig“
        await chef.click(".task:has-text('Vorschlag-Aufgabe') >> text=✓ Erledigt"); await chef.fill("#dName", "Chef"); await chef.click("#dlgF >> text=Als erledigt markieren"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.tasks.find(t=>t.title==='Vorschlag-Aufgabe').status") == 'erledigt', "Chef-Büro kann Aufgaben abhaken")
        # Erinnerung genau zum Aufgabenzeitpunkt (WaWi)
        if await wawi.evaluate("new Date(Date.now()+10*60000).getDate()===new Date().getDate()"):
            await sync(wawi); await wawi.click(".tab[data-view=cal]")
            t1 = await wawi.evaluate("(()=>{const d=new Date(Date.now()+60000); return pad(d.getHours())+':'+pad(d.getMinutes());})()")
            await wawi.fill("#wTitle", "Punkt-Aufgabe"); await wawi.fill("#wTime", t1); await wawi.click("button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(600)
            pc = "notes.filter(n=>n.kind==='rem' && n.title.includes('Punkt-Aufgabe')).length"
            check(await wawi.evaluate(pc) == 0, "Vor dem Aufgabenzeitpunkt: noch keine Erinnerung")
            await wawi.evaluate("(()=>{ const n=Date.now; Date.now=()=>n()+125000; checkReminders(); Date.now=n; })()")
            check(await wawi.evaluate(pc) == 1, "Zum Aufgabenzeitpunkt: Erinnerung kommt")
        # Arbeitsplatz schnell wechseln
        await hv.click("#roleBtn"); await hv.click("#dlg >> text=Backoffice"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("role") == 'backoffice' and await hv.inner_text("#roleLbl") == 'Backoffice', "Pfeil am Arbeitsplatz: schnell zu 'Backoffice' gewechselt")
        await hv.click("#roleBtn"); await hv.click("#dlg >> text=HV"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("role") == 'hv', "…und zurück zu 'HV'")

        # ---------- Version 7.3: Einstellungen → Installation und Initialisierung ----------
        await wawi.evaluate("openSettings('setup')"); await wawi.wait_for_timeout(300)
        check(await wawi.inner_text(".set-nav button >> nth=0") == '🛠️Installation und Initialisierung' or 'Installation und Initialisierung' in await wawi.inner_text(".set-nav button >> nth=0"), "Einstellungen: erster Bereich heißt 'Installation und Initialisierung'")
        txt = await wawi.inner_text("#setBody")
        check('Schritt 1: Programm herunterladen und installieren' in txt and 'Schritt 3: Windows-Benachrichtigungen erlauben' in txt, "Schritte 'Installieren' und 'Benachrichtigungen erlauben' vorhanden")
        check('Noch nicht als App installiert' in txt and 'Weg A' in txt and 'Weg C' in txt, "Nicht installiert: Anleitung mit drei Wegen")
        check(await wawi.locator(".stand .st.ok").count() >= 3, "Stand-Übersicht: Ordner, Arbeitsplatz und Edge-Erlaubnis mit grünem Haken")
        check(await wawi.locator("a[href='ms-settings:notifications']").count() == 1, "Knopf öffnet die Windows-Einstellungen für Benachrichtigungen")
        await wawi.evaluate("installEvt = { prompt(){ window.__prompted = 1; }, userChoice: Promise.resolve({outcome:'accepted'}) }; render()")
        await wawi.click("text=📥 Programm jetzt installieren"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("window.__prompted") == 1, "Knopf 'Programm jetzt installieren' startet die Edge-Installation")
        await wawi.click("#setup3 >> text=Nein"); await wawi.wait_for_timeout(200)
        check('nicht' in await wawi.inner_text("#setup3 .warn"), "Test-Meldung nicht gesehen: Hinweis zum Prüfen")
        await wawi.click("#setup3 >> button:text-is('Ja')"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#setup3 .warn").count() == 0 and 'funktioniert' in await wawi.inner_text("#setup3"), "Test-Meldung gesehen: grüner Haken")
        await wawi.screenshot(path='screenshot_v73_einrichtung.png', full_page=True)
        await wawi.evaluate("lsSet('welcome75', null); entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("document.getElementById('dlg').open && document.getElementById('dlgH').textContent") == 'Neu in Version 7.5', "Bisheriger PC ohne App: einmaliger Hinweis 'Neu in Version 7.5'")
        await wawi.click("#dlgF >> text=Jetzt einrichten"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("view + '/' + setSec") == 'settings/setup', "'Jetzt einrichten' öffnet die Einrichtungs-Seite")
        await wawi.evaluate("entered=false; enterApp()"); await wawi.wait_for_timeout(500)
        check(not await wawi.evaluate("document.getElementById('dlg').open"), "Hinweis kommt nur einmal")
        await wawi.evaluate("setView('tasks')")

        # ---------- Rückwärtskompatibel: unbekannte Felder bleiben ----------
        await chef.evaluate("mutate(d=>{ d.zukunft = {x:1}; })"); await chef.wait_for_timeout(300)
        await wawi.evaluate("arSet('t-woche', ['W2030-01'], true, 'X')"); await wawi.wait_for_timeout(500)
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(raw.get('zukunft') == {'x': 1} and 'areas' in raw and raw['tasks'] and raw['events'], "Datendatei: alles bleibt erhalten (auch unbekannte Felder)")
        check(await chef.evaluate("APP_VERSION") == json.load(open('../version.json'))['version'], "Version in index.html und version.json gleich")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
