"""Test Version 7.26: 📖 Anleitung (Knopf oben links in der Kopfzeile, von jedem Reiter erreichbar): Übersicht, Themen,
Sprung-Knöpfe zu Reitern/Einstellungen, Suche (Umlaute, mehrere Wörter), Zurück. Erst tests/testserver.py frisch starten."""
import asyncio, os, json
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, CHROME, HERE

TOPICS = ['start', 'cal', 'tasks', 'chat', 'areas', 'apo', 'memo', 'vac', 'chefcal', 'notif', 'settings', 'help']

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs, h=900)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.42', "Version 7.30")

        # ---------- Knopf oben links, von jedem Reiter erreichbar ----------
        for w in (1212, 1400, 1920):
            await chef.set_viewport_size({'width': w, 'height': 900}); await chef.wait_for_timeout(200)
            r = await chef.evaluate("(() => { const g = document.getElementById('guideBtn').getBoundingClientRect(), t = document.querySelector('.htools').getBoundingClientRect(), tb = document.querySelector('.tabs').getBoundingClientRect(); return [Math.round(g.left), Math.round(g.right), Math.round(t.left), Math.round(g.top), Math.round(tb.bottom), Math.round(t.top), Math.round(t.bottom), document.documentElement.scrollWidth, innerWidth]; })()")
            check(r[0] < 40 and r[1] < r[2] and r[3] >= r[4] - 2 and r[3] < r[6] and r[7] <= r[8], f"Breite {w}: „📖 Anleitung“ ganz links unter den Reitern, links neben der Symbolleiste {r}")
        await chef.set_viewport_size({'width': 1400, 'height': 900})
        for v in ('cal', 'areas', 'apo', 'memo', 'vac'):
            await chef.evaluate(f"setView('{v}')"); await chef.wait_for_timeout(200)
            await chef.click("#guideBtn"); await chef.wait_for_timeout(250)
            ok = await chef.evaluate(f"view === 'guide' && guidePrev === '{v}' && document.getElementById('guideBtn').classList.contains('active')")
            check(ok and await chef.locator(".gtile").count() == await chef.evaluate("GUIDE().length"), f"Aus Reiter „{v}“: Anleitung öffnet mit Übersicht (alle Themen)")
        await chef.evaluate("openSettings('tone')"); await chef.wait_for_timeout(200); await chef.click("#guideBtn"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view === 'guide' && guidePrev === 'vac'"), "Auch aus den Einstellungen erreichbar (Zurück führt zum letzten Reiter)")

        # ---------- Übersicht ----------
        await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(150); await chef.click("#guideBtn"); await chef.wait_for_timeout(250)
        check('Memos' in await chef.inner_text(".gfrom"), "Hinweis „Sie kommen gerade aus Memos“")
        await chef.click(".gfrom button"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("guideTopic") == 'memo' and 'Meine Memos' in await chef.inner_text("#gBody"), "„Anleitung dazu öffnen“ zeigt das Thema Memos")
        nav = await chef.locator("#gNav button").evaluate_all("l => l.map(x => x.dataset.g)")
        check(nav == TOPICS, f"Themenliste links vollständig {nav}")

        # ---------- jedes Thema ----------
        bad = []
        for k in TOPICS:
            await chef.click(f"#gNav button[data-g={k}]"); await chef.wait_for_timeout(120)
            n = await chef.locator("#gBody .gsec").count()
            txt = await chef.inner_text("#gBody")
            if n < 2 or len(txt) < 400 or 'undefined' in txt or '${' in txt: bad.append((k, n, len(txt)))
        check(not bad, f"Alle Themen haben Inhalt, ohne Platzhalter {bad}")
        # alle Sprung-Ziele gültig
        r = await chef.evaluate("""(() => { const keys = SET_SECS.map(s => s[0]), out = [];
          GUIDE().forEach(t => t.s.forEach(s => { const h = s[1];
            [...h.matchAll(/openSettings\\('([a-z]+)'\\)/g)].forEach(m => { if (!keys.includes(m[1])) out.push('set:' + m[1]); });
            [...h.matchAll(/guideGo\\('([a-z]+)'\\)/g)].forEach(m => { if (!GV[m[1]]) out.push('view:' + m[1]); });
            [...h.matchAll(/guideOpen\\('([a-z]+)'\\)/g)].forEach(m => { if (!GUIDE().some(x => x.k === m[1])) out.push('topic:' + m[1]); }); })); return out; })()""")
        check(r == [], f"Alle Knöpfe und Verweise zeigen auf vorhandene Bereiche {r}")
        quick = await chef.evaluate("(() => { guideOpen('start'); return [...document.querySelectorAll('.gquick button')].map(b => b.getAttribute('onclick')); })()")
        missing = []
        for q in quick:
            await chef.evaluate(q); await chef.wait_for_timeout(150)
            k, i = q.split("'")[1], q.split(',')[1].rstrip(')')
            if not await chef.evaluate(f"!!document.getElementById('g_{k}_{i}')"): missing.append(q)
            await chef.evaluate("guideOpen('start')")
        check(len(quick) == 10 and not missing, f"„Häufig gesucht“: alle 10 Knöpfe springen zum richtigen Abschnitt {missing}")

        # ---------- Sprung-Knöpfe ----------
        await chef.evaluate("guideOpen('vac')"); await chef.wait_for_timeout(150)
        await chef.click("#gBody .ghead .gbtn"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("view") == 'vac', "„➜ Zum Reiter … wechseln“ öffnet die Urlaubsplanung")
        await chef.evaluate("openGuide('notif')"); await chef.wait_for_timeout(200)
        await chef.click("#gBody button:has-text('Töne & Lautstärke')"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("view === 'settings' && setSec === 'tone'"), "„⚙️ …“ öffnet die passende Einstellung")
        await chef.evaluate("openGuide('cal')"); await chef.wait_for_timeout(200)
        await chef.click("#gBody a.glink:has-text('Aufgaben-Leiste')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view === 'guide' && guideTopic === 'tasks'"), "Verweis im Text öffnet das andere Thema")
        await chef.click("#gBody .gtoc a >> nth=2"); await chef.wait_for_timeout(700)
        r = await chef.evaluate("(() => { const e = document.getElementById('g_tasks_2').getBoundingClientRect(); return [e.top >= -5 && e.top < innerHeight / 2, document.getElementById('g_tasks_2').classList.contains('setflash')]; })()")
        check(r == [True, True], f"„Inhalt“ springt zum Abschnitt und hebt ihn hervor {r}")
        await chef.click(".gnext button:has-text('Team-Chat')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("guideTopic") == 'chat', "„Weiter ›“ unten führt zum nächsten Thema")

        # ---------- Suche ----------
        await chef.evaluate("scrollTo(0, 0)"); await chef.click("#guideQ"); await chef.keyboard.type("urlaub beantragen", delay=20); await chef.wait_for_timeout(400)
        first = await chef.locator(".ghit >> nth=0").inner_text()
        check(await chef.evaluate("document.activeElement.id") == 'guideQ' and 'Urlaub oder Fortbildung beantragen' in first and await chef.locator(".ghit mark").count() > 0, f"Suche „urlaub beantragen“: richtiger erster Treffer, markiert, Feld behält den Cursor ({first[:60]!r})")
        await chef.click(".ghit >> nth=0"); await chef.wait_for_timeout(700)
        r = await chef.evaluate("[guideTopic, guideQ, document.getElementById('guideQ').value, (() => { const e = document.querySelector('.gsec.setflash'); return e ? e.id : ''; })()]")
        check(r[0] == 'vac' and r[1] == '' and r[2] == '' and r[3].startswith('g_vac_'), f"Klick auf Treffer öffnet das Thema am richtigen Abschnitt {r}")
        for q, want in (('kuerzel', 'Kürzel'), ('Schrift größer', 'Schrift größer machen'), ('punkt rot', 'Punkt rot'), ('memo merken', 'Meine Memos'), ('stumm', 'stumm'), ('krank vertretung', 'Krank oder Urlaub')):
            await chef.fill("#guideQ", q); await chef.wait_for_timeout(350)
            t = await chef.inner_text("#gRes")
            check(want.lower() in t.lower() and await chef.locator(".ghit").count() > 0, f"Suche „{q}“ findet „{want}“")
        await chef.fill("#guideQ", "xyzqwv"); await chef.wait_for_timeout(350)
        check('Nichts gefunden' in await chef.inner_text("#gRes"), "Unbekanntes Wort: „Nichts gefunden“ mit Tipp")
        await chef.fill("#guideQ", "<img src=x onerror=window.__x=1>"); await chef.wait_for_timeout(350)
        check(not await chef.evaluate("window.__x || 0") and await chef.locator("#gRes img").count() == 0, "Suchtext wird sicher angezeigt")
        await chef.fill("#guideQ", ""); await chef.wait_for_timeout(350)
        check(await chef.locator("#gRes").count() == 0 and await chef.locator("#gBody .gsec").count() > 0, "Suchfeld leeren: wieder das Thema")
        await chef.fill("#guideQ", "memo"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("updateBusy()"), "Während gesucht wird, kein stilles Update")
        await chef.fill("#guideQ", ""); await chef.wait_for_timeout(300)

        # ---------- Zurück, Update-Merker, Hilfe-Fenster, „So funktioniert es“ ----------
        await chef.evaluate("setView('areas')"); await chef.wait_for_timeout(150); await chef.click("#guideBtn"); await chef.wait_for_timeout(200)
        check('Arbeitsbereiche' in await chef.inner_text("#guideBack"), "Zurück-Knopf nennt den letzten Reiter")
        check("view === 'guide' ? guidePrev" in await chef.evaluate("doUpdate.toString()"), "Stilles Update merkt sich statt der Anleitung den letzten Reiter")
        await chef.click("#guideBack"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("view") == 'areas', "„← Zurück“ führt zum Reiter zurück")
        await chef.click("#helpBtn"); await chef.wait_for_timeout(200)
        await chef.click("#dlg button:has-text('Zur Anleitung')"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("view === 'guide' && !document.getElementById('dlg').open"), "Hilfe-Fenster (❔) hat „📖 Zur Anleitung“")
        await chef.evaluate("openSettings('info')"); await chef.wait_for_timeout(200)
        await chef.click("#app button:has-text('Anleitung öffnen')"); await chef.wait_for_timeout(250)
        check(await chef.evaluate("view") == 'guide', "⚙️ → „So funktioniert es“ verweist auf die Anleitung")

        # ---------- Mitarbeiter-PC ----------
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs, h=900)
        await wawi.click("#guideBtn"); await wawi.wait_for_timeout(250)
        await wawi.evaluate("guideOpen('memo')"); await wawi.wait_for_timeout(150)
        check(await wawi.locator("#gBody .gchef").count() >= 1 and await wawi.locator("#gBody .gsec").count() == await wawi.evaluate("GUIDE().find(t => t.k === 'memo').s.length"), "Mitarbeiter-PC: Anleitung vollständig, Chef-Teile gekennzeichnet")

        # ---------- schmales Fenster ----------
        await chef.set_viewport_size({'width': 800, 'height': 900}); await chef.evaluate("openGuide('vac')"); await chef.wait_for_timeout(300)
        r = await chef.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        check(r[0] <= r[1], f"Schmales Fenster: nichts ragt heraus {r}")
        await chef.set_viewport_size({'width': 1212, 'height': 900}); await chef.evaluate("setView('memo')"); await chef.wait_for_timeout(200)
        await chef.click("#guideBtn"); await chef.wait_for_timeout(300); await chef.screenshot(path='screenshot_v726_anleitung.png')
        await chef.fill("#guideQ", "urlaub beantragen"); await chef.wait_for_timeout(400); await chef.screenshot(path='screenshot_v726_suche.png')
        await chef.click(".ghit >> nth=0"); await chef.wait_for_timeout(800); await chef.screenshot(path='screenshot_v726_thema.png')
        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER gefunden' if check.failed else 'alles OK')

if __name__ == "__main__":
    asyncio.run(main())
