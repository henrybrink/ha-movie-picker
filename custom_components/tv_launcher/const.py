"""Constants for TV Launcher."""

DOMAIN = "tv_launcher"
WEBOSTV_DOMAIN = "webostv"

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
