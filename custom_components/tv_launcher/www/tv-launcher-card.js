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

// Material Design Icons (Apache 2.0), the icon set Home Assistant uses.
const ICONS = {
  magnify:
    "M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z",
  close:
    "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  alert:
    "M13,13H11V7H13M13,17H11V15H13M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z",
  television:
    "M21,17H3V5H21M21,3H3A2,2 0 0,0 1,5V17A2,2 0 0,0 3,19H8V21H16V19H21A2,2 0 0,0 23,17V5A2,2 0 0,0 21,3Z",
  movie:
    "M18,4L20,8H17L15,4H13L15,8H12L10,4H8L10,8H7L5,4H4A2,2 0 0,0 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V4H18Z",
};

// Only Home Assistant theme variables, each with a fallback for older versions.
const STYLE = `
  :host {
    display: block;
    --tvl-space-1: var(--ha-space-1, 4px);
    --tvl-space-2: var(--ha-space-2, 8px);
    --tvl-space-3: var(--ha-space-3, 12px);
    --tvl-space-4: var(--ha-space-4, 16px);
    --tvl-radius: var(--ha-border-radius-md, 8px);
    --tvl-font-s: var(--ha-font-size-s, 12px);
    --tvl-font-m: var(--ha-font-size-m, 14px);
    --tvl-font-l: var(--ha-font-size-l, 16px);
    --tvl-medium: var(--ha-font-weight-medium, 500);
    --tvl-outline: var(--outline-color, var(--divider-color, rgba(0, 0, 0, 0.12)));
    --tvl-outline-hover: var(--outline-hover-color, rgba(0, 0, 0, 0.24));
    --tvl-primary: var(--primary-color, #03a9f4);
  }
  ha-card {
    overflow: hidden;
    font-family: var(--ha-font-family-body, Roboto, Noto, sans-serif);
    color: var(--primary-text-color);
  }
  svg { width: 20px; height: 20px; fill: currentColor; flex: none; display: block; }

  .header {
    display: flex; align-items: center; gap: var(--tvl-space-3);
    padding: var(--tvl-space-4) var(--tvl-space-4) var(--tvl-space-2);
  }
  .header .icon {
    width: 40px; height: 40px; border-radius: var(--ha-border-radius-circle, 50%);
    display: flex; align-items: center; justify-content: center;
    color: var(--state-icon-color, var(--secondary-text-color));
    background: var(--ha-color-fill-neutral-quiet-resting, rgba(0, 0, 0, 0.05));
    transition: color 180ms, background 180ms;
  }
  .header .icon.on {
    color: var(--state-media_player-active-color, var(--state-active-color, var(--tvl-primary)));
    background: var(--ha-color-fill-primary-quiet-resting, rgba(3, 169, 244, 0.1));
  }
  .header .text { flex: 1; min-width: 0; }
  .header h2 {
    margin: 0; font-size: var(--ha-card-header-font-size, var(--tvl-font-l));
    font-weight: var(--tvl-medium); line-height: var(--ha-line-height-condensed, 1.2);
    color: var(--ha-card-header-color, var(--primary-text-color));
  }
  .header .sub {
    font-size: var(--tvl-font-s); color: var(--secondary-text-color);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }

  .search {
    margin: var(--tvl-space-2) var(--tvl-space-4);
    display: flex; align-items: center; gap: var(--tvl-space-2);
    height: 48px; padding: 0 var(--tvl-space-1) 0 var(--tvl-space-3);
    border: 1px solid var(--tvl-outline); border-radius: var(--ha-border-radius-pill, 9999px);
    background: var(--input-fill-color, transparent);
    color: var(--secondary-text-color);
    transition: border-color 180ms;
  }
  .search:hover { border-color: var(--tvl-outline-hover); }
  .search:focus-within { border-color: var(--tvl-primary); box-shadow: inset 0 0 0 1px var(--tvl-primary); }
  .search input {
    flex: 1; min-width: 0; height: 100%; border: 0; outline: 0; background: transparent;
    color: var(--input-ink-color, var(--primary-text-color));
    font: inherit; font-size: var(--tvl-font-l);
  }
  .search input::placeholder { color: var(--secondary-text-color); }
  .search input::-webkit-search-cancel-button { display: none; }

  .icon-button {
    width: 40px; height: 40px; border: 0; border-radius: var(--ha-border-radius-circle, 50%);
    background: transparent; color: var(--secondary-text-color); cursor: pointer;
    display: flex; align-items: center; justify-content: center; padding: 0;
  }
  .icon-button:hover { background: var(--ha-color-fill-neutral-quiet-hover, rgba(0, 0, 0, 0.06)); }
  .icon-button[hidden] { display: none; }

  .chips {
    display: flex; flex-wrap: wrap; gap: var(--tvl-space-2);
    padding: var(--tvl-space-1) var(--tvl-space-4) var(--tvl-space-2);
  }
  .chips[hidden] { display: none; }
  .chip {
    display: inline-flex; align-items: center; gap: var(--tvl-space-1);
    height: 32px; padding: 0 var(--tvl-space-3); box-sizing: border-box;
    border: 1px solid var(--tvl-outline);
    border-radius: var(--md-filter-chip-container-shape, var(--ha-border-radius-lg, 8px));
    background: transparent; color: var(--primary-text-color); cursor: pointer;
    font: inherit; font-size: var(--tvl-font-m); font-weight: var(--tvl-medium);
    transition: background 180ms, border-color 180ms;
  }
  .chip svg { width: 18px; height: 18px; display: none; }
  .chip:hover { background: var(--ha-color-fill-neutral-quiet-hover, rgba(0, 0, 0, 0.04)); }
  .chip.selected {
    padding-left: var(--tvl-space-2); border-color: transparent;
    background: var(--ha-color-fill-primary-normal-resting, rgba(3, 169, 244, 0.15));
    color: var(--ha-color-on-primary-normal, var(--primary-text-color));
  }
  .chip.selected svg { display: block; }
  .chip.selected:hover { background: var(--ha-color-fill-primary-normal-hover, rgba(3, 169, 244, 0.22)); }

  .message {
    display: flex; align-items: center; gap: var(--tvl-space-2);
    margin: var(--tvl-space-2) var(--tvl-space-4); padding: var(--tvl-space-3);
    border-radius: var(--tvl-radius); font-size: var(--tvl-font-m);
    color: var(--secondary-text-color);
  }
  .message[hidden] { display: none; }
  .message.error {
    color: var(--error-color, #db4437);
    background: var(--ha-color-fill-danger-quiet-resting, rgba(219, 68, 55, 0.08));
  }
  .message.error .spinner { display: none; }
  .message:not(.error) .alert { display: none; }
  .spinner {
    width: 18px; height: 18px; flex: none; border-radius: 50%;
    border: 2px solid var(--tvl-outline); border-top-color: var(--tvl-primary);
    animation: spin 0.9s linear infinite;
  }
  .message:not(.loading) .spinner { display: none; }
  @keyframes spin { to { transform: rotate(360deg); } }

  .grid {
    display: grid; gap: var(--tvl-space-3);
    padding: var(--tvl-space-2) var(--tvl-space-4) var(--tvl-space-4);
    grid-template-columns: repeat(auto-fill, minmax(var(--tvl-poster-width, 110px), 1fr));
  }
  .tile {
    position: relative; display: flex; flex-direction: column; align-self: start;
    gap: var(--tvl-space-1); padding: 0; border: 0; background: none; cursor: pointer;
    color: inherit; font: inherit; text-align: left; border-radius: var(--tvl-radius);
    outline: none;
  }
  .art {
    position: relative; width: 100%; aspect-ratio: 2 / 3; border-radius: var(--tvl-radius);
    overflow: hidden; background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    box-shadow: var(--ha-card-box-shadow, none);
    transition: transform 180ms, box-shadow 180ms;
  }
  .art img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .art .placeholder {
    width: 100%; height: 100%; display: flex; flex-direction: column; gap: var(--tvl-space-2);
    align-items: center; justify-content: center; text-align: center;
    padding: var(--tvl-space-2); box-sizing: border-box;
    color: var(--secondary-text-color); font-size: var(--tvl-font-s);
  }
  .art .placeholder svg { width: 32px; height: 32px; }
  .tile:hover .art { transform: translateY(-2px); }
  .tile:focus-visible .art { box-shadow: 0 0 0 2px var(--tvl-primary); }
  .label {
    font-size: var(--tvl-font-s); line-height: var(--ha-line-height-condensed, 1.25);
    color: var(--primary-text-color); overflow: hidden;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  }
  .overlay {
    position: absolute; inset: 0; display: flex; flex-direction: column; gap: var(--tvl-space-1);
    align-items: center; justify-content: center;
    background: rgba(0, 0, 0, 0.55); color: #fff;
    font-size: var(--tvl-font-m); font-weight: var(--tvl-medium);
  }
  .overlay svg { width: 32px; height: 32px; }

  .footer { display: flex; justify-content: center; padding: 0 var(--tvl-space-4) var(--tvl-space-4); }
  .footer[hidden] { display: none; }
  .text-button {
    height: 40px; padding: 0 var(--tvl-space-4); border: 0;
    border-radius: var(--ha-border-radius-pill, 9999px); background: transparent;
    color: var(--tvl-primary); cursor: pointer;
    font: inherit; font-size: var(--tvl-font-m); font-weight: var(--tvl-medium);
  }
  .text-button:hover { background: var(--ha-color-fill-primary-quiet-hover, rgba(3, 169, 244, 0.08)); }
  .text-button:disabled { color: var(--disabled-text-color); cursor: default; background: none; }
`;

function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", ICONS[name]);
  svg.appendChild(path);
  return svg;
}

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

  async _play(item, art) {
    if (art.querySelector(".overlay")) return;
    const badge = document.createElement("div");
    badge.className = "overlay";
    const label = document.createElement("span");
    label.textContent = "Startet …";
    badge.append(icon("play"), label);
    art.appendChild(badge);
    try {
      await this._hass.callService("media_player", "play_media", {
        entity_id: this._config.entity,
        media_content_id: item.media_content_id,
        media_content_type: item.media_content_type || "movie",
      });
      label.textContent = "Läuft auf dem TV";
    } catch (err) {
      label.textContent = "Fehler";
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

  _chip(label, onClick) {
    const chip = this._el("button", "chip");
    chip.type = "button";
    chip.append(icon("check"), this._el("span", "", label));
    chip.addEventListener("click", onClick);
    return chip;
  }

  _build() {
    this._built = true;
    const root = this.attachShadow({ mode: "open" });
    const style = this._el("style");
    style.textContent = STYLE;
    const card = this._el("ha-card");

    const header = this._el("div", "header");
    this._tvIcon = this._el("div", "icon");
    this._tvIcon.appendChild(icon("television"));
    const text = this._el("div", "text");
    this._heading = this._el("h2", "", (this._config && this._config.title) || "Filme");
    this._tvName = this._el("div", "sub");
    text.append(this._heading, this._tvName);
    header.append(this._tvIcon, text);

    this._providerRow = this._el("div", "chips");

    const search = this._el("label", "search");
    this._input = this._el("input");
    this._input.type = "search";
    this._input.placeholder = "Ganzen Katalog durchsuchen";
    this._input.setAttribute("aria-label", "Katalog durchsuchen");
    this._input.addEventListener("input", () => this._onInput());
    this._input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") this._onInput(true);
      if (ev.key === "Escape") this._clearSearch();
    });
    this._clear = this._el("button", "icon-button");
    this._clear.type = "button";
    this._clear.title = "Suche löschen";
    this._clear.hidden = true;
    this._clear.appendChild(icon("close"));
    this._clear.addEventListener("click", () => this._clearSearch());
    search.append(icon("magnify"), this._input, this._clear);

    this._categoryRow = this._el("div", "chips");
    for (const [key, label] of CATEGORIES) {
      const chip = this._chip(label, () => {
        this._category = key;
        this._renderCategories();
        this._reload();
      });
      chip.dataset.key = key;
      this._categoryRow.appendChild(chip);
    }

    this._message = this._el("div", "message");
    this._message.append(this._el("div", "spinner"), icon("alert"));
    this._message.lastChild.classList.add("alert");
    this._messageText = this._el("span");
    this._message.appendChild(this._messageText);

    this._grid = this._el("div", "grid");
    this._footer = this._el("div", "footer");
    this._moreBtn = this._el("button", "text-button", "Mehr laden");
    this._moreBtn.type = "button";
    this._moreBtn.addEventListener("click", () => this._load(this._next, true));
    this._footer.appendChild(this._moreBtn);

    card.append(
      header,
      this._providerRow,
      search,
      this._categoryRow,
      this._message,
      this._grid,
      this._footer
    );
    root.append(style, card);
    this._renderCategories();
    this._renderList();
  }

  _clearSearch() {
    this._input.value = "";
    this._onInput(true);
    this._input.focus();
  }

  _onInput(now) {
    clearTimeout(this._timer);
    this._clear.hidden = !this._input.value;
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
    if (!this._hass || !this._config || !this._tvIcon) return;
    const player = this._hass.states[this._config.entity];
    const tvId = player && player.attributes.tv_entity_id;
    const tv = tvId && this._hass.states[tvId];
    const on = player && !["off", "unavailable", "unknown"].includes(player.state);
    this._tvIcon.classList.toggle("on", Boolean(on));
    const name = tv ? tv.attributes.friendly_name || tvId : "";
    this._tvName.textContent = name ? `${name} · ${on ? "an" : "aus"}` : "";
    if (!player) {
      this._error = `Entität ${this._config.entity} nicht gefunden.`;
      this._renderList();
    }
  }

  _renderProviders() {
    this._providerRow.replaceChildren();
    this._providerRow.hidden = this._providers.length < 2;
    for (const p of this._providers) {
      const chip = this._chip(p.title, () => {
        this._provider = p.id;
        this._renderProviders();
        this._reload();
      });
      chip.classList.toggle("selected", p.id === this._provider);
      this._providerRow.appendChild(chip);
    }
    const current = this._providers.find((p) => p.id === this._provider);
    if (!(this._config && this._config.title)) {
      // One provider: name it; several: the chips show which one is active.
      this._heading.textContent =
        this._providers.length === 1 && current ? current.title : "Filme";
    }
  }

  _renderCategories() {
    this._categoryRow.hidden = this._query.length >= MIN_QUERY;
    for (const chip of this._categoryRow.children) {
      chip.classList.toggle("selected", chip.dataset.key === this._category);
    }
  }

  _renderList() {
    if (!this._grid) return;
    const searching = this._query.length >= MIN_QUERY;
    let text = "";
    const loading = this._loading && !this._items.length && !this._error;
    if (this._error) text = this._error;
    else if (loading) text = searching ? `Suche nach „${this._query}“ …` : "Lädt …";
    else if (!this._items.length && searching) text = `Keine Treffer für „${this._query}“.`;
    else if (!this._items.length && this._provider) text = "Keine Titel gefunden.";
    this._messageText.textContent = text;
    this._message.hidden = !text;
    this._message.classList.toggle("error", Boolean(this._error));
    this._message.classList.toggle("loading", loading);

    this._grid.replaceChildren();
    for (const item of this._items) {
      const tile = this._el("button", "tile");
      tile.type = "button";
      tile.title = `${item.title} auf dem TV abspielen`;
      const art = this._el("div", "art");
      if (item.thumbnail) {
        const img = this._el("img");
        img.loading = "lazy";
        img.alt = "";
        img.src = item.thumbnail;
        art.appendChild(img);
      } else {
        const ph = this._el("div", "placeholder");
        ph.append(icon("movie"), this._el("span", "", item.title));
        art.appendChild(ph);
      }
      tile.append(art, this._el("div", "label", item.title));
      tile.addEventListener("click", () => this._play(item, art));
      this._grid.appendChild(tile);
    }

    this._footer.hidden = !this._next;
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
