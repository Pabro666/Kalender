"""Test Version 7.3: Arbeitsbereiche (❗ Wichtig, ⏳ Deadline, 🤒 Krank/Urlaub mit automatischer Vertretung)
und Team-Chat (Senden, Emojis, an einen Arbeitsplatz, Meldungen je nach Einstellung, gelesen, ältere als 48 Std., Archiv).
Erst tests/testserver.py starten (frisch), dann diesen Test (aus dem Ordner tests/).
Die Testdaten enthalten bewusst nur erfundene Namen."""
import asyncio, os, json
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = open(os.path.join(HERE, 'test_version6.py'), encoding='utf-8').read().split('FAKE = """')[1].split('"""')[0]
IMPORT = eval(open(os.path.join(HERE, 'test_version7.py'), encoding='utf-8').read().split('IMPORT = ')[1].split('\n\nasync def')[0])

def check(cond, msg):
    print(('OK   ' if cond else 'FEHLER ') + msg)
    if not cond: check.failed = True
check.failed = False
CHROME = os.environ.get('CHROME') or None

async def open_pc(b, origin, roleName, errs):
    c = await b.new_context(viewport={'width': 1400, 'height': 1000}, locale='de-DE', timezone_id='Europe/Berlin')
    await c.grant_permissions(['notifications'], origin=origin)
    pg = await c.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    pg.on('pageerror', lambda e: errs.append(origin + ': ' + str(e)))
    await pg.add_init_script("""window.__notifs=[]; const N=window.Notification; if (N) { window.Notification=function(t,o){ window.__notifs.push({title:t, body:o&&o.body, stay:o&&o.requireInteraction}); return {close(){}}; };
      Object.defineProperty(window.Notification,'permission',{get:()=>N.permission}); window.Notification.requestPermission=N.requestPermission.bind(N); }""")
    await pg.goto(origin + '/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate(FAKE)
    await pg.evaluate("(async()=>{dirHandle=window.__fake; await afterConnect();})()"); await pg.wait_for_timeout(300)
    await pg.click(f".choice button:has-text('{roleName}')"); await pg.wait_for_timeout(450)
    await pg.click("#dlgF >> text=Schließen")
    await pg.evaluate("lsSet('notifHintOff','1'); updateNotifHint(); window.__plays=[]; const _p=playSound; playSound=(k,t,f,v)=>{window.__plays.push([k,t,v||'']); _p(k,t,f,v);}; 0")
    await pg.evaluate("lsSet('forDef','alle'); lsSet('ncFine','1'); lsSet('ntOpen','1')")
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
        check(await chef.evaluate("APP_VERSION") == json.load(open(os.path.join(HERE, '..', 'version.json')))['version'], "Version in index.html und version.json gleich")
        await chef.evaluate(f"arImportData({json.dumps(IMPORT)}, 'test.json')"); await chef.click("#dlgF >> text=Einlesen"); await chef.wait_for_timeout(800)
        await chef.evaluate("arMut(a => a.items.forEach(x => x.createdAt = 0))"); await chef.wait_for_timeout(300)

        # ================= Arbeitsbereiche: Deadline =================
        dl = await chef.evaluate("""(() => { const it = { freq: 'weekly' }, p = arPeriod(it, '2026-12-16'), D = v => arDeadline({ ...it, dl: v }, p);
          return [D(''), D('0'), D('1'), D('3'), D('week'), arDeadline({ freq: 'weekly', day: 4, dl: '3' }, p), arDeadline({ freq: 'need', dl: '1' }, p)]; })()""")
        check(dl == [None, '2026-12-14', '2026-12-15', '2026-12-17', '2026-12-19', '2026-12-19', None],
              f"Deadline-Berechnung (keine / gleicher Tag / +1 / +3 / Ende der Woche / nicht über das Wochenende hinaus / bei Bedarf keine): {dl}")
        check(await chef.evaluate("[arWorkday('2026-12-20'), arWorkday('2026-12-25'), arWorkday('2026-12-16')]") == ['2026-12-21', '2026-12-28', '2026-12-16'],
              "Deadline auf Sonntag/Feiertag → nächster Werktag (Weihnachten → Mo 28.12.)")
        st = await chef.evaluate("""(() => { const it = { id: 'x', freq: 'weekly', dl: '1', createdAt: 0 }, s = arState(it, '2026-12-17'), s2 = arState({ ...it, createdAt: Date.parse('2026-12-16T12:00') }, '2026-12-17'),
          s3 = arState(it, '2026-12-15'); return [s.st, s.dl, s2.st, s2.dl, s3.st, s3.dl]; })()""")
        check(st == ['late', '2026-12-15', 'now', None, 'now', '2026-12-15'], f"Deadline vorbei → überfällig; erst danach angelegt → nicht überfällig, Deadline ausgeblendet: {st}")
        rel = await chef.evaluate("[arRelDay(today()), arRelDay(isoFromDnum(dnum(today())+1)), WL[wdIdx(isoFromDnum(dnum(today())+1))]]")
        check(rel[0].startswith('Heute (') and rel[1] == f"Morgen ({rel[2]})", f"Anzeige wie gewünscht: {rel[1]}")

        # Im Bearbeiten-Fenster: Wichtig + Deadline setzen
        await chef.click(".tab[data-view=areas]")
        await chef.click(".ai[data-ar='t-schild'] button:has-text('✏️ Bearbeiten')"); await chef.wait_for_timeout(300)
        check(await chef.locator("#arDl option").count() == 9, "Auswahl Deadline hat 9 Möglichkeiten")
        await chef.select_option("#arDl", "week"); await chef.check("#arImp"); await chef.click("#dlgF >> text=Speichern"); await chef.wait_for_timeout(500)
        x = await chef.evaluate("(() => { const i = arItem('t-schild'); return [i.imp, i.dl]; })()")
        check(x == [True, 'week'], f"Gespeichert: wichtig + Deadline Ende der Woche {x}")
        card = await chef.inner_text(".ai[data-ar='t-schild']")
        check('❗ Wichtig' in card and '⏳ Deadline' in card, "Karte zeigt ❗ Wichtig und ⏳ Deadline")
        check(await chef.evaluate("document.querySelector(\".ai[data-ar='t-schild']\").classList.contains('imp')"), "Wichtige Aufgabe ist hervorgehoben")
        first = await chef.evaluate("(() => { const r = arRows().filter(r => ['weekly','wdays'].includes(r.it.freq) && r.st === arState(arItem('t-schild')).st); const s = r.slice().sort(arSort); return [s[0].it.id, r.slice().sort((a,b)=>a.num-b.num)[0].it.id]; })()")
        check(first[0] == first[1], f"Innerhalb des Zustands entscheidet die Nummer ({first})")
        # Schnell-Knopf ❗ in den Einstellungen
        await chef.click("#gearBtn"); await chef.click(".set-nav button[data-sec=areas]")
        await chef.click(".arl:has-text('Ordner prüfen') .impq"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("arItem('t-woche').imp") is True, "❗-Knopf in den Einstellungen markiert als wichtig")
        check('❗ Wichtig' in await chef.inner_text(".arl:has-text('Ordner prüfen')"), "Liste in den Einstellungen zeigt ❗ Wichtig")
        # Import/Export behalten imp + dl
        cl = await chef.evaluate("(() => { const c = arClean({ items: [{ title: 'a', imp: 1, dl: '3' }, { title: 'b', dl: 'quatsch' }] }); return c.items.map(i => [i.imp, i.dl]); })()")
        check(cl == [[True, '3'], [False, '']], f"Import übernimmt ❗ und ⏳ (Unsinn wird verworfen): {cl}")

        # ================= Krank / Urlaub =================
        await chef.click(".tab[data-view=areas]")
        info = await chef.evaluate("(() => { const p = arPeriod(arItem('t-woche'), arRef()), mi = +p.start.slice(5,7)-1, r = A().rot.A; return [r[mi], r[(mi+1)%12], r[(mi+2)%12], p.start]; })()")
        P, SUB, SUB2, monday = info
        check(await chef.locator("#arAbsSel option").count() == 6, "Auswahlfeld 'Krank / Urlaub' neben dem Mitarbeiter-Feld")
        await chef.select_option("#arAbsSel", P); await chef.wait_for_timeout(300)
        check((await chef.evaluate("document.getElementById('dlgH').textContent")).startswith('🤒 Krank / Urlaub'), "Fenster 'Krank / Urlaub eintragen' öffnet sich")
        await chef.click("#abWhy label:has-text('Urlaub')"); await chef.wait_for_timeout(100); await chef.evaluate("arAbsPreview()")
        prev = await chef.inner_text("#abPrev")
        check('übernimmt' in prev and f'Ordner prüfen → {SUB}' in prev.replace('\n', ' '), f"Vorschau zeigt die Vertretung ({SUB})")
        await chef.click("#dlgF >> text=Eintragen"); await chef.wait_for_timeout(600)
        ab = await chef.evaluate("A().absent")
        check(len(ab) == 1 and ab[0]['name'] == P and ab[0]['why'] == 'urlaub' and ab[0]['from'] == (await chef.evaluate("isoFromDnum(dnum(today())-wdIdx(today()))")) and ab[0]['to'] == (await chef.evaluate("isoFromDnum(dnum(today())-wdIdx(today())+6)")),
              f"Eingetragen: {P}, Urlaub, diese Woche Mo–So")
        who = await chef.evaluate("arRows().find(r => r.it.id === 't-woche').wi")
        check(who['names'] == [SUB] and f'Vertretung für {P}' in who['text'], f"Aufgabe von {P} übernimmt automatisch {SUB} (die Person aus dem nächsten Monat): {who['text']}")
        card = await chef.inner_text(".ai[data-ar='t-woche']")
        check(f'Vertretung für {P}' in card and '🏖️ Urlaub' in card, "Karte zeigt '🔄 Vertretung für …' mit Grund")
        check(P in await chef.inner_text(".ar-abs"), "Leiste 'Abwesend' zeigt die Person")
        await chef.select_option("#arWhoSel", SUB); await chef.wait_for_timeout(300)
        check(await chef.locator(".ai[data-ar='t-woche']").count() == 1, f"Filter 'Nur {SUB}' zeigt die übernommene Aufgabe")
        await chef.select_option("#arWhoSel", P); await chef.wait_for_timeout(300)
        check(await chef.locator(".ai[data-ar='t-woche']").count() == 0, f"Filter 'Nur {P}' zeigt sie nicht mehr")
        await chef.select_option("#arWhoSel", ""); await chef.wait_for_timeout(200)
        # Vertretung fehlt auch → übernächster Monat
        await chef.evaluate(f"arMut(a => a.absent.push({{ id: 'ab2', name: '{SUB}', why: 'krank', from: '{monday}', to: isoFromDnum(dnum('{monday}')+6), by: 'Test', at: Date.now() }}))"); await chef.wait_for_timeout(400)
        who = await chef.evaluate("arRows().find(r => r.it.id === 't-woche').wi.names")
        check(who == [SUB2], f"Fehlt die Vertretung auch, übernimmt der übernächste Monat ({SUB2})")
        # feste Person ohne Vertretung
        dora = await chef.evaluate("(() => { const it = arItem('t-ende'), p = arPeriod(it, arRef()); arAbsExtra = { id: '_', name: 'Dora', why: 'krank', from: p.start, to: p.end }; try { return arWhoInfo(it, p).text; } finally { arAbsExtra = null; } })()")
        check('fehlt' in dora and 'Vertretung offen' in dora, f"Feste Person ohne Vertretung: deutlicher Hinweis ({dora})")
        # Tagesplan: halber Tag
        plan = await chef.evaluate("""(() => { const it = arItem('t-taeglich'), p = arPeriod(it, '2026-12-16'); arAbsExtra = { id: '_', name: 'Anna', why: 'krank', from: '2026-12-16', to: '2026-12-16' };
          try { return arWhoInfo(it, p, '2026-12-16').text; } finally { arAbsExtra = null; } })()""")
        check(plan == 'Bert (vormittags), Bert (nachmittags) (Vertretung für Anna)', f"Tagesplan: fehlt jemand nachmittags, übernimmt der Nachmittag des nächsten Monats ({plan})")
        # andere PCs sehen es auch
        await sync(wawi); await wawi.click(".tab[data-view=areas]")
        check(f'Vertretung für {P}' in await wawi.inner_text(".ai[data-ar='t-woche']"), "Warenwirtschaft sieht die Vertretung ebenfalls")
        # Löschen
        await chef.click(f".abs-chip:has-text('{SUB}') button"); await chef.click("#dlgF >> text=Löschen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("A().absent.length") == 1, "Abwesenheit lässt sich löschen")
        # Alte Abwesenheiten werden aufgeräumt, andere Felder bleiben
        await chef.evaluate("arMut(a => a.absent.push({ id: 'alt', name: 'Bert', why: 'krank', from: '2020-01-01', to: '2020-01-07' }))"); await chef.wait_for_timeout(400)
        check(await chef.evaluate("A().absent.some(x => x.id === 'alt')") is False, "Abwesenheiten älter als 60 Tage werden automatisch entfernt")

        # ================= Team-Chat =================
        for pg in (chef, wawi, hv): await pg.click(".tab[data-view=cal]")
        # Kalender bleibt gleich groß
        await chef.set_viewport_size({'width': 1900, 'height': 1000}); await chef.wait_for_timeout(200)   # ab 7.8: links Aufgaben, Mitte Kalender, rechts Tag + Chat
        w = await chef.evaluate("[document.querySelector('.cmain').getBoundingClientRect().width, document.querySelector('.cal-side').getBoundingClientRect().width, !!document.querySelector('.cmain > #chatCard')]")
        check(abs(w[1] - 290) < 1 and w[0] > 900 and w[2], f"Kalender bleibt groß: Chat steht unter dem Kalender (ab 7.22), rechte Spalte 290 px {w}")
        await chef.set_viewport_size({'width': 1400, 'height': 1000}); await chef.wait_for_timeout(200)
        check(await chef.locator("#chatCard").count() == 1 and await chef.locator("#dayCard").count() == 1, "Chat unter der Tagesansicht")
        # Senden mit Emoji
        await hv.evaluate("lsSet('chatLevel','wichtig'); 0")   # vorher einstellen: HV kann die Nachricht schon über die 10-s-Abfrage bekommen
        await chef.click("#chatIn"); await chef.type("#chatIn", "Hallo Team ")
        await chef.click("#chatCard .emob"); await chef.wait_for_timeout(200)
        check(await chef.locator("#chatEmo button").count() >= 40, "Emoji-Auswahl öffnet sich")
        await chef.click("#chatEmo button:text-is('👋')") if await chef.locator("#chatEmo button:text-is('👋')").count() else await chef.click("#chatEmo button:text-is('👍')")
        check(await chef.input_value("#chatIn") in ("Hallo Team 👋", "Hallo Team 👍"), f"Emoji wird an der Schreibstelle eingefügt ({await chef.input_value('#chatIn')})")
        await chef.press("#chatIn", "Shift+Enter"); await chef.type("#chatIn", "Zweite Zeile")
        await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(600)
        m = await chef.evaluate("data.chat")
        check(len(m) == 1 and m[0]['role'] == 'chef' and m[0]['text'].endswith('\nZweite Zeile') and m[0]['to'] == '' and m[0]['imp'] is False, "Enter sendet, Shift+Enter macht eine neue Zeile")
        check(await chef.input_value("#chatIn") == '' and await chef.locator("#chatList .cm.own").count() == 1, "Eingabefeld leer, eigene Nachricht rechts")
        check(await chef.evaluate("chatUnread()") == 0 and await chef.evaluate("window.__plays.filter(x=>x[0]==='chat').length") == 0, "Eigene Nachricht meldet sich nicht")
        # Andere PCs: Meldung je nach Einstellung
        await sync(wawi, hv)
        check(await wawi.evaluate("chatUnread()") == 1 and await wawi.inner_text("#chatN") == '1', "Warenwirtschaft: 1 ungelesen, Zahl am 💬-Knopf")
        check(await wawi.locator(".toast.chat").count() == 1 and 'Hallo Team' in await wawi.inner_text(".toast.chat"), "Warenwirtschaft: Hinweisfenster mit dem Text")
        check(any('Chef-Büro' in n['title'] for n in await wawi.evaluate("window.__notifs")), "Warenwirtschaft: Windows-Meldung")
        check(await wawi.evaluate("window.__plays.filter(x=>x[0]==='chat').map(x=>x[1])") == ['harfe'], "Warenwirtschaft: Chat-Ton (Harfe)")
        check(await wawi.locator("#chatList .cm.unread").count() == 1, "Ungelesene Nachricht ist markiert")
        check(await hv.evaluate("chatUnread()") == 1 and await hv.locator(".toast.chat").count() == 0 and await hv.evaluate("window.__plays.filter(x=>x[0]==='chat').length") == 0,
              "HV (nur wichtige melden): zählt ungelesen, aber ohne Ton und Fenster")
        check(await wawi.evaluate("attentionCount()") >= 1 and '(' in await wawi.title(), "Ungelesene Chat-Nachricht zählt in der roten Zahl")
        await wawi.evaluate("lsSet('chatBadge','aus'); 0")
        check(await wawi.evaluate("attentionCount() === (data.tasks||[]).filter(t=>t.status!=='erledigt'&&forMe(t)).length + notes.filter(n=>!n.read&&n.kind!=='chat'&&!(n.ref&&n.ref.type==='task')&&!(n.target&&n.target.view==='tasks')).length"), "…abschaltbar ('In der roten Zahl mitzählen')")
        await wawi.evaluate("lsSet('chatBadge',null); 0")
        # Gelesen durch Klick in den Chat
        await wawi.evaluate("lsSet('ntOpen', null); render()"); await wawi.evaluate("document.getElementById('chatIn').scrollIntoView({block: 'start'})")   # 7.20: Formular zu, Chat-Feld nicht unter den Hinweisfenstern
        await wawi.dispatch_event("#chatIn", "mousedown"); await wawi.focus("#chatIn"); await wawi.wait_for_timeout(200)   # 7.20: Hinweisfenster liegen über der schmalen rechten Spalte
        check(await wawi.evaluate("chatUnread()") == 0 and not await wawi.is_visible("#chatN") and await wawi.locator(".toast.chat").count() == 0, "Klick in den Chat: gelesen, Zahl weg, Fenster weg")
        # Antwort an einen bestimmten Arbeitsplatz + wichtig
        await wawi.select_option("#chatToSel", "chef"); await wawi.wait_for_timeout(150)
        await wawi.evaluate("document.getElementById('toasts').innerHTML = ''")   # 7.20: Hinweisfenster liegen über der schmalen rechten Spalte
        await wawi.click("#chatCard .impb"); await wawi.fill("#chatIn", "Rückruf bitte"); await wawi.click("text=Senden ➤"); await wawi.wait_for_timeout(600)
        m = await wawi.evaluate("data.chat[data.chat.length-1]")
        check(m['to'] == 'chef' and m['imp'] is True and m['role'] == 'wawi', "Nachricht nur an das Chef-Büro, als wichtig")
        await sync(chef, hv)
        check(await chef.evaluate("chatUnread()") == 1 and await chef.locator(".toast.chat.imp").count() == 1, "Chef-Büro: wichtige Nachricht mit deutlichem Fenster")
        check(await chef.evaluate("window.__plays.filter(x=>x[0]==='chat').map(x=>x[1])") == ['signal'], "Chef-Büro: Ton für Wichtiges")
        check(any(n.get('stay') for n in await chef.evaluate("window.__notifs")), "Wichtige Windows-Meldung bleibt stehen")
        check(await hv.evaluate("chatUnread()") == 1 and await hv.locator(".toast.chat").count() == 0, "HV: Nachricht an das Chef-Büro meldet sich dort nicht")
        check(await hv.locator("#chatList .cm.notme").count() == 1 and '→ Chef-Büro' in await hv.inner_text("#chatList .cm.notme"), "HV sieht sie blass mit '→ Chef-Büro'")
        # Automatisch wichtig durch das Wort „wichtig“, HV meldet sich
        await chef.evaluate("document.getElementById('toasts').innerHTML = ''")   # 7.20: Hinweisfenster liegen über der schmalen rechten Spalte
        await chef.click("#chatIn"); await chef.fill("#chatIn", "Wichtig: Lieferung kommt später"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(600)
        await sync(hv)
        check(await hv.locator(".toast.chat").count() == 1, "HV (nur wichtige): Nachricht mit 'Wichtig' meldet sich")
        # Stumm
        await wawi.evaluate("setPause('immer'); document.querySelectorAll('.toast').forEach(t=>t.remove()); window.__plays=[]; 0")
        await chef.fill("#chatIn", "Leise Nachricht"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(500); await sync(wawi)
        check(await wawi.locator(".toast.chat").count() == 0 and not await wawi.evaluate("window.__plays.length") and await wawi.evaluate("chatUnread()") >= 1, "Stumm: kein Ton, kein Fenster – ungelesen wird trotzdem gezählt")
        await wawi.evaluate("setPause(null); 0")
        # Eigene Chat-Lautstärke und Ton aus
        await wawi.evaluate("lsSet('chatVol','leise'); lsSet('tonChat','marimba'); window.__plays=[]; 0")
        await chef.fill("#chatIn", "Test Lautstärke"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(500); await sync(wawi)
        check(await wawi.evaluate("window.__plays") == [['chat', 'marimba', 'leise']], f"Eigener Ton und eigene Lautstärke für den Chat {await wawi.evaluate('window.__plays')}")
        # Hinweisfenster verschwindet nach eingestellter Zeit
        await wawi.evaluate("lsSet('chatToastSec','1'); document.querySelectorAll('.toast').forEach(t=>t.remove()); 0")
        await chef.fill("#chatIn", "Kurz sichtbar"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(500); await sync(wawi)
        check(await wawi.locator(".toast.chat").count() == 1, "Hinweisfenster erscheint …")
        await wawi.wait_for_timeout(1300)
        check(await wawi.locator(".toast.chat").count() == 0, "… und verschwindet nach der eingestellten Zeit")
        # Glocke (abschaltbar, Voreinstellung aus)
        check(not any(n['kind'] == 'chat' for n in await wawi.evaluate("notes")), "Chat landet ab Werk nicht unter der Glocke")
        await wawi.evaluate("lsSet('chatBell','an'); 0"); await chef.fill("#chatIn", "Glocke"); await chef.press("#chatIn", "Enter"); await chef.wait_for_timeout(500); await sync(wawi)
        check(any(n['kind'] == 'chat' for n in await wawi.evaluate("notes")), "…auf Wunsch auch unter der Glocke")
        # Über den 💬-Knopf öffnen (aus einer anderen Ansicht)
        await wawi.click(".tab[data-view=cal]"); await wawi.click("#chatBtn"); await wawi.wait_for_timeout(600)
        check(await wawi.evaluate("view") == 'cal' and await wawi.evaluate("chatUnread()") == 0 and await wawi.evaluate("document.activeElement.id") == 'chatIn', "💬-Knopf öffnet den Chat, markiert gelesen, Cursor im Eingabefeld")
        # Ältere als 48 Stunden
        await chef.evaluate("mutate(d => { d.chat.push({ id: 'cAlt3', at: Date.now() - 3*864e5, pc: 'x', role: 'hv', name: 'HV', text: 'Drei Tage alt', to: '' }); })"); await chef.wait_for_timeout(500)
        check('Drei Tage alt' not in await chef.inner_text("#chatList"), "Nachrichten älter als 48 Std. stehen nicht in der Liste")
        await chef.click("#chatOldBtn"); await chef.wait_for_timeout(500)
        check('Drei Tage alt' in await chef.inner_text("#chatOld"), "'🕘 Ältere ▾' klappt sie auf")
        await chef.fill("#chatQIn", "zwei"); await chef.wait_for_timeout(300)
        check('Drei Tage alt' not in await chef.inner_text("#chatOld"), "Suche in älteren Nachrichten filtert")
        await chef.fill("#chatQIn", ""); await chef.wait_for_timeout(200)
        # Archiv
        await chef.evaluate("mutate(d => { d.chat.push({ id: 'cAlt40', at: Date.now() - 40*864e5, pc: 'x', role: 'wawi', name: 'Warenwirtschaft', text: 'Vierzig Tage alt', to: '' }); })"); await chef.wait_for_timeout(500)
        await chef.evaluate("chatArchive(true)"); await chef.wait_for_timeout(1500)
        check(await chef.evaluate("data.chat.some(m => m.id === 'cAlt40')") is False and await chef.evaluate("data.chat.some(m => m.id === 'cAlt3')") is True, "Nach 30 Tagen ins Archiv verschoben (jüngere bleiben)")
        ym = await chef.evaluate("isoDate(new Date(Date.now() - 40*864e5)).slice(0, 7)")
        arc = await chef.evaluate(f"chatArcRead('{ym}')")
        check(len(arc) == 1 and arc[0]['text'] == 'Vierzig Tage alt', f"Archiv-Datei Chat-Archiv/chat-{ym}.json enthält die Nachricht")
        await chef.evaluate("chatArchive(true)"); await chef.wait_for_timeout(800)
        check(len(await chef.evaluate(f"chatArcRead('{ym}')")) == 1, "Erneutes Archivieren erzeugt keine Doppelten")
        await chef.click("#chatOldBtn"); await chef.wait_for_timeout(300); await chef.click("#chatOldBtn"); await chef.wait_for_timeout(500)
        await chef.select_option("#chatArcSel", ym); await chef.wait_for_timeout(500)
        check('Vierzig Tage alt' in await chef.inner_text("#chatOld"), "Archiv-Monat lässt sich im Chat ansehen")
        await chef.click("#chatOldBtn"); await chef.wait_for_timeout(300)
        # Löschen
        n0 = await chef.evaluate("data.chat.length")
        await chef.hover("#chatList .cm.own >> nth=-1"); await chef.click("#chatList .cm.own >> nth=-1 >> .cdel"); await chef.click("#dlgF >> text=Löschen"); await chef.wait_for_timeout(500)
        check(await chef.evaluate("data.chat.length") == n0 - 1, "Eigene Nachricht lässt sich löschen")
        check(await wawi.locator("#chatList .cm:not(.own) .cdel").count() == 0, "Fremde Nachrichten kann ein Mitarbeiter-PC nicht löschen")
        # Einstellungen
        await hv.click("#gearBtn"); await hv.evaluate("goSec('nc_chat')"); await hv.wait_for_timeout(300)
        t = await hv.inner_text("#setBody")
        check(all(x in t for x in ['Meldungen aus diesem Bereich', 'Ton', 'Lautstärke', 'Hinweisfenster verschwindet nach', 'Windows-Meldung', 'Chat-Archiv']), "Einstellungen → 💬 Team-Chat vollständig")
        await hv.select_option("#p_chatLevel", "aus"); await hv.wait_for_timeout(200)
        check(await hv.evaluate("pref('chatLevel')") == 'aus', "Einstellung wird gespeichert")
        await hv.click(".set-nav button[data-sec=tone]")
        check('💬 Team-Chat' in await hv.inner_text("#setBody"), "Chat-Ton auch unter 🎵 Töne")
        # Begrüßung 7.3 für bestehende PCs
        await hv.evaluate("lsSet('welcome73', null); enterApp()"); await hv.wait_for_timeout(500)
        check(await hv.evaluate("!document.getElementById('dlg').open"), "Ab 7.21: bestehende PCs bekommen kein Fenster 'Neu in Version …' mehr")
        # Rückwärtskompatibel: unbekannte Felder bleiben, Datei ohne chat geht
        raw = json.loads(await chef.evaluate("(async()=> await readRawText())()"))
        check(isinstance(raw.get('chat'), list) and isinstance(raw['areas'].get('absent'), list) and raw['tasks'] is not None, "Datendatei enthält chat und areas.absent zusätzlich")
        check(await chef.evaluate("(() => { const d = data; data = { tasks: [], events: [], taskSeries: [], settings: {} }; try { return renderChat().includes('Team-Chat') && chatUnread() === 0; } finally { data = d; } })()"), "Alte Datei ohne Chat: kein Fehler")

        check(not errs, f"Keine JavaScript-Fehler {errs}")
        await b.close()
    print('\nERGEBNIS:', 'FEHLER' if check.failed else 'alles OK')

asyncio.run(main())
