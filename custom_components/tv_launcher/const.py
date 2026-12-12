"""Constants for TV Launcher."""

DOMAIN = "tv_launcher"
WEBOSTV_DOMAIN = "webostv"

# Main config entry
CONF_API_KEY = "tmdb_api_key"
CONF_REGION = "region"
DEFAULT_REGION = "DE"

# Options: selected streaming services, [{"id": <TMDB provider id>, "name": ...}]
CONF_SERVICES = "services"
# Entries from v0.4 and earlier only knew Netflix.
DEFAULT_SERVICES = [{"id": 8, "name": "Netflix"}]

# Subentry per TV
SUBENTRY_TV = "tv"
CONF_TV = "tv_entity_id"

ATTR_PROVIDER = "provider"
ATTR_CONTENT = "content"
ATTR_ENTITY_ID = "entity_id"

SERVICE_PLAY = "play"

# Seconds to wait after closing the app before launching the deep link.
CLOSE_DELAY = 2
# Seconds to wait for the TV to come up after media_player.turn_on.
TURN_ON_TIMEOUT = 30
TURN_ON_SETTLE = 5
# Seconds to wait for the TV to report its sources (apps) after turning on.
SOURCE_LIST_TIMEOUT = 10

STORAGE_KEY = f"{DOMAIN}.provider_ids"
STORAGE_VERSION = 1
