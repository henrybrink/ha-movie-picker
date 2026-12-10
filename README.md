# TV Launcher für Home Assistant

Startet Filme und Serien direkt auf einem LG webOS TV, ohne Suchen in der App. Version 0.1 unterstützt Netflix; Disney+ und HBO Max folgen.

## Voraussetzungen

- Home Assistant mit eingerichteter Integration **LG webOS TV**
- Damit der TV aus dem Standby startet: eine Einschalt-Automation (Wake-on-LAN) für den TV

## Installation (HACS)

1. HACS → Benutzerdefinierte Repositories → `https://github.com/henrybrink/ha-movie-picker`, Typ *Integration*
2. **TV Launcher** installieren, Home Assistant neu starten
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **TV Launcher**

Der TV wird automatisch erkannt. Nur bei mehreren LG-TVs fragt die Einrichtung nach dem Standard-TV.

## Nutzung

```yaml
action: tv_launcher.play
data:
  provider: netflix
  content: https://www.netflix.com/title/80189685   # Link oder nur die ID
  # entity_id: media_player.wohnzimmer_tv           # optional
```

Ablauf: TV ggf. einschalten → Netflix schließen → Titel per Deep-Link starten
(`m=http://api.netflix.com/catalog/titles/movies/<ID>&source_type=4`).

## Entwicklung

```bash
pip install pytest
pytest tests
```
