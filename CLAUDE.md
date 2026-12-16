# Projekt: Kalender Büro Wawi – Aufgaben & Kalender der Luisen-Apotheke Aachen

Claude Code liest diese Datei bei jedem Start. Hier steht alles, was man zum Weiterentwickeln braucht.

## Wer arbeitet hier
- Die Luisen-Apotheke Aachen ist ein Familienbetrieb (Vater und Sohn). Auch Mitarbeiter nutzen Claude.
- Die Nutzer sind **Computer-Laien**. Bitte immer auf Deutsch, in der Sie-Form und ohne Fachchinesisch erklären, Schritt für Schritt. Bei jedem Schritt klar sagen, wo man klicken soll.
- Gearbeitet wird an Windows-PCs mit Microsoft Edge. Im Explorer gibt es **kein „Dieser PC“**: Laufwerk X: immer über die Adresszeile ansteuern lassen (`X:\Kalender Büro Wawi`).

## Ziel
Mehrere PCs (Chef-Büro, Warenwirtschaft, bei Bedarf weitere) teilen sich einen Kalender und eine Aufgabenliste:
- Der Chef legt Aufgaben an, die Warenwirtschaft erledigt sie und hakt sie ab. Der Chef sieht, wer was wann erledigt hat.
- Es gibt einen gemeinsamen Kalender. Der Outlook-Kalender des Chefs darf dabei **nicht** verändert werden.
- Benachrichtigungen kommen mit lautem Ton, als Windows-Meldung und mit roter Zahl.

## Rahmenbedingungen (wichtig!)
- Netz und Server betreut der Warenwirtschafts-Dienstleister. **Nichts auf dem Server installieren, keine Geräte ins Netz hängen und keine System- oder Firewall-Änderungen ohne dessen schriftliches OK.**
- **Die Daten liegen nur auf Laufwerk X:**, im Ordner `X:\Kalender Büro Wawi` (Datei `aufgaben-kalender-daten.json` plus Ordner `Sicherungen`). Dieses Repository enthält **nur das Programm**, niemals Daten.
- **Datenschutz:** keine Patientennamen oder Gesundheitsdaten. Das Programm weist darauf hin.
- **Dieses Repository ist öffentlich** (GitHub Pages). Deshalb gehören hier **keine** internen Angaben hinein: keine Servernamen, keine Netzwerkdetails, keine Zugangsdaten, keine Personendaten.
- Das Logo darf **niemals verändert** werden, nur proportional skaliert. Farben: Navy `#1f2a44` und Gold `#b8975a`.

## Dateien
| Datei | Zweck |
|---|---|
| `index.html` | Das komplette Programm (HTML/CSS/JS, ohne Bibliotheken) |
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
5. Die PCs prüfen alle 15 Minuten `version.json`. Bei einer neuen Version erscheint ein Hinweis, und das Programm lädt nach 30 Sekunden neu, aber nie, solange ein Eingabefenster offen ist. **Der Nutzer muss nichts tun.**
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
- **Aktualisierung:** Abfrage alle 10 s über `lastModified`. Erinnerungen werden alle 20 s geprüft.
- **Rollen:** pro PC in localStorage, entweder `chef` oder `wawi`. Das Chef-Büro ist optional mit einer PIN geschützt (SHA-256 in der Datendatei). Die PIN ist nur ein Komfortschutz und keine echte Sicherheit.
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
- **Ansichten:** Monat und „Nächste 30 Tage“.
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
- **Mehrere PCs:** Jeder PC wählt einmal seine Rolle (`chef` oder `wawi`). Mehrere PCs dürfen dieselbe Rolle haben. Änderungen werden über die zufällige PC-Kennung (`updatedByPc`) dem anderen PC zugeordnet. Getestet ist das mit drei PCs.
- **Automatische Updates:** `APP_VERSION`, `checkUpdate()` und `doUpdate()`. Bei `file://` (Notfall-Kopie auf X:) ist das abgeschaltet.

## Testen
- `tests/testserver.py` stellt das Repository auf Port 8765 bereit und simuliert den Ordner X: über `/fs/...` (Auflisten: `/fs/?list=<Präfix>`; Unterordner werden als `Ordner__Datei` abgelegt). **Vor jedem Test neu starten**, weil er die Daten im Speicher behält.
- Die Tests, jeweils aus dem Ordner `tests/` gestartet:
  - `test_zwei_arbeitsplaetze.py`: der Grundablauf.
  - `test_wiederkehrende_aufgaben.py`: wiederkehrende Aufgaben.
  - `test_benachrichtigungen.py`: Ton, Wiederholen, Windows-Meldungen, rote Zahl und App-Modus.
  - `test_updates_drei_pcs.py`: drei PCs, automatisches Update (ändert `version.json` kurz und stellt sie wieder her) und Start ohne Internet.
  - `test_version5.py`: Termine abhaken, Aufgaben der Warenwirtschaft, Aufgaben-Erinnerungen, Töne.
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
- Ordner `X:\Kalender Büro Wawi` mit den Daten. Die beiden PCs Chef-Büro und Warenwirtschaft sind eingerichtet.
- Vorher lief die Datei direkt von X: aus (`Aufgaben und Kalender.html`, Version 4). Sie bleibt dort als **Notfall-Kopie ohne Internet** liegen.
- Die Desktop-Verknüpfungen hatten das Symbol `Kalender-Luisen-Apotheke.ico`, lokal auf dem Desktop gespeichert. Nach der Umstellung wird die Verknüpfung der installierten Edge-App benutzt.

## Offene Punkte / Ideen
1. **Automatisch beim Hochfahren öffnen:** bei der installierten Edge-App über `edge://apps` → App → „Beim Anmelden des Geräts automatisch starten“. Erklärt in der Einrichtungs-Anleitung.
2. **Programme aus Terminen starten** (z. B. „Rechnungen drucken“). Ein Browser darf das nicht. Möglich wäre ein kleiner Helfer pro PC; das ist eine Systemänderung, deshalb nur mit OK des IT-Dienstleisters.
3. Die Rückmeldung vom Nutzer zu Windows-Meldungen und den neuen Tönen (Version 6) auf den echten PCs steht noch aus.
