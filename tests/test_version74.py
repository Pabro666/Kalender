"""Test Version 7.4: Benachrichtigungen je Bereich (Aufgaben, Kalender, Arbeitsbereiche, Chat) mit allen genauen Einstellungen,
Einstellungen je Arbeitsplatz (gemeinsame Datei, Chef stellt auch andere Arbeitsplätze ein, Umzug der alten PC-Einstellungen),
Fragezeichen-Erklärungen, Desktop-Verknüpfung/Autostart-Anleitung, Arbeitsbereiche: tägliche Aufgaben auf einen Blick, Nummern.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/). Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = open(os.path.join(HERE, 'test_version6.py'), encoding='utf-8').read().split('FAKE = """')[1].split('"""')[0]
IMPORT = eval(open(os.path.join(HERE, 'test_version7.py'), encoding='utf-8').read().split('IMPORT = ')[1].split('\n\nasync def')[0])
# 8 tägliche Aufgaben wie in der Apotheke (erfundene Texte)
for i in range(7):
    IMPORT['items'].append({"id": f"t-d{i}", "title": f"Tagesaufgabe {i + 2} mit etwas längerem Titel", "short": "Kurz erklärt: was genau zu tun ist, damit es jeder versteht und nichts vergessen wird.",
                            "desc": "Genaue Anleitung …", "freq": "daily", "days": [0, 1, 2, 3, 4, 5, 6], "assign": "person", "person": ["Anna", "Bert", "Cleo", "Dora"][i % 4]})

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False
CHROME = os.environ.get('CHROME') or None

async def open_pc(b, origin, roleName, errs, h=1000, forDef='alle'):
    c = await b.new_context(viewport={'width': 1400, 'height': h}, locale='de-DE', timezone_id='Europe/Berlin')
    await c.grant_permissions(['notifications', 'clipboard-read', 'clipboard-write'], origin=origin)
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.add_init_script("""window.__notifs=[]; const N=window.Notification; if (N) { window.Notification=function(t,o){ window.__notifs.push({title:t, body:o&&o.body, stay:o&&o.requireInteraction}); return {close(){}}; };
      Object.defineProperty(window.Notification,'permission',{get:()=>N.permission}); window.Notification.requestPermission=N.requestPermission.bind(N); }""")
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f".choice button:has-text('{roleName}')"); await pg.wait_for_timeout(450)
    await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate(f"lsSet('forDef','{forDef}')") if forDef else None
    await pg.evaluate("lsSet('ntOpen','1'); lsSet('ncFine','1')")
    await pg.evaluate("lsSet('notifHintOff','1'); updateNotifHint(); window.__plays=[]; const _p=playSound; playSound=(k,t,f,v)=>{window.__plays.push([k,t,v||'']); _p(k,t,f,v);}; 0")
    return pg

async def sync(*pgs):
    for pg in pgs:
        await pg.evaluate("reload(true)"); await pg.wait_for_timeout(450)

async def fresh(pg):
    # ab 7.41: Meldungen liegen je Arbeitsplatz gemeinsam in der Datei (data.inbox) → dort auch leeren
    await pg.evaluate("""(async () => { window.__plays=[]; window.__notifs=[]; notes=[]; clearTimeout(inboxT); inboxT = null;
      if (connected && !demo) { const dc = detectChanges, ts = takeSnapshot; detectChanges = () => {}; takeSnapshot = () => {};   // nur leeren – Änderungen anderer PCs erkennt erst der nächste Abgleich
        try { await mutate(d => { if (d.inbox && typeof d.inbox === 'object') d.inbox[role] = []; }); } finally { detectChanges = dc; takeSnapshot = ts; } }
      notes=[]; saveNotes(); document.getElementById('toasts').innerHTML=''; })()""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        hv = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] != '', "Version in index.html und version.json gleich")

        # ================= 1. Bereiche: alle mit denselben genauen Einstellungen =================
        await wawi.evaluate("openSettings('notif')"); await wawi.wait_for_timeout(200)
        nav = await wawi.evaluate("[...document.querySelectorAll('.set-nav button.subn')].map(b=>b.dataset.sec)")
        check(nav == ['nc_tasks', 'nc_cal', 'nc_areas', 'nc_apo', 'nc_memo', 'nc_info', 'nc_vac', 'nc_chat'], f"Unter 🔔 je Bereich ein eigener Punkt: {nav}")
        check(await wawi.locator(".nctile").count() == 8, "Übersicht: 8 Bereichs-Kacheln mit Zusammenfassung")
        for k in ['tasks', 'cal', 'areas', 'chat']:
            await wawi.evaluate(f"goSec('nc_{k}')"); await wawi.wait_for_timeout(150)
            ids = ['Level', 'ImpLoud', 'Vol', 'Popup', 'ToastSec', 'Win', 'WinStay', 'Bell', 'Badge']
            have = [s for s in ids if await wawi.locator(f"#p_{k}{s}").count() == 1]
            check(have == ids, f"Bereich {k}: alle Einstellungen vorhanden ({len(have)}/{len(ids)})")
            qn = await wawi.locator("#setBody .srow .q").count(); rows = await wawi.locator("#setBody .srow").count()
            check(qn == rows and qn >= 10, f"Bereich {k}: jede Einstellung hat ein ? ({qn} von {rows})")
        await wawi.evaluate("goSec('nc_cal')")
        await wawi.click(".srow:has(#p_calToastSec) .q")
        check(await wawi.is_visible(".help[data-help=h_cal_sec]") and 'Glocke' in await wawi.inner_text(".help[data-help=h_cal_sec]"), "? öffnet die Erklärung")
        check(await wawi.locator("#p_calRep").count() == 1 and await wawi.locator("#p_areasRep").count() == 0, "Wiederholen nur bei Bereichen mit Erinnerungen")
        check(await wawi.evaluate("[NCATS.length, typeof secCat, NCATS.every(c => c.k && c.tone && c.ic)]") == [9, 'function', True], "Bereiche zentral in NCATS (neue Reiter: ein Eintrag genügt)")
        await wawi.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_set_cal.png', full_page=True)

        # ================= 3. Je Arbeitsplatz (gemeinsame Datei) =================
        await wawi.select_option("#p_calVol", "leise"); await wawi.wait_for_timeout(400)
        raw = json.loads(await wawi.evaluate("(async()=> await readRawText())()"))
        check(raw['settings']['np']['wawi'].get('calVol') == 'leise', "Gespeichert in der Datei je Arbeitsplatz (settings.np.wawi)")
        await sync(chef, hv)
        check(await chef.evaluate("[pref('calVol'), prefFor('wawi','calVol')]") == ['', 'leise'] and await hv.evaluate("pref('calVol')") == '', "Andere Arbeitsplätze behalten ihre eigene Einstellung")
        # Ein zweiter PC wird zur Warenwirtschaft → hat sofort dieselben Einstellungen
        await hv.evaluate("switchRole('wawi')"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("pref('calVol')") == 'leise', "Zweiter PC als Warenwirtschaft: dieselben Einstellungen")
        await hv.evaluate("switchRole('hv')"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("pref('calVol')") == '', "Zurück zur HV: wieder die Einstellungen der HV")
        # Chef stellt die HV ein
        await chef.click("#gearBtn"); await chef.evaluate("goSec('nc_chat')"); await chef.wait_for_timeout(200)
        await chef.select_option("#npSel", "hv"); await chef.wait_for_timeout(200)
        check(await chef.is_visible(".npbar.other") and 'HV' in await chef.inner_text(".npbar"), "Chef: Auswahl 'Einstellungen für Arbeitsplatz: HV' mit Warnhinweis")
        await chef.select_option("#p_chatLevel", "wichtig"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("[pref('chatLevel'), prefFor('hv','chatLevel')]") == ['alle', 'wichtig'], "Chef ändert die HV, nicht sich selbst")
        await chef.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_chef_hv.png', full_page=True)
        await sync(hv)
        check(await hv.evaluate("pref('chatLevel')") == 'wichtig', "HV-PC übernimmt die Einstellung vom Chef")
        check(await hv.evaluate("(()=>{ setSec='nc_chat'; openSettings(); return document.getElementById('npSel') === null && document.querySelector('.npbar').textContent.includes('HV'); })()"), "Mitarbeiter-PC: keine Auswahl anderer Arbeitsplätze")
        await hv.evaluate("setView(prevView)")
        await chef.evaluate("setView(prevView)")
        check(await chef.evaluate("npEdit") == '', "Beim Verlassen der Einstellungen wieder der eigene Arbeitsplatz")
        # Umzug: alte PC-Einstellungen werden Arbeitsplatz-Einstellungen
        await chef.evaluate("lsSet('npMig', null); lsSet('vol', 'sehrlaut'); lsSet('tonTermin', 'glocke'); npMigrate()"); await chef.wait_for_timeout(500)
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(raw['settings']['np'].get('chef', {}).get('vol') == 'sehrlaut' and raw['settings']['np']['chef'].get('tonTermin') == 'glocke'
              and await chef.evaluate("[lsGet('vol'), lsGet('npMig'), pref('vol')]") == [None, '1', 'sehrlaut'], "Bisherige Einstellungen dieses PCs ziehen einmalig zum Arbeitsplatz um")

        # ================= Verhalten je Bereich =================
        # Kalender: nur wichtige
        await wawi.evaluate("setPref('calLevel','wichtig')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await chef.evaluate("mutate(d => { d.events.push({ id: 'e1', title: 'Normaler Termin', date: today(), allDay: true, remind: -1, color: 'blau', createdAt: Date.now(), updatedAt: Date.now() }); d.events.push({ id: 'e2', title: 'Wichtiger Termin', prio: 'hoch', imp: true, date: today(), allDay: true, remind: -1, color: 'rot', createdAt: Date.now(), updatedAt: Date.now() }); })"); await chef.wait_for_timeout(300)
        await sync(wawi)
        t = await wawi.evaluate("notes.map(n=>n.title)")
        check(len(t) == 1 and 'Wichtiger Termin' not in t[0] and '❗' in t[0], f"Kalender 'nur wichtige': nur der wichtige Termin meldet sich {t}")
        pl = await wawi.evaluate("window.__plays")
        check(pl and pl[0][1] == await wawi.evaluate("toneFor('tonWichtig')"), f"Wichtiges deutlich: Ton für Wichtiges {pl}")
        check(await wawi.locator(".toast.imp").count() == 1, "Wichtiges: Hinweisfenster hervorgehoben")
        # Kalender: Hinweisfenster aus, Windows-Meldung aus, Glocke aus, eigene Lautstärke
        await wawi.evaluate("setPref('calLevel','alle'); setPref('calPopup','aus'); setPref('calWin','aus'); setPref('calBell','aus')"); await wawi.wait_for_timeout(400); await fresh(wawi)
        await chef.evaluate("mutate(d => { d.events.find(e => e.id === 'e1').title = 'Normaler Termin (geändert)'; d.events.find(e => e.id === 'e1').updatedAt = Date.now(); })"); await chef.wait_for_timeout(300)
        await sync(wawi)
        r = await wawi.evaluate("[document.querySelectorAll('.toast').length, window.__notifs.length, unreadCount(), notes.length, notes[0] && notes[0].nobell, window.__plays.map(x=>x[1]+'/'+x[2])]")
        check(r[0] == 0 and r[1] == 0 and r[2] == 0 and r[3] == 1 and r[4] == True, f"Kalender: kein Fenster, keine Windows-Meldung, nicht unter der Glocke {r[:5]}")
        check(r[5] == [await wawi.evaluate("toneFor('tonTermin')") + '/leise'], f"… aber der Kalender-Ton in eigener Lautstärke 'leise' {r[5]}")
        # Aufgaben: Hinweisfenster verschwindet nach eingestellter Zeit, Ton je Bereich
        await wawi.evaluate("setPref('tasksToastSec','1'); setPref('tonAufgabe','marimba')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await chef.click(".tab[data-view=cal]"); await chef.fill("#nTitle", "Neue Testaufgabe"); await chef.click("text=Aufgabe anlegen"); await chef.wait_for_timeout(300)
        await sync(wawi)
        check(await wawi.locator(".toast").count() == 1 and await wawi.evaluate("window.__plays.map(x=>x[1])") == ['marimba'], "Aufgaben: Fenster + eigener Ton (Marimba)")
        await wawi.wait_for_timeout(1300)
        check(await wawi.locator(".toast").count() == 0 and await wawi.evaluate("unreadCount()") == 1, "Fenster verschwindet nach der eingestellten Zeit, Meldung bleibt unter der Glocke")
        check(await wawi.evaluate("window.__notifs.length") == 1 and await wawi.evaluate("window.__notifs[0].stay"), "Windows-Meldung für neue Aufgabe bleibt stehen (Voreinstellung)")
        # Rote Zahl: offene Aufgaben zählen nicht mehr, wenn ausgeschaltet
        n1 = await wawi.evaluate("attentionCount()")
        await wawi.evaluate("setPref('tasksBadge','aus')"); await wawi.wait_for_timeout(300)
        n2 = await wawi.evaluate("attentionCount()")
        check(n1 >= 1 and n2 == 0, f"Rote Zahl je Bereich abschaltbar ({n1} → {n2})")
        await wawi.evaluate("setPref('tasksBadge','an')"); await wawi.wait_for_timeout(300)
        # Erinnerung wiederholen je Bereich
        await fresh(wawi)
        await wawi.evaluate("setPref('calRep','0'); setPref('calPopup','an'); setPref('calBell','an'); notify('T', 'x', 'rem', null, false, { cat: 'cal' }); notes.forEach(n => n.ts -= 120000); window.__plays=[]; ringAgain()")
        check(await wawi.evaluate("window.__plays.length") == 0, "Kalender 'nicht wiederholen': kein Nachklingeln")
        await wawi.evaluate("setPref('calRep','5'); window.__plays=[]; ringAgain()")
        check(await wawi.evaluate("window.__plays.length") == 1, "… mit Wiederholen: klingelt erneut")
        # Bereich ganz aus
        await wawi.evaluate("setPref('tasksLevel','aus')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        check(await wawi.evaluate("[wants('newTask'), wants('remTask'), wants('remEv')]") == [False, False, True], "Bereich 'Gar keine' schaltet alle seine Meldungs-Arten ab")
        await wawi.evaluate("setPref('tasksLevel','alle')"); await wawi.wait_for_timeout(300)
        # Arbeitsbereiche: eigener Ton, nur wichtige
        await chef.evaluate(f"arImportData({json.dumps(IMPORT)}, 'test.json')"); await chef.click("#dlgF >> text=Einlesen"); await chef.wait_for_timeout(900)
        await chef.evaluate("arMut(a => { a.items.forEach(x => x.createdAt = 0); a.hour = 0; a.items.find(x => x.id === 't-d1').imp = true; })"); await chef.wait_for_timeout(400)
        await sync(wawi); await fresh(wawi)
        await wawi.evaluate("lsSet('fired', '{}'); checkReminders()")
        n = await wawi.evaluate("notes.filter(n => n.cat === 'areas').map(n => [n.title, n.snd])")
        check(len(n) >= 1 and n[0][1] == await wawi.evaluate("toneFor('tonWichtig')"), f"Arbeitsbereiche melden sich (mit ❗ im Ton für Wichtiges) {n[:1]}")
        await wawi.evaluate("setPref('areasImpLoud','aus')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await wawi.evaluate("lsSet('fired', '{}'); checkReminders()")
        n = await wawi.evaluate("notes.filter(n => n.cat === 'areas').map(n => [n.title, n.snd, n.text])")
        check(len(n) >= 1 and n[0][1] == 'marimba', f"Arbeitsbereiche: eigener Ton (Marimba) {n[:1]}")
        check(any(ch.isdigit() for ch in n[0][2].split('\n')[0][:4]), f"Meldung nennt die Nummern: {n[0][2][:40]!r}")
        await wawi.evaluate("setPref('areasLevel','wichtig')"); await wawi.wait_for_timeout(300); await fresh(wawi)
        await wawi.evaluate("lsSet('fired', '{}'); checkReminders()")
        n = await wawi.evaluate("notes.filter(n => n.cat === 'areas').map(n => n.text)")
        check(len(n) == 1 and n[0].count('\n') == 0 and '❗' in n[0], f"Arbeitsbereiche 'nur wichtige': nur die wichtige Aufgabe {n}")
        await wawi.evaluate("setPref('areasLevel','alle')"); await wawi.wait_for_timeout(300)
        # Probe-Meldung je Bereich
        await fresh(wawi); await wawi.click("#gearBtn"); await wawi.evaluate("goSec('nc_areas')")
        await wawi.click("text=🔊 Probe-Meldung anzeigen"); await wawi.wait_for_timeout(200)
        check(await wawi.locator(".toast").count() == 1 and len(await wawi.evaluate("window.__plays")) == 1, "Probe-Meldung je Bereich")
        await wawi.evaluate("setView(prevView)")

        # ================= 6. + 7. Arbeitsbereiche: tägliche Aufgaben auf einen Blick, Nummern =================
        await wawi.click(".tab[data-view=areas]"); await wawi.wait_for_timeout(300)
        nd = await wawi.evaluate("A().items.filter(x => x.freq === 'daily' && !x.off).length")
        rows = await wawi.locator("#ars_daily .ad").count()
        check(nd == 8 and rows == 8, f"Tägliche Aufgaben: alle {rows} von {nd} als kompakte Liste")
        box = await wawi.evaluate("(() => { const l = [...document.querySelectorAll('#ars_daily .ad')].pop().getBoundingClientRect(); return [l.bottom, innerHeight, document.getElementById('ars_daily').getBoundingClientRect().top]; })()")
        check(box[0] <= box[1], f"Alle täglichen Aufgaben ohne Scrollen sichtbar (unterste Zeile endet bei {int(box[0])} px, Fenster {box[1]} px)")
        nums = await wawi.evaluate("[...document.querySelectorAll('#ars_daily .ad .anum')].map(e => e.textContent)")
        check(nums == [str(i) for i in range(1, 9)], f"Tägliche Aufgaben nummeriert 1–8: {nums}")
        await wawi.click("#ars_daily .ad[data-ar='t-d0'] .ckbtn"); await wawi.wait_for_timeout(300)
        if await wawi.is_visible("#dlg[open]"): await wawi.click("#dlgF >> text=Ohne Kürzel abhaken"); await wawi.wait_for_timeout(400)
        nums2 = await wawi.evaluate("[...document.querySelectorAll('#ars_daily .ad')].map(e => e.dataset.ar)")
        check(await wawi.evaluate("document.querySelector(\"#ars_daily .ad[data-ar='t-d0']\").classList.contains('done')") and nums2.index('t-d0') == 1, "Abgehakt bleibt an seinem Platz (abgehakt, durchgestrichen)")
        check(await wawi.locator(".ai .anum").count() >= 5, "Nummern auch bei den anderen Aufgaben sichtbar")
        await wawi.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_areas.png')
        # Nummer ändern im Chef-Büro
        await chef.click("#gearBtn"); await chef.evaluate("goSec('areas')"); await chef.wait_for_timeout(200)
        check(await chef.locator(".arlh").count() >= 4, "Einrichten: Aufgaben nach Abschnitten mit Nummern")
        last = await chef.evaluate("(() => { const n = arNums(); return Object.keys(n).filter(id => arItem(id).freq === 'daily').sort((a, b) => n[b] - n[a])[0]; })()")
        await chef.fill(f".arl[data-arl='{last}'] .numin", "1"); await chef.press(f".arl[data-arl='{last}'] .numin", "Enter"); await chef.wait_for_timeout(500)
        d = await chef.evaluate("(() => { const n = arNums(); return Object.keys(n).filter(id => arItem(id).freq === 'daily').sort((a, b) => n[a] - n[b]); })()")
        check(d[0] == last and len(set(await chef.evaluate("Object.values(arNums())"))) > 1, f"Nummer 1 eintippen → Aufgabe steht oben, die anderen rutschen nach ({d[:3]})")
        dn = await chef.evaluate("(() => { const n = arNums(); return Object.keys(n).filter(id => arItem(id).freq === 'daily').map(id => n[id]).sort((a, b) => a - b); })()")
        check(dn == list(range(1, 9)), f"Lückenlos 1–8: {dn}")
        await chef.click(f".arl[data-arl='{last}'] .mv button >> nth=1"); await chef.wait_for_timeout(500)
        check(await chef.evaluate(f"arNums()['{last}']") == 2, "▼ schiebt eine Nummer nach unten")
        await chef.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_set_areas.png', full_page=True)
        await sync(wawi)
        check(await wawi.evaluate(f"document.querySelectorAll('#ars_daily .ad')[1].dataset.ar") == last, "Andere PCs zeigen die neue Reihenfolge")
        # Nummer im Bearbeiten-Fenster
        await chef.evaluate("arEdit('t-woche')"); await chef.wait_for_timeout(200)
        await chef.fill("#arNum", "1"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("arNums()['t-woche']") == 1, "Nummer im Bearbeiten-Fenster änderbar")
        # Reihenfolge im Abschnitt: Zustand, dann Nummer
        r = await chef.evaluate("(() => { const r = arRows().filter(x => x.st === 'now' && ['weekly','wdays'].includes(x.it.freq)).sort(arSort); return r.map(x => x.num); })()")
        check(r == sorted(r), f"Innerhalb 'jetzt dran' nach Nummer sortiert {r}")
        await chef.evaluate("setView(prevView)")

        # ================= 4. Desktop-Verknüpfung & Autostart =================
        await chef.evaluate("setSec='pc'; openSettings()"); await chef.wait_for_timeout(200)
        check(await chef.locator("#setBody >> text=Öffnen …").count() == 0, "⚙️ → 💻: kein doppelter Verweis mehr auf Desktop/Autostart (ab 7.49)")
        await chef.evaluate("goSec('setup')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'setup', "⚙️ → 🛠️ Erste Einrichtung dieses PCs")
        check(await chef.is_visible("#setup2") and 'Schritt 2' in await chef.inner_text("#setup2") and 'Desktop-Verknüpfung' in await chef.inner_text("#setup2") and 'automatisch starten' in await chef.inner_text("#setup2"), "Einstellungen: Karte Desktop-Verknüpfung & automatischer Start")
        await chef.click("#setup2 >> text=Einschalten …"); await chef.wait_for_timeout(200)
        t = await chef.inner_text("#dlgB")
        check('Bei Geräteanmeldung automatisch starten' in t and 'Kalender Apotheke' in t and 'Strg + V' in t, "Anleitung zum Einschalten Schritt für Schritt")
        await chef.click("#dlgB >> text=📋 Adresse kopieren"); await chef.wait_for_timeout(300)
        check('Kopiert' in await chef.inner_text("#dlgB") or 'eintippen' in await chef.inner_text("#dlgB"), "Knopf 'Adresse kopieren' meldet sich")
        await chef.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_desk.png')
        await chef.click("#dlgF >> text=Fertig")
        await chef.click("#setup2 >> text=Ausschalten …"); await chef.wait_for_timeout(200)
        check('Haken verschwindet' in await chef.inner_text("#dlgB"), "Anleitung zum Ausschalten")
        await chef.click("#dlgF >> text=Fertig")
        await chef.click("#setup2 >> text=Erstellen …"); await chef.wait_for_timeout(200)
        check('Desktopverknüpfung erstellen' in await chef.inner_text("#dlgB"), "Anleitung Desktop-Verknüpfung erstellen")
        await chef.click("#dlgF >> text=Fertig")
        await chef.click("#setup2 >> text=Entfernen …"); await chef.wait_for_timeout(200)
        check('Löschen' in await chef.inner_text("#dlgB") and 'bleibt installiert' in await chef.inner_text("#dlgB"), "Anleitung Desktop-Verknüpfung entfernen")
        await chef.click("#dlgF >> text=OK")
        await chef.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_set_pc.png', full_page=True)
        await chef.evaluate("setView(prevView)")

        # ================= 5. Rote Zahl: Hinweis zur Farbe =================
        await chef.evaluate("setSec='notif'; openSettings()"); await chef.wait_for_timeout(200)
        await chef.screenshot(path='/tmp/claude-0/s/869541871872/scratchpad/v74_set_notif.png', full_page=True)
        await chef.click(".srow:has(#p_chBadge) .q")
        check('kann kein Programm ändern' in await chef.inner_text(".help[data-help=h_badge]"), "Erklärung zur Farbe der Taskleisten-Zahl")
        await chef.evaluate("setView(prevView)")

        # ================= Begrüßung 7.5 =================
        await hv.evaluate("lsSet('welcome75', null); enterApp()"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("!document.getElementById('dlg').open"), "Ab 7.21: bestehende PCs bekommen kein Fenster 'Neu in Version …' mehr")
        # Rückwärtskompatibel
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(isinstance(raw['settings'].get('np'), dict) and raw['tasks'] is not None, "Datendatei: settings.np kommt nur dazu")
        check(await chef.evaluate("(() => { const d = data; data = { tasks: [], events: [], taskSeries: [], settings: {} }; try { return [pref('calLevel'), pref('n_remEv'), toneFor('tonAreas')].join(); } finally { data = d; } })()") == 'alle,an,marimba', "Alte Datei ohne settings.np: Voreinstellungen")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
