# TV Launcher für Home Assistant

Durchsuche den Katalog deiner Streaming-Dienste direkt in Home Assistant und starte einen Film mit einem Klick auf einem LG webOS TV. Version 0.2 unterstützt Netflix (Filme); Disney+ und HBO Max folgen.

## Voraussetzungen

- Home Assistant 2025.4 oder neuer mit eingerichteter Integration **LG webOS TV**
- Ein kostenloser **TMDB-API-Key**: Konto auf [themoviedb.org](https://www.themoviedb.org) anlegen → Einstellungen → API
- Damit der TV aus dem Standby startet: eine Einschalt-Automation (Wake-on-LAN) für den TV

## Installation (HACS)

1. HACS → Benutzerdefinierte Repositories → `https://github.com/henrybrink/ha-movie-picker`, Typ *Integration*
2. **TV Launcher** installieren, Home Assistant neu starten
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **TV Launcher**
4. TMDB-API-Key und Land (z. B. `DE`) eintragen. Der Key wird sofort geprüft.

Gibt es genau einen LG-TV, wird er automatisch hinzugefügt. Weitere TVs fügst du in der Integration über **TV hinzufügen** hinzu. Jeder TV bekommt ein eigenes Gerät mit einer eigenen Media-Player-Entität (`media_player.tv_launcher_<tv>`).

Den API-Key änderst du über **Neu konfigurieren** in der Integration.

## Nutzung

### Im Dashboard

Pro TV gibt es zwei Entitäten:

- `media_player.tv_launcher_<tv>`: der Katalog-Browser
- `text.tv_launcher_<tv>_suche` (bzw. `_search`): das Suchfeld

Beispiel-Karten:

```yaml
type: vertical-stack
cards:
  - type: entities
    entities:
      - entity: text.tv_launcher_wohnzimmer_suche
  - type: media-control
    entity: media_player.tv_launcher_wohnzimmer
```

In der Media-Control-Karte öffnest du **Medien durchsuchen**:

- Anbieter wählen (Netflix)
- Kategorie wählen (Beliebt, Neu, Bestbewertet), oder
- **Suche**: Steht etwas im Suchfeld, erscheint ganz oben der Ordner *Suche: „…“*. Er durchsucht den **gesamten** Katalog des Anbieters über TMDB (nicht nur die geladene Liste). Über *Mehr …* kommen weitere Treffer.
- Film anklicken: er startet auf dem TV

Das Filterfeld oben im Medienbrowser von Home Assistant filtert nur die gerade angezeigte Liste. Für die Katalogsuche ist das Suchfeld der Integration gedacht.

Gezeigt werden nur Filme, die im eingestellten Land im Abo des Anbieters enthalten sind.

### Als Aktion

```yaml
action: tv_launcher.play
data:
  provider: netflix
  content: https://www.netflix.com/title/80189685   # Link oder nur die ID
  # entity_id: media_player.wohnzimmer_tv           # optional
```

## Wie ein Film gestartet wird

1. TV ggf. einschalten, Netflix schließen
2. Netflix-ID des Films über **Wikidata** (TMDB-ID → Netflix-ID) ermitteln und lokal cachen
3. Deep Link starten: `m=http://api.netflix.com/catalog/titles/movies/<ID>&source_type=4`
4. Kennt Wikidata den Film nicht, öffnet sich stattdessen die Netflix-Suche mit dem Filmtitel (experimentell, auf LG noch unbestätigt), sonst nur die App.

## Datenquellen

- Katalog, Suche und Poster: [TMDB](https://www.themoviedb.org). *This product uses the TMDB API but is not endorsed or certified by TMDB.*
- Streaming-Verfügbarkeit: [JustWatch](https://www.justwatch.com) (über TMDB)
- Anbieter-IDs für Deep Links: [Wikidata](https://www.wikidata.org) (CC0)

Jeder Nutzer verwendet seinen eigenen TMDB-Key. Er wird in der Config Entry gespeichert und in Diagnosedaten entfernt.

## Entwicklung

```bash
pip install -r requirements_test.txt
pytest
```
