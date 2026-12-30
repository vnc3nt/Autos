# Autos

Web-App, mit der ein Haushalt seine Autos teilt: sehen, welches Auto frei ist, reservieren, Tankstatus melden.
Aufgebaut wie [Arbeitszeiten](https://github.com/vnc3nt/Arbeitszeiten): Flask, SQLAlchemy, Supabase (PostgreSQL), Render.

## Auf Render veröffentlichen

1. Ordner mit VS Code auf GitHub hochladen. `.env` wird durch `.gitignore` nicht mit hochgeladen.
2. Auf render.com **New → Web Service** wählen und das Repository verbinden.
   - Region: Frankfurt
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn main:app`
3. Unter **Environment** eintragen:

   | Variable | Wert |
   | --- | --- |
   | `uname`, `db`, `password`, `host`, `port` | dieselben Supabase-Werte wie bei Arbeitszeiten |
   | `SECRET_KEY` | neuer Zufallswert, siehe unten |

   Statt der Supabase-Einzelwerte geht auch `DATABASE_URL`. `debug` auf Render **nicht** setzen.

`SECRET_KEY` erzeugen:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

In Supabase ist nichts vorzubereiten: Beim ersten Start legt die App das Schema `autos` samt Tabellen selbst an.
Das Schema `arbeitszeiten` bleibt unberührt. `autos` nicht unter **Project Settings → Data API → Exposed schemas**
eintragen: Die Zugriffsrechte prüft die App, nicht die Datenbank.

## Auf Vercel veröffentlichen (Hobby, kostenlos)

`main.py` wird als Flask-App erkannt, `vercel.json` legt die Region Frankfurt fest. Unter **Settings → Environment
Variables** dieselben Variablen wie bei Render eintragen, `debug` nicht setzen. Hobby ist nur für private Nutzung.
Vorher unter **Team Settings → Data Preferences** das KI-Training abschalten.

## Lokal starten

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

`.env.example` als `.env` kopieren, ausfüllen, dann:

```bash
.venv/bin/python main.py
```

Die App läuft unter http://localhost:5002.

## Aufbau

| Ort | Inhalt |
| --- | --- |
| `main.py`, `extensions.py`, `constants.py` | App, Sicherheit, feste Werte |
| `models.py`, `db_setup.py` | Tabellen im Schema `autos`, Anlegen beim Start |
| `login.py` | Anmeldung, Sitzungen, Passwort |
| `routes/` | Seiten |
| `api.py`, `api_resources/` | Schnittstelle für JavaScript unter `/api` |
| `utils/` | Regeln für Haushalte und Reservierungen, Bilder, Datum |
| `translations.py` | alle Texte, Deutsch und Englisch |
| `templates/legal/` | Impressum, Datenschutzerklärung, AGB |
| `static/css/design.css` | gesamtes Aussehen; prüfen mit `python3 tools/check_design.py` |

## Regeln

- Zeiten gelten in `Europe/Berlin` (änderbar mit `APP_TIMEZONE`) und sind minutengenau. Das Ende zählt nicht mehr
  dazu: 17–18 Uhr und 18–19 Uhr überschneiden sich nicht.
- Überschneidungen verhindert auch der Server, selbst wenn zwei Personen gleichzeitig reservieren.
- Wiederholungen (alle 1–30 Tage oder Wochen, höchstens 120 Termine) werden als einzelne Reservierungen gespeichert.
  Ist einer der Termine belegt, wird keiner gebucht.
- Alle Mitglieder dürfen reservieren, einladen und Autos bearbeiten. Mitglieder entfernen und den Haushalt löschen
  darf nur der Verwalter. Verlässt er den Haushalt, übernimmt das dienstälteste Mitglied.
- Reservierungen werden 12 Monate nach ihrem Ende gelöscht (`RESERVATION_KEEP_DAYS` in `constants.py`; steht auch in der
  Datenschutzerklärung).
- Freigestellte Autobilder (PNG, WebP mit Transparenz) werden ohne Kreis und Hintergrund gezeigt.
- Einladungslinks gelten 7 Tage und werden ungültig, sobald jemand den Haushalt verlässt.
