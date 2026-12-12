/*
 * TV Launcher frontend. Served and loaded on every dashboard by the tv_launcher integration.
 *
 * Opening the more-info dialog of a TV Launcher entity (for example by tapping a tile card)
 * shows the catalog browser instead of Home Assistant's standard dialog:
 *
 *   type: tile
 *   entity: media_player.tv_launcher_wohnzimmer
 *
 * Tapping a poster opens its details page; the play button there starts it on the TV.
 * The cog button in the dialog opens the standard dialog (settings, history, related).
 */

const DOMAIN = "tv_launcher";
const ALL = "all";
const MEDIA_TYPES = [
  ["movie", "Filme"],
  ["tv", "Serien"],
];
const CATEGORIES = [
  ["popular", "Beliebt"],
  ["new", "Neu"],
  ["top_rated", "Bestbewertet"],
];
const SEARCH_DELAY_MS = 450;
const MIN_QUERY = 2;
const HASS_SYNC_MS = 1000;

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
  "arrow-left": "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  star: "M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z",
  cog:
    "M12,15.5A3.5,3.5 0 0,1 8.5,12A3.5,3.5 0 0,1 12,8.5A3.5,3.5 0 0,1 15.5,12A3.5,3.5 0 0,1 12,15.5M19.43,12.97C19.47,12.65 19.5,12.33 19.5,12C19.5,11.67 19.47,11.34 19.43,11L21.54,9.37C21.73,9.22 21.78,8.95 21.66,8.73L19.66,5.27C19.54,5.05 19.27,4.96 19.05,5.05L16.56,6.05C16.04,5.66 15.5,5.32 14.87,5.07L14.5,2.42C14.46,2.18 14.25,2 14,2H10C9.75,2 9.54,2.18 9.5,2.42L9.13,5.07C8.5,5.32 7.96,5.66 7.44,6.05L4.95,5.05C4.73,4.96 4.46,5.05 4.34,5.27L2.34,8.73C2.21,8.95 2.27,9.22 2.46,9.37L4.57,11C4.53,11.34 4.5,11.67 4.5,12C4.5,12.33 4.53,12.65 4.57,12.97L2.46,14.63C2.27,14.78 2.21,15.05 2.34,15.27L4.34,18.73C4.46,18.95 4.73,19.03 4.95,18.95L7.44,17.94C7.96,18.34 8.5,18.68 9.13,18.93L9.5,21.58C9.54,21.82 9.75,22 10,22H14C14.25,22 14.46,21.82 14.5,21.58L14.87,18.93C15.5,18.67 16.04,18.34 16.56,17.94L19.05,18.95C19.27,19.03 19.54,18.95 19.66,18.73L21.66,15.27C21.78,15.05 21.73,14.78 21.54,14.63L19.43,12.97Z",
};

// Only Home Assistant theme variables, each with a fallback for older versions.
const BASE_STYLE = `
  :host {
    --tvl-space-1: var(--ha-space-1, 4px);
    --tvl-space-2: var(--ha-space-2, 8px);
    --tvl-space-3: var(--ha-space-3, 12px);
    --tvl-space-4: var(--ha-space-4, 16px);
    --tvl-radius: var(--ha-border-radius-md, 8px);
    --tvl-font-s: var(--ha-font-size-s, 12px);
    --tvl-font-m: var(--ha-font-size-m, 14px);
    --tvl-font-l: var(--ha-font-size-l, 16px);
    --tvl-font-xl: var(--ha-font-size-xl, 20px);
    --tvl-medium: var(--ha-font-weight-medium, 500);
    --tvl-outline: var(--outline-color, var(--divider-color, rgba(0, 0, 0, 0.12)));
    --tvl-outline-hover: var(--outline-hover-color, rgba(0, 0, 0, 0.24));
    --tvl-primary: var(--primary-color, #03a9f4);
  }
  :host([hidden]) { display: none !important; }
  [hidden] { display: none !important; }
  svg { width: 20px; height: 20px; fill: currentColor; flex: none; display: block; }
  .icon-button {
    width: 40px; height: 40px; border: 0; border-radius: var(--ha-border-radius-circle, 50%);
    background: transparent; color: var(--secondary-text-color); cursor: pointer;
    display: flex; align-items: center; justify-content: center; padding: 0; flex: none;
  }
  .icon-button:hover { background: var(--ha-color-fill-neutral-quiet-hover, rgba(0, 0, 0, 0.06)); }
  .icon-button:focus-visible { outline: 2px solid var(--tvl-primary); outline-offset: -2px; }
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
  .chips .sep { width: 1px; margin: var(--tvl-space-1) var(--tvl-space-1); background: var(--tvl-outline); }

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

`;

const BROWSER_STYLE = `
  :host { display: block; color: var(--primary-text-color); }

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
  .meta {
    margin-top: calc(-1 * var(--tvl-space-1) / 2);
    font-size: var(--tvl-font-s); color: var(--secondary-text-color);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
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

const DETAILS_STYLE = `
  :host { display: block; color: var(--primary-text-color); padding-bottom: var(--tvl-space-4); }
  .hero {
    position: relative; height: 200px; overflow: hidden;
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
  }
  .hero img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .hero::after {
    content: ""; position: absolute; inset: 0;
    background: linear-gradient(to bottom, transparent 40%, var(--ha-dialog-surface-background,
      var(--mdc-theme-surface, var(--card-background-color, #fff))));
  }
  .head {
    position: relative; display: flex; gap: var(--tvl-space-4); align-items: flex-end;
    padding: var(--tvl-space-3) var(--tvl-space-4) 0;
  }
  .poster {
    width: 104px; aspect-ratio: 2 / 3; flex: none; overflow: hidden;
    border-radius: var(--tvl-radius); display: flex; align-items: center; justify-content: center;
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    color: var(--secondary-text-color);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
  }
  .poster.lifted { margin-top: -72px; }
  .poster img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .poster svg { width: 32px; height: 32px; }
  .info { min-width: 0; flex: 1; padding-bottom: var(--tvl-space-1); }
  h3 {
    margin: 0 0 var(--tvl-space-1); font-size: var(--tvl-font-xl); font-weight: var(--tvl-medium);
    line-height: var(--ha-line-height-condensed, 1.2);
  }
  .facts {
    display: flex; flex-wrap: wrap; align-items: center; gap: var(--tvl-space-1) var(--tvl-space-3);
    font-size: var(--tvl-font-m); color: var(--secondary-text-color);
  }
  .rating { display: inline-flex; align-items: center; gap: 2px; }
  .rating svg { width: 16px; height: 16px; color: var(--warning-color, #ffa600); }
  .tagline {
    margin-top: var(--tvl-space-1); font-size: var(--tvl-font-m); font-style: italic;
    color: var(--secondary-text-color);
  }

  .actions {
    display: flex; flex-direction: column; gap: var(--tvl-space-2);
    padding: var(--tvl-space-4) var(--tvl-space-4) 0;
  }
  .services { display: flex; flex-wrap: wrap; align-items: center; gap: var(--tvl-space-2); }
  .services:empty { display: none; }
  .services-label { font-size: var(--tvl-font-m); color: var(--secondary-text-color); margin-right: var(--tvl-space-1); }
  .play-button {
    align-self: flex-start; display: inline-flex; align-items: center; gap: var(--tvl-space-2);
    height: 40px; padding: 0 var(--tvl-space-4) 0 var(--tvl-space-3); border: 0;
    border-radius: var(--ha-border-radius-pill, 9999px); cursor: pointer;
    background: var(--tvl-primary); color: var(--text-primary-color, #fff);
    font: inherit; font-size: var(--tvl-font-m); font-weight: var(--tvl-medium);
    transition: filter 180ms, background 180ms;
  }
  .play-button:hover { filter: brightness(1.08); }
  .play-button:focus-visible { outline: 2px solid var(--tvl-primary); outline-offset: 2px; }
  .play-button.done { background: var(--success-color, #43a047); }
  .play-button:disabled {
    cursor: default; filter: none;
    background: var(--ha-color-fill-disabled-normal-resting, rgba(0, 0, 0, 0.12));
    color: var(--disabled-text-color, rgba(0, 0, 0, 0.38));
  }
  .play-button.done:disabled { background: var(--success-color, #43a047); color: var(--text-primary-color, #fff); }

  .overview {
    margin: var(--tvl-space-4) var(--tvl-space-4) 0; font-size: var(--tvl-font-m);
    line-height: var(--ha-line-height-normal, 1.5);
  }

  .episodes { margin-top: var(--tvl-space-4); }
  h4 {
    margin: 0; padding: 0 var(--tvl-space-4) var(--tvl-space-1);
    font-size: var(--tvl-font-l); font-weight: var(--tvl-medium);
  }
  .episode-list { list-style: none; margin: 0; padding: 0 var(--tvl-space-4); }
  .episode {
    display: flex; gap: var(--tvl-space-3); padding: var(--tvl-space-3) 0;
    border-top: 1px solid var(--tvl-outline);
  }
  .episode:first-child { border-top: 0; }
  .still {
    width: 128px; aspect-ratio: 16 / 9; flex: none; overflow: hidden;
    border-radius: var(--tvl-radius); background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
  }
  .still img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .episode-text { min-width: 0; flex: 1; }
  .episode-title { font-size: var(--tvl-font-m); font-weight: var(--tvl-medium); }
  .episode-meta { font-size: var(--tvl-font-s); color: var(--secondary-text-color); margin-top: 2px; }
  .episode-overview {
    margin-top: var(--tvl-space-1); font-size: var(--tvl-font-s); color: var(--secondary-text-color);
    line-height: var(--ha-line-height-normal, 1.4); overflow: hidden;
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical;
  }
  .episode:has(.episode-overview) { cursor: pointer; }
  .episode.expanded .episode-overview { -webkit-line-clamp: unset; display: block; }
  @media (max-width: 450px) {
    .hero { height: 160px; }
    .poster { width: 88px; }
    .poster.lifted { margin-top: -56px; }
    .still { width: 96px; }
  }
`;

const DIALOG_STYLE = `
  :host { display: contents; }
  dialog {
    box-sizing: border-box; padding: 0; border: 0; overflow: hidden;
    width: min(var(--tvl-dialog-width, 720px), calc(100vw - 32px));
    max-width: none; height: min(840px, calc(100vh - 64px)); max-height: none;
    border-radius: var(--ha-dialog-border-radius, 24px);
    background: var(--ha-dialog-surface-background,
      var(--mdc-theme-surface, var(--card-background-color, #fff)));
    color: var(--primary-text-color);
    box-shadow: var(--ha-dialog-box-shadow, 0 8px 32px rgba(0, 0, 0, 0.3));
    font-family: var(--ha-font-family-body, Roboto, Noto, sans-serif);
  }
  dialog[open] { display: flex; flex-direction: column; animation: tvl-in 160ms ease-out; }
  dialog::backdrop { background: var(--mdc-dialog-scrim-color, rgba(0, 0, 0, 0.32)); }
  @keyframes tvl-in { from { opacity: 0; transform: scale(0.97); } }
  @media (max-width: 450px), (max-height: 500px) {
    dialog {
      width: 100vw; height: 100vh; height: 100dvh; margin: 0; inset: 0;
      max-width: 100vw; max-height: 100vh; max-height: 100dvh; border-radius: 0;
    }
  }

  .top {
    display: flex; align-items: center; gap: var(--tvl-space-2); flex: none;
    padding: var(--tvl-space-2) var(--tvl-space-2) var(--tvl-space-1);
    padding-top: max(var(--tvl-space-2), env(safe-area-inset-top));
  }
  .tv {
    width: 40px; height: 40px; border-radius: var(--ha-border-radius-circle, 50%); flex: none;
    display: flex; align-items: center; justify-content: center;
    color: var(--state-icon-color, var(--secondary-text-color));
    background: var(--ha-color-fill-neutral-quiet-resting, rgba(0, 0, 0, 0.05));
    transition: color 180ms, background 180ms;
  }
  .tv.on {
    color: var(--state-media_player-active-color, var(--state-active-color, var(--tvl-primary)));
    background: var(--ha-color-fill-primary-quiet-resting, rgba(3, 169, 244, 0.1));
  }
  .text { flex: 1; min-width: 0; padding-left: var(--tvl-space-1); }
  h2 {
    margin: 0; outline: none; font-size: var(--tvl-font-xl); font-weight: var(--tvl-medium);
    line-height: var(--ha-line-height-condensed, 1.2);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .sub {
    font-size: var(--tvl-font-s); color: var(--secondary-text-color);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .body {
    flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain;
    padding-bottom: env(safe-area-inset-bottom);
  }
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

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function iconButton(name, title, onClick) {
  const button = el("button", "icon-button");
  button.type = "button";
  button.title = title;
  button.setAttribute("aria-label", title);
  button.appendChild(icon(name));
  button.addEventListener("click", onClick);
  return button;
}

function formatRuntime(minutes) {
  if (minutes < 60) return `${minutes} Min.`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} Std. ${m} Min.` : `${h} Std.`;
}

function errorText(err) {
  return (err && err.message) || String(err);
}

/** Catalog browser: provider and category chips, server-side search, poster grid. */
class TvLauncherBrowser extends HTMLElement {
  constructor() {
    super();
    this._hass = null;
    this._entity = null;
    this._request = 0;
    this._reset();
    this._build();
  }

  set hass(hass) {
    this._hass = hass;
    this._maybeStart();
  }

  set entity(entityId) {
    if (entityId === this._entity) return;
    this._entity = entityId;
    this._request++;
    this._reset();
    this._input.value = "";
    this._clear.hidden = true;
    this._renderProviders();
    this._renderCategories();
    this._renderList();
    this._maybeStart();
  }

  /** Name of the selected service; empty for "all services". */
  get providerTitle() {
    if (this._provider === ALL) return "";
    const current = this._providers.find((p) => p.id === this._provider);
    return current ? current.title : "";
  }

  _reset() {
    this._providers = [];
    this._provider = null;
    this._mediaType = "movie";
    this._category = "popular";
    this._query = "";
    this._items = [];
    this._next = null;
    this._loading = false;
    this._error = "";
    this._started = false;
  }

  _maybeStart() {
    if (this._started || !this._hass || !this._entity) return;
    this._started = true;
    this._loadProviders();
  }

  // --- data -----------------------------------------------------------------

  _browse(id) {
    const msg = { type: "media_player/browse_media", entity_id: this._entity };
    if (id) {
      msg.media_content_type = "video";
      msg.media_content_id = id;
    }
    return this._hass.callWS(msg);
  }

  async _loadProviders() {
    const token = ++this._request;
    this._loading = true;
    this._renderList();
    try {
      const root = await this._browse(null);
      if (token !== this._request) return;
      this._providers = (root.children || []).map((c) => ({
        id: c.media_content_id,
        title: c.title,
      }));
      this._provider = this._providers.length ? this._providers[0].id : null;
      this._renderProviders();
      this._reload();
    } catch (err) {
      if (token !== this._request) return;
      this._loading = false;
      this._error = errorText(err);
      this._started = false; // retry on the next open
      this._renderList();
    }
  }

  _currentId() {
    if (!this._provider) return null;
    if (this._query.length >= MIN_QUERY) {
      return `${this._provider}/search/1/${encodeURIComponent(this._query)}`;
    }
    return `${this._provider}/${this._mediaType}/${this._category}/1`;
  }

  _reload() {
    this._items = [];
    this._next = null;
    this._load(this._currentId(), false);
  }

  async _load(id, append) {
    if (!id) {
      this._loading = false;
      this._renderList();
      return;
    }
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
      this._error = errorText(err);
    }
    this._loading = false;
    this._renderList();
  }

  // --- rendering --------------------------------------------------------------

  _chip(label, onClick) {
    const chip = el("button", "chip");
    chip.type = "button";
    chip.append(icon("check"), el("span", "", label));
    chip.addEventListener("click", onClick);
    return chip;
  }

  _build() {
    const root = this.attachShadow({ mode: "open" });
    const style = el("style");
    style.textContent = BASE_STYLE + BROWSER_STYLE;

    this._providerRow = el("div", "chips");

    const search = el("label", "search");
    this._input = el("input");
    this._input.type = "search";
    this._input.placeholder = "Ganzen Katalog durchsuchen";
    this._input.setAttribute("aria-label", "Katalog durchsuchen");
    this._input.addEventListener("input", () => this._onInput());
    this._input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") this._onInput(true);
      if (ev.key === "Escape" && this._input.value) {
        // Clear first; a second Escape closes the dialog.
        ev.preventDefault();
        ev.stopPropagation();
        this._clearSearch();
      }
    });
    this._clear = iconButton("close", "Suche löschen", () => this._clearSearch());
    this._clear.hidden = true;
    search.append(icon("magnify"), this._input, this._clear);

    // Movies/series and the category share one row; searching covers both.
    this._categoryRow = el("div", "chips");
    for (const [key, label] of MEDIA_TYPES) {
      const chip = this._chip(label, () => {
        this._mediaType = key;
        this._renderCategories();
        this._reload();
      });
      chip.dataset.type = key;
      this._categoryRow.appendChild(chip);
    }
    this._categoryRow.appendChild(el("div", "sep"));
    for (const [key, label] of CATEGORIES) {
      const chip = this._chip(label, () => {
        this._category = key;
        this._renderCategories();
        this._reload();
      });
      chip.dataset.key = key;
      this._categoryRow.appendChild(chip);
    }

    this._message = el("div", "message");
    const alert = icon("alert");
    alert.classList.add("alert");
    this._messageText = el("span");
    this._message.append(el("div", "spinner"), alert, this._messageText);

    this._grid = el("div", "grid");
    this._footer = el("div", "footer");
    this._moreBtn = el("button", "text-button", "Mehr laden");
    this._moreBtn.type = "button";
    this._moreBtn.addEventListener("click", () => this._load(this._next, true));
    this._footer.appendChild(this._moreBtn);

    root.append(
      style,
      this._providerRow,
      search,
      this._categoryRow,
      this._message,
      this._grid,
      this._footer
    );
    this._renderProviders();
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
    this.dispatchEvent(new Event("provider-changed"));
  }

  _renderCategories() {
    this._categoryRow.hidden = this._query.length >= MIN_QUERY;
    for (const chip of this._categoryRow.children) {
      if (chip.dataset.type) chip.classList.toggle("selected", chip.dataset.type === this._mediaType);
      if (chip.dataset.key) chip.classList.toggle("selected", chip.dataset.key === this._category);
    }
  }

  /** "Serie · Netflix": the type while searching, the service in the all-services view. */
  _meta(item, searching) {
    const parts = [];
    const series = item.media_content_type === "tvshow" || item.media_class === "tv_show";
    if (searching) parts.push(series ? "Serie" : "Film");
    if (this._provider === ALL) {
      const key = String(item.media_content_id || "").split("/")[0];
      const service = this._providers.find((p) => p.id === key);
      if (service) parts.push(service.title);
    }
    return parts.join(" · ");
  }

  _renderList() {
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
      const tile = el("button", "tile");
      tile.type = "button";
      tile.title = `Details zu ${item.title}`;
      const art = el("div", "art");
      if (item.thumbnail) {
        const img = el("img");
        img.loading = "lazy";
        img.alt = "";
        img.src = item.thumbnail;
        art.appendChild(img);
      } else {
        const ph = el("div", "placeholder");
        ph.append(icon("movie"), el("span", "", item.title));
        art.appendChild(ph);
      }
      tile.append(art, el("div", "label", item.title));
      const meta = this._meta(item, searching);
      if (meta) tile.appendChild(el("div", "meta", meta));
      tile.addEventListener("click", () =>
        this.dispatchEvent(new CustomEvent("title-selected", { detail: { item } }))
      );
      this._grid.appendChild(tile);
    }

    this._footer.hidden = !this._next;
    this._moreBtn.disabled = this._loading;
    this._moreBtn.textContent = this._loading && this._items.length ? "Lädt …" : "Mehr laden";
  }
}

/** Details page: facts, overview, service picker, play button and (for series) episodes. */
class TvLauncherDetails extends HTMLElement {
  constructor() {
    super();
    this._hass = null;
    this._entity = null;
    this._ref = null;
    this._details = null;
    this._service = null;
    this._seasonNumber = null;
    this._seasons = new Map();
    this._request = 0;
    this._build();
  }

  set hass(hass) {
    this._hass = hass;
  }

  set entity(entityId) {
    this._entity = entityId;
  }

  /** Show a title from the catalog (a browse item with "<service>/<type>/<tmdb id>"). */
  show(item) {
    const [scope, mediaType, tmdbId] = String(item.media_content_id).split("/");
    this._ref = { scope, mediaType, tmdbId: Number(tmdbId), item };
    this._details = null;
    this._service = null;
    this._seasonNumber = null;
    this._seasons = new Map();
    this._playState = "";
    this._error = "";
    this._render();
    this._load();
  }

  // --- data -----------------------------------------------------------------

  async _load() {
    const token = ++this._request;
    const ref = this._ref;
    try {
      const details = await this._hass.callWS({
        type: `${DOMAIN}/details`,
        media_type: ref.mediaType,
        tmdb_id: ref.tmdbId,
      });
      if (token !== this._request) return;
      this._details = details;
      const keys = details.services.map((s) => s.key);
      // Preselect the service the catalog showed, else the user's first.
      this._service = keys.includes(ref.scope) ? ref.scope : keys[0] || null;
      const seasons = details.seasons || [];
      if (seasons.length) this._selectSeason(seasons[0].number);
    } catch (err) {
      if (token !== this._request) return;
      this._error = errorText(err);
    }
    this._render();
  }

  async _selectSeason(number) {
    this._seasonNumber = number;
    this._renderEpisodes();
    if (this._seasons.has(number)) return;
    const ref = this._ref;
    let season;
    try {
      season = await this._hass.callWS({
        type: `${DOMAIN}/season`,
        tmdb_id: ref.tmdbId,
        season_number: number,
      });
    } catch (err) {
      season = { error: errorText(err) };
    }
    if (this._ref !== ref) return; // another title was opened meanwhile
    // Errors are not cached, so choosing the season again retries.
    if (!season.error) this._seasons.set(number, season);
    if (this._seasonNumber === number) this._renderEpisodes(season);
  }

  async _play() {
    if (!this._service || this._playState === "starting") return;
    const ref = this._ref;
    this._playState = "starting";
    this._error = "";
    this._renderActions();
    try {
      await this._hass.callService("media_player", "play_media", {
        entity_id: this._entity,
        media_content_id: `${this._service}/${ref.mediaType}/${ref.tmdbId}`,
        media_content_type: ref.mediaType === "tv" ? "tvshow" : "movie",
      });
      this._playState = "started";
      setTimeout(() => {
        if (this._ref === ref && this._playState === "started") {
          this._playState = "";
          this._renderActions();
        }
      }, 4000);
    } catch (err) {
      this._playState = "";
      this._error = errorText(err);
    }
    this._renderActions();
  }

  // --- rendering --------------------------------------------------------------

  _build() {
    const root = this.attachShadow({ mode: "open" });
    const style = el("style");
    style.textContent = BASE_STYLE + DETAILS_STYLE;

    this._hero = el("div", "hero");
    this._heroImg = el("img");
    this._heroImg.alt = "";
    this._hero.appendChild(this._heroImg);

    const head = el("div", "head");
    this._poster = el("div", "poster");
    const info = el("div", "info");
    this._name = el("h3");
    this._facts = el("div", "facts");
    this._tagline = el("div", "tagline");
    info.append(this._name, this._facts, this._tagline);
    head.append(this._poster, info);

    this._actions = el("div", "actions");
    this._serviceRow = el("div", "services");
    this._playBtn = el("button", "play-button");
    this._playBtn.type = "button";
    this._playLabel = el("span");
    this._playBtn.append(icon("play"), this._playLabel);
    this._playBtn.addEventListener("click", () => this._play());
    this._actions.append(this._serviceRow, this._playBtn);

    this._message = el("div", "message");
    const alert = icon("alert");
    alert.classList.add("alert");
    this._messageText = el("span");
    this._message.append(el("div", "spinner"), alert, this._messageText);

    this._overview = el("p", "overview");

    this._episodesSection = el("section", "episodes");
    const heading = el("h4", "", "Folgen");
    this._seasonRow = el("div", "chips");
    this._episodeMessage = el("div", "message");
    this._episodeMessage.append(el("div", "spinner"), el("span"));
    this._episodeList = el("ol", "episode-list");
    this._episodesSection.append(heading, this._seasonRow, this._episodeMessage, this._episodeList);

    root.append(
      style,
      this._hero,
      head,
      this._actions,
      this._message,
      this._overview,
      this._episodesSection
    );
  }

  _render() {
    const ref = this._ref;
    if (!ref) return;
    const d = this._details;
    const item = ref.item;

    const backdrop = d && d.backdrop;
    this._hero.hidden = !backdrop;
    if (backdrop) this._heroImg.src = backdrop;
    this._poster.classList.toggle("lifted", Boolean(backdrop));

    const posterUrl = (d && d.poster) || item.thumbnail;
    this._poster.replaceChildren();
    if (posterUrl) {
      const img = el("img");
      img.alt = "";
      img.src = posterUrl;
      this._poster.appendChild(img);
    } else {
      this._poster.appendChild(icon("movie"));
    }

    this._name.textContent = d ? d.title : item.title;
    this._facts.replaceChildren(...this._factNodes(d));
    this._tagline.textContent = (d && d.tagline) || "";
    this._tagline.hidden = !(d && d.tagline);
    this._overview.textContent = d ? d.overview || "Keine Beschreibung vorhanden." : "";
    this._overview.hidden = !d;

    this._renderActions();
    this._renderSeasons();
    this._renderEpisodes();
  }

  _factNodes(d) {
    if (!d) return [];
    const parts = [];
    if (d.year) parts.push(d.year);
    if (d.media_type === "tv") {
      parts.push("Serie");
      const n = d.number_of_seasons;
      if (n) parts.push(n === 1 ? "1 Staffel" : `${n} Staffeln`);
    } else if (d.runtime) {
      parts.push(formatRuntime(d.runtime));
    }
    if (d.genres.length) parts.push(d.genres.slice(0, 3).join(", "));
    const nodes = [el("span", "", parts.join(" · "))];
    if (d.rating) {
      const rating = el("span", "rating");
      rating.title = "Bewertung auf TMDB";
      rating.append(icon("star"), el("span", "", d.rating.toLocaleString(this._lang())));
      nodes.push(rating);
    }
    return nodes;
  }

  _renderActions() {
    const d = this._details;
    const loading = !d && !this._error;
    this._actions.hidden = !d;
    this._serviceRow.replaceChildren();

    if (d) {
      const services = d.services;
      if (services.length > 1) {
        this._serviceRow.appendChild(el("span", "services-label", "Ansehen bei"));
        for (const s of services) {
          const chip = el("button", "chip");
          chip.type = "button";
          chip.append(icon("check"), el("span", "", s.name));
          chip.classList.toggle("selected", s.key === this._service);
          chip.addEventListener("click", () => {
            this._service = s.key;
            this._playState = "";
            this._renderActions();
          });
          this._serviceRow.appendChild(chip);
        }
      }
      const current = services.find((s) => s.key === this._service);
      this._playBtn.disabled = !current || this._playState === "starting";
      this._playBtn.classList.toggle("done", this._playState === "started");
      if (!current) this._playLabel.textContent = "Bei keinem deiner Dienste";
      else if (this._playState === "starting") this._playLabel.textContent = "Startet …";
      else if (this._playState === "started") this._playLabel.textContent = "Läuft auf dem TV";
      else this._playLabel.textContent = `Bei ${current.name} abspielen`;
    }

    let text = "";
    if (this._error) text = this._error;
    else if (loading) text = "Lädt …";
    else if (d && !d.services_known) text = "Verfügbarkeit konnte nicht geprüft werden.";
    this._messageText.textContent = text;
    this._message.hidden = !text;
    this._message.classList.toggle("error", Boolean(this._error));
    this._message.classList.toggle("loading", loading);
  }

  _renderSeasons() {
    const seasons = (this._details && this._details.seasons) || [];
    this._episodesSection.hidden = !seasons.length;
    this._seasonRow.replaceChildren();
    if (seasons.length < 2) return;
    for (const s of seasons) {
      const chip = el("button", "chip");
      chip.type = "button";
      chip.dataset.number = String(s.number);
      chip.append(icon("check"), el("span", "", s.number === 0 ? s.name : `Staffel ${s.number}`));
      chip.addEventListener("click", () => this._selectSeason(s.number));
      this._seasonRow.appendChild(chip);
    }
  }

  _renderEpisodes(loaded) {
    for (const chip of this._seasonRow.children) {
      chip.classList.toggle("selected", Number(chip.dataset.number) === this._seasonNumber);
    }
    this._episodeList.replaceChildren();
    if (this._seasonNumber === null) {
      this._episodeMessage.hidden = true;
      return;
    }
    const season = loaded || this._seasons.get(this._seasonNumber);
    const msg = this._episodeMessage;
    msg.hidden = Boolean(season && !season.error && season.episodes.length);
    msg.classList.toggle("loading", !season);
    msg.classList.toggle("error", Boolean(season && season.error));
    msg.lastChild.textContent = !season
      ? "Folgen werden geladen …"
      : season.error || "Keine Folgen gefunden.";
    if (!season || season.error) return;

    for (const ep of season.episodes) {
      const li = el("li", "episode");
      const still = el("div", "still");
      if (ep.still) {
        const img = el("img");
        img.loading = "lazy";
        img.alt = "";
        img.src = ep.still;
        still.appendChild(img);
      }
      const text = el("div", "episode-text");
      text.appendChild(el("div", "episode-title", `${ep.number}. ${ep.name || `Folge ${ep.number}`}`));
      const meta = [];
      if (ep.runtime) meta.push(formatRuntime(ep.runtime));
      if (ep.air_date) meta.push(this._date(ep.air_date));
      if (meta.length) text.appendChild(el("div", "episode-meta", meta.join(" · ")));
      if (ep.overview) {
        const overview = el("div", "episode-overview", ep.overview);
        // Tap to read the whole description.
        li.addEventListener("click", () => li.classList.toggle("expanded"));
        text.appendChild(overview);
      }
      li.append(still, text);
      this._episodeList.appendChild(li);
    }
  }

  _lang() {
    const hass = this._hass;
    return (hass && ((hass.locale && hass.locale.language) || hass.language)) || "de";
  }

  _date(value) {
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString(this._lang(), {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  }
}

/** More-info replacement for TV Launcher entities: header with TV state, catalog browser. */
class TvLauncherDialog extends HTMLElement {
  constructor() {
    super();
    this._entity = null;
    this._hass = null;
    this._timer = null;
    this._build();
  }

  open(entityId) {
    if (entityId !== this._entity) this._showList();
    this._browser.entity = entityId;
    this._details.entity = entityId;
    this._entity = entityId;
    this._sync();
    if (!this._dialog.open) {
      this._dialog.showModal();
      this._timer = setInterval(() => this._sync(), HASS_SYNC_MS);
    }
  }

  close() {
    if (this._dialog.open) this._dialog.close();
  }

  _build() {
    const root = this.attachShadow({ mode: "open" });
    const style = el("style");
    style.textContent = BASE_STYLE + DIALOG_STYLE;

    this._dialog = el("dialog");
    this._dialog.setAttribute("aria-labelledby", "title");
    // A click on the backdrop targets the dialog itself; content covers the rest.
    this._dialog.addEventListener("click", (ev) => {
      if (ev.target === this._dialog) this.close();
    });
    this._dialog.addEventListener("close", () => {
      clearInterval(this._timer);
      this._timer = null;
      this._showList();
    });
    // Escape on the details page goes back to the list first.
    this._dialog.addEventListener("cancel", (ev) => {
      if (!this._details.hidden) {
        ev.preventDefault();
        this._showList();
      }
    });

    const top = el("div", "top");
    const close = iconButton("close", "Schließen", () => this.close());
    this._closeBtn = close;
    this._backBtn = iconButton("arrow-left", "Zurück", () => this._showList());
    this._backBtn.hidden = true;
    this._tvIcon = el("div", "tv");
    this._tvIcon.appendChild(icon("television"));
    const text = el("div", "text");
    this._title = el("h2");
    this._title.id = "title";
    this._title.tabIndex = -1;
    // Focus the title, not the search field, so phones don't open the keyboard.
    this._title.autofocus = true;
    this._sub = el("div", "sub");
    text.append(this._title, this._sub);
    const details = iconButton("cog", "Einstellungen und Verlauf", () => this._openStandard());
    top.append(this._backBtn, close, this._tvIcon, text, details);

    this._body = el("div", "body");
    this._browser = document.createElement("tv-launcher-browser");
    this._browser.addEventListener("provider-changed", () => this._renderHeader());
    this._browser.addEventListener("title-selected", (ev) => this._showDetails(ev.detail.item));
    this._details = document.createElement("tv-launcher-details");
    this._details.hidden = true;
    this._body.append(this._browser, this._details);

    this._dialog.append(top, this._body);
    root.append(style, this._dialog);
  }

  /** Home Assistant replaces its hass object on every state change; pick up the new one. */
  _sync() {
    const hass = haRoot() && haRoot().hass;
    if (hass && hass !== this._hass) {
      this._hass = hass;
      this._browser.hass = hass;
      this._details.hass = hass;
    }
    this._renderHeader();
  }

  _showDetails(item) {
    this._listScroll = this._body.scrollTop;
    this._browser.hidden = true;
    this._details.hidden = false;
    this._details.show(item);
    this._body.scrollTop = 0;
    this._backBtn.hidden = false;
    this._closeBtn.hidden = true;
    this._backBtn.focus({ preventScroll: true });
  }

  _showList() {
    if (!this._details || this._details.hidden) return;
    this._details.hidden = true;
    this._browser.hidden = false;
    this._backBtn.hidden = true;
    this._closeBtn.hidden = false;
    this._body.scrollTop = this._listScroll || 0;
  }

  _renderHeader() {
    const hass = this._hass;
    if (!hass || !this._entity) return;
    const player = hass.states[this._entity];
    const tvId = player && player.attributes.tv_entity_id;
    const tv = tvId && hass.states[tvId];
    const on = player && !["off", "standby", "unavailable", "unknown"].includes(player.state);
    this._tvIcon.classList.toggle("on", Boolean(on));
    this._title.textContent =
      (player && player.attributes.friendly_name) || this._browser.providerTitle || "Filme";
    const parts = [];
    if (this._browser.providerTitle) parts.push(this._browser.providerTitle);
    if (tv) parts.push(`${tv.attributes.friendly_name || tvId} ${on ? "an" : "aus"}`);
    else if (!player) parts.push(`Entität ${this._entity} nicht gefunden`);
    this._sub.textContent = parts.join(" · ");
  }

  _openStandard() {
    const entityId = this._entity;
    this.close();
    const target = haRoot();
    if (!target) return;
    target.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId, tvLauncherBypass: true },
        bubbles: true,
        composed: true,
      })
    );
  }
}

function haRoot() {
  return document.querySelector("home-assistant");
}

function isLauncherEntity(hass, entityId) {
  if (!hass || !entityId || !entityId.startsWith("media_player.")) return false;
  const entry = hass.entities && hass.entities[entityId];
  if (entry && entry.platform) return entry.platform === DOMAIN;
  const state = hass.states[entityId];
  return Boolean(state && state.attributes.tv_entity_id);
}

let dialogInstance = null;
function launcherDialog() {
  if (!dialogInstance || !dialogInstance.isConnected) {
    dialogInstance = document.createElement("tv-launcher-dialog");
    document.body.appendChild(dialogInstance);
  }
  return dialogInstance;
}

/*
 * Cards, the entity list and the search all open more-info by firing "hass-more-info",
 * which bubbles up to <home-assistant>. Catch it on the way down (capture phase on window)
 * for TV Launcher entities. Specific views (history, settings) and our own "standard
 * dialog" button pass through.
 */
function onMoreInfo(ev) {
  const detail = ev.detail || {};
  if (detail.tvLauncherBypass || (detail.view && detail.view !== "info")) return;
  const root = haRoot();
  if (!isLauncherEntity(root && root.hass, detail.entityId)) return;
  ev.stopImmediatePropagation();
  launcherDialog().open(detail.entityId);
}

if (!customElements.get("tv-launcher-dialog")) {
  customElements.define("tv-launcher-browser", TvLauncherBrowser);
  customElements.define("tv-launcher-details", TvLauncherDetails);
  customElements.define("tv-launcher-dialog", TvLauncherDialog);
  window.addEventListener("hass-more-info", onMoreInfo, true);
}
