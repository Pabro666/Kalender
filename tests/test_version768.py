"""Test Version 7.68: Urlaub & Stunden – „✅ Genehmigter Urlaub“ an Mitarbeiter-PCs ab Werk nur die eigenen (auch frühere, nach Jahren),
Fenster mit „Beantragt am“/„Genehmigt am“/Nachricht vom Chef-Büro, „📅 Im Kalender zeigen“ (markiert bis zum nächsten Klick),
neue Einstellungsseite ⚙️ → 🗂️ Kalender-Bereiche → 🏖️ Urlaubskalender mit E-Mail-Vorlagen (Platzhalter, Vorschau, Zurücksetzen).
Erst tests/testserver.py starten (frisch), dann diesen Test. Nur erfundene Namen."""
import asyncio, os, json, urllib.parse
from playwright.async_api import async_playwright
from test_version74 import open_pc, check, sync, fresh, CHROME, HERE

PEOPLE = "[{name:'Anna Beispiel', short:'AB', mail:'anna@beispiel.de'}, {name:'Bert Muster', short:'BM'}]"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        chef = await open_pc(b, 'http://localhost:8765', 'Chef-Büro', errs)
        wawi = await open_pc(b, 'http://127.0.0.1:8765', 'Warenwirtschaft', errs)
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'] == '7.76', "Version 7.68 in index.html und version.json")
        # Anträge: Anna – zwei frühere (letztes Jahr, vorletztes Jahr nicht nötig), ein kommender, ein abgelehnter; Bert – ein kommender
        D = lambda k: chef.evaluate(f"isoFromDnum(dnum(today()) + {k})")
        p1, p1e, p2, p2e, f1, f1e, n1, n1e, b1, b1e = [await D(k) for k in (-300, -296, -40, -38, 30, 34, 60, 61, 45, 47)]
        now = await chef.evaluate("Date.now()")
        await chef.evaluate(f"arMut(a => {{ a.people = {PEOPLE}; }})"); await chef.wait_for_timeout(250)
        js = f"""vacMut(v => {{ const mk = (id, who, from, to, st, extra) => ({{ id, who, short: who === 'Anna Beispiel' ? 'AB' : 'BM', kind: 'urlaub', from, to, prio: 'normal',
              note: 'GEHEIMER GRUND', noteChef: 'PRIVATE CHEFNOTIZ', noteMa: '', seenAt: {now}, decidedAt: st ? {now} - 86400000 : 0, ok: st === 'ok' ? vacDayList(from, to) : [], no: st === 'no' ? vacDayList(from, to) : [],
              createdAt: {now} - 5 * 86400000, createdBy: 'Warenwirtschaft', createdByRole: 'wawi', ...extra }});
            v.reqs.push(mk('vp1', 'Anna Beispiel', '{p1}', '{p1e}', 'ok', {{}}), mk('vp2', 'Anna Beispiel', '{p2}', '{p2e}', 'ok', {{ noteMa: 'Schöne Erholung!' }}),
              mk('vf1', 'Anna Beispiel', '{f1}', '{f1e}', 'ok', {{ noteMa: 'Gern genehmigt, viel Spaß.' }}), mk('vn1', 'Anna Beispiel', '{n1}', '{n1e}', 'no', {{}}),
              mk('vb1', 'Bert Muster', '{b1}', '{b1e}', 'ok', {{ noteMa: 'NACHRICHT FÜR BERT' }})); }})"""
        await chef.evaluate(js); await chef.wait_for_timeout(300)
        await sync(wawi)

        # ================= 1. Liste „✅ Genehmigter Urlaub“ am Mitarbeiter-PC =================
        await wawi.evaluate("setView('vac'); vacUser = 'Anna Beispiel'; render()"); await wawi.wait_for_timeout(300)
        await wawi.click("#vsOk > summary"); await wawi.wait_for_timeout(200)
        check(await wawi.locator("#vsOkF").count() == 1 and await wawi.evaluate("document.getElementById('vsOkF').value") == 'me', "Filter ist ab Werk „Meine genehmigten Urlaube“")
        ids = await wawi.evaluate("[...document.querySelectorAll('#vsOk .vrow')].map(r => r.dataset.id)")
        check(ids == ['vf1', 'vp2', 'vp1'], f"Nur eigene genehmigte, auch frühere – Kommende zuerst, dann frühere (neueste zuerst) {ids}")
        grp = await wawi.evaluate("[...document.querySelectorAll('#vsOk .vokg')].map(g => g.dataset.g)")
        y1, y2 = p1[:4], p2[:4]
        check(grp[0] == 'up' and y2 in grp and y1 in grp, f"Nach Jahren gruppiert {grp}")
        check('(3)' in await wawi.inner_text("#vsOk > summary"), "Zahl in der Überschrift = 3")
        await wawi.select_option("#vsOkF", 'all'); await wawi.wait_for_timeout(250)
        ids = await wawi.evaluate("[...document.querySelectorAll('#vsOk .vrow')].map(r => r.dataset.id)")
        check(ids == ['vf1', 'vb1'], f"„Alle Mitarbeiter“: wie bisher nur kommende aller {ids}")
        check(await wawi.evaluate("document.getElementById('vsOk').open"), "Feld bleibt beim Umschalten offen")
        await wawi.evaluate("vacLogout(); vacUser = 'Anna Beispiel'; render()"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("vacOkF") == 'me', "Nach dem Abmelden wieder „Meine“")

        # ================= 2. Fenster mit Beantragt / Genehmigt / Nachricht =================
        await wawi.click("#vsOk > summary"); await wawi.wait_for_timeout(150)
        await wawi.click("#vsOk .vrow[data-id=vp2]"); await wawi.wait_for_timeout(250)
        t = await wawi.inner_text("#dlg")
        check('Beantragt am' in t and 'Genehmigt am' in t, "Fenster zeigt „Beantragt am“ und „Genehmigt am“")
        cr = await wawi.evaluate("fmtDT(vacGet('vp2').createdAt)"); dc = await wawi.evaluate("fmtDT(vacGet('vp2').decidedAt)")
        check(cr in t and dc in t, f"… mit Datum und Uhrzeit ({cr} / {dc})")
        check('Schöne Erholung!' in t and 'Nachricht vom Chef-Büro' in t, "Nachricht vom Chef-Büro steht drin")
        check('GEHEIMER GRUND' not in t and 'PRIVATE CHEFNOTIZ' not in t, "Grund und private Notiz stehen nicht drin")
        check(await wawi.locator("#dlgF button", has_text="Im Kalender zeigen").count() == 1, "Knopf „📅 Im Kalender zeigen“")

        # ================= 3. Im Kalender zeigen + Markierung bis zum nächsten Klick =================
        await wawi.click("#dlgF >> text=Im Kalender zeigen"); await wawi.wait_for_timeout(500)
        check(not await wawi.evaluate("dlgIsOpen()"), "Fenster schließt")
        check(await wawi.evaluate("vacMonth.getFullYear() * 12 + vacMonth.getMonth()") == int(p2[:4]) * 12 + int(p2[5:7]) - 1, "Urlaubskalender blättert zum Monat des Urlaubs")
        nmark = await wawi.locator(".vday.vmarkd").count()
        check(nmark >= 3, f"Tage des Urlaubs sind markiert ({nmark})")
        check(await wawi.locator(".vch.vmark[data-id=vp2]").count() >= 1, "Eintrag im Kalender ist markiert")
        await wawi.evaluate("render()"); await wawi.wait_for_timeout(150)
        check(await wawi.locator(".vch.vmark").count() >= 1, "Markierung bleibt beim Neuzeichnen (z. B. 10-s-Abgleich)")
        await wawi.wait_for_timeout(400)
        await wawi.click(".vhead, h1, #app", position={'x': 3, 'y': 3}); await wawi.wait_for_timeout(250)
        check(await wawi.locator(".vch.vmark, .vday.vmarkd").count() == 0, "Klick woanders → Markierung weg")
        await wawi.evaluate("render()"); await wawi.wait_for_timeout(150)
        check(await wawi.locator(".vch.vmark, .vday.vmarkd").count() == 0, "… und bleibt weg")
        await wawi.screenshot(path='screenshot_v768_1_liste.png')

        # Fremder Antrag: keine Nachricht für Bert sichtbar
        await wawi.evaluate("vacOpen('vb1')"); await wawi.wait_for_timeout(250)
        check('NACHRICHT FÜR BERT' not in await wawi.inner_text("#dlg"), "Nachricht an einen anderen Mitarbeiter sieht man nicht")
        await wawi.evaluate("closeDlg()")

        # ================= 4. Einstellungsseite 🏖️ Urlaubskalender =================
        check(await chef.evaluate("themeOf('vac')[0]") == 'tabs', "🏖️ Urlaubskalender steht unter 🗂️ Kalender-Bereiche")
        await wawi.evaluate("openSettings('vac')"); await wawi.wait_for_timeout(200)
        check(await wawi.evaluate("setSec") == 'home', "Mitarbeiter-PC: Seite nicht erreichbar (nur Chef-Büro)")
        await chef.evaluate("openSettings('vac')"); await chef.wait_for_timeout(300)
        check(await chef.evaluate("setSec") == 'vac' and await chef.locator("#vacMailCard").count() == 1, "Chef-Büro: Seite mit den E-Mail-Vorlagen")
        gos = await chef.evaluate("[...document.querySelectorAll('#vacMoved [data-go]')].map(b => b.dataset.go)")
        check(gos == ['work', 'min', 'ferien', 'team', 'nc_vac'], f"Knöpfe zu Arbeitszeiten, Mindestbesetzung, Ferien, Mitarbeiter, Benachrichtigungen {gos}")
        prev = await chef.inner_text("#vmPrev")
        check('Hallo Erika' in prev and 'wurde genehmigt' in prev and 'Viele Grüße' in prev, "Vorschau mit Beispiel")
        check(await chef.locator("#vmReset").is_disabled(), "Zurücksetzen erst, wenn etwas geändert ist")
        # Standard-Mail unverändert gegenüber vorher
        await chef.evaluate("vacMut(v => { const r = v.reqs.find(x => x.id === 'vf1'); r.ok = r.ok.slice(0, 3); r.no = vacDayList(r.from, r.to).slice(3); })"); await chef.wait_for_timeout(200)
        m = await chef.evaluate("vacMailText(vacGet('vf1'))")
        check(m['subject'].startswith('Luisen-Apotheke: Urlaub teilweise genehmigt – '), f"Betreff wie bisher: {m['subject']}")
        check(m['body'].startswith('Hallo Anna,\n\ndein Urlaub-Antrag vom ') and 'wurde teilweise genehmigt.\n\nGenehmigt: ' in m['body'] and '\nNicht genehmigt: ' in m['body']
              and '\n\nNachricht vom Chef-Büro:\nGern genehmigt, viel Spaß.' in m['body'] and m['body'].endswith('\n\nViele Grüße'), "Text wie bisher (Standard)")
        check('GEHEIMER GRUND' not in m['body'] and 'PRIVATE CHEFNOTIZ' not in m['body'], "Grund und private Notiz nie in der Mail")
        m2 = await chef.evaluate("vacMailText(vacGet('vp1'))")
        check('Nachricht vom Chef-Büro' not in m2['body'] and 'Nicht genehmigt' not in m2['body'] and '\n\n\n' not in m2['body'], "Leere Platzhalter-Zeilen fallen weg, keine dreifachen Leerzeilen")

        # Eigener Text: Fall „teilweise“
        await chef.click(".vmtab[data-case=teils]"); await chef.wait_for_timeout(250)
        await chef.fill("#vmSubj-teils", "Ihr Antrag [Zeitraum]"); await chef.press("#vmSubj-teils", "Tab"); await chef.wait_for_timeout(400)
        await chef.fill("#vmBody-teils", "Liebe(r) [Vorname],\nleider nur zum Teil.\n"); await chef.wait_for_timeout(100)
        await chef.focus("#vmBody-teils"); await chef.keyboard.press("Control+End")
        await chef.click(".vmphb[data-ph='Abgelehnte Tage']"); await chef.wait_for_timeout(100)
        await chef.keyboard.type("\n[Nachricht vom Chef]\nGruß"); await chef.wait_for_timeout(100)
        check('Liebe(r) Erika' in await chef.inner_text("#vmPrev") and 'Nicht genehmigt: ' in await chef.inner_text("#vmPrev"), "Vorschau ändert sich beim Tippen, Platzhalter eingefügt")
        await chef.click("#vacMailCard .vmhint"); await chef.wait_for_timeout(500)   # Feld verlassen → speichern (nicht auf die Überschrift: die klappt die Karte zu)
        tpl = await chef.evaluate("JSON.parse(JSON.stringify(data.vac.mailTpl || null))")
        check(tpl and tpl.get('teils', {}).get('s') == 'Ihr Antrag [Zeitraum]' and '[Abgelehnte Tage]' in tpl['teils'].get('b', '') and 'ok' not in tpl, f"Gespeichert nur der geänderte Fall {tpl}")
        m = await chef.evaluate("vacMailText(vacGet('vf1'))")
        check(m['subject'].startswith('Ihr Antrag ') and m['body'].startswith('Liebe(r) Anna,\nleider nur zum Teil.\nNicht genehmigt: ')
              and '\nNachricht vom Chef-Büro:\nGern genehmigt' in m['body'] and m['body'].endswith('Gruß'), f"Mail nutzt die eigene Vorlage: {m['body']!r}")
        check(await chef.locator(".vmtab[data-case=teils] .vmown").count() == 1 and not await chef.locator("#vmReset").is_disabled(), "Reiter zeigt ✎, Zurücksetzen möglich")
        await chef.evaluate("window.__mail = ''; vacOpenMail = u => { window.__mail = u; }")
        await chef.evaluate("vacMail('vf1')"); await chef.wait_for_timeout(200)
        mail = urllib.parse.unquote(await chef.evaluate("window.__mail"))
        check(mail.startswith('mailto:anna@beispiel.de') and 'subject=Ihr Antrag' in mail, "📧 E-Mail vorbereiten nimmt die Vorlage")
        # anderer PC liest die Vorlage
        await sync(wawi)
        check(await wawi.evaluate("VC().mailTpl.teils.s") == 'Ihr Antrag [Zeitraum]', "Vorlage gilt für alle PCs (in der Datei)")
        await chef.screenshot(path='screenshot_v768_2_einstellungen.png', full_page=True)
        # Zurücksetzen
        await chef.click("#vmReset"); await chef.wait_for_timeout(200)
        await chef.click("#dlgF >> text=Zurücksetzen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.vac.mailTpl === undefined") and await chef.input_value("#vmSubj-teils") == await chef.evaluate("VAC_MAIL_DEF.teils.s"), "Auf Standard zurückgesetzt (Feld und Datei)")
        m = await chef.evaluate("vacMailText(vacGet('vf1'))")
        check(m['subject'].startswith('Luisen-Apotheke: Urlaub teilweise genehmigt'), "Mail wieder wie ab Werk")
        # Kaputte Vorlage in der Datei → Standard
        await chef.evaluate("vacMut(v => { v.mailTpl = { ok: { s: 5, b: '' }, no: 'x' }; })"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("VC().mailTpl.ok.s === VAC_MAIL_DEF.ok.s && VC().mailTpl.no.b === VAC_MAIL_DEF.no.b"), "Kaputte/leere Vorlage → Standard")
        await chef.evaluate("vacMut(v => { delete v.mailTpl; })")
        # Alter Link goSec('vac') → neue Seite; Suche findet sie
        await chef.evaluate("goSec('vac')"); await chef.wait_for_timeout(200)
        check(await chef.evaluate("setSec") == 'vac', "goSec('vac') öffnet 🏖️ Urlaubskalender")
        hits = await chef.evaluate("setFind('E-Mail Mitarbeiter').map(h => h.k).slice(0, 8)")
        check(any('vac' == h for h in hits) or 'vac' in json.dumps(hits), f"Suche findet die Seite {hits}")
        # Anleitung
        g = await chef.evaluate("JSON.stringify(GUIDE())")
        check('Im Kalender zeigen' in g and 'Urlaubskalender' in g and '[Vorname]' in g, "Anleitung erklärt die Neuerungen")

        check(not errs, f"Keine JavaScript-Fehler {errs[:3]}")
        await b.close()
    print('ERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
