"""Version 7.45 – Chat: Nachrichten an einen Arbeitsplatz melden sich NUR dort, auch wenn sie wichtig sind
(nicht bei anderen Arbeitsplätzen, nicht an den übrigen PCs des Absender-Arbeitsplatzes). Nur erfundene Namen."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

STATE = "[window.__plays.filter(p => p[0] === 'chat').length, window.__notifs.length, notes.filter(n => n.cat === 'chat').length, document.querySelectorAll('.toast.chat').length]"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs)
        bo1 = await open_pc(b, 'http://pc3.localhost:8765', 'Backoffice', errs)
        bo2 = await open_pc(b, 'http://pc4.localhost:8765', 'Backoffice', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.55', "Version 7.45")
        pcs = {'Chef': chef, 'HV': hv, 'BO1': bo1, 'BO2': bo2}

        async def send(pg, text, to, imp):
            await pg.evaluate(f"(async () => {{ await mutate(d => {{ d.chat ||= []; d.chat.push({{ id: 'c' + uid(), at: Date.now(), pc: PC, role, name: ROLES[role], text: {json.dumps(text)}, to: {json.dumps(to)}, imp: {str(imp).lower()} }}); }}); }})()")

        async def round_(sender, text, to, imp, lv):
            for pg in pcs.values():
                await pg.evaluate(f"(async () => {{ await setNp('chatLevel', '{lv}'); }})()")
            await sync(*pcs.values())
            for pg in pcs.values(): await fresh(pg)
            await send(pcs[sender], text, to, imp)
            await sync(*pcs.values())
            return {n: await pg.evaluate(STATE) for n, pg in pcs.items()}

        for lv in ('alle', 'mich', 'wichtig'):
            for sender, imp, text in (('Chef', True, 'Bitte Lieferung prüfen'), ('Chef', False, 'Das ist wichtig: Kasse'), ('BO1', True, 'Rückruf Großhandel')):
                r = await round_(sender, text, 'hv', imp, lv)
                tag = f"[{lv}] {sender} → HV ({'❗ markiert' if imp else '„wichtig“ im Text'})"
                check(r['HV'][0] >= 1 and r['HV'][3] == 1, f"{tag}: HV wird gemeldet {r['HV']}")
                for n in ('BO1', 'BO2', 'Chef'):
                    if n == sender: continue
                    check(r[n] == [0, 0, 0, 0], f"{tag}: {n} bekommt keine Meldung {r[n]}")
            await sync(hv)
        check(await hv.evaluate("chatUnread()") > 0 and await bo2.evaluate("chatUnread()") == 0, "Rote Zahl am 💬 nur beim Empfänger")

        # Nachricht an alle (wichtig) → alle anderen Arbeitsplätze und die übrigen PCs des eigenen wie bisher
        r = await round_('BO1', 'Wichtig: Teambesprechung', '', True, 'wichtig')
        check(all(r[n][3] == 1 for n in ('HV', 'Chef')) and r['BO1'] == [0, 0, 0, 0] and r['BO2'] == [0, 0, 0, 0], f"Wichtige Nachricht an alle: bei den anderen Arbeitsplätzen gemeldet, nicht am eigenen (auch nicht am 2. Backoffice-PC) {r}")
        # An Backoffice → beide Backoffice-PCs, nicht HV
        r = await round_('Chef', 'Wichtig: Bestellung', 'backoffice', True, 'alle')
        check(r['BO1'][3] == 1 and r['BO2'][3] == 1 and r['HV'] == [0, 0, 0, 0], f"An Backoffice: beide Backoffice-PCs, HV nicht {r}")

        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('meldet sich die Nachricht <b>nur dort</b>' in g, "Anleitung erklärt: nur beim gewählten Arbeitsplatz")
        check(not errs, f"Keine Fehler {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

asyncio.run(main())
