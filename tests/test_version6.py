"""Test Version 6: Einstellungen-Seite, Stumm-Knopf, Meldungs-Arten und -Wege je PC, PIN, Speichern/Sicherungen, Töne, Feiertage.
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os, json
from playwright.async_api import async_playwright

CHROME = os.environ.get('CHROME') or None
# Simulierter Ordner X: – mit Auflisten und "Datei existiert nicht" (für Sicherungen)
FAKE = """
(()=>{ async function names(prefix){ return await (await fetch('/fs/?list=' + encodeURIComponent(prefix))).json(); }
 function fh(path){ return { kind:'file', async getFile(){ const r=await fetch('/fs/'+path); const b=await r.blob(); return {lastModified:+r.headers.get('X-Mod'), size:b.size, text:()=>b.text(), arrayBuffer:()=>b.arrayBuffer()}; },
  async createWritable(){ const parts=[]; return { async write(x){parts.push(x)}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:new Blob(parts)}); } }; } }; }
 function dh(prefix, name){ return { kind:'directory', name, async getFileHandle(n, o){ if (!(o && o.create) && !(await names(prefix+n)).includes('')) { const e=new Error('nicht gefunden'); e.name='NotFoundError'; throw e; } return fh(prefix+n); },
   async getDirectoryHandle(n){ return dh(prefix+n+'__', n); },
   async removeEntry(n){ if (!(await names(prefix+n)).includes('')) { const e=new Error('nicht gefunden'); e.name='NotFoundError'; throw e; } await fetch('/fs/'+prefix+n,{method:'DELETE'}); },
   async *entries(){ for (const k of await names(prefix)) if (k && !k.includes('__')) yield [k, fh(prefix+k)]; } }; }
 window.__fake = dh('', 'Kalender Büro Wawi'); })();
"""

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

async def open_pc(b, origin, roleName, errs, perm=True):
    c = await b.new_context(viewport={'width': 1300, 'height': 950}, locale='de-DE', timezone_id='Europe/Berlin', accept_downloads=True)
    if perm: await c.grant_permissions(['notifications'], origin=origin)
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.add_init_script("""window.__notifs=[]; const N=window.Notification; if (N) { window.Notification=function(t,o){ window.__notifs.push({title:t, requireInteraction:!!(o&&o.requireInteraction)}); return {close(){}}; };
      Object.defineProperty(window.Notification,'permission',{get:()=>N.permission}); window.Notification.requestPermission=N.requestPermission.bind(N); }""")
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(450)
    check(await pg.evaluate("document.getElementById('dlg').open && document.getElementById('dlgH').textContent") == 'Willkommen!', f"{roleName}: Begrüßung beim ersten Start")
    await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('notifHintOff','1'); updateNotifHint(); window.__plays=[]; const _p=playSound; playSound=(k,t,f)=>{window.__plays.push([k,t||null]); _p(k,t,f);}; 0")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1')")
    return pg

async def sync(*pgs):
    for pg in pgs:
        await pg.evaluate("reload(true)"); await pg.wait_for_timeout(450)

async def reset_seen(pg):
    await pg.evaluate("window.__plays=[]; window.__notifs=[]; document.querySelectorAll('.toast').forEach(t=>t.remove()); 0")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)

        # ---------- Einstellungen-Seite: alle Bereiche ----------
        await chef.click("#gearBtn")
        check(await chef.is_visible("#setHome") and await chef.locator(".settile").count() == 8 and await chef.evaluate("view") == 'settings', "⚙️ öffnet die Einstellungen-Seite (ab 7.49: Übersicht mit 8 Themen)")
        for sec in ('notif', 'tone', 'cal', 'disp', 'pin', 'save', 'pc', 'info'):
            await chef.evaluate(f"goSec('{sec}')"); await chef.wait_for_timeout(150)
            check(await chef.locator("#setBody .card").count() >= 1, f"Bereich '{sec}' wird angezeigt")
        await chef.evaluate("goSec('notif')")
        qn = await chef.locator("#setBody .q").count()
        check(qn >= 8, f"Fragezeichen-Erklärungen vorhanden ({qn})")
        await chef.click(".srow:has(#p_chWin) .q")
        check(await chef.is_visible(".help[data-help=h_win]"), "Klick auf ? zeigt die Erklärung")
        await chef.click(".srow:has(#p_chWin) .q")
        check(not await chef.is_visible(".help[data-help=h_win]"), "Nochmal klicken blendet sie aus")
        await chef.screenshot(path='screenshot_v6_1_benachrichtigungen.png', full_page=True)

        # Voreinstellungen je Rolle
        defs = lambda pg: pg.evaluate("NTYPES.map(t=>t[0]+':'+pref('n_'+t[0])).join(' ')")
        check(await defs(chef) == 'remEv:an remTask:aus newTask:an doneTask:an chgTask:an ev:an areas:aus areasDl:aus remApo:an apoChg:an apoDone:an memoNew:an memoRead:an infoNew:an infoChg:an memoProp:an vacNew:an vacDec:aus arProp:an areasChg:aus vacSwap:an chefEv:an chefBd:an', f"Chef-Voreinstellung: {await defs(chef)}")
        check(await defs(wawi) == 'remEv:an remTask:an newTask:an doneTask:aus chgTask:an ev:an areas:an areasDl:an remApo:an apoChg:an apoDone:aus memoNew:an memoRead:aus infoNew:an infoChg:an memoProp:an vacNew:aus vacDec:an arProp:an areasChg:an vacSwap:an chefEv:aus chefBd:aus', f"WaWi-Voreinstellung: {await defs(wawi)}")

        # ---------- Chef: keine Windows-Meldungen, nur Ton ----------
        await chef.click(".srow:has(#p_chWin) .switch")
        check(await chef.evaluate("pref('chWin')") == 'aus' and await chef.is_visible("#flash"), "Schalter 'Windows-Meldung' aus – sofort gespeichert (✓ Gespeichert)")
        await chef.click("#gearBtn"); await chef.evaluate("goSec('notif')")  # Seite neu zeichnen
        check(not await chef.is_checked("#p_chWin"), "Schalter bleibt nach dem Neuzeichnen aus")
        await chef.evaluate("setPref('allTasks','an')"); await reset_seen(chef)
        await wawi.fill("#wTitle", "Test WaWi 1") if await wawi.is_visible("#wTitle") else None
        await wawi.fill("#wTitle", "Test WaWi 1"); await wawi.click("#wNew button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(400)
        await sync(chef)
        check(await chef.evaluate("window.__notifs.length") == 0, "Chef: keine Windows-Meldung mehr")
        check(len(await chef.evaluate("window.__plays")) == 1 and await chef.locator(".toast").count() == 1, "… aber Ton und Hinweisfenster kommen")

        # ---------- Chef: Meldungs-Art 'Termine' ausschalten ----------
        await chef.evaluate("goSec('nc_cal')"); await chef.click("#p_n_ev + span"); await reset_seen(chef)
        await wawi.click(".tab[data-view=cal]"); await wawi.click("text=+ Termin eintragen"); await wawi.fill("#evTitle", "Termin von WaWi"); await wawi.select_option("#evRem", "-1")  # ohne Erinnerung: sonst klingelt es je nach Uhrzeit
        await wawi.click("#dlgF >> text=Speichern"); await wawi.wait_for_timeout(400)
        await sync(chef)
        check(not any('Termin' in n['title'] for n in await chef.evaluate("notes")), "Ausgeschaltete Meldungs-Art erscheint gar nicht (auch nicht unter der Glocke)")
        check(await chef.evaluate("window.__plays") == [], "… und macht keinen Ton")

        # ---------- Stumm-Knopf ----------
        await chef.evaluate("setView(prevView)"); await chef.wait_for_timeout(200)
        await chef.click("#muteBtn"); await chef.wait_for_timeout(200)
        check('stumm' in (await chef.evaluate("document.getElementById('dlgH').textContent")), "🔕 öffnet die Auswahl 'Für wie lange?'")
        await chef.screenshot(path='screenshot_v6_2_stumm.png')
        await chef.click("#dlgB >> text=1 Stunde"); await chef.wait_for_timeout(200)
        mt = await chef.inner_text("#muteBtn")
        check(mt.startswith('Stumm bis') and mt.endswith('Einschalten') and 'mute-on' in await chef.get_attribute("#muteBtn", 'class'), f"Oben steht rot '{mt}'")
        await reset_seen(chef); await chef.evaluate("lsSet('chWin','an'); 0")
        await wawi.click(".tab[data-view=cal]")
        await wawi.fill("#wTitle", "Während stumm"); await wawi.click("#wNew button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(400)
        await sync(chef)
        check(await chef.evaluate("window.__plays.length + window.__notifs.length") == 0 and await chef.locator(".toast").count() == 0, "Stumm: kein Ton, keine Windows-Meldung, kein Hinweisfenster")
        check(any(n['title'] == 'Neue Aufgabe von der Warenwirtschaft' and 'Während stumm' in n['text'] and not n['read'] for n in await chef.evaluate("notes")), "… aber die Meldung liegt unter der Glocke")
        await chef.evaluate("window.__plays=[]; notes.forEach(n=>{ if(!n.read){ n.kind='rem'; n.ts-=61000 } }); ringAgain()")
        check(await chef.evaluate("window.__plays") == [], "Stumm: auch kein Wiederholungs-Klingeln")
        await chef.evaluate("notes.forEach(n=>{ if(n.kind==='rem') n.read=true }); saveNotes(); 0")
        await chef.click("#muteBtn"); await chef.wait_for_timeout(200)
        check('Stummschalten' in (await chef.inner_text("#muteBtn")) and not await chef.evaluate("paused()"), "Ein Klick auf 'Stumm' schaltet alles wieder ein")
        await chef.evaluate("lsSet('pause', String(Date.now()-1000)); updatePauseUi(); 0")
        check(not await chef.evaluate("paused()"), "Abgelaufene Stumm-Zeit endet von selbst")
        await chef.evaluate("setPause('immer')")
        check(await chef.inner_text("#muteBtn") == 'Stumm · Einschalten', "'Bis ich sie wieder einschalte' – ohne Uhrzeit")
        await chef.evaluate("setPause(null)")

        # ---------- Hinweisfenster aus / Rote Zahl aus ----------
        await chef.evaluate("setPref('chPopup','aus'); 0"); await reset_seen(chef)
        await chef.evaluate("notify('X','Y','rem',null,false,{})")
        check(await chef.locator(".toast").count() == 0 and len(await chef.evaluate("window.__plays")) == 1, "Hinweisfenster aus: kein Kästchen, Ton kommt")
        await chef.evaluate("setPref('chPopup','an'); notes.forEach(n=>n.read=true); saveNotes(); 0")

        # ---------- WaWi: Erledigt-Meldungen standardmäßig aus, einschaltbar ----------
        await chef.fill("#nTitle", "Chef-Aufgabe A"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await sync(wawi)
        await chef.evaluate("mutate(d=>{const t=d.tasks.find(t=>t.title==='Chef-Aufgabe A'); t.status='erledigt'; t.doneAt=Date.now(); t.updatedAt=Date.now();})"); await chef.wait_for_timeout(300)
        await sync(wawi)
        check(not any(n['title'].startswith('Aufgabe erledigt') for n in await wawi.evaluate("notes")), "WaWi: 'Aufgabe erledigt' standardmäßig nicht gemeldet")

        # ---------- Töne ----------
        await wawi.click("#gearBtn"); await wawi.evaluate("goSec('tone')")
        check(await wawi.locator(".tonegal button").count() == 7, "7 Töne zum Probehören")
        await wawi.evaluate("window.__plays=[]"); await wawi.click(".tonegal button >> nth=0")
        check(await wawi.evaluate("window.__plays") == [['rem', 'aufsteigend']], "Probehören spielt den Ton")
        await wawi.select_option("#p_tonHinweis", "aus")
        await wawi.evaluate("window.__plays=[]; lsSet('sound','aus'); 0"); await wawi.click(".tonegal button >> nth=1")
        check(await wawi.evaluate("window.__plays.length") == 1, "Probehören klappt auch bei ausgeschaltetem Ton")
        await wawi.evaluate("lsSet('sound','an'); 0")
        await wawi.screenshot(path='screenshot_v6_3_toene.png', full_page=True)
        check(await wawi.evaluate("toneFor('tonHinweis')") == 'aus', "'Kein Ton' wählbar")
        # Dauer aller Töne messen: kurz (höchstens 1,6 s)
        dur = await wawi.evaluate("""(()=>{ const a = audio(); const T0 = a.currentTime; let mx = {}; const orig = a.createOscillator.bind(a);
            const res = {}; Object.keys(TONES).forEach(t => { let end = 0; a.createOscillator = () => { const o = orig(); const s = o.stop.bind(o); o.stop = x => { end = Math.max(end, x); s(x); }; return o; };
              const st = a.currentTime; playSound('rem', t, true); res[t] = Math.round((end - st) * 100) / 100; });
            a.createOscillator = orig; return res; })()""")
        check(all(v <= 1.65 for v in dur.values()), f"Alle Töne kurz: {dur}")
        check(await wawi.evaluate("VOLUMES.leise && VOLUMES.sehrlaut && Object.keys(VOLUMES).length") == 4, "4 Lautstärken (leise … sehr laut)")
        check(await wawi.evaluate("toneFor('tonAufgabe')") == 'aufsteigend', "Alte Ton-Einstellung (z. B. 'melodie') fällt auf neue Voreinstellung zurück") if not await wawi.evaluate("lsGet('tonAufgabe')") else None
        await wawi.evaluate("lsSet('tonAufgabe','melodie'); 0")
        check(await wawi.evaluate("toneFor('tonAufgabe')") == 'aufsteigend', "Ton aus Version 5 ('melodie') → neuer Standard 'Aufsteigend'")

        # ---------- PIN ----------
        await chef.click("#gearBtn"); await chef.evaluate("goSec('pin')")
        await chef.fill("#pinNew", "12"); await chef.fill("#pinNew2", "12"); await chef.click("text=PIN-Schutz einschalten")
        check('mindestens 4' in await chef.inner_text("#dlgB"), "Zu kurze PIN wird abgelehnt"); await chef.click("#dlgF >> text=OK")
        await chef.fill("#pinNew", "4711"); await chef.fill("#pinNew2", "4712"); await chef.click("text=PIN-Schutz einschalten")
        check('nicht gleich' in await chef.inner_text("#dlgB"), "Ungleiche Wiederholung wird abgelehnt"); await chef.click("#dlgF >> text=OK")
        await chef.fill("#pinNew", "Apo4711"); await chef.fill("#pinNew2", "Apo4711"); await chef.click("text=PIN-Schutz einschalten"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("!!data.settings.pinHash") and 'eingeschaltet' in await chef.inner_text(".bigstate"), "PIN (auch mit Buchstaben) festgelegt")
        check(await chef.input_value("#pinOld") == '' and await chef.is_visible("#lockBtn"), "Felder leer, 🔒 oben sichtbar")
        await chef.screenshot(path='screenshot_v6_4_pin.png', full_page=True)
        await chef.fill("#pinOld", "falsch"); await chef.fill("#pinNew", "9999"); await chef.fill("#pinNew2", "9999"); await chef.click("button:text-is('PIN ändern')")
        check('aktuelle PIN' in await chef.inner_text("#dlgB"), "PIN ändern: falsche aktuelle PIN abgelehnt"); await chef.click("#dlgF >> text=OK")
        await chef.fill("#pinOld", "Apo4711"); await chef.fill("#pinNew", "9999"); await chef.fill("#pinNew2", "9999"); await chef.click("button:text-is('PIN ändern')"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("data.settings.pinHash") == await chef.evaluate("hash('9999')"), "PIN geändert")
        # Einstellungen schützen
        await chef.click(".srow:has(#p_setLock) .switch"); await chef.wait_for_timeout(400)
        await sync(wawi)
        await wawi.evaluate("setView(prevView)"); await wawi.click("#gearBtn"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("document.getElementById('dlg').open && view !== 'settings'"), "WaWi: Einstellungen fragen nach der PIN")
        await wawi.fill("#setPinIn", "0000"); await wawi.click("#dlgF >> text=Öffnen"); await wawi.wait_for_timeout(200)
        check(await wawi.is_visible("#setPinErr .warn"), "Falsche PIN → 'PIN falsch'")
        await wawi.fill("#setPinIn", "9999"); await wawi.click("#dlgF >> text=Öffnen"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("view") == 'settings', "Richtige PIN öffnet die Einstellungen")
        await wawi.evaluate("setView(prevView)"); await wawi.click("#gearBtn"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("document.getElementById('dlg').open"), "Nach dem Verlassen wird wieder gefragt"); await wawi.click("#dlgF >> text=Abbrechen")
        check(await wawi.evaluate("typeof muteMenu") == 'function' and await wawi.is_visible("#muteBtn"), "Stumm-Knopf an der WaWi geht trotzdem")
        # Sperren / Auto-Sperre
        await chef.click("#lockBtn"); await chef.wait_for_timeout(200)
        check(await chef.is_visible("#pinIn") and not await chef.is_visible("#hdr"), "🔒 sperrt das Chef-Büro sofort")
        await chef.fill("#pinIn", "9999"); await chef.press("#pinIn", "Enter"); await chef.wait_for_timeout(400)
        check(await chef.is_visible("#hdr") and await chef.evaluate("view") == 'settings', "Entsperren: zurück an derselben Stelle")
        await chef.select_option("#p_autoLock", "5")
        await chef.evaluate("lastAct = Date.now() - 6*60000; 0"); await chef.wait_for_timeout(31000)
        check(await chef.is_visible("#pinIn"), "Automatische Sperre nach 5 Minuten ohne Benutzung")
        await chef.fill("#pinIn", "9999"); await chef.press("#pinIn", "Enter"); await chef.wait_for_timeout(400)
        await chef.select_option("#p_autoLock", "0")
        # PIN ausschalten
        await chef.fill("#pinOff", "9999"); await chef.click("button:text-is('PIN-Schutz ausschalten')"); await chef.wait_for_timeout(400)
        check(not await chef.evaluate("data.settings.pinHash || data.settings.settingsLock"), "PIN-Schutz (und Einstellungs-Schutz) ausgeschaltet")
        check(not await chef.is_visible("#lockBtn"), "🔒 oben wieder ausgeblendet")

        # ---------- Speichern & Sicherungen ----------
        await chef.evaluate("goSec('save')"); await chef.wait_for_timeout(500)
        bk0 = await chef.locator("#bkList .bk").count()
        await chef.keyboard.press("Control+s"); await chef.wait_for_timeout(700)
        check('Gespeichert' in await chef.inner_text("#flash"), "Strg+S speichert ('💾 Gespeichert ✓')")
        await chef.click("#saveBtn"); await chef.wait_for_timeout(700)
        names = await chef.evaluate("listBackups().then(l=>l.map(x=>x.name))")
        check(any(n.endswith('-manuell.json') for n in names), f"Sicherungskopie von Hand angelegt: {names[:3]}")
        td = await chef.evaluate('today()')
        check(('sicherung-' + td + '.json') in names, "Automatische Tageskopie vorhanden")
        await chef.evaluate("goSec('save')"); await chef.wait_for_timeout(600)
        check(await chef.locator("#bkList .bk").count() >= 2 and await chef.locator("#bkList >> text=Wiederherstellen").count() >= 2, "Liste der Sicherungen mit 'Wiederherstellen'")
        await chef.screenshot(path='screenshot_v6_5_sicherung.png', full_page=True)
        # Wiederherstellen: Stand mit 'Chef-Aufgabe B' sichern, dann löschen, dann zurückholen
        await chef.evaluate("setView(prevView)"); await chef.fill("#nTitle", "Chef-Aufgabe B"); await chef.click("button:text-is('Aufgabe anlegen')"); await chef.wait_for_timeout(400)
        await chef.wait_for_timeout(60500 - (await chef.evaluate("Date.now() % 60000")) if await chef.evaluate("Date.now() % 60000") > 57000 else 0)
        await chef.click("#saveBtn"); await chef.wait_for_timeout(600)
        nb = await chef.evaluate("listBackups().then(l=>l.find(x=>x.name.endsWith('-manuell.json')).name)")
        await chef.evaluate("mutate(d=>{d.tasks=d.tasks.filter(t=>t.title!=='Chef-Aufgabe B')})"); await chef.wait_for_timeout(400)
        await chef.evaluate(f"restoreBackup('{nb}')"); await chef.wait_for_timeout(300)
        check('wiederherstellen' in (await chef.inner_text("#dlgH")).lower() and 'an allen PCs' in await chef.inner_text("#dlgB"), "Wiederherstellen fragt mit deutlicher Warnung nach")
        await chef.click("#dlgF >> text=Ja, wiederherstellen"); await chef.wait_for_timeout(900)
        check(await chef.evaluate("data.tasks.some(t=>t.title==='Chef-Aufgabe B')"), "Sicherung wiederhergestellt – gelöschte Aufgabe ist zurück")
        names = await chef.evaluate("listBackups().then(l=>l.map(x=>x.name))")
        check(any('vor-wiederherstellung' in n for n in names), "Vorher automatisch 'Stand vor einer Wiederherstellung' gesichert")
        await sync(wawi)
        check(await wawi.evaluate("data.tasks.some(t=>t.title==='Chef-Aufgabe B')"), "Auch der andere PC sieht den wiederhergestellten Stand")
        check(await wawi.evaluate("(setSec='save', openSettings(), new Promise(r=>setTimeout(r,500))).then(()=>document.querySelectorAll('#bkList button').length)") == 0, "WaWi sieht Sicherungen, kann aber nicht wiederherstellen")
        # Herunterladen
        async with chef.expect_download() as dl:
            await chef.evaluate("setSec='save'; openSettings()"); await chef.click("button:text-is('⬇️ Herunterladen')")
        d = await dl.value; path = await d.path()
        j = json.load(open(path, encoding='utf-8'))
        check(d.suggested_filename.startswith('Kalender-Sicherung-') and isinstance(j.get('tasks'), list), f"Kopie herunterladen: {d.suggested_filename}")

        # ---------- Kalender: Feiertage, KW, Vorschläge, Schriftgröße ----------
        hol = await chef.evaluate("['2026-02-16','2026-04-03','2026-04-06','2026-05-14','2026-05-25','2026-06-04','2026-12-24','2027-03-26','2027-05-27'].map(d=>{const h=holidaysOf(+d.slice(0,4))[d];return h?h.n:null})")
        check(hol == ['Rosenmontag', 'Karfreitag', 'Ostermontag', 'Christi Himmelfahrt', 'Pfingstmontag', 'Fronleichnam', 'Heiligabend', 'Karfreitag', 'Fronleichnam'], f"Feiertage richtig berechnet: {hol}")
        kws = await chef.evaluate("['2026-12-14','2026-12-28','2027-01-04','2026-01-01','2025-12-29'].map(isoWeek)")
        check(kws == [51, 53, 1, 1, 1], f"Kalenderwochen richtig: {kws}")
        await chef.evaluate("goSec('cal')")
        await chef.select_option("#p_defEvRem", "30"); await chef.click(".srow .colors .sw[title=Grün]")
        await chef.select_option("#p_defTaskRem", "60"); await chef.evaluate("goSec('disp')"); await chef.select_option("#p_zoom", "115")
        check(await chef.evaluate("document.body.style.zoom") == '1.15', "Schriftgröße 'Groß' wird sofort angewendet")
        await chef.screenshot(path='screenshot_v6_6_kalender_einst.png', full_page=True)
        await chef.select_option("#p_zoom", "100")
        await chef.evaluate("setView(prevView)")
        check(await chef.input_value("#nRem") == '60', "Neue Aufgabe: Erinnerung-Vorschlag '1 Stunde vorher'")
        await chef.click(".tab[data-view=cal]"); await chef.evaluate("calMonth=new Date(2026,1,1); selDay='2026-02-16'; render()")
        check(await chef.locator(".day .hol >> text=Rosenmontag").count() == 1 and await chef.locator(".kw >> text=KW 8").count() == 1, "Monatskalender zeigt Rosenmontag und KW")
        await chef.evaluate("calMonth=new Date(2026,11,1); selDay='2026-12-25'; render()")
        await chef.screenshot(path='screenshot_v6_7_kalender.png', full_page=True)
        await chef.click("text=+ Termin eintragen")
        check(await chef.input_value("#evRem") == '30' and await chef.evaluate("document.querySelector('.sw.on').dataset.c") == 'gruen', "Neuer Termin: Vorschlag 30 Min. vorher, Farbe Grün")
        await chef.click("#dlgF >> text=Abbrechen")
        await chef.evaluate("lsSet('holidays','gesetzlich'); render()")
        check(await chef.evaluate("[!!holiday('2026-02-16'), !!holiday('2026-12-25')]") == [False, True], "'Nur gesetzliche': kein Rosenmontag, aber Weihnachten")

        # ---------- Arbeitsplatz: Name, Startansicht, Zurücksetzen ----------
        await wawi.evaluate("goSec('pc')") if await wawi.is_visible(".set-nav") else None
        await wawi.evaluate("setSec='pc'; openSettings()"); await wawi.wait_for_timeout(200)
        await wawi.fill("#p_pcName", "WaWi 2"); await wawi.press("#p_pcName", "Tab"); await wawi.wait_for_timeout(200)
        check('WaWi 2' in await wawi.inner_text("#roleLbl"), "Name des PCs erscheint oben")
        await wawi.evaluate("setView(prevView)")
        await wawi.fill("#wTitle", "Mit Namen"); await wawi.click("#wNew button:text-is('Aufgabe anlegen')"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("data.tasks.find(t=>t.title==='Mit Namen').createdBy") == 'WaWi 2', "'Angelegt von WaWi 2'")
        await wawi.evaluate("lsSet('startView','cal'); entered=false; enterApp()"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("view") == 'cal', "Startansicht 'Kalender' wird beim Öffnen benutzt")
        await wawi.evaluate("setSec='pc'; openSettings()"); await wawi.click("text=Zurücksetzen …"); await wawi.click("#dlgF >> text=Zurücksetzen"); await wawi.wait_for_timeout(300)
        check(await wawi.evaluate("[pref('startView'), pref('pcName'), toneFor('tonHinweis'), role]") == ['cal', '', 'aus', 'wawi'], "Zurücksetzen (PC): Voreinstellungen, Arbeitsplatz und Benachrichtigungen des Arbeitsplatzes bleiben")
        await wawi.evaluate("setSec='notif'; openSettings()"); await wawi.click("#setBody >> text=Zurücksetzen …"); await wawi.click("#dlgF >> text=Zurücksetzen"); await wawi.wait_for_timeout(400)
        check(await wawi.evaluate("[toneFor('tonHinweis'), JSON.stringify(npOf('wawi'))]") == ['zweiklang', '{}'], "Benachrichtigungen des Arbeitsplatzes zurücksetzen")
        await wawi.screenshot(path='screenshot_v6_8_arbeitsplatz.png', full_page=True)

        # ---------- Rote Zahl in der Taskleiste abschaltbar ----------
        calls = await wawi.evaluate("(()=>{ const c=[]; navigator.setAppBadge=n=>{c.push('set'+n)}; navigator.clearAppBadge=()=>{c.push('clear')}; updateBadges(); lsSet('chBadge','aus'); updateBadges(); return c; })()")
        check(calls[0].startswith('set') and calls[1] == 'clear', f"Rote Zahl in der Taskleiste abschaltbar {calls}")

        # ---------- Test-Benachrichtigung zeigt, was gesendet wurde ----------
        await wawi.evaluate("lsSet('chWin','aus'); 0"); await wawi.evaluate("setSec='notif'; openSettings()")
        await wawi.click("text=Test-Benachrichtigung senden"); await wawi.wait_for_timeout(200)
        check(await wawi.inner_text("#flash") == 'Gesendet: Ton + Hinweisfenster', f"Test zeigt, was ankommt: {await wawi.inner_text('#flash')}")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
