"""Test: Ton, Wiederholen, Windows-Benachrichtigungen, rote Zahl und App-Modus (Version 4).
Erst tests/testserver.py starten, dann diesen Test (aus dem Ordner tests/)."""
import asyncio, os
from playwright.async_api import async_playwright

CHROME = os.environ.get('CHROME') or None
FAKE = """
(()=>{ function fh(path){ return { async getFile(){ const r=await fetch('/fs/'+path); const t=await r.text(); return {lastModified:+r.headers.get('X-Mod'), text:async()=>t}; },
  async createWritable(){ let buf=''; return { async write(x){buf+=x}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:buf}); } }; } }; }
 function dh(prefix){ return { name:'Kalender Büro Wawi', async getFileHandle(n){ return fh(prefix+n); }, async getDirectoryHandle(n){ return dh(prefix+n+'__'); } }; }
 window.__fake = dh(''); })();
"""
# Windows-Benachrichtigungen und Töne mitschreiben
SPY = """
(()=>{ const N = window.Notification; window.__notifs = [];
  function F(t, o){ window.__notifs.push({title: t, ...o}); return { close(){}, onclick: null }; }
  Object.defineProperty(F, 'permission', { get: () => N.permission });
  F.requestPermission = (...a) => N.requestPermission(...a);
  window.Notification = F; })();
"""

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False

async def open_pc(b, origin, roleName, errs, notif):
    c = await b.new_context(viewport={'width': 1300, 'height': 900}, locale='de-DE', timezone_id='Europe/Berlin')
    if notif: await c.grant_permissions(['notifications'], origin=origin)
    await c.add_init_script(SPY)
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(400)
    await pg.evaluate("window.__plays=[]; const _p=playSound; playSound=k=>{window.__plays.push(k); _p(k);}; 0")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1')")
    return pg

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=['--autoplay-policy=no-user-gesture-required']); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, notif=False)
        if await chef.evaluate("document.getElementById('dlg').open"): await chef.click("#dlgF >> text=Schließen")
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, notif=True)
        if await wawi.evaluate("document.getElementById('dlg').open"): await wawi.click("#dlgF >> text=Schließen")

        # Hinweisleiste: nur wo Benachrichtigungen noch aus sind
        check(await chef.is_visible("#notifHint >> text=Jetzt einschalten"), "Chef-PC: rote Leiste 'Windows-Benachrichtigungen ... Jetzt einschalten'")
        check(not await wawi.is_visible("#notifHint"), "WaWi-PC (erlaubt): keine Leiste")
        await chef.click("#notifHint >> text=Ausblenden")
        check(not await chef.is_visible("#notifHint"), "Leiste lässt sich ausblenden")

        # Einstellungen: Lautstärke + Wiederholen
        await wawi.click("#lnkSettings")
        await wawi.evaluate("goSec('nc_cal')")
        check(await wawi.input_value("#p_calRep") == '5', "Voreinstellung: 5 Minuten wiederholen (Kalender)")
        await wawi.click(".set-nav button[data-sec=tone]")
        check(await wawi.input_value("#p_vol") == 'laut', "Voreinstellung: Laut")
        await wawi.select_option("#p_vol", "sehrlaut")
        await wawi.click(".set-nav button[data-sec=notif]")
        await wawi.click("text=Test-Benachrichtigung senden"); await wawi.wait_for_timeout(300)
        await wawi.screenshot(path='screenshot_benachr_1.png')
        await wawi.click("text=← Zurück")
        check(await wawi.evaluate("pref('vol')") == 'sehrlaut', "Lautstärke 'Sehr laut' gespeichert")
        n = await wawi.evaluate("window.__notifs")
        check(len(n) == 1 and n[0]['title'] == 'Test-Benachrichtigung' and n[0]['requireInteraction'], f"Test-Benachrichtigung geht an Windows ({len(n)})")
        pl = await wawi.evaluate("window.__plays"); check(pl == ["rem"], f"Test spielt den Erinnerungston {pl}")
        for v in ('leise', 'normal', 'laut', 'sehrlaut'):
            await wawi.evaluate(f"lsSet('vol','{v}'); playSound('rem'); playSound('chg')")
        await wawi.evaluate("lsSet('vol','sehrlaut')")
        await wawi.evaluate("document.querySelectorAll('.toast').forEach(t=>t.remove()); window.__notifs=[]; window.__plays=[]")

        # Chef legt 2 Aufgaben an -> WaWi: rote Zahl = 2 offene Aufgaben
        for t in ("Retouren vorbereiten", "Kühlschrank prüfen"):
            await chef.fill("#nTitle", t); await chef.click("text=Aufgabe anlegen"); await chef.wait_for_timeout(300)
        await wawi.evaluate("reload(true)"); await wawi.wait_for_timeout(600)
        n = await wawi.evaluate("window.__notifs")
        check(len(n) == 2 and all(x['requireInteraction'] for x in n), "Neue Aufgaben: 2 Windows-Meldungen, bleiben stehen bis Klick")
        check((await wawi.title()).startswith('(2)'), f"WaWi Tab-Titel zeigt 2: {await wawi.title()}")
        check(await wawi.evaluate("attentionCount()") == 2, "Rote Zahl WaWi = 2 offene Aufgaben (Meldungen nicht doppelt gezählt)")
        check(await wawi.evaluate("window.__plays") == ['rem', 'rem'], "Neue Aufgaben spielen den Aufgaben-Ton")

        # Chef trägt Termin mit Erinnerung ein -> WaWi: +1 Termin-Meldung, +1 Erinnerung
        tm = await chef.evaluate("(()=>{const d=new Date(Date.now()+10*60000);return pad(d.getHours())+':'+pad(d.getMinutes())})()")
        await chef.click(".tab[data-view=cal]"); await chef.click("text=+ Termin eintragen")
        await chef.fill("#evTitle", "Außendienst Firma X"); await chef.fill("#evStart", tm)
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        await wawi.evaluate("window.__plays=[]; reload(true)"); await wawi.wait_for_timeout(600)
        check(await wawi.evaluate("attentionCount()") == 4, f"WaWi: 2 Aufgaben + neuer Termin + Erinnerung = {await wawi.evaluate('attentionCount()')}")
        check(await wawi.locator(".toast.ring").count() == 1, "Erinnerung wackelt im Programm (Hinweisfenster)")
        rem = [x for x in await wawi.evaluate("window.__notifs") if 'Außendienst' in x['title']]
        check(len(rem) == 1 and rem[0]['requireInteraction'], "Erinnerung als Windows-Meldung, bleibt stehen")
        await wawi.screenshot(path='screenshot_benachr_2.png')

        # Wiederholen: 1 Minute später klingelt es erneut, nach OK nicht mehr
        await wawi.evaluate("window.__plays=[]; notes.forEach(n=>{ if(n.kind==='rem') n.ts -= 61000 }); ringAgain()")
        check(await wawi.evaluate("window.__plays") == ['rem'], "Nach 1 Minute ohne OK: klingelt erneut")
        await wawi.evaluate("window.__plays=[]; ringAgain()")
        check(await wawi.evaluate("window.__plays") == [], "Nicht öfter als einmal pro Minute")
        await wawi.evaluate("notes.forEach(n=>{ if(n.kind==='rem') n.ts -= 10*60000 }); for(let i=0;i<12;i++) ringAgain()")
        check(await wawi.evaluate("notes.find(n=>n.kind==='rem').rings") == 5, "Höchstens 5 Wiederholungen")
        await wawi.evaluate("notes.forEach(n=>{ if(n.kind==='rem'){ n.rings=0; } })")
        await wawi.click(".toast.rem >> text=OK"); await wawi.evaluate("window.__plays=[]; ringAgain()")
        check(await wawi.evaluate("window.__plays") == [], "Nach Klick auf OK: Ruhe")
        await wawi.evaluate("lsSet('rep','0'); notes.forEach(n=>{ if(n.kind==='rem'){ n.read=false; n.ts-=120000 } }); window.__plays=[]; ringAgain(); notes.forEach(n=>{ if(n.kind==='rem') n.read=true }); saveNotes()")
        check(await wawi.evaluate("window.__plays") == [], "Einstellung 'nur einmal' wird beachtet")

        # Aufgabe erledigt -> Zahl sinkt; Chef bekommt Meldung + Zahl
        await wawi.click(".tab[data-view=cal]"); await wawi.wait_for_timeout(200)
        await wawi.click(".task button:has-text('✓ Erledigt') >> nth=0"); await wawi.fill("#dName", "MK")
        await wawi.click("text=Als erledigt markieren"); await wawi.wait_for_timeout(500)
        check(await wawi.evaluate("attentionCount()") == 2, f"WaWi nach Abhaken: 1 Aufgabe + 1 Termin-Meldung = {await wawi.evaluate('attentionCount()')}")
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        check('Aufgabe erledigt ✓' in await chef.evaluate("notes.map(n=>n.title)") and (await chef.title()).startswith('('), f"Chef: Meldung + Zahl im Titel ({await chef.title()})")
        fav = await chef.evaluate("document.querySelector('link[rel=icon]').href.length")
        check(fav > 1000, "Tab-Symbol mit roter Zahl wird gezeichnet")

        # App-Modus (wie später über https): Manifest, Symbole, Service Worker
        app = await (await b.new_context()).new_page(); app.on('pageerror', lambda e: errs.append('app: ' + str(e)))
        await app.goto('http://localhost:8765/'); await app.wait_for_timeout(500)
        man = await app.evaluate("(async()=>{const l=document.querySelector('link[rel=manifest]'); if(!l) return null; const r=await fetch(l.href); return await r.json();})()")
        check(man and man['display'] == 'standalone' and len(man['icons']) == 2, "App: Manifest vorhanden und gültig")
        ok_icons = await app.evaluate("Promise.all(['icon-192.png','icon-512.png'].map(u=>fetch(u).then(r=>r.ok)))")
        check(all(ok_icons), "App: Symbole erreichbar")
        sw = await app.evaluate("navigator.serviceWorker.ready.then(r=>!!r.active)")
        check(sw, "App: Service Worker läuft (Voraussetzung für Installation)")
        await app.reload(); await app.wait_for_timeout(300)
        check(await app.evaluate("!!navigator.serviceWorker.controller"), "App: Seite wird vom Service Worker bedient (startet auch offline)")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
