"""Test Version 7.41: Meldungen, rote Zahlen, Chat-Lesestand und „neue Memos“ gelten je ARBEITSPLATZ, nicht je PC.
Drei PCs: Chef-Büro (localhost), HV 1 (127.0.0.1), HV 2 (pc3.localhost).
Erst tests/testserver.py frisch starten. Nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE, sync

async def wait_save(*pgs):
    for pg in pgs:
        await pg.wait_for_timeout(500); await pg.evaluate("inboxFlush()"); await pg.wait_for_timeout(500)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        hv1 = await open_pc(b, 'http://127.0.0.1:8765', 'HV', errs, h=900)
        hv2 = await open_pc(b, 'http://pc3.localhost:8765', 'HV', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.41', "Version 7.41")

        # ================= 1. Chat: Chef schreibt vom Büro-PC an HV, wechselt dann am selben PC zu HV =================
        await chef.evaluate("setView('cal'); chatTo = 'hv'; render()"); await chef.wait_for_timeout(200)
        await chef.fill("#chatIn", "Bitte die Lieferung Beispiel prüfen"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(700)
        mid = await chef.evaluate("data.chat[data.chat.length - 1].id")
        check(await chef.evaluate("chatUnread()") == 0, "Chef-Büro: eigene Nachricht ist nicht ungelesen")
        await sync(hv1, hv2)
        r = [await pg.evaluate("[chatUnread(), document.getElementById('chatN').textContent, document.getElementById('chatN').style.display]") for pg in (hv1, hv2)]
        check(r == [[1, '1', ''], [1, '1', '']], f"Beide HV-PCs: 1 ungelesene Nachricht mit roter Zahl {r}")
        await chef.evaluate("switchRole('hv')"); await chef.wait_for_timeout(700)
        r = await chef.evaluate(f"[role, chatUnread(), document.getElementById('chatN').textContent, document.querySelector('#chatCard .cm[data-id=\"{mid}\"]')?.classList.contains('own'), document.querySelector('#chatCard .cm[data-id=\"{mid}\"]')?.classList.contains('unread')]")
        check(r == ['hv', 1, '1', False, True], f"Büro-PC als HV: die Nachricht des Chefs ist neu (nicht „eigene“) {r}")
        toast2 = await hv2.locator("#toasts .toast.chat").count()
        await hv1.evaluate("openChat()"); await hv1.wait_for_timeout(800)
        check(await hv1.evaluate("chatUnread()") == 0, "HV 1 liest den Chat")
        st = await hv1.evaluate("data.settings.chatSeen && data.settings.chatSeen.hv")
        check(st and st['t'] > 0 and mid in st['ids'], f"Gelesen-Stand gemeinsam für den Arbeitsplatz gespeichert {st}")
        await sync(hv2, chef)
        r = [await pg.evaluate("[chatUnread(), document.getElementById('chatN').style.display, document.querySelectorAll('#toasts .toast.chat').length]") for pg in (hv2, chef)]
        check(r == [[0, 'none', 0], [0, 'none', 0]], f"HV 2 und Büro-PC (als HV): Zahl und Chat-Hinweis sofort weg (vorher Hinweisfenster an HV 2: {toast2}) {r}")
        await chef.evaluate("switchRole('chef')"); await chef.wait_for_timeout(700)
        check(await chef.evaluate("[role, chatUnread()]") == ['chef', 0], "Zurück im Chef-Büro: nichts Ungelesenes (Nachricht war vom Chef-Büro)")
        await hv2.evaluate("setView('cal'); chatTo = ''; render()"); await hv2.wait_for_timeout(200)
        await hv2.fill("#chatIn", "Kasse 2 ist frei"); await hv2.press("#chatIn", "Enter"); await hv2.wait_for_timeout(700)
        await sync(chef, hv1)
        r = [await chef.evaluate("chatUnread()"), await hv1.evaluate("chatUnread()")]
        check(r == [1, 0], f"Nachricht von HV an alle: Chef-Büro 1 neu, der andere HV-PC (gleicher Arbeitsplatz) 0 {r}")
        await chef.evaluate("openChat()"); await chef.wait_for_timeout(700)

        # ================= 2. Glocke: dieselbe Meldung an zwei HV-PCs, einmal lesen → überall gelesen =================
        await chef.evaluate("""mutate(d => d.events.push({ id: 'e741', title: 'Besprechung Beispiel', date: today(), allDay: true, color: 'blue', for: ['hv'], createdAt: Date.now(), createdBy: 'Chef-Büro', createdByRole: 'chef', updatedAt: Date.now() }))""")
        await chef.wait_for_timeout(600)
        await sync(hv1, hv2); await wait_save(hv1, hv2); await sync(hv1, hv2)
        inb = await hv1.evaluate("inboxOf(data, 'hv').filter(n => (n.text || '').includes('Besprechung Beispiel'))")
        check(len(inb) == 1, f"Gemeinsame Meldungsliste HV: die Meldung steht nur EINMAL drin (beide PCs haben sie erkannt) {len(inb)}")
        r = [await pg.evaluate("[notes.filter(n => (n.text || '').includes('Besprechung Beispiel')).length, unreadCount(), document.querySelectorAll('#toasts .toast').length]") for pg in (hv1, hv2)]
        check(r[0][0] == 1 and r[1][0] == 1 and r[0][1] >= 1 and r[1][1] >= 1 and r[0][2] >= 1 and r[1][2] >= 1, f"Beide HV-PCs: Meldung unter der Glocke und Hinweisfenster {r}")
        a1 = await hv1.evaluate("attentionCount()")
        await hv1.click("#toasts .toast:has-text('Besprechung Beispiel') >> text=OK"); await wait_save(hv1)
        await sync(hv2)
        r = await hv2.evaluate("[notes.find(n => (n.text || '').includes('Besprechung Beispiel')).read, document.querySelectorAll('#toasts .toast').length, unreadCount(), attentionCount()]")
        check(r[0] is True and r[1] == 0 and r[2] == 0, f"HV 2: nach „OK“ an HV 1 gelesen, Hinweisfenster weg, Glocke 0 {r}")
        check(await hv1.evaluate("attentionCount()") < a1, "Rote Zahl wird kleiner")

        # Arbeitsplatz-Wechsel: Glocke zeigt die Meldungen des eingestellten Arbeitsplatzes
        await hv1.evaluate("""mutate(d => d.events.push({ id: 'e742', title: 'Inventur Beispiel', date: today(), allDay: true, color: 'green', for: [], createdAt: Date.now(), createdBy: 'HV', createdByRole: 'hv', updatedAt: Date.now() }))""")
        await hv1.wait_for_timeout(600); await sync(chef); await wait_save(chef)
        check(await chef.evaluate("notes.some(n => (n.text || '').includes('Inventur Beispiel')) && !notes.some(n => (n.text || '').includes('Besprechung Beispiel'))"), "Chef-Büro: eigene Meldung (Inventur) unter der Glocke, nicht die der HV")
        await chef.evaluate("switchRole('hv')"); await chef.wait_for_timeout(700)
        r = await chef.evaluate("[notes.some(n => (n.text || '').includes('Besprechung Beispiel')), notes.some(n => (n.text || '').includes('Inventur Beispiel') && n.title.includes('Neuer Termin')), document.querySelectorAll('#toasts .toast').length]")
        check(r[0] and r[2] == 0, f"Büro-PC als HV: Glocke zeigt die HV-Meldungen, keine Hinweisfenster des Chef-Büros {r}")
        await chef.evaluate("switchRole('chef')"); await chef.wait_for_timeout(700)
        check(await chef.evaluate("notes.some(n => (n.text || '').includes('Inventur Beispiel'))"), "Zurück im Chef-Büro: wieder die eigenen Meldungen")

        # ================= 3. Erinnerung: an einem HV-PC bestätigt → am anderen still, auch an einem später gestarteten PC =================
        await chef.evaluate("""(() => { const t = new Date(Date.now() + 3 * 60000), hm = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0');
          return mutate(d => d.events.push({ id: 'e743', title: 'Anruf Großhandel Beispiel', date: today(), allDay: false, start: hm, end: hm, remind: 5, color: 'red', for: ['hv'], createdAt: Date.now() - 600000, createdBy: 'Chef-Büro', createdByRole: 'chef', updatedAt: Date.now() - 600000 })); })()""")
        await chef.wait_for_timeout(600)
        await sync(hv1, hv2); await hv1.evaluate("checkReminders()"); await hv2.evaluate("checkReminders()"); await wait_save(hv1, hv2); await sync(hv1, hv2)
        inb = await hv1.evaluate("inboxOf(data, 'hv').filter(n => n.kind === 'rem' && n.title.includes('Anruf Großhandel'))")
        check(len(inb) == 1 and inb[0]['k'].startswith('#e|e743|'), f"Erinnerung nur einmal in der Liste, mit fester Kennung {[x.get('k') for x in inb]}")
        r = [await pg.locator("#toasts .toast.ring:has-text('Anruf Großhandel')").count() for pg in (hv1, hv2)]
        check(r == [1, 1], f"Beide HV-PCs klingeln und zeigen das Hinweisfenster {r}")
        await hv2.click("#toasts .toast.ring:has-text('Anruf Großhandel') >> text=OK"); await wait_save(hv2); await sync(hv1)
        await hv1.evaluate("window.__plays=[]; notes.forEach(n => { if (n.kind === 'rem') n.ts -= 61000 }); ringAgain()")
        r = await hv1.evaluate("[document.querySelectorAll('#toasts .toast.ring').length, window.__plays.length, notes.find(n => n.title.includes('Anruf Großhandel')).read]")
        check(r == [0, 0, True], f"HV 1: nach Bestätigung an HV 2 kein Hinweisfenster, kein Nachklingeln {r}")
        await chef.evaluate("window.__plays=[]; switchRole('hv')"); await chef.wait_for_timeout(800); await chef.evaluate("checkReminders()"); await chef.wait_for_timeout(300)
        r = await chef.evaluate("[document.querySelectorAll('#toasts .toast').length, window.__plays.filter(x => x[0] === 'rem').length]")
        check(r == [0, 0], f"Büro-PC wechselt später zu HV: schon bestätigte Erinnerung meldet sich nicht noch einmal {r}")
        await chef.evaluate("switchRole('chef')"); await chef.wait_for_timeout(700)

        # ================= 4. „Alle gelesen“ und „Später“ wirken am ganzen Arbeitsplatz =================
        await chef.evaluate("""mutate(d => { ['Lager Beispiel A', 'Lager Beispiel B'].forEach((t, i) => d.events.push({ id: 'e75' + i, title: t, date: today(), allDay: true, color: 'blue', for: ['hv'], createdAt: Date.now(), createdBy: 'Chef-Büro', createdByRole: 'chef', updatedAt: Date.now() })); })""")
        await chef.wait_for_timeout(600); await sync(hv1, hv2); await wait_save(hv1, hv2); await sync(hv1, hv2)
        check(await hv1.evaluate("unreadCount()") >= 2, "Zwei neue Meldungen an HV")
        await hv2.click("#bellBtn"); await hv2.wait_for_timeout(200); await hv2.click("#nAllRead"); await wait_save(hv2); await sync(hv1)
        r = await hv1.evaluate("[unreadCount(), document.querySelectorAll('#toasts .toast:not(.chat)').length, document.getElementById('bellN').style.display]")
        check(r == [0, 0, 'none'], f"„✓ Alle gelesen“ an HV 2 → an HV 1 alles gelesen {r}")
        await hv2.evaluate("toggleNotes()")

        # ================= 5. Memos: „neu“ je Arbeitsplatz =================
        await chef.evaluate("""mutate(d => { d.memos = d.memos || {}; d.memos.items = d.memos.items || []; d.memos.items.push({ id: 'm741', title: 'Testmemo Beispiel', file: 'x741.docx', name: 'x.docx', size: 10, ext: 'docx', date: today(), createdAt: Date.now(), createdBy: 'Chef-Büro', createdByRole: 'chef' }); })""")
        await chef.wait_for_timeout(600); await sync(hv1, hv2)
        r = [await pg.evaluate("memoNewCount()") for pg in (hv1, hv2)]
        check(r == [1, 1], f"Neues Memo: an beiden HV-PCs „1 neu“ {r}")
        await hv1.evaluate("memoMarkOpened('m741')"); await hv1.wait_for_timeout(700); await sync(hv2, chef)
        r = [await hv2.evaluate("[memoNewCount(), document.getElementById('cntMemo').style.display]"), await chef.evaluate("memoNewCount()"), await hv2.evaluate("data.memos.seen.hv")]
        check(r[0] == [0, 'none'] and r[1] == 1 and 'm741' in r[2], f"An HV 1 geöffnet → an HV 2 nicht mehr neu, das Chef-Büro zählt weiter selbst {r}")

        # ================= 6. Bisherige Meldungen dieses PCs werden einmal übernommen =================
        await hv2.evaluate("""lsSet('notesMig', ''); lsSet('notes', JSON.stringify([{ id: 'old741', ts: Date.now() - 3600000, title: 'Alte Meldung Beispiel', text: 'von vor dem Update', kind: 'chg', read: false }])); notesInit()""")
        await wait_save(hv2); await sync(hv1)
        r = await hv1.evaluate("[notes.some(n => n.id === 'old741'), inboxOf(data, 'hv').some(n => n.id === 'old741')]")
        check(r == [True, True], f"Alte Meldungen (bis 7.40 je PC) stehen danach beim Arbeitsplatz {r}")

        # ================= 7. Schutz: kaputte und gefährliche Einträge =================
        await chef.evaluate("""mutate(d => { d.inbox.hv.push({ id: 'bad741', title: '<img src=x onerror="window.__x=1">', text: '<b>x</b>', kind: 'chg"><img src=x onerror=window.__x=2>', target: { view: 'cal', day: '2026-01-01', deep: { a: 1 } }, read: false, ts: Date.now() },
          { id: '"><svg onload=window.__x=3>', title: 'böse', ts: Date.now() }, 5, null, 'text');
          d.settings.chatSeen.hv.ids.push('"><x'); d.settings.chatSeen.wawi = 'kaputt'; d.memos.seen.hv.push(7); })""")
        await chef.wait_for_timeout(600); await sync(hv1); await hv1.click("#bellBtn"); await hv1.wait_for_timeout(300)
        r = await hv1.evaluate("""[window.__x || 0, notes.some(n => n.id === 'bad741'), notes.some(n => n.title === 'böse'), (notes.find(n => n.id === 'bad741') || {}).kind || '', JSON.stringify((notes.find(n => n.id === 'bad741') || {}).target),
          document.querySelector('#npanel .nitem[data-id="bad741"] b').textContent, data.settings.chatSeen.wawi === undefined, data.settings.chatSeen.hv.ids.includes('"><x'), data.memos.seen.hv.includes(7)]""")
        check(r[0] == 0 and r[1] and not r[2] and r[3] == '' and r[4] == '{"view":"cal","day":"2026-01-01"}' and r[5].startswith('<img') and r[6] and not r[7] and not r[8],
              f"Gefährliche/kaputte Einträge: nichts ausgeführt, nur sichere Felder, Text sicher angezeigt {r}")
        await hv1.evaluate("toggleNotes()")

        # ================= 8. Anleitung =================
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('je Arbeitsplatz' in g and 'an allen PCs' in g, "Anleitung: Meldungen gelten je Arbeitsplatz, gelesen an allen PCs")

        check(not errs, f"Keine Programmfehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
