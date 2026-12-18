"""Trägt Jans Angaben aus einem Prüf-Issue in die Seiten ein und führt pruefen/status.json.

Ersetzt nur gelbe Platzhalter, die es wörtlich gibt: <span class="ph">[…]</span> auf der genannten Seite.
Die Antwort wird HTML-maskiert eingesetzt. Was nicht automatisch geht, steht im Bericht und das Issue bleibt offen.
"""
import datetime, html, json, os, pathlib, re, sys

ev = json.load(open(sys.argv[1], encoding="utf-8"))
issue = ev["issue"]
m = re.findall(r"```json\s*(\{.*?\})\s*```", issue.get("body") or "", re.S)
bericht, offen = [], False


def ende():
    pathlib.Path("bericht.md").write_text("\n".join(bericht) + "\n", encoding="utf-8")
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as f:
        f.write(f"offen={'ja' if offen else 'nein'}\n")
    sys.exit(0)


if not m:
    bericht.append("Keine Daten gefunden, nichts übernommen.")
    offen = True
    ende()
p = json.loads(m[-1])
slug = str(p.get("seite", "")).strip("/")
if not re.fullmatch(r"[a-z0-9-]+(/[a-z0-9-]+)?|", slug) or not pathlib.Path(slug or ".", "index.html").is_file():
    bericht.append(f"Unbekannte Seite `{slug}`, nichts übernommen.")
    offen = True
    ende()

datei = pathlib.Path(slug or ".", "index.html")
t = datei.read_text(encoding="utf-8")
heute = datetime.date.today()
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
datum = f"{heute.day}. {MONATE[heute.month - 1]} {heute.year}"

eingetragen, manuell, ersetzen = [], [], []
for a in p.get("antworten", []):
    alt, neu = str(a.get("alt", "")).strip(), str(a.get("neu", "")).strip()
    if not alt or not neu:
        continue
    nr, anzahl = int(a.get("nr", 1)), int(a.get("anzahl", 1))
    muster = re.compile(r'<span class="ph">\s*' + re.escape(html.escape(alt, quote=False)) + r"\s*</span>")
    treffer = list(muster.finditer(t))
    zusatz = f" (Stelle {nr})" if anzahl > 1 else ""
    # Nur eintragen, wenn die Stelle im Quelltext genauso oft vorkommt wie auf der Seite, sonst wäre die Zuordnung unsicher
    if len(treffer) == anzahl and 1 <= nr <= anzahl:
        x = treffer[nr - 1]
        ersetzen.append((x.start(), x.end(), html.escape(neu, quote=False)))
        eingetragen.append(f"- {alt}{zusatz} → {neu}")
    else:
        manuell.append(f"- {alt}{zusatz} → {neu}")
for start, end, neu in sorted(set(ersetzen), reverse=True):
    t = t[:start] + neu + t[end:]

if p.get("freigegeben"):
    t, n = re.subn(r'<span class="ph">\s*\[Datum bei (?:Freigabe|Veröffentlichung)\]\s*</span>', datum, t)
    if n:
        eingetragen.append(f"- Datum „Zuletzt aktualisiert“ → {datum}")

datei.write_text(t, encoding="utf-8")

st_datei = pathlib.Path("pruefen/status.json")
st = json.loads(st_datei.read_text(encoding="utf-8")) if st_datei.exists() else {"seiten": {}}
alt_st = st["seiten"].get(slug, {})
st["seiten"][slug] = {
    "freigegeben": bool(p.get("freigegeben")) or alt_st.get("freigegeben", False),
    "datum": heute.isoformat(),
    "anmerkung": p.get("anmerkung", "") or alt_st.get("anmerkung", ""),
    "issue": issue["number"],
}
st_datei.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

bericht.append(f"Seite `/{slug}`: " + ("**freigegeben**." if p.get("freigegeben") else "gespeichert, noch nicht freigegeben."))
if eingetragen:
    bericht += ["", "Eingetragen:"] + eingetragen
if manuell:
    offen = True
    bericht += ["", "Nicht automatisch eintragbar (Stelle wird per Skript erzeugt), bitte von Hand übernehmen:"] + manuell
if p.get("anmerkung"):
    offen = True
    bericht += ["", "Wunsch zum Text, bitte bearbeiten und das Issue danach schließen:", "> " + p["anmerkung"].replace("\n", "\n> ")]
ende()
