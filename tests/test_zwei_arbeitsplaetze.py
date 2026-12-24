import asyncio
from playwright.async_api import async_playwright
FAKE = """
(()=>{ function fh(path){ return { async getFile(){ const r=await fetch('/fs/'+path); const t=await r.text(); return {lastModified:+r.headers.get('X-Mod'), text:async()=>t}; },
  async createWritable(){ let buf=''; return { async write(x){buf+=x}, async close(){ await fetch('/fs/'+path,{method:'PUT',body:buf}); } }; } }; }
 function dh(prefix){ return { name:'Aufgaben-Kalender', async getFileHandle(n){ return fh(prefix+n); }, async getDirectoryHandle(n){ return dh(prefix+n+'__'); } }; }
 window.__fake = dh(''); })();
"""
async def open_pc(b, origin, roleName, errs):
    c=await b.new_context(viewport={'width':1300,'height':900}, locale='de-DE', timezone_id='Europe/Berlin')
    pg=await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pg.on('pageerror',lambda e:errs.append(origin+': '+str(e)))
    await pg.goto(origin+'/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f"text={roleName} >> nth=0"); await pg.wait_for_timeout(400)
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1'); render()")
    return pg
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=__import__('os').environ.get('CHROME') or None); errs=[]
        chef=await open_pc(b,'http://localhost:8765','Chef-Büro',errs)
        await chef.screenshot(path='screenshot_0.png')
        # close settings dlg if open
        if await chef.evaluate("document.getElementById('dlg').open"): await chef.click("#dlgF >> text=Schließen")
        wawi=await open_pc(b,'http://127.0.0.1:8765','Warenwirtschaft',errs)
        if await wawi.evaluate("document.getElementById('dlg').open"): await wawi.click("#dlgF >> text=Schließen")
        # Chef: task
        await chef.fill("#nTitle","Retouren vorbereiten"); await chef.click("text=Aufgabe anlegen"); await chef.wait_for_timeout(400)
        # Chef: recurring event weekly Mo,Mi red important
        await chef.click(".tab[data-view=cal]"); await chef.wait_for_timeout(200)
        await chef.click("text=+ Termin eintragen")
        await chef.fill("#evTitle","Retouren-Abholung Phoenix"); await chef.fill("#evStart","10:00")
        await chef.select_option("#rType","custom"); await chef.select_option("#rUnit","week")
        await chef.check("#rDays input[value='0']"); await chef.check("#rDays input[value='2']")
        await chef.click(".sw[data-c=rot]"); await chef.check("#evPrio"); await chef.fill("#evLink","X:\\Rechnungen")
        await chef.screenshot(path='screenshot_1.png')
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(300)
        # monthly 3rd tuesday
        await chef.click("text=+ Termin eintragen"); await chef.fill("#evTitle","Teambesprechung")
        await chef.select_option("#rType","month"); await chef.select_option("#rMonthMode","nth"); await chef.click(".sw[data-c=gruen]")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(300)
        # event soon with reminder -> now+10min
        t=await chef.evaluate("(()=>{const d=new Date(Date.now()+10*60000);return pad(d.getHours())+':'+pad(d.getMinutes())})()")
        await chef.click("text=+ Termin eintragen"); await chef.fill("#evTitle","Außendienst Firma X"); await chef.fill("#evStart",t); await chef.click(".sw[data-c=lila]")
        await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(800)
        await chef.screenshot(path='screenshot_2.png')
        # WaWi reload
        await wawi.evaluate("reload(true)"); await wawi.wait_for_timeout(800)
        await wawi.screenshot(path='screenshot_3.png')
        print('wawi notes', await wawi.evaluate("notes.map(n=>n.title)"), await wawi.title())
        await wawi.click(".task button:has-text('✓ Erledigt') >> nth=0"); await wawi.fill("#dName","MK"); await wawi.click("text=Als erledigt markieren"); await wawi.wait_for_timeout(500)
        await chef.evaluate("reload(true)"); await chef.wait_for_timeout(600)
        print('chef notes', await chef.evaluate("notes.map(n=>n.title)"), await chef.title())
        await chef.click("#bellBtn"); await chef.wait_for_timeout(200)
        await chef.screenshot(path='screenshot_4.png')
        await chef.click("#bellBtn"); await chef.click("text=Nächste 30 Tage"); await chef.wait_for_timeout(200)
        await chef.screenshot(path='screenshot_5.png', full_page=True)
        # occurrence checks
        print(await chef.evaluate("(()=>{const e=data.events.find(x=>x.title.startsWith('Teamb'));return [e.date, recText(e), ['2027-01-19','2027-01-12','2027-02-16'].map(d=>occursOn(e,d))]})()"))
        print("ERRS",errs)
        await b.close()
asyncio.run(main())
