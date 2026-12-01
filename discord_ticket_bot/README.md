# Discord Ticket-Bot

## Auf diesem PC vorbereitet

Die Python-Umgebung liegt unter `%LOCALAPPDATA%\SupportTicketBot\venv`.
`einrichten.py` öffnet ein lokales Fenster für den Token und lädt danach Server und Rollen
direkt von Discord. **Verbinden / Server laden**, Support-Rollen auswählen, anschließend
**Speichern und starten**. Der Token wird nur zur Anmeldung bei Discord verwendet und
in `%LOCALAPPDATA%\SupportTicketBot\.env` gespeichert. Die Laufzeitprotokolle stehen dort
in `bot.log`. Spätere Starts sind mit `Start_Bot.bat` möglich. Nur eine Bot-Instanz starten.
Der lokale Bot läuft solange dieser PC eingeschaltet und mit dem Internet verbunden ist.

Ein Discord-Bot mit privatem Ticket-Kanal und frei wählbarer Support-Rolle pro Ticket. Der Bot verwendet Python 3.10+ und `discord.py`.

## Einrichtung

1. Erstelle eine Application und einen Bot im [Discord Developer Portal](https://discord.com/developers/applications).
2. Lade den Bot auf deinen Server ein. Er benötigt die Berechtigungen **Manage Channels**, **View Channels**, **Send Messages**, **Read Message History** und **Embed Links**. Aktiviere beim Einladen den `bot`- und `applications.commands`-Scope.
3. Kopiere `.env.example` nach `.env` und trage den Bot-Token ein. Setze `SELECTABLE_ROLE_IDS` auf die IDs der Rollen, die beim Öffnen eines Tickets auswählbar sein sollen (kommagetrennt).
4. Optional: Trage `TICKET_CATEGORY_ID` ein, wenn neue Tickets in einer bestimmten Server-Kategorie landen sollen. Für sofort verfügbare Slash-Commands während der Einrichtung setze `GUILD_ID` auf deine Server-ID.
5. Installiere die Abhängigkeit und starte den Bot:

   ```powershell
   py -m pip install -r requirements.txt
   py bot.py
   ```

## Verwendung

- Ein Admin mit **Server verwalten** führt `/ticket-panel` in dem gewünschten Textkanal aus.
- Mitglieder drücken **Ticket erstellen**, wählen eine der eingerichteten Rollen und erhalten einen privaten Ticket-Kanal.
- Sichtbar ist der Kanal für den Ersteller, die ausgewählte Support-Rolle und den Bot. Der Ersteller, die Support-Rolle oder ein Admin mit **Kanäle verwalten** kann das Ticket schließen.
- Pro Mitglied ist jeweils ein offenes Ticket erlaubt. Ticket-Buttons funktionieren auch nach einem Neustart weiter.

Die Rolle des Bots muss in der Server-Rollenliste über allen Support-Rollen stehen. Rollen-IDs kopiert man in Discord mit aktiviertem Entwicklermodus per Rechtsklick auf die Rolle.
