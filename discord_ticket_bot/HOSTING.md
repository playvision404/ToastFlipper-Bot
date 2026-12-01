# 24/7 Hosting für den Discord Ticket-Bot

## Einfacher Weg: Railway

1. Lade den Ordner `discord_ticket_bot` als GitHub-Repository hoch (die `.env` niemals hochladen; sie enthält deinen geheimen Bot-Token).
2. Railway: neues Projekt → Deploy from GitHub Repo → Repository auswählen. Railway erkennt das Dockerfile automatisch.
3. Unter Variables diese Werte setzen:
   - `DISCORD_TOKEN`: Bot-Token aus der lokalen `.env`
   - `SELECTABLE_ROLE_IDS`: Support-Rollen-IDs, kommagetrennt
   - `GUILD_ID`: Server-ID (für sofortige Slash-Befehle)
   - `TICKET_CATEGORY_ID`: optional, sonst leer lassen
   - `TICKET_REASONS`: Gründe mit `|` trennen
4. Im Railway Plan mit dauerhaftem Betrieb Always-on aktivieren (Hobby kostet laut aktuellem Preisplan mindestens 5 US-Dollar pro Monat, Verbrauch darüber kann extra kosten).
5. Vor dem Deploy den Bot auf dem PC stoppen. Danach im Deploy-Log „Bot online“ abwarten. Der Rechner kann dann ausgeschaltet werden.

Der kostenlose Plan garantiert keinen Dauerbetrieb; für verlässliche 24/7-Verfügbarkeit ist ein Always-on-Plan erforderlich. Beim Wechsel immer nur eine Instanz gleichzeitig starten.

## Alternative: eigener Linux-Server mit Docker

`.env` mit den obigen Variablen neben `compose.yaml` ablegen und aus diesem Ordner starten:

```sh
docker compose up -d --build
docker compose logs -f bot
```

Stoppen: `docker compose down`. Docker startet den Container nach einem Server-Neustart durch `restart: unless-stopped` erneut.

## Ticket-Gründe und Bedienung

Im lokalen Einrichtungsfenster stehen Gründe zeilenweise. In Hosting-Variablen werden sie mit `|` getrennt. Standard: Allgemeine Frage, Technisches Problem, Fehler melden, Spieler melden, Sonstiges. In Discord veröffentlicht ein Admin mit „Server verwalten“ das Panel über `/ticket-panel`. `/ticket-status` zeigt Rollen, Gründe und Berechtigungen. Der Ersteller oder Support kann den Kanal über die Schaltfläche schließen; `/ticket-schliessen` ist der Ersatzweg.
