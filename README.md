# TV Launcher für Home Assistant

Durchsuche den Katalog deiner Streaming-Dienste direkt in Home Assistant und starte Filme und Serien mit einem Klick auf einem LG webOS TV. Du wählst die Dienste, die du abonniert hast; Katalog und Suche zeigen nur Titel aus diesen Abos. Netflix-Titel starten direkt, bei allen anderen Diensten öffnet sich vorerst nur die App.

## Voraussetzungen

- Home Assistant 2025.4 oder neuer mit eingerichteter Integration **LG webOS TV**
- Ein kostenloser **TMDB-API-Key**: Konto auf [themoviedb.org](https://www.themoviedb.org) anlegen → Einstellungen → API
- Damit der TV aus dem Standby startet: eine Einschalt-Automation (Wake-on-LAN) für den TV

## Installation (HACS)

1. HACS → Benutzerdefinierte Repositories → `https://github.com/henrybrink/ha-movie-picker`, Typ *Integration*
2. **TV Launcher** installieren, Home Assistant neu starten
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **TV Launcher**
4. TMDB-API-Key und Land (z. B. `DE`) eintragen. Der Key wird sofort geprüft.
5. Streaming-Dienste auswählen. Zur Auswahl stehen alle Dienste, die TMDB für dein Land kennt.

Gibt es genau einen LG-TV, wird er automatisch hinzugefügt. Weitere TVs fügst du in der Integration über **TV hinzufügen** hinzu. Jeder TV bekommt ein eigenes Gerät mit einer eigenen Media-Player-Entität (`media_player.tv_launcher_<tv>`).

Die Streaming-Dienste änderst du über **Konfigurieren**, den API-Key über **Neu konfigurieren** in der Integration.

## Nutzung

### Im Dashboard

Leg eine normale **Kachel-Karte** (Tile) für die TV-Launcher-Entität an:

```yaml
type: tile
entity: media_player.tv_launcher_wohnzimmer
icon: mdi:movie-open-play   # optional
```

Ein Tipp auf die Kachel öffnet statt des Standard-Dialogs den Katalog-Dialog der Integration. Das gilt überall, wo Home Assistant den Info-Dialog der Entität öffnet (andere Karten, Suche, Entitätenliste). Die Integration lädt das Skript dafür automatisch, du musst keine Ressource anlegen. Das Zahnrad oben rechts öffnet den Standard-Dialog mit Einstellungen und Verlauf.

Der Dialog zeigt:

- bei mehreren Diensten: **Alle Dienste** oder einen einzelnen Dienst
- ein **Suchfeld**, das den **gesamten** Katalog der Dienste nach Filmen und Serien durchsucht (über TMDB, auf dem Server)
- **Filme** oder **Serien**, jeweils mit den Kategorien Beliebt, Neu und Bestbewertet und „Mehr laden“
- ein Poster-Raster. Unter dem Poster steht, bei welchem Dienst der Titel startet. Ein Tipp öffnet die **Detailseite**:
  - Jahr, Genres, Laufzeit bzw. Staffeln, TMDB-Bewertung und Beschreibung (fehlt die deutsche, wird die englische gezeigt)
  - gibt es den Titel bei mehreren deiner Dienste, wählst du hier, bei welchem er startet
  - **Abspielen** startet ihn auf dem TV
  - bei Serien die Folgen jeder Staffel. Einzelne Folgen lassen sich noch nicht direkt starten, Netflix öffnet die Serie.

Gezeigt werden nur Titel, die im eingestellten Land im Abo eines gewählten Dienstes enthalten sind. Gibt es einen Titel bei mehreren deiner Dienste, startet er bei dem, den du in der Auswahl zuerst gewählt hast. Der Medienbrowser von Home Assistant („Medien durchsuchen“) funktioniert weiterhin, sein Filterfeld durchsucht aber nur die gerade angezeigte Liste.

### Als Aktion

```yaml
action: tv_launcher.play
data:
  provider: netflix
  content: https://www.netflix.com/title/80189685   # Link oder nur die ID
  # entity_id: media_player.wohnzimmer_tv           # optional
```

## Wie ein Titel gestartet wird

Zuerst wird der TV ggf. eingeschaltet. Dann je nach Dienst:

**Netflix** (Deep Link)

1. Netflix schließen
2. Netflix-ID des Titels über **Wikidata** (TMDB-ID → Netflix-ID) ermitteln und lokal cachen
3. Deep Link starten: `m=http://api.netflix.com/catalog/titles/movies/<ID>&source_type=4` (für Filme bestätigt, für Serien noch nicht)
4. Kennt Wikidata den Titel nicht, öffnet sich stattdessen die Netflix-Suche mit dem Titel (experimentell, auf LG noch unbestätigt), sonst nur die App.

**Prime Video, Disney+, Apple TV+**: Die App wird über ihre bekannte webOS-App-ID geöffnet.

**Alle anderen Dienste** (z. B. HBO Max): Die App wird in der Quellenliste des TVs anhand des Namens gesucht und geöffnet. Findet sich keine passende App, gibt es eine Fehlermeldung.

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
