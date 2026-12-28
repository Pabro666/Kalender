// ab 7.47: Der Chefkalender kann als einzelne Einstellungsseite IM Einstellungsmenü des Kalender Apotheke laufen
// (chef/index.html?embed=1#/einstellungen?tab=…). Dann: keine Kopfzeile, kein Menü links, keine Meldungen ans Hauptprogramm.
export const EMBED = (() => { try { return new URLSearchParams(location.search).has('embed') && window.parent !== window; } catch { return false; } })();
if (EMBED) document.documentElement.classList.add('embed');
