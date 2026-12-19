# Projekt: Kalender Büro Wawi – Aufgaben & Kalender der Luisen-Apotheke Aachen

Claude Code liest diese Datei bei jedem Start. Hier steht alles, was man zum Weiterentwickeln braucht.

## Wer arbeitet hier
- Die Luisen-Apotheke Aachen ist ein Familienbetrieb (Vater und Sohn). Auch Mitarbeiter nutzen Claude.
- Die Nutzer sind **Computer-Laien**. Bitte immer auf Deutsch, in der Sie-Form und ohne Fachchinesisch erklären, Schritt für Schritt. Bei jedem Schritt klar sagen, wo man klicken soll.
- Gearbeitet wird an Windows-PCs mit Microsoft Edge. Im Explorer gibt es **kein „Dieser PC“**: Laufwerk X: immer über die Adresszeile ansteuern lassen (`X:\Kalender Büro Wawi`).

## Ziel
Mehrere PCs (Chef-Büro, Warenwirtschaft, HV, Backoffice) teilen sich einen Kalender und eine Aufgabenliste:
- Der Chef legt Aufgaben an, die Warenwirtschaft erledigt sie und hakt sie ab. Der Chef sieht, wer was wann erledigt hat.
- Es gibt einen gemeinsamen Kalender. Der Outlook-Kalender des Chefs darf dabei **nicht** verändert werden.
- Benachrichtigungen kommen mit lautem Ton, als Windows-Meldung und mit roter Zahl – je Bereich und je Arbeitsplatz genau einstellbar.

## Rahmenbedingungen (wichtig!)
- Netz und Server betreut der Warenwirtschafts-Dienstleister. **Nichts auf dem Server installieren, keine Geräte ins Netz hängen und keine System- oder Firewall-Änderungen ohne dessen schriftliches OK.**
- **Die Daten liegen nur auf Laufwerk X:**, im Ordner `X:\Kalender Büro Wawi` (Datei `aufgaben-kalender-daten.json` plus Ordner `Sicherungen`). Dieses Repository enthält **nur das Programm**, niemals Daten.
- **Datenschutz:** keine Patientennamen oder Gesundheitsdaten. Das Programm weist darauf hin.
- **Dieses Repository ist öffentlich** (GitHub Pages). Deshalb gehören hier **keine** internen Angaben hinein: keine Servernamen, keine Netzwerkdetails, keine Zugangsdaten, keine Personendaten.
- Das Logo darf **niemals verändert** werden, nur proportional skaliert. Farben: Navy `#1f2a44` und Gold `#b8975a`.
- **Designregel für alle Programme des Nutzers:** ähnlicher Aufbau und Stil, aber jedes Programm mit leicht anderer Farbe. Kalender = Navy;
  QM-Handbuch (Repo `Pabro666/QM-Handbuch`) = sanftes Dunkelgrün `#1f4d3a`. Neue Programme bekommen wieder eine eigene, ruhige Farbe.

## Dateien
| Datei | Zweck |
|---|---|
| `index.html` | Das komplette Programm (HTML/CSS/JS, ohne Bibliotheken) |
| (auf X:) `Memos/` | Word-Dateien der Memos (ab 7.9) – liegen nur auf X:, nie im Repository |
| `version.json` | Aktuelle Versionsnummer, wird von den PCs alle 15 Min. abgefragt |
| `sw.js`, `manifest.json`, `icon-192.png`, `icon-512.png` | Machen das Programm als Edge-App installierbar und offline startbar |
| `Kalender-Luisen-Apotheke.ico` | Symbol für Desktop-Verknüpfungen |
| `tests/` | Automatische Tests (Playwright) |

## UPDATE-ABLAUF (bei jeder Änderung genau so!)
1. Ändern Sie `index.html`.
2. **Version hochzählen**, und zwar an **beiden** Stellen gleich:
   - in `index.html` bei `const APP_VERSION = '…'`
   - in `version.json`
   
   Sonst erkennen die PCs das Update nicht. Ein Test prüft, dass beide Werte übereinstimmen.
3. Alle Tests laufen lassen (siehe unten). Erst weitermachen, wenn alle „alles OK“ melden.
4. Commit und Push auf `main`. GitHub Pages veröffentlicht nach etwa 1–2 Minuten.
5. Die PCs prüfen alle 15 Minuten `version.json`. Bei einer neuen Version lädt das Programm **still, ohne jeden Hinweis** neu (ab 7.21), und zwar nur in einem ruhigen Moment (siehe Version 7.21). **Der Nutzer muss nichts tun.**
6. **Das Datenformat muss rückwärtskompatibel bleiben.** Neue Felder sind nur als Ergänzung erlaubt, nichts umbenennen oder entfernen. Ältere Programmstände (z. B. die Notfall-Kopie auf X:) müssen die Datei weiter lesen und schreiben können, ohne Neues zu verlieren. Das klappt, weil `mutate()` die ganze Datei frisch liest und unbekannte Felder mitschreibt.
7. Dem Nutzer in einfachen Worten sagen, was neu ist und dass sich das Programm von selbst aktualisiert.

## Aufbau des Programms (`index.html`)
- Eine einzige Datei: HTML, CSS und JavaScript, ohne Bibliotheken und ohne Internet.
- **File System Access API** (`showDirectoryPicker`, nur Edge oder Chrome). Der Ordner-Handle wird in IndexedDB gespeichert.
- **Daten:** `aufgaben-kalender-daten.json` im gewählten Ordner. Dazu kommt täglich eine Kopie in `Sicherungen/sicherung-JJJJ-MM-TT.json`.
- **Gleichzeitiges Arbeiten:**
  - Jede Änderung läuft über `mutate(fn)`: frisch von der Platte lesen, ändern, sofort schreiben, und zwar nacheinander in einer Warteschlange.
  - Geänderte Einträge bekommen `updatedByPc` (eine zufällige PC-Kennung in localStorage).
  - Ist die JSON-Datei kaputt, wird sie **nie** überschrieben.
- **Aktualisierung:** Abfrage alle 10 s über `lastModified`. Erinnerungen werden alle 10 s geprüft und zusätzlich direkt nach jeder eigenen Änderung (`mutate`).
- **Rollen (Arbeitsplätze):** pro PC in localStorage: `chef`, `wawi`, `hv` oder `backoffice` (`ROLES`). `hv` und `backoffice` verhalten sich wie `wawi`; im Code heißt das `worker()` (= nicht Chef). Das Chef-Büro ist optional mit einer PIN geschützt (SHA-256 in der Datendatei). Die PIN ist nur ein Komfortschutz und keine echte Sicherheit.
- **Aufgaben:**
  - Felder: Titel, Beschreibung, fällig, Priorität (normal/hoch).
  - Zustände „gesehen“ (`seenAt`, setzt der WaWi-PC) und „erledigt“ (`doneBy`, `doneAt`, `doneNote`).
- **Termine:**
  - Felder: Titel, Datum, ganztägig oder von/bis, Farbe (8 Stück), Wichtig, Notiz, Link (Webseite, E-Mail, Datei-Pfad → `file:///`) und Erinnerung in Minuten vorher.
  - Wiederholung `rec`: `{freq: day|week|month|year, interval, days[0=Mo], monthMode: date|nth|last, endType: never|until|count, until, count}`.
  - Einzelne Termine einer Serie lassen sich über `exdates` löschen. Bearbeiten ändert immer die ganze Serie.
- **Benachrichtigungen:**
  - Darstellung: Hinweisfenster im Programm, Glocke mit roter Zahl, Zahl im Tab-Titel und im Tab-Symbol (Canvas-Favicon) und ein Ton (WebAudio).
  - Windows-Benachrichtigung über die Notification API. In der installierten App ist das zuverlässig; ob es auch bei `file://` klappt, wurde auf den echten PCs nicht geprüft.
  - `navigator.setAppBadge` funktioniert nur bei einer installierten App.
  - Erkannt werden Änderungen des **anderen** PCs, über einen Snapshot in localStorage.
- **Ansichten:** Monat und „Nächste 30 Tage“ (ab 7.8 mit der Aufgaben-Spalte links, siehe Version 7.8 und 7.9).
- **Ton und Benachrichtigungen (Version 4):**
  - `playSound` spielt Dreiklang-Töne über einen DynamicsCompressor. Lautstärke `VOLUMES` (normal/laut/sehrlaut), gespeichert in localStorage `vol`, Standard ist „laut“.
  - `ringAgain` lässt ungelesene Erinnerungen jede Minute erneut klingeln, höchstens `rep` Mal (Standard 5, 0 = aus).
  - Windows-Meldungen bleiben stehen (`requireInteraction`) bei Erinnerungen und, am WaWi-PC, bei neuen Aufgaben.
  - Die Leiste `#notifHint` erscheint, solange die Erlaubnis `default` oder `denied` ist.
  - Die rote Zahl (`attentionCount`) zählt am WaWi-PC die offenen Aufgaben plus ungelesene Meldungen, die keine Aufgaben betreffen. Im Chef-Büro zählt sie die ungelesenen Meldungen. Sie erscheint im Tab-Titel, im Tab-Symbol und per `setAppBadge` in der Taskleiste (nur als installierte App). Die Glocke zeigt weiter die ungelesenen Meldungen.
- **App-Modus:**
  - Dateien: `manifest.json`, `sw.js` (Programmdateien zuerst aus dem Netz mit `cache: 'no-cache'`, ohne Internet aus dem Speicher; andere Anfragen gehen am Service Worker vorbei), `icon-192/512.png`.
  - Manifest und Service Worker werden nur geladen, wenn die Seite nicht über `file:` läuft und `isSecureContext` gilt.
  - Bereitgestellt über **GitHub Pages** (dieses Repository, Zweig `main`, Hauptordner). Die Daten bleiben auf X:.
  - **Windows zeigt auf Desktop-Verknüpfungen nie eine Zahl, nur am Taskleisten-Symbol einer installierten App.** Das wurde dem Nutzer so erklärt.
- **Wiederkehrende Aufgaben (Version 3):**
  - Vorlagen liegen in `data.taskSeries`: `{id ('s…'), title, desc, prio, date (Start), rec (gleiches Format wie bei Terminen), genUntil, createdAt, updatedAt}`.
  - `genSeries(d)` erzeugt für jeden passenden Tag von `genUntil+1` bis heute eine normale Aufgabe. Es wird höchstens 31 Tage nachgeholt.
  - Die Aufgabe hat die feste Kennung `<serienId>_<JJJJ-MM-TT>` und `seriesId`. Beide PCs dürfen erzeugen, wegen der festen Kennung entstehen keine Doppelten.
  - Eine neue Serie erzeugt nichts rückwirkend: `genUntil` = max(Start, heute) − 1.
  - Ablauf: `ensureSeries()` läuft beim Start, nach jedem Neuladen und jede Minute (für den Tageswechsel). Am WaWi-PC selbst erzeugte Aufgaben werden dort direkt gemeldet.
  - Bearbeiten ändert auch die noch offenen Aufgaben der Serie. „Beenden“ fragt, ob offene Aufgaben bleiben oder gelöscht werden sollen; erledigte bleiben immer.
  - Erledigte Serien-Aufgaben werden nach 365 Tagen automatisch entfernt.
  - Im Kalender erscheinen künftige Fälligkeiten gestrichelt mit 🔁 (`seriesOn`).
  - Die Wiederholungs-Bausteine sind gemeinsam: `recSelectHtml`, `recBoxHtml`, `readRec`, `initEventForm`. Das Datumsfeld heißt in beiden Formularen `evDate`.
  - Eine ältere Programmversion (2) behält `taskSeries` beim Speichern bei, erzeugt aber selbst nichts.

- **Version 5 – Abhaken, Aufgaben der Warenwirtschaft, Töne:**
  - Termine abhaken: pro Tag in `e.done[JJJJ-MM-TT] = {by, at}` (bei Serien nur dieser eine Tag). Abgehakte Termine erinnern nicht mehr, Meldungen dazu verschwinden auf allen PCs (`syncNotes`). Einträge älter als 400 Tage werden entfernt.
  - Aufgaben haben zusätzlich `dueTime` (Uhrzeit, optional), `remind` (−1 aus, 0 am Fälligkeitstag 8 Uhr bzw. zur Uhrzeit, sonst Minuten vorher), `createdByRole` (`chef`/`wawi`), `lastEditBy`, `lastEditAt`. Fehlt `remind`, gilt 0.
  - Aufgaben-Erinnerungen gibt es (Voreinstellung, ab Version 6 je PC änderbar) nur an WaWi-PCs; überfällige Aufgaben erinnern jeden Morgen ab 8 Uhr erneut.
  - Die Warenwirtschaft kann eigene Aufgaben anlegen (`#wNew`), bearbeiten, löschen und wieder öffnen (`canEdit`). Chef-Aufgaben kann sie nur abhaken. Das Chef-Büro wird über neue/geänderte WaWi-Aufgaben benachrichtigt.
  - Meldungen zu offenen Aufgaben bleiben am WaWi-PC stehen („Später“ vertagt nur) und verschwinden erst, wenn die Aufgabe erledigt ist (`stickyOpen`, `ref.clear`).
  - 5 Töne (in Version 6 ersetzt), wählbar pro PC für Termine, Aufgaben und Wichtiges (`TONE_SLOTS`, localStorage).
  - Rückfrage beim Schließen (`beforeunload`, abschaltbar über `closeAsk`), weil ein geschlossenes Programm nicht erinnern kann. Erinnerungen bei geschlossener App sind ohne Server nicht möglich.
  - Beim automatischen Neuzeichnen bleiben getippte Eingaben und geöffnete Bereiche erhalten.
- **Version 6 – Einstellungen-Seite, Stumm, Speichern, neue Töne:**
  - Einstellungen sind eine eigene Ansicht (`view = 'settings'`, `renderSettings`, Bereiche `SET_SECS`: notif, tone, cal, pin, save, pc, info). Jede Änderung wird sofort gespeichert (`setPref`), Erklärungen über `?`-Knöpfe (`qBtn`/`helpBox`, offen gehaltene in `openHelp`). Felder mit `data-pref` werden von `render()` nicht „festgehalten“.
  - PC-Einstellungen in localStorage mit Voreinstellungen in `PREFS`, gelesen über `pref(k)`/`isOn(k)`. Meldungs-Arten `NTYPES` (remEv, remTask, newTask, doneTask, chgTask, ev) als `n_<art>`, Voreinstellung je Rolle; geprüft mit `wants(art)` in `detectChanges`, `checkReminders`, `ensureSeries`.
  - Meldungs-Wege je PC: `sound`, `chWin` (Windows-Meldung), `winStay` (requireInteraction), `chPopup` (Hinweisfenster), `chBadge` (Taskleisten-Zahl).
  - Stumm-Knopf (`muteMenu`, `setPause`, localStorage `pause` = Zeitstempel oder `immer`): kein Ton, keine Windows-Meldung, kein Hinweisfenster, kein Nachklingeln; Meldungen landen trotzdem unter der Glocke.
  - Gemeinsame Einstellungen in `data.settings`: `pinHash` (PIN oder Passwort, mind. 4 Zeichen), `settingsLock` (Einstellungen nur mit PIN). Pro PC: `autoLock` (Minuten), Knopf 🔒 (`lockNow`).
  - Speichern: weiterhin automatisch bei jeder Änderung. Zusätzlich `saveNow()` (💾, Strg+S) mit Sicherungskopie `Sicherungen/sicherung-JJJJ-MM-TT-HHMM-manuell.json`. Wiederherstellen nur im Chef-Büro (`confirmRestore`), vorher Kopie `…-vor-wiederherstellung.json`; ersetzt `tasks`, `events`, `taskSeries`, nicht `settings`. Herunterladen über `exportData()`.
  - 7 Töne (`TONES`: aufsteigend, dingdong, glocke, marimba, harfe, zweiklang, signal), alle ≤ 1,6 s, Tiefpass gegen Schärfe. Slots `tonTermin`, `tonAufgabe`, `tonWichtig`, `tonHinweis`, jeweils auch `aus`. Lautstärken leise/normal/laut/sehrlaut. Unbekannte (alte) Tonnamen fallen auf die Voreinstellung zurück.
  - Kalender: Feiertage NRW (`holidaysOf`, Ostern per Gauß) plus Rosenmontag/Heiligabend/Silvester (`spec`), Kalenderwochen (`isoWeek`). Vorschläge für neue Einträge `defEvRem`, `defColor`, `defTaskRem`. Schriftgröße `zoom`. Startansicht `startView`/`calStart`. Name des PCs `pcName` (`myName()` für createdBy/lastEditBy).
  - Einmaliger Dialog `welcome()` (localStorage `welcome6`): neuer PC „Willkommen!“, sonst „Neu in Version 6“. Tests schließen ihn mit „Schließen“.
- **Version 7 – KW, Wichtig, HV/Backoffice, Ziel-Arbeitsplatz, Arbeitsbereiche:**
  - Kalenderwochen: `#kwLbl` in der Kopfzeile, KW-Spalte im Monat (`.kwcell`, abschaltbar mit `kw`), KW-Überschriften in der Liste (`.agkw`), KW in der Tagesansicht und bei Fälligkeiten.
  - „Wichtig“ automatisch: `isHigh(x)` statt `prio === 'hoch'` überall. Steht „wichtig“ (nicht „unwichtig“) in Titel/Beschreibung/Notiz, gilt der Eintrag als wichtig; beim Speichern wird `prio: 'hoch'` gesetzt, beim Tippen springt die Auswahl um (`liveWichtig`). Abschaltbar für alle PCs: `data.settings.autoWichtigOff`.
  - Ziel-Arbeitsplatz: optionales Feld `for: ['wawi', …]` an Aufgaben, Terminen und Serien (leer/fehlend = alle). `forMe(x)`, `forPicker`/`readFor`/`resetFor`. Nicht für diesen PC: ausgegraut (`.notme`), keine Meldung, keine Erinnerung, zählt nicht in der roten Zahl, wird nicht „gesehen“. Das Chef-Büro sieht in der Aufgabenübersicht alle Aufgaben normal (Abzeichen „für …“) und bekommt Aufgaben-Meldungen für andere Arbeitsplätze, solange `allTasks` an ist (Voreinstellung Chef an, sonst aus).
  - Meldungs-Art `areas` (Arbeitsbereiche, Voreinstellung Chef aus, sonst an).
  - **Arbeitsbereiche** (eigener Reiter, `view = 'areas'`, Name änderbar über `data.settings.areasName`): `data.areas = { items, done, people, groups, rot, rotCycle, hour, notes }`.
    - `items`: `{id, title, short, desc, freq: daily|wdays|weekly|half|monthly|quarter|need, days, day, win, mins, no, assign: group|person|plan|none, group, person, plan: {odd|even: [[vormittags, nachmittags] × Mo–Fr]}, off, order}`.
    - Zeiträume `arPeriod` (Schlüssel `D…`, `W<Jahr>-<KW>`, `H<JJJJ-MM>-1/2` mit 1.–14./ab 15., `M…`, `Q…`, `N`). Ein Zeitraum beginnt um `hour` Uhr (Voreinstellung 8, `arRef`). Zeitfenster im Monat `win` (w1, w12, w2, w3, w34, w4, last, end) → Zustände `now`/`later`/`late`/`done` (`arState`).
    - Abhaken: `done['<id>|<Schlüssel>'] = {by (Kürzel), at, pc, ahead?}`; im Voraus für die nächsten 4 Zeiträume (`arAhead`). Einträge älter als 400 Tage werden entfernt.
    - Zuständig (`arWho`): Gruppe → `rot[Gruppe][Monat 0–11]` (Rhythmus 3 = wie die Excel-Tabelle, 12 = jeder Monat einzeln), feste Person, oder Tagesplan nach geradem/ungeradem Monat.
    - Einrichten nur im Chef-Büro: ⚙️ → 🧹 (`secAreas`). Import/Export als JSON mit `type: 'luisen-arbeitsbereiche'` (`arImportData`, `arClean` säubert alles). Vor dem Import Sicherungskopie `…-vor-import.json`.
    - **Die echten Arbeitsbereiche (Anleitungen, Mitarbeiternamen) gehören NICHT in dieses öffentliche Repository.** Sie liegen nur auf X: (in der Datendatei) bzw. als private Import-Datei beim Nutzer.
  - Wiederherstellen einer Sicherung übernimmt auch `areas` (falls in der Sicherung vorhanden).
  - Begrüßung `welcome7` („Neu in Version 7“).
- **Version 7.1 – Termin-Erinnerungen repariert:**
  - Der Merker für ausgelöste Termin-Erinnerungen (localStorage `fired`) heißt jetzt `<id>|<Datum>|<Beginn oder 'ganztags'>|<Minuten vorher>`. Wird ein Termin verschoben oder der Vorlauf geändert, kommt die Erinnerung neu. Alte Merker `<id>|<Datum>` (bis 7.0) gelten nur, solange der Termin danach nicht geändert wurde (`updatedAt`).
  - Nach dem Speichern sofort `checkReminders()`, damit z. B. ein Termin „in 1 Minute“ ohne Verzögerung erinnert.
  - Nach dem Speichern eines Termins sagt `evRemInfo(e)`, wann die Erinnerung an diesem PC kommt oder warum nicht (keine Erinnerung, anderer Arbeitsplatz, Meldungs-Art aus, stumm).
- **Version 7.2 – Vorschläge, „genau zum Zeitpunkt“, Chef hakt ab, Arbeitsplatz-Pfeil:**
  - Neue Aufgabe (Formulare `n` und `w`): Datum = heute, Uhrzeit = jetzt + 15 Min. (`autoDue`). Die Vorschläge werden alle 20 s und bei jedem `render()` aufgefrischt (`refreshAutoDue`), außer das Feld wurde selbst geändert (`autoEdited`). Nach dem Anlegen `resetAutoDue(p)`.
  - Erinnerungs-Auswahl `0` heißt jetzt „⏰ Genau zum Aufgaben-/Terminzeitpunkt“ (`TASK_REM`, `REMINDERS`); bei Aufgaben zusätzlich „5 Minuten vorher“. Voreinstellung `defTaskRem` bleibt `0`.
  - Nach dem Speichern einer Aufgabe sagt `taskRemInfo(t)`, wann bzw. wo erinnert wird (am Chef-PC sind Aufgaben-Erinnerungen ab Werk aus).
  - Das Chef-Büro kann offene Aufgaben selbst abhaken (Knopf „✓ Erledigt“ → `markDone`).
  - Arbeitsplatz oben rechts ist ein Knopf mit ▾ (`#roleBtn`, `roleMenu`, `switchRole`): schneller Wechsel; das Chef-Büro fragt die PIN, beim Verlassen des Chef-Büros wird es wieder gesperrt.
- **Version 7.3 – Team-Chat, Arbeitsbereiche: Wichtig, Deadline, Krank/Urlaub:**
  - **Arbeitsbereiche – Wichtig:** Feld `imp` an `items` (Einrichten-Fenster oder Knopf ❗ in der Liste unter ⚙️ → 🧹, `arToggleImp`). `arImp(it)` = `imp` oder „wichtig“ im Titel/Kurztext. Wichtige stehen innerhalb ihres Zustands oben (`arSort`), sind rot umrandet und melden sich mit dem Ton für Wichtiges.
  - **Deadline:** Feld `dl` an `items`: `''` (keine), `'0'`, `'1'`, `'2'`, `'3'`, `'5'`, `'7'`, `'14'` (Tage nach Erscheinen) oder `'week'` (Samstag derselben Woche), siehe `AR_DL`. `arDeadline(it, p)` zählt ab dem Tag, an dem die Aufgabe erscheint (`arWin(it,p)[0]`), schiebt Sonntag/Feiertag auf den nächsten Werktag (`arWorkday`) und geht nie über das Ende des Zeitraums (dann letzter Werktag davor). Nach der Deadline ist der Zustand `late`. Wurde die Aufgabe erst nach der Deadline angelegt, gilt `now` und die Deadline wird nicht angezeigt. Anzeige „⏳ Deadline: Morgen (Freitag)“ (`arRelDay`). Meldung „⏳ Deadline heute“ morgens zur Zeitraum-Uhrzeit.
  - **Krank/Urlaub:** `data.areas.absent = [{id, name, why: krank|urlaub|sonst, from, to, by, at}]` (älter als 60 Tage wird entfernt). Auswahlfeld `#arAbsSel` neben dem Mitarbeiter-Filter, Fenster `arAbsDlg` (Woche + Dauer oder genaue Tage, Vorschau `arAbsPreview`), Leiste `arAbsBar`, Löschen `arAbsDel`. Jeder PC darf eintragen.
  - **Vertretung:** `arWhoInfo(it, p, ref)` → `{text, names, parts}`. Fehlt die eingeteilte Person am Tag, an dem die Aufgabe dran ist, übernimmt, wer die Aufgabe im nächsten Monat hätte (`arBase`/`arCand`, Monat +1, +2 …; beim Tagesplan dieselbe Tageshälfte). Feste Person ohne Vertretung → „fehlt – Vertretung offen“. Der Mitarbeiter-Filter benutzt `names` (die tatsächlich Zuständigen).
  - **Team-Chat** (Kalender-Seite, rechte Spalte unter dem Tag in `.cal-side` – die Kalender-Spalte bleibt gleich breit; Kopfzeilen-Knopf `#chatBtn` mit Zahl, `openChat()`):
    - `data.chat = [{id ('c…'), at, pc, role, name, text (max. 1000), to ('' oder Rolle), imp}]`. Senden `chatSend` (Enter; Shift+Enter = neue Zeile), Emojis `EMOJIS`, Empfänger `chatTo`, ❗ `chatImp` (auch automatisch bei „wichtig“). Löschen: eigene Nachrichten, im Chef-Büro alle.
    - Angezeigt: letzte 48 Stunden. „🕘 Ältere ▾“ (`chatOlder`) zeigt ältere mit Suche (`chatQ`) und das Archiv.
    - **Archiv:** Nachrichten älter als 30 Tage (`CHAT_KEEP`) verschiebt `chatArchive()` (höchstens alle 6 Std. je PC) in den Ordner `Chat-Archiv/chat-JJJJ-MM.json` neben der Datendatei; aus `data.chat` entfernt wird nur, was danach nachweislich in der Archiv-Datei steht (doppelt sicher, keine Doppelten).
    - Erkennen `chatDetect(d)` in `detectChanges` über localStorage `chatKnown` (bekannte IDs), ungelesen `chatUnread`; gelesen bei Klick in den Chat oder über 💬.
    - Meldungen `chatAlert`/`chatShowAlert` mit eigenen PC-Einstellungen (Bereich `chat` in `SET_SECS`, `secChat`): `chatLevel` (alle/mich/wichtig/aus), `chatImpLoud`, Ton-Slot `tonChat` (Harfe), `chatVol` (eigene Lautstärke, `playSound(kind, tone, force, vol)`), `chatPopup`, `chatToastSec`, `chatWin`, `chatBell` (ab Werk aus), `chatBadge`. Die allgemeinen Schalter (Ton, Windows-Meldung, Hinweisfenster) und Stumm gelten zusätzlich. Nachrichten an einen anderen Arbeitsplatz: blass, keine Meldung, nicht ungelesen.
  - Begrüßung `welcome73` („Neu in Version 7.3“) für schon eingerichtete PCs.
- **Version 7.4 – Einstellungen → 🛠️ „Installation und Initialisierung“:**
  - Neuer erster Bereich in `SET_SECS` (`setup`, `secSetup`): Übersicht „Stand dieses PCs“ (`.stand`, Häkchen für Adresse, App installiert `isInstalled()`, Ordner, Arbeitsplatz, Edge-Erlaubnis, Test-Meldung `winTest` → localStorage `winTest`).
  - Schritt 1 Installieren: Knopf über `beforeinstallprompt` (`installApp`), sonst Anleitung mit drei Wegen (Menü → Apps, Symbol in der Adresszeile, Weitere Tools → An Taskleiste anheften) plus Hilfe, falls nichts davon da ist (InPrivate, Edge-Update, „In App öffnen“, Organisations-Sperre). `appinstalled` frischt die Seite auf.
  - Schritt 2 Autostart (`edge://apps`), Schritt 3 Benachrichtigungen: 3a Edge (Erlauben-Knopf, „ruhige Anfragen“-Glocke, Sperre aufheben), 3b Windows über Link `ms-settings:notifications`, 3c Test mit Ja/Nein. Kopier-Knöpfe für Adressen (`copyTxt`, `adr`).
  - `navigator.permissions` meldet Änderungen der Erlaubnis → Anzeige wird sofort angepasst. Hinweisleiste und `askNotif` verweisen auf die neue Seite.
  - Einmaliger Hinweis `welcome74` für bestehende PCs, nur wenn die App nicht installiert oder die Erlaubnis nicht erteilt ist.
  - Technisch geprüft: Die Seite ist für Chromium/Edge installierbar (`Page.getInstallabilityErrors` leer). Fehlende Installationsmöglichkeit liegt also an der Edge-Bedienung bzw. an Richtlinien am PC.
- **Version 7.5 – Benachrichtigungen je Bereich und je Arbeitsplatz, Desktop/Autostart, Arbeitsbereiche mit Nummern:**
  - **Bereiche (`NCATS`)**: `tasks` 📝, `cal` 📅, `areas` 🧹, `chat` 💬. Jeder Bereich hat dieselben genauen Einstellungen, Schlüssel `<Bereich><Endung>` (`NSUF`): `Level` (alle / nur wichtige / aus; Chat zusätzlich „an mich“), `ImpLoud` (Wichtiges immer deutlich: Ton für Wichtiges, Fenster bleibt, Windows-Meldung), `Vol`, `Popup`, `ToastSec`, `Win`, `WinStay`, `Bell` (aus → Meldung mit `nobell`, nicht unter der Glocke und nicht in der Zahl), `Badge`, `Rep` (nur Bereiche mit `rep: true`). Dazu ein Ton-Slot je Bereich (`tonAufgabe`, `tonTermin`, `tonAreas` neu, `tonChat`) und die Meldungs-Arten `types` (`NTYPES`, neu `areasDl`).
  - `notify(title, text, kind, target, silentStore, { cat, imp, ref })` entscheidet alles zentral nach diesen Einstellungen. `wants(type)` berücksichtigt auch `Level = aus`. Die Hauptschalter `sound`, `chWin`, `chPopup`, `chBadge` gelten zusätzlich.
  - Einstellungsseiten: Übersicht `secNotif` (Kacheln je Bereich), je Bereich `secCat(k)` (Abschnitt `nc_<k>`, `'chat'` ist ein Alias für `nc_chat`). **Jede Einstellung hat ein ? mit Erklärung** (`catHelp`, `NT_HELP`).
  - **REGEL (Wunsch des Nutzers): Jeder neue Reiter/Bereich bekommt diese genauen Benachrichtigungs-Einstellungen.** Dazu einen Eintrag in `NCATS` ergänzen (k, ic, name, tone + Eintrag in `TONE_SLOTS`, types + `NTYPES`, what, imp) und bei seinen `notify`-Aufrufen `cat` und `imp` mitgeben. Dann gibt es automatisch Seite, Kachel, ?-Erklärungen, Voreinstellungen.
  - **Je Arbeitsplatz:** Alle Benachrichtigungs- und Ton-Einstellungen (`isNKey`) stehen in `data.settings.np[<Arbeitsplatz>]` und gelten an allen PCs dieses Arbeitsplatzes (`prefFor(r, k)`, `setNp`). Das Chef-Büro kann über `#npSel` die anderen Arbeitsplätze einstellen (`npEdit`/`editRole()`, Felder `sw`/`sel` lesen `ep(k)`). Pro PC bleiben: Stumm, Windows-Erlaubnis, Ansicht, Schrift, Vorschläge, PC-Name, Kürzel-Abfrage. Einmaliger Umzug alter PC-Werte: `npMigrate()` (localStorage `npMig`, Kopie in `npBackup`). Zurücksetzen: `npReset()`.
  - **Rote Zahl in der Taskleiste:** Die Farbe malt Edge/Chromium selbst (fest dunkel, „wie die Windows-10-Badge-API“) – per Webseite nicht änderbar. Das ist dem Nutzer erklärt (? bei „Rote Zahl in der Taskleiste“).
  - **Desktop-Verknüpfung & Autostart:** Karte `deskCard()` als Schritt 2 unter ⚙️ → 🛠️ Installation und Initialisierung (und Verweis unter 🖥️). Eine Webseite darf das nicht selbst; `deskDlg(what, on)` führt Schritt für Schritt durch Edge (Installieren-Fenster mit Haken bzw. `edge://apps` → „Desktopverknüpfung erstellen“ / „Bei Geräteanmeldung automatisch starten“, Adresse kopieren mit `copyApps`), auch zum Ausschalten/Entfernen.
  - **Arbeitsbereiche – Nummern:** je Abschnitt (`AR_SECS`) automatisch 1, 2, 3 … nach `order` (`arNums`, pausierte ohne Nummer). Ändern unter ⚙️ → 🧹 (Eingabefeld `.numin`, ▲▼) oder im Bearbeiten-Fenster (`#arNum`); `arPlace(a, id, pos)` setzt die Position und nummeriert alles lückenlos neu. Sortierung `arSort`: Zustand, dann Nummer. Die Anleitungs-Nr. `no` heißt in der Anzeige „Anl.“.
  - **Tägliche Aufgaben auf einen Blick:** eigene kompakte Liste `#ars_daily` (`arDayRow`, eine Zeile je Aufgabe, fest nach Nummer, Erledigtes bleibt abgehakt an seinem Platz) direkt unter den Filtern; sie ist nicht mehr in der Übersicht `.ar-sumc`.
  - Begrüßung `welcome75` („Neu in Version 7.5“).
- **Version 7.6 – Ton-Hauptschalter repariert:**
  - Fehler bis 7.5: `npMigrate` übernahm ein „aus“ der Hauptschalter (`NMASTER` = `sound`, `chWin`, `chPopup`, `chBadge`) eines einzelnen PCs für den ganzen Arbeitsplatz – beim Nutzer war dadurch an der Warenwirtschaft der Ton ganz aus. Jetzt übernimmt der Umzug ein „aus“ dieser Schalter nicht mehr.
  - Einmalige Reparatur `npFix76()` (Merker `data.settings.npFix76`): löscht in `settings.np` aller Arbeitsplätze die Hauptschalter mit „aus“ (→ Voreinstellung „an“). Läuft nur einmal; danach bewusst Ausgeschaltetes bleibt aus.
  - Ist der Ton aus: Hinweis mit Knopf „🔊 Ton jetzt einschalten“ (`soundOffWarn`, `soundOn`); Probe/Test fragt nach statt still zu bleiben (`soundOffAsk`, `lastTest`).
- **Version 7.7 – Apothekenaufgaben (eigener Reiter `view = 'apo'`, `#tabApo`, `renderApo`):**
  - Daten: `data.apo = { items, done, pharmacists: [{name, short}], resp: [{name, main, dep}], editAll }`. Nur Ergänzung, ältere Versionen schreiben `apo` unverändert mit.
  - `items`: `{id, kind: rezept|notdienst|custom, title, desc, imp, dates[], added{Datum: eingetragen am}, time, remind, resp (Verantwortungsbereich), person (fest), for, start, rec, ex, off, createdAt, createdBy, updatedAt, updatedByPc, lastEditBy}`. Notdienst zusätzlich `ndPh {Datum: Apotheker}` und `bst {on, title, time, remind, resp, person, sat}`.
  - Eingebaut: `rezept` (📄 Rezeptabholung, 2× im Monat, Daten frei eintragbar) und `notdienst` (🚑). Sie existieren virtuell (`AP()`, `apoDefault`) und werden erst beim ersten Speichern angelegt (`apoStored`).
  - **Notdienstbestellung:** zu jedem Notdienst automatisch eine Aufgabe am **letzten Werktag vor** dem Notdienst (`apoOrderDay`): kein Sa/So (Samstag nur mit `bst.sat`), keine gesetzlichen Feiertage (`apoLegalHoliday`; Rosenmontag/Heiligabend/Silvester gelten als Werktag). Geprüft 2024–2032.
  - Vorkommen `apoOccs(von, bis)` mit Schlüssel `<id>|<Datum>|m` (Aufgabe) bzw. `|o` (Bestellung, Datum = Notdienst-Tag). Abhaken (Pflicht): `done[Schlüssel] = {by, at, pc, pcid, note}` über `apoCheck` (Kürzel-Knöpfe aus Apothekern + Mitarbeitern, Bemerkung, Zurücknehmen); älter als 400 Tage wird entfernt, Daten älter als 2 Jahre auch.
  - Zustand `apoState`: done / later / now / late / old. „old“ = mehr als 31 Tage überfällig oder Datum liegt vor dem Tag, an dem es eingetragen wurde (`added`, sonst `createdAt`) → keine Erinnerung, kein Zählen.
  - Verantwortlich (`apoWho`): feste Person/Notdienst-Apotheker, sonst Verantwortungsbereich → verantwortlich, bei Krank/Urlaub (`arAbsent`) die Vertretung.
  - Einrichten (⚙️ → 💊, `secApo`): Verantwortliche Apotheker, Verantwortungsbereiche (Umbenennen ändert alle Verweise), alle Aufgaben, „Wer darf einrichten“ (`editAll`, Voreinstellung nur Chef-Büro). Abhaken darf jeder Arbeitsplatz.
  - Bearbeiten (`apoEdit`/`apoSave`): Datumsliste, „Viele Daten auf einmal“ (`apoParseDates`: 05.01.2027, 5.1.27, 2027-01-05, 05.01.), Wiederholung wie bei Terminen. Speichern übernimmt nur die **Änderungen** des Fensters (hinzugefügte/entfernte Daten, geänderte Apotheker), damit gleichzeitige Einträge eines anderen PCs erhalten bleiben.
  - Benachrichtigungen: Bereich `apo` in `NCATS` (Arten `remApo`, `apoChg`, `apoDone`, Ton `tonApo`). Erinnerung zum Zeitpunkt, danach jeden Morgen ab 8 Uhr „⚠️ Noch nicht abgehakt“ (ersetzt die alte Meldung). Hinweisfenster nur „✓ Abhaken“/„Ansehen“/„Später“; „Später“ klingelt nicht nach. Meldungen bleiben stehen, bis abgehakt (oder „old“). Rote Zahl zählt offene Apothekenaufgaben (`apoDue(true)`), außer `apoBadge` aus oder `apoLevel` „Gar keine“.
  - Kalender: Chips `apoChip`, Tagesansicht-Abschnitt, Liste. „Demnächst“ zeigt je Aufgabe nur den nächsten Termin plus „+ N weitere“.
  - Begrüßung `welcome77`.
- **Version 7.8 – Aufgaben im Reiter „Kalender & Aufgaben“, zweite Erinnerung, Aufgaben aus Datei:**
  - Der eigene Reiter „Aufgaben“ ist weg. Die Aufgaben stehen im Reiter `cal` („Kalender & Aufgaben“, Zahl `#cntOpen`) in einer linken Spalte `#tCol` (`taskColHtml` → `renderChef`/`renderWawi` liefern jetzt HTML): oben „➕ Aufgabe erstellen“ (`newTaskCard`, Formular `n` bzw. `w`, Karte `#nNew`/`#wNew`, immer offen), darunter „Anstehende Aufgaben“ (`#tOpen`; Chef mit Filtern Offen/Erledigt/Alle und „Wiederkehrende Aufgaben“; Mitarbeiter zusätzlich „Für andere Arbeitsplätze“ und „In den letzten 7 Tagen erledigt“). Alle Funktionen von vorher bleiben.
  - Alter Wert `view = 'tasks'` (Meldungs-Ziele, gespeicherte Startansicht) wird überall zu `cal` (`setView`, `render`, `openNote`, `enterApp`). Meldungen behalten `target.view = 'tasks'` (wichtig für `catOf`).
  - Aufbau `.cal-wrap.cal3` (CSS-Grid, `body.wide` macht die Seite breiter): ab 1500 px drei Spalten (Aufgaben 390 px | Kalender | Tag + Chat 330 px), darunter zwei Spalten (Tag + Chat unter dem Kalender), unter 1000 px alles untereinander.
  - **„📅 Später fällig“** (`<details id="tLater">`, ganz unten in der Spalte, zugeklappt): offene Aufgaben mit Fälligkeit nach `monthAhead()` (heute + 1 Kalendermonat, am Monatsende gekürzt), `isLater(t)`. Sie zählen nicht in `#cntOpen` und nicht in der roten Zahl, ihre Meldungen bleiben nicht stehen (`stickyOpen`). `markSeen()`: am Mitarbeiter-PC gelten sichtbare Aufgaben als gesehen, „Später fällig“ erst beim Aufklappen.
  - **Zweite Erinnerung:** Feld `remind2` (Minuten vorher wie `remind`, −1/fehlt = keine), Auswahl `#<p>Rem2`. `taskRems(t)` = aktive Erinnerungen (früheste zuerst). `checkReminders` löst jede einmal aus (Merker `t|id|Datum|Uhrzeit|Minuten`, für die erste unverändert wie bisher); sind mehrere gleichzeitig fällig, kommt nur eine Meldung. Text „Morgen fällig (…)“ am Vortag.
  - **Aufgaben aus Datei** (Knopf „📥 Aus Datei …“, `impOpen`/`impRead`/`impParse`, alle Arbeitsplätze): `.json` im Format `{type: 'luisen-aufgaben', title, hinweis, defaults: {title, time, remind, remind2, prio, desc, for}, tasks: [{due, title?, time?, desc?}]}` (`impJson`), `.ics` (`impIcs`: VEVENT, DTSTART als Datum/Ortszeit/UTC, SUMMARY, DESCRIPTION, verschachtelte VALARM werden übersprungen, RRULE → nur erster Termin, STATUS:CANCELLED weg) oder Text mit Daten (`impText` über `apoParseDates`). Vorschau `impDraw` mit Auswahl (vergangene und schon eingetragene abgewählt, Auswahl je Titel), Uhrzeit, Erinnerungen mit Beispiel (`impPrev`), Wichtig, Arbeitsplatz, Beschreibung. `impSave` legt alles in einem `mutate` an, mit `importId`/`importName`; Doppelte (gleicher Titel + Datum) werden übersprungen. Höchstens 500 Termine, 2 MB.
  - Andere PCs bekommen für mehrere Aufgaben aus einer Datei **eine** Meldung „📥 N Aufgaben aus Datei übernommen“ (`detectChanges`). Löschen einer solchen Aufgabe bietet „Alle N aus dieser Datei löschen“ (`deleteImport`).
  - Die Datei für die blaue Tonne (2027, vorläufig berechnet aus dem Abfuhrkalender 2026) hat der Nutzer als `Blaue-Tonne-2027.json` bekommen – sie liegt bewusst **nicht** im Repository.
  - Begrüßung `welcome78`.
- **Version 7.9 – Aufgaben-Spalte umgestellt, Apothekenaufgaben bei den Aufgaben, Memos, kurzes Datum:**
  - Aufgaben-Spalte: **„📋 Anstehende Aufgaben“ steht oben** (`#tOpen`, Klasse `topen`: dunkelroter Rahmen `#8b1a1a`, 3 px), darunter „➕ Aufgabe erstellen“, dann (Chef) Wiederkehrende, (Mitarbeiter) „Für andere Arbeitsplätze“, ganz unten „📅 Später fällig“. In `#tOpen` die Knöpfe `tFilterBtns`: „Offen“, **„✓ Erledigt“** (`#tDoneBtn`, in den letzten 7 Tagen erledigt) und nur im Chef-Büro „Alle“; Chef zusätzlich aufklappbar „Ältere erledigte Aufgaben“ (`#tDoneOld`). Die frühere eigene Karte „In den letzten 7 Tagen erledigt“ gibt es nicht mehr. Filter-Variable bleibt `chefFilter` (gilt für beide Rollen, `taskFilter()`, setzen über `setTFilter`). Damit neue Aufgaben nicht übersehen werden: beim Wechsel in den Reiter und 5 Minuten nach dem Umschalten automatisch zurück auf „Offen“; `markSeen` markiert nur in der Ansicht „Offen“.
  - **Apothekenaufgaben bei den Aufgaben:** Feld `inTasks` am Eintrag bzw. `bst.inTasks` für die Notdienstbestellung (Kästchen im Bearbeiten-Fenster `#apoInTasks`/`#apoBstInTasks` und in der Liste `apoInTasksBox`/`apoSetInTasks`). Solche Vorkommen (`apoTaskOccs`/`apoTaskOpen`: fällige und überfällige alle, von künftigen bis `monthAhead()` je Aufgabe nur die nächste; erledigt der letzten 7 Tage) stehen gemischt mit den Aufgaben (`colItems`/`colHtml`, Darstellung `apoRow(o, true, true)` mit Abzeichen „💊 Apothekenaufgabe“), Abhaken über `apoCheck`. **Es sind keine echten Aufgaben** – deshalb nur EINE Meldung (Bereich 💊) und nicht doppelt in der roten Zahl. Sie zählen in `#cntOpen` mit.
  - **Kurzes Datum:** Der Getter von `HTMLInputElement.prototype.value` ist für `type=date` überschrieben (`DATE_FIX`: Jahr 00xx → 20xx); beim Verlassen des Feldes (`focusout`) wird der Wert sichtbar korrigiert und `input`/`change` ausgelöst. „020327“ wird so zum 02.03.2027. `apoParseDates(txt, true)` (nur bei Eingaben von Hand, z. B. „Viele Daten auf einmal“) versteht auch `020327`/`02032027`.
  - **Memos** (eigener Reiter `view = 'memo'`, `#tabMemo`, Zahl `#cntMemo` = aktuelle Memos, die an diesem PC noch nicht geöffnet wurden, localStorage `memoOpened`):
    - Word-Dateien im Ordner **`Memos`** neben der Datendatei (Dateiname `JJJJ-MM-TT_<Überschrift-ASCII>_<id>.docx`), Angaben in `data.memos = { items, editAll }`; `items`: `{id ('m…'), title, file, name (Originalname), size, ext (docx|doc), date (Erstellungsdatum), perm (📌 dauerhaft), imp, arch (null | {at, by, imp?}), back (zurückgeholt am), reads {Kürzel: {at, pc, pcid}}, prev [{h, t}] (Text fürs Vorschaubild), createdAt, createdBy, createdByRole, updatedAt, updatedByPc, lastEditBy}`.
    - **Archiv** nur rechnerisch: `memoArchived(m)` = `arch` gesetzt oder (nicht `perm` und `memoArchDay(m)` = Erstellungsdatum bzw. `back` + 2 Monate ≤ heute). Seite `renderMemo`: „📌 Dauerhafte Memos“ (eigenes Feld), „Aktuelle Memos“ (Vorschaubilder `memoThumb`/`memoCard`), unten zwei Dropdowns `#memArchP` (archivierte dauerhafte) und `#memArch` (ALLE archivierten, auch die dauerhaften; Suche ab 7.10 oben, siehe dort). Zurückholen `memoUnarchive` (setzt `back` = heute), Archivieren `memoArchive`, Löschen `memoDelete` (Angaben zuerst, dann `removeEntry` der Datei), Bearbeiten `memoEdit`. Verwalten nur Chef-Büro, außer `editAll` (⚙️ → 🗒️ `secMemo`).
    - **Öffnen mit einem Klick** (`memoOpen`): eigener DOCX-Leser ohne Bibliothek (`zipOpen` über das zentrale Verzeichnis + `DecompressionStream('deflate-raw')`, `docxRead`: Absätze, Überschriften, fett/kursiv/Farbe/Größe, Nummerierung aus `numbering.xml`, Tabellen, Bilder als Blob-URLs, Links nur http/https/mailto; alles über `esc`). Zwischenspeicher `memoCache`. `.doc` kann nicht angezeigt werden → Hinweis. „📄 In Word öffnen“ (`memoDownload`) gibt die Originaldatei über Edge (Downloads → „Datei öffnen“).
    - **Gelesen bestätigen:** Kürzel-Knöpfe aus der Mitarbeiter-Liste der Arbeitsbereiche (`memoPeople` aus `A().people`), zweimal klicken nimmt zurück (`memoReadTap`, `memoUndo`). Anzeige „2 von 3 gelesen · noch nicht: …“.
    - **Alte Memos übernehmen** (⚙️ → 🗒️): `.json` `{type: 'luisen-memos', memos: [{title, date, file, data (Base64 der Word-Datei), perm?, imp?}]}` und/oder mehrere `.docx`/`.doc` direkt (Datum aus Word `docProps/core.xml`, sonst Dateidatum). Vorschau zum Ändern (`memoImpDraw`), schon Vorhandenes (gleiche Überschrift + Datum) abgewählt; gespeichert als **archiviert** (`arch.imp`).
    - Benachrichtigungen: Bereich `memo` in `NCATS` (Arten `memoNew` – nicht für archiviert Übernommenes –, `memoRead`; Ton `tonMemo`), `memoSnap`/`memoDetect` in `takeSnapshot`/`detectChanges`. Lesebestätigungen kommen nie als „Wichtig“-Alarm; „Memo wieder aktuell“ nur, wenn ein anderer PC es wirklich zurückgeholt hat (`back` geändert). „Ansehen“ bei „Neues Memo“ öffnet es direkt (`target.memo`).
  - Begrüßung `welcome79`.
- **Version 7.10 – Memos suchen (Überschrift und Inhalt, aktuelle und archivierte):**
  - Ein Suchfeld oben auf der Memo-Seite (`memoSearchBar`: `#memS`, Auswahl `#memSM` „in Überschrift und Inhalt“/„nur in der Überschrift“ und `#memSA` alle/aktuelle/archivierte, `#memSX` leeren); Ergebnisse in `#memSRes` (`memoResHtml`, nur dieser Teil wird neu gezeichnet: `memoDrawRes`, 250 ms nach dem Tippen `memoSInput` → `memoSGo`). Die frühere Archiv-Suche `#memQ`/`memoQ` gibt es nicht mehr.
  - Vergleich (`memoFoldN`, `memoWords`): Groß/klein egal, ä = ae, ö = oe, ü = ue, ß = ss (auch é → e …); mehrere Wörter = alle müssen vorkommen (in Überschrift, Datum, Dateiname oder Text); Wörter unter 2 Zeichen zählen nicht. Reihenfolge: alle Wörter in der Überschrift zuerst, dann nach Datum. Höchstens 60 Ergebnisse angezeigt.
  - Ergebnis-Zeile (`memoHitRow`): Abzeichen Aktuell/📌 Dauerhaft/🗄️ Archiv, Markierung `<mark>` (`memoHl`, Text immer über `esc`), Ausschnitt um die erste Fundstelle (`memoSnip`), „Gefunden in der Überschrift / im Text (N Stellen) / im Datum / im Dateinamen“. Klick → `memoOpen(id, Suchwort)`: Fundstellen im Dokument gelb (`memoMarkDoc`, auch über mehrere Word-Stücke eines Absatzes hinweg; `mark.mhit[data-h]`), Leiste `#memHits` mit ▲/▼ (`memoHitGo`).
  - **Text der Word-Dateien** (`memoExtract`): .docx über `docxRead(buf, {textOnly: true})` (Absätze, Tabellen, Textfelder; ohne gelöschte Änderungen und verborgenen Text), .doc grob über lesbare Zeichenfolgen (`memoDocText`). Höchstens `MEMO_TXT_MAX` = 100.000 Zeichen je Memo.
  - **Merken je PC:** `memoTxt` (Schlüssel `Datei|Größe`) in IndexedDB `memoTxt` (`memoTxtLoad`/`memoTxtSave`). Auf X: wird nichts zusätzlich gespeichert. Beim ersten Suchen im Inhalt (oder beim Klick ins Suchfeld) liest der PC alle noch unbekannten Memos einmal nacheinander (`memoIdxBuild`, Fortschritt „⏳ … X von Y“); neue Memos kommen beim Hochladen/Übernehmen gleich hinein (`memoTxtPut`), gelöschte werden entfernt. Nicht lesbare Dateien: Hinweis, nur Überschrift durchsucht, nach 2 Minuten neuer Versuch (`memoIdxFail`).
  - Begrüßung `welcome710` (wer `welcome79` gerade erst sieht, bekommt den Hinweis dort mit).
- **Version 7.11 – Urlaubsplanung (eigener Reiter `view = 'vac'`, `#tabVac`, Zahl `#cntVac` = neue Anträge, nur Chef-Büro; `renderVac`):**
  - Daten `data.vac = { reqs, min, sumFrom, sumTo, people, ferien, ferienOff }`. Nur Ergänzung. `reqs`: `{id ('v…'), who, short (Kürzel), kind urlaub|fortb|krank, from, to, prio normal|wichtig|dringend, note (Grund, nur Chef), seenAt, decidedAt, ok[Tage], no[Tage], noteChef (privat), noteMa (sieht der Mitarbeiter), createdAt, createdBy, createdByRole, updatedAt, updatedByPc, lastEditBy}`. `min[sommer|winter][0..5] = [vormittags, nachmittags]`; `people[Name] = {days, sched {0..5: [V, N]}, mail}`; `ferien [{id, name, from, to}]`. Anträge werden 730 Tage nach `to` entfernt.
  - Status `vacStatus`: neu / gesehen / ok / teils / no / krank. Besetzung `vacStaff`/`vacAway` (Wochenplan minus Abwesende, Feiertage und Sonntag frei) gegen `vacMin` (Sommer/Winter über `sumFrom`–`sumTo`): unter Minimum = rot, genau Minimum = gelb. Zwei Monate sichtbar, rechts Liste (Noch zu bearbeiten / Angesehen / Entschieden), Statistik nur Chef.
  - Rechte: Mitarbeiter sehen Kürzel/Name und Zeitraum, **nie** Grund, private Notiz, Urlaubstage; kein Krank, keine Vergangenheit, höchstens 120 Tage, keine Überschneidung je Person; zurückziehen nur solange unentschieden. Einstellungen (⚙️ → 🏖️ `secVac`) nur Chef-Büro. **Grund/Notizen sind nur in der Oberfläche verborgen, nicht in der Datei auf X: (dem Nutzer so gesagt).** Nur ganze Tage, kein PDF-Import.
  - Entscheiden `vacDecide`: alles oder einzelne Tage (`ok`/`no`), „Angesehen“, „Zurücknehmen“. Mail Weg A: `vacMailText` (ohne Grund und private Notiz, mit Resturlaub), `vacMail` baut `mailto:`, `vacOpenMail(url)` ist getrennt, damit Tests es abfangen.
  - Ferien: eingebaut `VAC_FERIEN` (nur Termine, die dem NRW-Schulministerium zugeordnet waren; Nutzer soll gegen die offizielle Ferienordnung prüfen), dazu von Hand, „Viele auf einmal einfügen“ (`vacFerienParse`), abschaltbar.
  - Benachrichtigungen: Bereich `vac` in `NCATS` (Arten `vacNew`, `vacDec`, Ton `tonVac`), `vacSnap`/`vacDetect`; Ziel `{view:'vac', req:id}`.
  - Gleichzeitiges Schreiben zweier PCs im selben Augenblick kann (wie überall im Programm) einen Eintrag verlieren; nacheinander ist es sicher (getestet).
  - 7.13: Monatspfeile ‹ › im Kalender stehen direkt nebeneinander links (`.navpair`); in der Urlaubsplanung waren sie schon beieinander. Mehrere ältere Tests (`test_benachrichtigungen`, `test_version5`, `test_version7`) schlagen nach ca. 22 Uhr fehl, weil sie Termine „in X Minuten/Stunden“ anlegen (läuft dann über Mitternacht) – nicht im Programm.
  - 7.12: In der Chef-Liste werden offene Anträge, die die Mindestbesetzung unterschreiten, rot hervorgehoben (`vacListRow`, `.vred`, Abzeichen „Unterbesetzt an N Tagen“). Hinweis: `test_version7.py` schlägt abends nach ca. 22 Uhr fehl (Test legt Termin „in 120 Minuten“ an, das ist dann morgen) – kein Programmfehler.
  - Begrüßung `welcome711` wird von `welcome79`/`welcome710` **nicht** unterdrückt.
- **Version 7.14 – Chef-Büro nicht unnötig belasten:**
  - Neue Aufgaben, Termine, wiederkehrende Aufgaben, Apothekenaufgaben und Importe sind ab Werk **für alle Arbeitsplätze außer dem Chef-Büro** (`forDefault()`, Auswahl `forPicker(id, list, isNew)`; Hinweis „Chef-Büro bekommt nur dann Meldungen …“). Alle vier angehakt = `for: []` (= alle, auch Chef). **Bestehende Einträge bleiben unverändert** (leer = alle; beim Bearbeiten steht weiter „Alle“). PC-Einstellung `forDef` (`ohne` ab Werk / `alle`) unter ⚙️ → 📅 Kalender; die Tests setzen `forDef = alle` (jedes `open_pc`), nur `test_version714.py` prüft die neue Voreinstellung.
  - Das Chef-Büro sieht eigene und fremde Termine/Aufgaben nie ausgegraut (`notMe(x)` statt `forMe`-Ausgrauen).
  - `allTasks` („Auch Aufgaben melden, die nicht für diesen Arbeitsplatz bestimmt sind“) ist ab Werk **überall aus**, auch im Chef-Büro (vorher Chef an). `taskForMe(t)` = für mich bestimmt ODER Schalter an ODER (Chef-Büro und vom Chef-Büro angelegt → Rückmeldungen „erledigt/geändert“ bleiben). Die Chef-Einstellung steht zusätzlich als eigene Karte oben in ⚙️ → 🔔 Benachrichtigungen (nur sichtbar, wenn das Chef-Büro eingestellt wird). Termine für andere Arbeitsplätze meldeten dem Chef schon vorher nichts.
  - Folge für die Tests: `test_version6.py` (Chef braucht `allTasks=an`), `test_version7.py` (Erwartung „aus“). Nach ca. 22 Uhr schlagen `test_version7`/`test_version5`/`test_benachrichtigungen` wegen Uhrzeiten fehl (auch mit 7.10).
- **Version 7.15 – Symbolleiste neu, Arbeitsplatz/Kalender geprüft:**
  - Kopfzeile: gemeinsame Leiste `.htools` mit Linien-Symbolen (SVG, Tabelle `HIC`, `hic(k)`; im HTML `<svg data-i="…">`) und Beschriftung: Chat, Meldungen (`#bellBtn`, jetzt wie die anderen `.hbtn`), Stummschalten (`#muteBtn`; bei Stumm roter `.mute-on`-Knopf „Stumm bis hh:mm · Einschalten“ mit Symbol), Speichern, **Aktualisieren** (`#syncBtn`, `reload(true)`), Sperren (nur Chef mit PIN), Einstellungen, **Hilfe** (`#helpBtn` → `hdrHelp()` erklärt jedes Symbol, KW, Arbeitsplatz und den grünen Punkt). Jeder Knopf hat zusätzlich einen erklärenden Hinweistext (`title`). Rote Zahlen `.hbtn .n` (`#chatN`, `#bellN`).
  - Der **Arbeitsplatz bleibt nach Ausschalten des PCs gespeichert** (localStorage `la_rolle`; `start()` → `afterConnect()` → `enterApp()` ohne Auswahl). Nur zwei Dinge können einen Klick nötig machen: (1) Edge fragt nach Neustart den Zugriff auf den Ordner X: erneut („Verbinden“, `regrant`), wenn die Erlaubnis nicht dauerhaft ist; (2) das Chef-Büro fragt – falls eine PIN gesetzt ist – die PIN (`chefOk` nur für die Sitzung). Wird der Browser-Speicher gelöscht (InPrivate, „Websitedaten löschen“), wird der Arbeitsplatz neu abgefragt.
  - Feiertage werden berechnet (`holidaysOf`, Ostern nach Gauß/Meeus), nicht aus einer Liste: gültig für **jedes Jahr** (getestet 2024–2100 gegen `dateutil.easter`, auch KW bis 2100). Nur die **Schulferien** (`VAC_FERIEN`) sind begrenzt (2027–2028) und müssen von Hand ergänzt werden.
  - `test_version715.py`.
- **Version 7.16 – Vollbild für Kalender und Urlaubskalender:**
  - Knopf `#fsBtn` (`fsBtn(on, fn)`, Symbole `FS_IC`) rechts oben in der Kopfzeile des Kalenders (`.cal-head`, Monat und „Nächste 30 Tage“) bzw. der Urlaubsplanung (`.vnav`). `toggleCalFull()`/`toggleVacFull()`, Zustand `calFull`/`vacFull` (nur im Speicher; Reiterwechsel und Esc beenden es, `body.fs` sperrt das Scrollen).
  - **Gleiche Ansicht, nur größer:** `.cal-wrap.cfull` bzw. `.vac-page.vfull` sind `position:fixed` über dem ganzen Fenster (z-index 50, unter Hinweisfenstern/Toasts). Kalender: Monatsraster füllt die Höhe (`--rows` = 5/6 Wochen), bis zu 6 statt 3 Termine je Tag, Tagesansicht (Termine, „+ Termin eintragen“, Bearbeiten/Löschen) bleibt rechts, Aufgaben-Spalte und Chat sind ausgeblendet. Klick = Tag wählen, Doppelklick = neuer Termin. Urlaubsplanung: Auswahl **2 / 3 / 4 Monate** (`vacN`, ab 1800 px Breite Voreinstellung 3), rechts Seitenliste und Tagesansicht wie sonst.
  - `test_version716.py` (Screenshots `screenshot_v716_*.png`).
- **Version 7.17 – Urlaubskalender zeigt volle Namen:** Statt der Kürzel stehen überall (Kalender-Chips, Listen, Tagesansicht, Statistik, Wer-Auswahl, Fenster, Meldungen, Mailknopf) die vollen Namen aus ⚙️ → 🧹 (`r.who` / `p.name`). Chips (`.vch`) sind Blockzeilen mit „…“ bei Platzmangel, der volle Name steht im Hinweistext. Das Kürzel bleibt nur als Datenfeld `short` (und in der Liste in Klammern). Im Vollbild (7.16) ist mehr Platz.
- **Version 7.18 – Namensabfrage in der Urlaubsplanung, Bilder:**
  - Mitarbeiter-PCs (nicht Chef-Büro) sehen beim Öffnen des Reiters zuerst „Wer sind Sie?“ (`vacPickerHtml`, `vacUser` nur im Speicher; wird beim Verlassen des Reiters und beim Arbeitsplatzwechsel zurückgesetzt). Gruppen `AR_GRPS` (Apotheker/PTA/PKA/Sonstige, Feld `grp` an `areas.people`, Einstellung ab 7.19 ⚙️ → 👥). Danach Name oben (`.vwho`, „Wechseln“) und Karte „📬 Meine Meldungen“ (`vacMineHtml`): entschiedene Anträge der Person mit Knopf „✓ Gelesen“ (`vacAck` setzt `ackAt` am Antrag; neue Entscheidung setzt `ackAt` zurück). Zahl am Reiter `#cntVac` = offene Meldungen (Chef: neue Anträge). Die Meldung „Entscheidung liegt vor“ nennt für Mitarbeiter keinen Namen und öffnet keinen fremden Antrag.
  - Bilder (nur Chef-Büro, ⚙️ → 🧹): je Arbeitsplatz `data.settings.roleImg[Rolle]`, je Mitarbeiter `areas.people[i].img`; JPEG 96×96 (`imgPick`, `imgOk`), Anzeige `roleImgHtml`/`personImgHtml` (ohne Bild: Anfangsbuchstaben) neben dem Arbeitsplatz oben, in der Arbeitsplatz-Auswahl und in der Namensabfrage. Die Bilder liegen nur in der Datendatei auf X:, nie im Repository.
  - `test_version718.py`.
- **Version 7.19 – Einstellungen übersichtlich:**
  - `SET_SECS` = `[Schlüssel, Symbol, Name, Beschreibung, nur Chef richtet ein]`, Liste links in Gruppen `SET_GROUPS` (Dieser PC / Melden & Töne / Reiter einrichten / Team & Sicherheit / Hilfe); 🔒 an Bereichen, die das Chef-Büro einrichtet (nur an Mitarbeiter-PCs). `data-sec` der Knöpfe unverändert (Tests klicken darauf).
  - Jeder Bereich hat oben einen Kopf `.sechd` (Symbol, Titel, Beschreibung, ? mit Erklärung aus `SEC_HELP`), „📑 Springe zu …“ (`#setJump`) und „Alle zu/auf“. Jede Karte (`.card > h2`) bekommt `▾` (`.cfold`, `setDecorate`/`setFold`), zugeklappt wird je PC gemerkt (localStorage `setFold`). Ab Werk alles offen.
  - Suche `#setQ` (`setSearch`/`setIndex`/`setResHtml`/`setGo`): baut alle Bereiche als HTML, durchsucht Kartentitel und Zeilen (`.srow`), Umlaute wie bei Memos (`memoFoldN`); Klick springt hin, klappt auf und hebt kurz hervor (`.setflash`).
  - Neuer Bereich **👥 Mitarbeiter & Arbeitsplätze** (`secTeam`): Mitarbeiter nach Berufsgruppe (Name, Kürzel, Berufsgruppe, Bild, Löschen, „Neuen Mitarbeiter hinzufügen“ mit `#arNewGrp`), Arbeitsplätze mit Bild, „Wo die Liste benutzt wird“. Mitarbeiter-PCs: nur ansehen. Unter 🧹 steht nur noch ein Verweis. „Berufsgruppe“ heißt so, damit sie nicht mit den Gruppen A/B/C der Monats-Zuteilung verwechselt wird.
  - Umbenennen eines Mitarbeiters (`arPerson` → `arRename(a, alt, neu, d)`) nimmt jetzt auch Krank/Urlaub (`areas.absent`), Urlaubsanträge (`vac.reqs[].who`) und Urlaubstage/Wochenplan (`vac.people[Name]`) mit; Kürzel-Änderung ändert `short` der Anträge. Doppelte Namen werden abgelehnt.
  - `test_version719.py`.
  - Hinweis Tests: `test_version7.py` („Aufgaben stehen an“) – die Test-Aufgabe „Tagesdienst“ gilt nur Mo–Fr; ab 7.23 wird diese Prüfung am Wochenende übersprungen (Wunsch des Nutzers).
- **Version 7.20 – schmale Bildschirme (ca. 1280 px), einklappbare Seitenleisten:**
  - Kalender `.cal-wrap.cal3`: drei Spalten `var(--tcw) 1fr var(--sw)` (290 | Kalender | 290 px); unter 1100 px Aufgaben | Kalender (rechte Spalte darunter), unter 760 px alles untereinander. Kopfzeile bricht bei schmalen Fenstern um.
  - **Aufgaben-Leiste links einklappbar:** Pfeil `#tcTog` (‹) bzw. schmaler Streifen `#tcMini` (›, Zahl offener Aufgaben `openTaskCount()`); je PC gemerkt (localStorage `tcolClosed`, `tcClosed`/`toggleTCol`). Eingeklappt gilt nichts als „gesehen“ (`markSeen`). Aufgaben zeigen nur das Wichtigste (Fälligkeit), Rest über „Mehr ▾“ (`tMore`, `.mx`).
  - **„➕ Aufgabe erstellen“ rechts** (ab 7.22 wieder links, siehe dort; Karte `#nNew`/`#wNew`): zugeklappt ein Knopf `#ntBtn` plus „📥 Aus Datei …“/„🔁 Wiederkehrend …“; Klick öffnet das Formular und verbreitert die Spalte auf 360 px (`ntOpen`/`toggleNt`, localStorage `ntOpen`; ✕ `.ntclose` schließt). Die Tests setzen `ntOpen = 1` in `open_pc`.
  - Vollbild-Knopf `#fsBtn` sitzt fest oben rechts in der Kalender-Karte bzw. der Urlaubs-Kopfzeile, im Vollbild mit Text „Verkleinern“ an fast derselben Stelle.
  - Urlaubsplanung: Seitenleiste (Meldungen, Anträge, Tag) einklappbar (`#vsTog`/`#vsMini`, localStorage `vacSideClosed`); `.vlay` = `1fr 320px` bzw. `1fr 44px`, unter 1000 px untereinander.
  - Einstellungen: Liste links `position:sticky` mit eigener Scrollleiste (`max-height: 100vh − 24px`); Unterpunkte der Benachrichtigungen nur aufgeklappt, wenn man in den Benachrichtigungen ist oder ▸ (`#subTog`, `setSubOpen`) klickt.
  - `test_version720.py` (Screenshots `screenshot_v720_*.png` bei 1280 px).
- **Version 7.21 – Updates still, „Erstellt am … vom Arbeitsplatz …“:**
  - **Wunsch des Nutzers: keinerlei Anzeige bei Updates.** `checkUpdate` merkt sich nur `updatePending`, ohne Meldung/Ton. `doUpdate()` lädt erst in einem ruhigen Moment neu (`updateBusy`: kein Fenster offen, kein Vollbild, kein Eingabefeld im Fokus, kein angefangener Text in `#app`, 2 Minuten keine Maus/Tastatur `lastAct`), sonst neuer Versuch alle 30 s. Vorher wird Ansicht/`calMode`/`vacUser` in sessionStorage `updState` gemerkt und in `enterApp` wiederhergestellt. „Nach Updates suchen“ von Hand (`manualUpdate`) lädt sofort (`doUpdate(true)`).
  - Keine „Neu in Version …“-Fenster mehr: `enterApp` setzt alle `WELCOME_KEYS` still; nur ein ganz neuer PC bekommt einmal „Willkommen!“. **Künftig keine neuen Begrüßungs-/Update-Fenster einbauen.**
  - Termine (`createdByRole` neu, beim Bearbeiten `lastEditAt`/`lastEditBy`/`lastEditRole`) und Urlaubsanträge zeigen `createdLine(x)`: „📝 Erstellt am TT.MM.JJJJ, hh:mm Uhr vom Arbeitsplatz … (PC „Name“)“ plus „✏️ Zuletzt geändert …“ (Tagesansicht `.evmade`, Antragsliste und -fenster `.vmade`); Hinweistext (`createdTip`) an Kalender-Chips und Urlaubs-Chips. Ältere Einträge: Arbeitsplatz aus `createdBy`, sonst „von einem älteren Programmstand“.
  - `test_version721.py`.
- **Version 7.22 – Kalender-Leisten, Urlaubskalender per Maus, E-Mail bei 👥, Wochen-Rhythmus, Mail-Text:**
  - Kalender-Seite: **Team-Chat unter dem Kalender** (`.cmain > #chatCard`, nicht im Vollbild); der Chat-Knopf „Senden“ ragte in der schmalen Spalte heraus (`.chatbar` bricht jetzt um).
  - **„➕ Aufgabe erstellen“ wieder links** in der Aufgaben-Leiste, direkt unter „Anstehende Aufgaben“ (`newTaskCard` in `renderChef`/`renderWawi`); offen wird die Leiste breiter (`.ntopen` → `--tcw` 350/330 px). Eingeklappter Streifen `#tcMini` hat ＋ (`#tcAdd` → `toggleNt(true)` klappt Leiste und Formular auf).
  - **Rechte Leiste (Tag mit Terminen) einklappbar:** `#dsTog` (›), Streifen `#dsMini` (‹, gold, ＋ `#dsAdd` → `addEvent(selDay)`, Zahl der Termine, „📅 Termin eintragen · Tag“); localStorage `daySideClosed` (`dsClosed`/`toggleDs`), Klasse `.dsclosed` → `--sw` 44 px. Im Vollbild ist die Tagesansicht immer offen.
  - Verweise auf die Mitarbeiter-Liste (Memos „Kürzel für Gelesen“, Urlaubsplanung, Hinweise) führen zu ⚙️ → 👥 (`goSec('team')`).
  - **Urlaubskalender per Maus:** Klick = Tag ansehen; **Doppelklick** = `vacNew(Tag)` (selbst erkannt in `vacPick`, zwei Klicks < 450 ms, weil `render()` dazwischen neu zeichnet); **Ziehen** mit gedrückter linker Maustaste (`mousedown`/`mouseover`/`mouseup` am `document`, `vacDrag`, Markierung `.vdrag`) → `vacNew(von, '', bis)`. Mitarbeiter-PCs: eigener Name ist vorgewählt.
  - **Zurückziehen nur die Person selbst** (`vacUser === r.who`, auch in `vacWithdraw` geprüft); andere sehen einen Hinweis, wer es darf. Das Chef-Büro löscht wie bisher.
  - **E-Mail je Mitarbeiter unter ⚙️ → 👥** (`areas.people[i].mail`, `arPersonMail`, Spalte nur für das Chef-Büro); zusätzlich weiter in `vac.people[Name].mail` (ältere Programmstände). `vacMailRaw`/`vacMailOf` lesen zuerst 👥. Kein E-Mail-Feld mehr unter 🏖️; „Adresse eintragen“ führt zu 👥.
  - **Wochen-Rhythmus** je Mitarbeiter (⚙️ → 🏖️): `vac.people[Name].rhy` (2/3/4; fehlt = jede Woche) und `rhyFrom` (Montag einer Arbeitswoche). `vacWeekOn`, `vacSchedOn(name, iso)` (in `vacWorks` und `vacStaff`), Anzeige der nächsten Arbeitswochen `vacRhyNext`.
  - Mail (`vacMailText`): Betreff beginnt mit „Luisen-Apotheke: “; Nachricht an den Mitarbeiter nur mit Überschrift „Nachricht vom Chef-Büro:“ (leer = weg); Resturlaub „voraussichtlich“ plus Hinweis „nicht zwingend zutreffend … Verbindlich ist die Personalabrechnung“.
  - `test_version722.py` (Screenshots `screenshot_v722_*.png`).
  - (Der Wochen-Rhythmus galt hier noch für die ganze Woche; ab 7.23 je Wochentag, siehe dort.)
- **Version 7.23 – Rhythmus je Wochentag, Einstellungen-Liste bei großer Schrift:**
  - **Wunsch des Nutzers:** z. B. „Paul arbeitet samstags nur jede 2. Woche, die anderen Tage normal“. Daten `vac.people[Name].rhyD[0..5] = {n: 2|3|4, from: Montag einer Woche, in der an diesem Tag gearbeitet wird}`; fehlt der Eintrag = jede Woche. Funktionen `vacMonday`, `vacRhyDay(name, wd)` (rhyD, sonst altes `rhy`/`rhyFrom` aus 7.22 für alle Tage, sonst jede Woche), `vacWeekOn(name, iso)`, `vacSchedOn` (in `vacWorks`/`vacStaff`), `vacRhyNext(name, wd)` (nächste 3 Termine). Ändern: `vacSetRhyD`/`vacSetRhyDFrom`; beim ersten Ändern wandelt `vacRhyFix` ein altes `rhy` in `rhyD` um und entfernt `rhy`/`rhyFrom`.
  - Oberfläche ⚙️ → 🏖️: in jedem Wochentag-Kästchen (`.vsd`, wenn V oder N angehakt) Auswahl `select.vrhyd` „jede Woche / jede 2./3./4. Woche“, bei Rhythmus Datum „z. B. am“ (`.vrhyfrom`) und „nächste: …“ (`.vrhyinfo`); Kästchen mit Rhythmus gold umrandet (`.rhy`).
  - **Einstellungen-Liste links blieb bei „Mitarbeiter“ stehen:** Ursache war die Schriftgröße über 100 % (`zoom` am `body` vergrößert auch `100vh`). `applyZoom` setzt jetzt `--zf`, `.set-nav` hat `max-height: calc((100vh − 24px) / var(--zf))`.
  - `test_version723.py` (Screenshot `screenshot_v723_rhythmus.png`).
- **Version 7.24 – Einstellungs-Liste links wirklich bis unten scrollbar:**
  - Fehler in 7.23: Die Liste (`.set-nav`, sticky) war fensterhoch, beginnt aber erst unter Kopfzeile und Reitern. Bei ganz oben stehender Seite lag ihr unteres Ende (ca. 180 px) außerhalb des Fensters; das Mausrad über der Liste rückte die Seite wegen `overscroll-behavior:contain` nicht weiter → die letzten Punkte waren nur nach Scrollen rechts erreichbar. Der 7.23-Test hatte die Seite vorher selbst heruntergerückt und den Fehler deshalb nicht gesehen.
  - Jetzt setzt `fitSetNav()` die Höhe immer auf den **sichtbaren** Platz unter der Oberkante der Liste (bei `render`, `applyZoom`, Scrollen und Fenstergröße; Schriftgröße über `offsetHeight / Rechteckhöhe` herausgerechnet, mindestens 160 px; unter 850 px Breite ohne Begrenzung).
  - `test_version723.py` prüft das jetzt mit echtem Mausrad von ganz oben (Schrift 100–150 %, nach Scrollen rechts, kleineres Fenster).
- **Mehrere PCs:** Jeder PC wählt einmal seine Rolle (`chef`, `wawi`, `hv`, `backoffice`). Mehrere PCs dürfen dieselbe Rolle haben. Änderungen werden über die zufällige PC-Kennung (`updatedByPc`) dem anderen PC zugeordnet. Getestet ist das mit drei PCs.
- **Automatische Updates:** `APP_VERSION`, `checkUpdate()` und `doUpdate()`. Bei `file://` (Notfall-Kopie auf X:) ist das abgeschaltet.

## Testen
- `tests/testserver.py` stellt das Repository auf Port 8765 bereit und simuliert den Ordner X: über `/fs/...` (Auflisten: `/fs/?list=<Präfix>`; Unterordner werden als `Ordner__Datei` abgelegt). **Vor jedem Test neu starten**, weil er die Daten im Speicher behält.
- Die Tests, jeweils aus dem Ordner `tests/` gestartet:
  - `test_zwei_arbeitsplaetze.py`: der Grundablauf.
  - `test_wiederkehrende_aufgaben.py`: wiederkehrende Aufgaben.
  - `test_benachrichtigungen.py`: Ton, Wiederholen, Windows-Meldungen, rote Zahl und App-Modus.
  - `test_updates_drei_pcs.py`: drei PCs, automatisches Update (ändert `version.json` kurz und stellt sie wieder her) und Start ohne Internet.
  - `test_version5.py`: Termine abhaken, Aufgaben der Warenwirtschaft, Aufgaben-Erinnerungen, Töne.
  - `test_version7.py`: KW, „Wichtig“ automatisch, HV, Ziel-Arbeitsplatz, Arbeitsbereiche (Zeiträume, Abhaken, im Voraus, Zuteilung, Tagesplan, Import). Benutzt nur erfundene Namen.
  - `test_version73.py`: Arbeitsbereiche (❗, ⏳ Deadline, Krank/Urlaub mit Vertretung) und Team-Chat (Senden, Emojis, Meldungen je Einstellung, gelesen, 48 Std., Archiv). Benutzt nur erfundene Namen.
  - `test_version74.py` (prüft Version 7.5): Benachrichtigungen je Bereich (alle Einstellungen, ?), je Arbeitsplatz (Datei, Chef stellt HV ein, Umzug), Verhalten (nur wichtige, Fenster/Windows/Glocke aus, Lautstärke, Dauer, Ton, rote Zahl, Wiederholen), tägliche Aufgaben ohne Scrollen, Nummern, Desktop/Autostart-Anleitung. Nur erfundene Namen.
  - `test_version76.py`: Reparatur des Ton-Hauptschalters, Umzug ohne „aus“, Hinweis und Probe bei ausgeschaltetem Ton.
  - `test_version79.py`: Aufgaben-Spalte (Reihenfolge, dunkelroter Rahmen, „✓ Erledigt“ der letzten 7 Tage), Apothekenaufgaben bei den Aufgaben (nur eine Meldung, Abhaken), kurzes Datum (020327), Memos (Hochladen, Vorschau, Öffnen mit Word-Inhalt, Kürzel, Archiv automatisch/von Hand, dauerhaft, zurückholen, löschen, alte Memos übernehmen, Rechte, Meldungen, HTML-Schutz). Das Test-Laufwerk (`FAKE` in `test_version6.py`, `testserver.py`) kann dafür Binärdateien und `removeEntry`. Nur erfundene Namen.
  - `test_version710.py`: Memo-Suche (Überschrift/Inhalt, aktuelle/archivierte, Umlaute, mehrere Wörter, Datum, .doc, verborgener/gelöschter Text, Markierung im Ergebnis und im geöffneten Memo mit ▲/▼, einmaliges Lesen mit Fortschritt und Merken je PC, fehlende Datei mit neuem Versuch, Löschen, HTML-Schutz, Geschwindigkeit mit 300 langen Memos). Nur erfundene Namen.
  - `test_version711.py`: Urlaubsplanung (Rechte, Einstellungen, Mindestbesetzung Sommer/Winter, zwei Monate, Rot/Gelb, Vorschau, Grund nur Chef, Meldungen, Teilgenehmigung, Mail-Text, Ablehnen/Zurücknehmen, Statistik, Krank/Fortbildung, Zurückziehen/Löschen, Ferien, veralteter PC, Begrüßung). Nur erfundene Namen.
  - `test_version714.py`: Voreinstellung „alle außer Chef-Büro“ (Aufgabe, Termin, Hinweis, alte Einträge bleiben „Alle“), Chef-Büro meldet nur Bestimmtes, Rückmeldung zu eigenen Aufgaben, Schalter, Einstellungskarte. Nur erfundene Namen.
  - `test_version715.py`: Arbeitsplatz nach Neustart, Feiertage/KW 2024–2100, Symbolleiste (Symbole, Hilfe, Stumm-Anzeige, Zahlen). Nur erfundene Namen.
  - `test_version716.py`: Vollbild Kalender/Urlaubskalender (füllt Bildschirm, größere Tage, Klicken/Doppelklick/Termin anlegen und bearbeiten, mehr Termine je Tag, Esc, Reiterwechsel, 2/3/4 Monate). Nur erfundene Namen.
  - `test_version718.py`: Namensabfrage Urlaubsplanung (Gruppen, Meldungen je Person, abhaken), Bilder für Arbeitsplätze/Mitarbeiter, nur Chef stellt ein. Nur erfundene Namen.
  - `test_version719.py`: Einstellungen (Gruppen, Kopf mit ? je Bereich, Suche, Zuklappen, Springe zu, Mitarbeiter & Arbeitsplätze, Umbenennen mit Urlaubsdaten, Mitarbeiter-PC nur ansehen). Nur erfundene Namen.
  - `test_version720.py`: schmale Bildschirme (1280/700 px), Aufgaben-Leiste ein-/ausklappen, „Mehr ▾“, „Aufgabe erstellen“ auf-/zuklappen, Vollbild-Knopf bleibt an seiner Stelle, Urlaubs-Seitenleiste, Einstellungen-Liste scrollt selbst, Benachrichtigungs-Unterpunkte. Nur erfundene Namen.
  - `test_version721.py`: stilles Update (kein Hinweis, kein „Neu in Version“, wartet auf ruhigen Moment, gleiche Seite danach, von Hand sofort), „Erstellt am … vom Arbeitsplatz …“ bei Terminen (neu, geändert, ältere) und Urlaubsanträgen. Nur erfundene Namen.
  - `test_version722.py`: Chat unter dem Kalender (nichts ragt heraus), „Aufgabe erstellen“ links (auch aus dem eingeklappten Streifen), rechte Leiste einklappbar mit ＋ Termin, Memo-Verweis auf 👥, E-Mail unter 👥 (alt weiter gültig, Mitarbeiter-PC sieht keine), Wochen-Rhythmus, Doppelklick/Ziehen im Urlaubskalender, Zurückziehen nur selbst, Mail-Text. Nur erfundene Namen.
  - `test_version723.py`: Einstellungen-Liste mit dem Mausrad von ganz oben bis zum letzten Punkt bei Schrift 100–150 % (ab 7.24), Rhythmus je Wochentag (Samstag jede 2. Woche, andere Tage normal, Besetzung, Urlaubstage, Anzeige), alter Wochen-Rhythmus wird übernommen. Nur erfundene Namen.
  - `test_version78.py`: Aufgaben-Spalte im Kalender (Aufbau je Bildschirmbreite, alte Sprungziele), „Später fällig“, zweite Erinnerung, Aufgaben aus Datei (JSON/ICS/Text, Doppelte, Sammel-Meldung, Sammel-Löschen, kaputte Dateien, HTML-Schutz). Nur erfundene Namen.
  - `test_version77.py`: Apothekenaufgaben (Bestelltag-Regeln, Daten einfügen, Verantwortliche/Vertretung, Abhaken mit Kürzel, Erinnerungen, rote Zahl, gleichzeitiges Bearbeiten, Rechte, kaputte Daten). Nur erfundene Namen.
  - `test_version6.py`: Einstellungen-Seite, Stumm, Meldungs-Arten und -Wege, PIN, Speichern/Sicherungen/Wiederherstellen, Feiertage, KW (dauert gut 1 Minute wegen der Auto-Sperre).
  - Alle Tests bestätigen das Schließen-Nachfragefenster automatisch (`pg.on('dialog', …)`).
- Mehrere PCs simulieren die Tests über verschiedene Origins: `localhost`, `127.0.0.1` und `pc3.localhost`.
- Voraussetzungen: `pip install playwright`. In der Claude-Code-Cloud: `CHROME=/opt/pw-browsers/chromium` setzen, sonst vorher `playwright install chromium`.
- Ein Beispiel für alle Tests:
  ```
  cd tests; for t in test_*.py; do pkill -f testserver.py; sleep 0.5; (python3 testserver.py &); sleep 1; python3 $t | tail -3; done; pkill -f testserver.py
  ```
- Hinweis: `test_zwei_arbeitsplaetze.py` gibt am Ende feste Wochentage aus („3. Dienstag“). An manchen Tagen weicht diese Ausgabe ab, das ist kein Fehler im Programm.

## Stand beim Nutzer
- Das GitHub-Repository ist `Pabro666/Kalender`, die Adresse des Programms lautet **https://pabro666.github.io/Kalender/**. GitHub Pages muss der Nutzer selbst einschalten (Settings → Pages); über die API geht das aus der Cloud-Sitzung nicht.
- Ordner `X:\Kalender Büro Wawi` mit den Daten (ab Version 7.3 zusätzlich Unterordner `Chat-Archiv`). Die beiden PCs Chef-Büro und Warenwirtschaft sind eingerichtet. HV und Backoffice gibt es ab Version 7 als Auswahl.
- Die Arbeitsbereiche hat der Nutzer als Word-/Excel-Datei geliefert; daraus wurde eine private `Arbeitsbereiche-Import.json` erzeugt (Zuteilung aus Excel „Tabelle3“). Offene Frage an den Nutzer: Im Tagesplan der Excel steht noch ein altes Kürzel („K“); die Zuordnung soll der Nutzer prüfen.
- Vorher lief die Datei direkt von X: aus (`Aufgaben und Kalender.html`). Sie bleibt dort als **Notfall-Kopie ohne Internet** liegen; mit Version 7 wurde dem Nutzer eine aktuelle Kopie geliefert.
- Die Desktop-Verknüpfungen hatten das Symbol `Kalender-Luisen-Apotheke.ico`, lokal auf dem Desktop gespeichert. Nach der Umstellung wird die Verknüpfung der installierten Edge-App benutzt.

## Offene Punkte / Ideen
1. **Automatisch beim Hochfahren öffnen:** im Programm erklärt (⚙️ → 🛠️ Installation und Initialisierung, Schritt 2, `deskCard`/`deskDlg`).
2. **Programme aus Terminen starten** (z. B. „Rechnungen drucken“). Ein Browser darf das nicht. Möglich wäre ein kleiner Helfer pro PC; das ist eine Systemänderung, deshalb nur mit OK des IT-Dienstleisters.
3. Die Rückmeldung vom Nutzer zu Windows-Meldungen und den neuen Tönen (Version 6) auf den echten PCs steht noch aus.
