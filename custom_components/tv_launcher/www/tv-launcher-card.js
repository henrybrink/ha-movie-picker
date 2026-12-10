/*
 * TV Launcher card: browse and search a streaming catalog, start a title on the TV.
 * Served and registered automatically by the tv_launcher integration.
 *
 *   type: custom:tv-launcher-card
 *   entity: media_player.tv_launcher_wohnzimmer
 */

const CATEGORIES = [
  ["popular", "Beliebt"],
  ["new", "Neu"],
  ["top_rated", "Bestbewertet"],
];
const SEARCH_DELAY_MS = 450;
const MIN_QUERY = 2;

const STYLE = `
  :host { display: block; }
  ha-card { padding: 12px 12px 16px; }
  .head { display: flex; align-items: center; gap: 8px; margin: 0 4px 10px; }
  .head h2 { flex: 1; margin: 0; font-size: 1.2em; font-weight: 500; }
  .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--disabled-text-color, #999); }
  .dot.on { background: var(--success-color, #43a047); }
  .tv { color: var(--secondary-text-color); font-size: 0.85em; }
  .row { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 4px 10px; }
  .chip {
    border: 1px solid var(--divider-color, #ccc); background: transparent;
    color: var(--primary-text-color); border-radius: 16px; padding: 5px 12px;
    font: inherit; font-size: 0.9em; cursor: pointer;
  }
  .chip.active {
    background: var(--primary-color); border-color: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  .search { position: relative; margin: 0 4px 10px; }
  .search input {
    width: 100%; box-sizing: border-box; padding: 10px 36px 10px 12px;
    border-radius: 8px; border: 1px solid var(--divider-color, #ccc);
    background: var(--card-background-color, #fff); color: var(--primary-text-color);
    font: inherit; font-size: 1em;
  }
  .search button {
    position: absolute; right: 4px; top: 50%; transform: translateY(-50%);
    border: 0; background: transparent; color: var(--secondary-text-color);
    font-size: 1.2em; cursor: pointer; padding: 4px 8px;
  }
  .status { margin: 8px 4px; color: var(--secondary-text-color); }
  .status.error { color: var(--error-color, #db4437); }
  .grid {
    display: grid; gap: 10px; padding: 0 4px;
    grid-template-columns: repeat(auto-fill, minmax(var(--tvl-poster-width, 110px), 1fr));
  }
  .tile {
    position: relative; cursor: pointer; border: 0; padding: 0; background: none;
    display: flex; flex-direction: column; align-self: start;
    color: inherit; font: inherit; text-align: left;
  }
  .poster {
    width: 100%; aspect-ratio: 2 / 3; object-fit: cover; border-radius: 8px; display: block;
    background: var(--secondary-background-color, #eee);
  }
  .noposter {
    width: 100%; aspect-ratio: 2 / 3; border-radius: 8px; display: flex;
    align-items: center; justify-content: center; text-align: center; padding: 6px;
    box-sizing: border-box; background: var(--secondary-background-color, #eee);
    font-size: 0.85em;
  }
  .title {
    margin-top: 4px; font-size: 0.8em; line-height: 1.25; overflow: hidden;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  }
  .tile:hover .poster, .tile:focus-visible .poster { outline: 2px solid var(--primary-color); }
  .badge {
    position: absolute; inset: 0 0 auto 0; aspect-ratio: 2 / 3; border-radius: 8px;
    display: flex; align-items: center; justify-content: center;
    background: rgba(0, 0, 0, 0.6); color: #fff; font-weight: 500;
  }
  .more { display: flex; justify-content: center; margin-top: 12px; }
`;

class TvLauncherCard extends HTMLElement {
  constructor() {
    super();
    this._providers = [];
    this._provider = null;
    this._category = "popular";
    this._query = "";
    this._items = [];
    this._next = null;
    this._loading = false;
    this._error = "";
    this._request = 0;
    this._built = false;
  }

  static getStubConfig(hass) {
    const entity = Object.keys(hass.states).find(
      (id) => id.startsWith("media_player.") && hass.states[id].attributes.tv_entity_id
    );
    return { entity: entity || "" };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Bitte eine TV-Launcher-Entität angeben (entity).");
    }
    this._config = config;
    this._started = false;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._built) this._build();
    this._renderStatus();
    if (!this._started && this._config) {
      this._started = true;
      this._loadProviders();
    }
  }

  getCardSize() {
    return 8;
  }

  // --- data -----------------------------------------------------------------

  _browse(id) {
    const msg = { type: "media_player/browse_media", entity_id: this._config.entity };
    if (id) {
      msg.media_content_type = "video";
      msg.media_content_id = id;
    }
    return this._hass.callWS(msg);
  }

  async _loadProviders() {
    try {
      const root = await this._browse(null);
      this._providers = (root.children || []).map((c) => ({
        id: c.media_content_id,
        title: c.title,
      }));
      this._provider = this._providers.length ? this._providers[0].id : null;
      this._renderProviders();
      this._reload();
    } catch (err) {
      this._fail(err);
    }
  }

  _currentId() {
    if (!this._provider) return null;
    if (this._query.length >= MIN_QUERY) {
      return `${this._provider}/search/1/${encodeURIComponent(this._query)}`;
    }
    return `${this._provider}/${this._category}/1`;
  }

  _reload() {
    this._items = [];
    this._next = null;
    this._load(this._currentId(), false);
  }

  async _load(id, append) {
    if (!id) return;
    const token = ++this._request;
    this._loading = true;
    this._error = "";
    this._renderList();
    try {
      const result = await this._browse(id);
      if (token !== this._request) return;
      const children = result.children || [];
      const movies = children.filter((c) => c.can_play);
      const more = children.find((c) => c.can_expand && !c.can_play);
      this._items = append ? this._items.concat(movies) : movies;
      this._next = more ? more.media_content_id : null;
    } catch (err) {
      if (token !== this._request) return;
      this._error = (err && err.message) || String(err);
    }
    this._loading = false;
    this._renderList();
  }

  async _play(item, tile) {
    const badge = document.createElement("div");
    badge.className = "badge";
    badge.textContent = "Startet …";
    tile.appendChild(badge);
    try {
      await this._hass.callService("media_player", "play_media", {
        entity_id: this._config.entity,
        media_content_id: item.media_content_id,
        media_content_type: item.media_content_type || "movie",
      });
      badge.textContent = "▶ Läuft";
    } catch (err) {
      badge.textContent = "Fehler";
      this._error = (err && err.message) || String(err);
      this._renderList();
    }
    setTimeout(() => badge.remove(), 3000);
  }

  _fail(err) {
    this._loading = false;
    this._error = (err && err.message) || String(err);
    this._renderList();
  }

  // --- rendering --------------------------------------------------------------

  _el(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    return el;
  }

  _build() {
    this._built = true;
    const root = this.attachShadow({ mode: "open" });
    const style = this._el("style");
    style.textContent = STYLE;
    const card = this._el("ha-card");

    const head = this._el("div", "head");
    this._dot = this._el("span", "dot");
    this._heading = this._el("h2", "", (this._config && this._config.title) || "Filme");
    this._tvName = this._el("span", "tv");
    head.append(this._dot, this._heading, this._tvName);

    this._providerRow = this._el("div", "row");

    const search = this._el("div", "search");
    this._input = this._el("input");
    this._input.type = "search";
    this._input.placeholder = "Ganzen Katalog durchsuchen …";
    this._input.addEventListener("input", () => this._onInput());
    this._input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") this._onInput(true);
    });
    const clear = this._el("button", "", "×");
    clear.title = "Suche löschen";
    clear.addEventListener("click", () => {
      this._input.value = "";
      this._onInput(true);
    });
    search.append(this._input, clear);

    this._categoryRow = this._el("div", "row");
    for (const [key, label] of CATEGORIES) {
      const chip = this._el("button", "chip", label);
      chip.dataset.key = key;
      chip.addEventListener("click", () => {
        this._category = key;
        this._renderCategories();
        this._reload();
      });
      this._categoryRow.appendChild(chip);
    }

    this._statusEl = this._el("div", "status");
    this._grid = this._el("div", "grid");
    this._moreRow = this._el("div", "more");
    this._moreBtn = this._el("button", "chip", "Mehr laden");
    this._moreBtn.addEventListener("click", () => this._load(this._next, true));
    this._moreRow.appendChild(this._moreBtn);

    card.append(
      head,
      this._providerRow,
      search,
      this._categoryRow,
      this._statusEl,
      this._grid,
      this._moreRow
    );
    root.append(style, card);
    this._renderCategories();
    this._renderList();
  }

  _onInput(now) {
    clearTimeout(this._timer);
    const run = () => {
      const q = this._input.value.trim();
      if (q === this._query) return;
      this._query = q;
      this._renderCategories();
      if (q.length === 0 || q.length >= MIN_QUERY) this._reload();
    };
    if (now) run();
    else this._timer = setTimeout(run, SEARCH_DELAY_MS);
  }

  _renderStatus() {
    if (!this._hass || !this._config || !this._dot) return;
    const player = this._hass.states[this._config.entity];
    const tvId = player && player.attributes.tv_entity_id;
    const tv = tvId && this._hass.states[tvId];
    const on = player && player.state !== "off" && player.state !== "unavailable";
    this._dot.classList.toggle("on", Boolean(on));
    this._tvName.textContent = tv ? tv.attributes.friendly_name || tvId : "";
    if (!player) {
      this._error = `Entität ${this._config.entity} nicht gefunden.`;
      this._renderList();
    }
  }

  _renderProviders() {
    this._providerRow.replaceChildren();
    this._providerRow.style.display = this._providers.length > 1 ? "" : "none";
    for (const p of this._providers) {
      const chip = this._el("button", "chip" + (p.id === this._provider ? " active" : ""), p.title);
      chip.addEventListener("click", () => {
        this._provider = p.id;
        this._renderProviders();
        this._reload();
      });
      this._providerRow.appendChild(chip);
    }
    const current = this._providers.find((p) => p.id === this._provider);
    if (current && !(this._config && this._config.title)) {
      this._heading.textContent = current.title;
    }
  }

  _renderCategories() {
    const searching = this._query.length >= MIN_QUERY;
    this._categoryRow.style.display = searching ? "none" : "";
    for (const chip of this._categoryRow.children) {
      chip.classList.toggle("active", chip.dataset.key === this._category);
    }
  }

  _renderList() {
    if (!this._grid) return;
    const searching = this._query.length >= MIN_QUERY;
    let status = "";
    if (this._error) status = this._error;
    else if (this._loading && !this._items.length) status = "Lädt …";
    else if (!this._items.length && searching) status = `Keine Treffer für „${this._query}“.`;
    else if (!this._items.length && this._provider) status = "Keine Titel gefunden.";
    this._statusEl.textContent = status;
    this._statusEl.className = "status" + (this._error ? " error" : "");
    this._statusEl.style.display = status ? "" : "none";

    this._grid.replaceChildren();
    for (const item of this._items) {
      const tile = this._el("button", "tile");
      tile.title = item.title;
      if (item.thumbnail) {
        const img = this._el("img", "poster");
        img.loading = "lazy";
        img.alt = item.title;
        img.src = item.thumbnail;
        tile.appendChild(img);
      } else {
        tile.appendChild(this._el("div", "noposter", item.title));
      }
      tile.appendChild(this._el("div", "title", item.title));
      tile.addEventListener("click", () => this._play(item, tile));
      this._grid.appendChild(tile);
    }

    this._moreRow.style.display = this._next ? "" : "none";
    this._moreBtn.disabled = this._loading;
    this._moreBtn.textContent = this._loading && this._items.length ? "Lädt …" : "Mehr laden";
  }
}

if (!customElements.get("tv-launcher-card")) {
  customElements.define("tv-launcher-card", TvLauncherCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tv-launcher-card",
    name: "TV Launcher",
    description: "Streaming-Katalog durchsuchen und Filme direkt auf dem TV starten.",
  });
}
