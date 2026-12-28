"""Version 7.50 – Chat: Reaktionen auf Nachrichten (👍, 👎, ⋯ mit allen Emojis). Nur sichtbar an der Nachricht
(„Warenwirtschaft 👍“), KEINE Meldung, kein Ton, keine Zahl. Je Arbeitsplatz eine Reaktion, nochmal = zurücknehmen.
Chef-Büro (localhost), HV (127.0.0.1), Warenwirtschaft (pc3.localhost). Nur erfundene Namen."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

STATE = "[window.__plays.length, window.__notifs.length, notes.length, document.querySelectorAll('#toasts .toast').length, chatUnread(), attentionCount()]"
MSG = "#chatList .cm[data-id=cR1]"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        hv = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs)
        ww = await open_pc(b, 'http://pc3.localhost:8765', 'Warenwirtschaft', errs)
        pcs = [chef, hv, ww]
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.50', "Version 7.50 in index.html und version.json")
        await chef.evaluate("(async () => { await mutate(d => { d.chat ||= []; d.chat.push({ id: 'cR1', at: Date.now(), pc: PC, role: 'chef', name: 'Chef-Büro', text: 'Lieferung ist da, bitte einräumen', to: '', imp: false }); }); })()")
        await chef.wait_for_timeout(300); await sync(*pcs)
        for pg in pcs:
            await pg.evaluate("setView('cal'); chatMarkRead()"); await pg.wait_for_timeout(200)
        await sync(*pcs)
        for pg in pcs: await fresh(pg)
        for pg in pcs: await pg.evaluate("window.__plays = []; window.__notifs = []; 0")
        before = {i: await pg.evaluate(STATE) for i, pg in enumerate(pcs)}

        # ---------- 1. Knöpfe unter jeder Nachricht ----------
        btns = await hv.evaluate(f"[...document.querySelectorAll('{MSG} .cra button')].map(b => b.textContent)")
        check(btns == ['👍', '👎', '⋯'], f"Unter der Nachricht: 👍, 👎 und ⋯ {btns}")
        check(await chef.locator(f"{MSG} .cra").count() == 1, "Auch unter der eigenen Nachricht")
        check(await hv.locator(f"{MSG} .creact").count() == 0, "Ohne Reaktion: nichts darunter")

        # ---------- 2. HV: Daumen hoch ----------
        await hv.click(f"{MSG} .cra button:has-text('👍')"); await hv.wait_for_timeout(600)
        r = await hv.evaluate("data.chat.find(m => m.id === 'cR1').react")
        check(r and r['hv']['e'] == '👍' and r['hv']['pc'] and r['hv']['at'] > 0 and len(r) == 1, f"In der Datei: Reaktion des Arbeitsplatzes HV {r}")
        check('HV 👍' in await hv.inner_text(f"{MSG} .creact") and await hv.locator(f"{MSG} .crx.me").count() == 1 and await hv.locator(f"{MSG} .crb.on").count() == 1, "HV sieht „HV 👍“ (eigene hervorgehoben, Knopf markiert)")
        await sync(*pcs)
        check('HV 👍' in await chef.inner_text(f"{MSG} .creact") and 'HV 👍' in await ww.inner_text(f"{MSG} .creact"), "Chef-Büro und Warenwirtschaft sehen „HV 👍“ klein unter der Nachricht")
        check(await chef.locator(f"{MSG} .crx.me").count() == 0, "… bei den anderen nicht als eigene hervorgehoben")

        # ---------- 3. Warenwirtschaft: ⋯ → beliebiges Emoji ----------
        await ww.click(f"{MSG} .crmore"); await ww.wait_for_timeout(300)
        check(await ww.locator("#crPop").count() == 1 and await ww.locator("#crPop .emo button").count() >= 40, "⋯ öffnet ein kleines Fenster mit vielen Emojis")
        await ww.evaluate("render()"); await ww.wait_for_timeout(200)
        check(await ww.locator("#crPop").count() == 1, "Fenster bleibt beim Neuzeichnen offen")
        await ww.click("#crPop .emo button:has-text('🎉')"); await ww.wait_for_timeout(600)
        check(await ww.locator("#crPop").count() == 0 and await ww.evaluate("data.chat.find(m => m.id === 'cR1').react.wawi.e") == '🎉', "Emoji gewählt: Fenster zu, Reaktion gespeichert")
        t = await ww.inner_text(f"{MSG} .creact")
        check('HV 👍' in t and 'Warenwirtschaft 🎉' in t, f"Beide Reaktionen sichtbar, in Reihenfolge ({t})")
        check(await ww.locator(f"{MSG} .crmore.on").count() == 1, "⋯ markiert, wenn ein anderes Emoji gewählt ist")
        await ww.screenshot(path=os.path.join(HERE, 'screenshot_v750_reaktionen.png'))
        # ersetzen und zurücknehmen
        await ww.click(f"{MSG} .cra button:has-text('👎')"); await ww.wait_for_timeout(600)
        r = await ww.evaluate("data.chat.find(m => m.id === 'cR1').react")
        check(r['wawi']['e'] == '👎' and r['hv']['e'] == '👍', "Anderes Emoji ersetzt die eigene Reaktion (eine je Arbeitsplatz)")
        await ww.click(f"{MSG} .cra button:has-text('👎')"); await ww.wait_for_timeout(600)
        r = await ww.evaluate("data.chat.find(m => m.id === 'cR1').react")
        check('wawi' not in r and r['hv']['e'] == '👍', "Dasselbe Emoji nochmal nimmt die Reaktion zurück")
        await ww.click(f"{MSG} .crmore"); await ww.wait_for_timeout(200)
        await ww.click("#chatIn"); await ww.wait_for_timeout(300)
        check(await ww.locator("#crPop").count() == 0, "Klick daneben schließt das Fenster")
        await ww.click(f"{MSG} .crmore"); await ww.wait_for_timeout(200); await ww.keyboard.press('Escape'); await ww.wait_for_timeout(200)
        check(await ww.locator("#crPop").count() == 0, "Esc schließt das Fenster")
        await ww.click(f"{MSG} .crmore"); await ww.wait_for_timeout(200)
        await ww.click("#crPop .emo button:has-text('☕')"); await ww.wait_for_timeout(500)
        await ww.click(f"{MSG} .crmore"); await ww.wait_for_timeout(200)
        await ww.click("#crPop .crdel"); await ww.wait_for_timeout(500)
        check('wawi' not in await ww.evaluate("data.chat.find(m => m.id === 'cR1').react"), "„Meine Reaktion entfernen“ im Fenster")
        # Chef reagiert auf die eigene Nachricht
        await sync(*pcs)
        await chef.click(f"{MSG} .cra button:has-text('👍')"); await chef.wait_for_timeout(600)
        await sync(*pcs)
        t = await hv.inner_text(f"{MSG} .creact")
        check('HV 👍' in t and 'Chef-Büro 👍' in t, f"Chef-Büro reagiert auch auf die eigene Nachricht ({t})")
        tip = await hv.get_attribute(f"{MSG} .crx[data-r=hv]", 'title')
        check('HV' in tip and 'Uhr' in tip or ':' in tip, f"Hinweistext mit Zeitpunkt: {tip}")

        # ---------- 4. KEINE Meldung ----------
        await asyncio.sleep(1); await sync(*pcs); await asyncio.sleep(1)
        after = {i: await pg.evaluate(STATE) for i, pg in enumerate(pcs)}
        for i, n in enumerate(['Chef-Büro', 'HV', 'Warenwirtschaft']):
            check(after[i] == before[i], f"{n}: kein Ton, keine Windows-Meldung, nichts unter der Glocke, kein Hinweisfenster, keine Zahl {before[i]} → {after[i]}")
        check(await chef.locator(f"{MSG}.unread").count() == 0 and await hv.locator(f"{MSG}.unread").count() == 0, "Nachricht wird durch Reaktionen nicht wieder „neu“")

        # ---------- 5. Gleichzeitig zwei Arbeitsplätze ----------
        await hv.evaluate("chatReact('cR1', '👍')"); await ww.evaluate("chatReact('cR1', '😊')"); await hv.wait_for_timeout(1500)
        await sync(*pcs)
        r = await chef.evaluate("data.chat.find(m => m.id === 'cR1').react")
        check(r.get('wawi', {}).get('e') == '😊' and 'hv' not in r and r['chef']['e'] == '👍', f"Gleichzeitig: beide Änderungen kommen an {r}")

        # ---------- 6. Daten säubern, HTML-Schutz, Archiv ----------
        await chef.evaluate("""(async () => { await mutate(d => { const m = d.chat.find(x => x.id === 'cR1');
            m.react = { hv: { e: '<img src=x onerror=alert(1)>', at: 1 }, wawi: { e: '👍', at: 5, name: '<b>X</b>' }, __proto__x: { e: '👍' }, gast: { e: '👍' }, backoffice: 'kaputt' };
            d.chat.push({ id: 'cR2', at: Date.now(), pc: 'x', role: 'hv', name: 'HV', text: 'Zweite', to: '', react: 'quatsch' }); }); })()""")
        await chef.wait_for_timeout(400)
        r = await chef.evaluate("[data.chat.find(m => m.id === 'cR1').react, 'react' in data.chat.find(m => m.id === 'cR2')]")
        check(list(r[0].keys()) == ['wawi'] and r[1] is False, f"Kaputte/fremde Reaktionen werden entfernt {r}")
        await chef.evaluate("render()"); await chef.wait_for_timeout(200)
        check(await chef.locator("#chatList img, #chatList .crx b").count() == 0 and 'Warenwirtschaft 👍' in await chef.inner_text(f"{MSG} .creact"), "HTML-Schutz bei Reaktionen")
        h = await chef.evaluate("chatMsgHtml(data.chat.find(m => m.id === 'cR1'), new Set(), true)")
        check('class="cra"' not in h and 'creact' in h, "Archiv: Reaktionen sichtbar, aber keine Knöpfe")
        check(await chef.evaluate("chatReactOk('👎') && chatReactOk('🎉') && !chatReactOk('x') && !chatReactOk(null)"), "Nur Emojis aus der Liste")

        # ---------- 7. Anleitung ----------
        g = await chef.evaluate("GUIDE().find(t => t.k === 'chat').s.find(s => s[0].includes('reagieren'))")
        check(g and 'keine Meldung' in g[1] and '⋯' in g[1] and 'Zurücknehmen' in g[1], "Anleitung: „👍 Auf eine Nachricht reagieren“")
        await chef.evaluate("openGuide('chat')"); await chef.fill('#guideQ', 'daumen'); await chef.wait_for_timeout(400)
        check('reagieren' in await chef.inner_text('#gBody'), "Suche „daumen“ findet den Abschnitt")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
