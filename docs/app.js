const DATA_URL = "data/taplist.json";
const SAVED_KEY = "socal_tap_radar_saved_v1";
const BELLFLOWER = { lat: 33.8803, lng: -118.1170 };
const NEW_WINDOW_MS = 48 * 60 * 60 * 1000;

const state = {
  data: null,
  query: "",
  region: "Long Beach",
  venueId: "All",
  style: "All",
  abv: "all",
  savedOnly: false,
  sortBy: "distance",
  origin: { ...BELLFLOWER, label: "Bellflower" },
  toggles: {
    newOnly: false,
    houseOnly: false,
    guestOnly: false,
    dogOnly: false,
    foodOnly: false,
  },
  savedIds: new Set(loadSavedIds()),
  collapsedIds: new Set(),
};

function loadSavedIds() {
  try {
    const raw = JSON.parse(localStorage.getItem(SAVED_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function persistSavedIds() {
  try {
    localStorage.setItem(SAVED_KEY, JSON.stringify([...state.savedIds]));
  } catch {
    // Ignore storage quota errors
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function haversineMiles(lat1, lng1, lat2, lng2) {
  if ([lat1, lng1, lat2, lng2].some((v) => typeof v !== "number" || Number.isNaN(v))) {
    return null;
  }
  const toRad = (d) => (d * Math.PI) / 180;
  const R = 3958.8;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function isNewlyTapped(firstSeen) {
  if (!firstSeen) return false;
  const ts = Date.parse(firstSeen);
  if (Number.isNaN(ts)) return false;
  return Date.now() - ts <= NEW_WINDOW_MS;
}

function cleanDisplayBeer(name) {
  return String(name || "")
    .replace(/^\*+\s*/, "")
    .replace(/\s+NEW$/i, "")
    .trim();
}

function cleanDisplayStyle(style) {
  return String(style || "")
    .replace(/\s*-\s*$/, "")
    .replace(/^\s*-\s*/, "")
    .trim();
}

function formatAbv(abv) {
  if (abv === null || abv === undefined || abv === "") return "";
  const num = Number(abv);
  if (Number.isFinite(num) && num > 0) {
    return `${num.toFixed(1).replace(/\.0$/, "")}% ABV`;
  }
  const str = String(abv).trim();
  if (!str) return "";
  return /abv/i.test(str) ? str : `${str}% ABV`;
}

function formatPrice(price) {
  if (price === null || price === undefined) return "";
  const clean = String(price).trim();
  if (!clean) return "";
  return clean.startsWith("$") ? clean : `$${clean}`;
}

function matchesAbvFilter(abv, filterKey) {
  if (filterKey === "all") return true;
  const num = Number(abv);
  if (!Number.isFinite(num) || num <= 0) return false;
  if (filterKey === "under55") return num < 5.5;
  if (filterKey === "55to79") return num >= 5.5 && num <= 7.9;
  if (filterKey === "80plus") return num >= 8.0;
  return true;
}

function matchesTapFilters(tap, venue) {
  if (state.style !== "All") {
    const tags = Array.isArray(tap.style_tags) ? tap.style_tags : [];
    const primary = tap.normalized_style || "";
    if (!tags.includes(state.style) && primary !== state.style) return false;
  }

  if (!matchesAbvFilter(tap.abv, state.abv)) return false;

  if (state.toggles.newOnly && !isNewlyTapped(tap.first_seen)) return false;

  const isGuest = Boolean(tap.is_guest || venue.is_taproom_only);
  if (state.toggles.houseOnly && isGuest) return false;
  if (state.toggles.guestOnly && !isGuest) return false;

  if (state.query) {
    const q = state.query.toLowerCase();
    const haystack = [
      tap.beer,
      tap.brewery,
      tap.raw_style,
      tap.normalized_style,
      ...(Array.isArray(tap.style_tags) ? tap.style_tags : []),
      tap.notes,
      tap.description,
      venue.name,
      venue.branch,
      venue.region,
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    if (!haystack.includes(q)) return false;
  }

  return true;
}

function populateVenueDropdown() {
  const select = document.getElementById("venue-select");
  if (!select || !state.data || !Array.isArray(state.data.venues)) return;

  const currentVal = state.venueId;
  const sortedVenues = [...state.data.venues].sort((a, b) =>
    `${a.name} ${a.branch || ""}`.localeCompare(`${b.name} ${b.branch || ""}`)
  );

  select.innerHTML = `<option value="All">All Venues</option>`;
  for (const v of sortedVenues) {
    if (state.region !== "All" && v.region !== state.region) continue;
    const label = v.branch ? `${v.name} – ${v.branch}` : v.name;
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = label;
    select.appendChild(opt);
  }

  const validValues = new Set([...select.options].map((o) => o.value));
  state.venueId = validValues.has(currentVal) ? currentVal : "All";
  select.value = state.venueId;
}

function renderTapRow(tap, venue) {
  const beerName = cleanDisplayBeer(tap.beer);
  if (!beerName) return "";

  const breweryName = (tap.brewery || "").trim();
  const showBrewery =
    breweryName && breweryName.toLowerCase() !== beerName.toLowerCase();

  const titleLine = showBrewery
    ? `${escapeHtml(beerName)} <span class="tap-dash">-</span> <span class="tap-brewery">${escapeHtml(breweryName)}</span>`
    : escapeHtml(beerName);

  const styleText = cleanDisplayStyle(tap.raw_style || tap.normalized_style || "");
  const abvText = formatAbv(tap.abv);
  const metaParts = [styleText, abvText].filter(Boolean);
  const metaLine = metaParts.length
    ? `<div class="tap-meta">${metaParts.map(escapeHtml).join(' <span class="tap-sep">·</span> ')}</div>`
    : "";

  const descRaw = (tap.description || tap.notes || "").trim();
  const cleanDesc =
    descRaw && descRaw.toLowerCase() !== styleText.toLowerCase() ? descRaw : "";
  const descLine = cleanDesc
    ? `<div class="tap-desc">${escapeHtml(cleanDesc)}</div>`
    : "";

  const priceText = formatPrice(tap.price);
  const priceLine = priceText
    ? `<div class="tap-price">${escapeHtml(priceText)}</div>`
    : "";

  const newBadge = isNewlyTapped(tap.first_seen)
    ? `<span class="tap-new-pill">NEW</span>`
    : "";

  return `
    <li class="tap-board-row">
      <div class="tap-board-main">
        <div class="tap-title-line">${titleLine}${newBadge}</div>
        ${metaLine}
        ${descLine}
      </div>
      ${priceLine}
    </li>
  `;
}

function renderVenueCard(venue, filteredTaps, distanceMiles, forceExpanded = false) {
  const isSaved = state.savedIds.has(venue.id);
  const isExpanded = forceExpanded || !state.collapsedIds.has(venue.id);
  const branchLabel = venue.branch ? ` – ${venue.branch}` : "";
  const distText =
    typeof distanceMiles === "number" ? `${distanceMiles.toFixed(1)} mi` : "";
  const tapCountText = `${filteredTaps.length} ${
    filteredTaps.length === 1 ? "tap" : "taps"
  }`;
  const subParts = [distText, tapCountText, venue.region].filter(Boolean);

  const mapsUrl =
    venue.maps_url ||
    (typeof venue.lat === "number" && typeof venue.lng === "number"
      ? `https://maps.google.com/?q=${venue.lat},${venue.lng}`
      : "");

  const perks = [];
  if (venue.dog_friendly) perks.push(`<span class="perk-tag">🐕 Dog OK</span>`);
  if (venue.has_food) perks.push(`<span class="perk-tag">🍔 Food</span>`);

  let bodyHtml = "";
  if (isExpanded) {
    const rowsHtml = filteredTaps.map((t) => renderTapRow(t, venue)).filter(Boolean).join("");
    bodyHtml = rowsHtml
      ? `<ul class="tap-board-list">${rowsHtml}</ul>`
      : `<p class="empty-state">No matching taps (${escapeHtml(venue.status || "empty")}).</p>`;
  }

  return `
    <article class="venue-card" data-venue-id="${escapeHtml(venue.id)}">
      <div class="venue-header">
        <div>
          <button
            type="button"
            class="venue-toggle-btn"
            data-toggle-venue="${escapeHtml(venue.id)}"
            aria-expanded="${isExpanded ? "true" : "false"}"
          >
            <h2 class="venue-title">${escapeHtml(venue.name)}${escapeHtml(branchLabel)}</h2>
            <span class="venue-chevron" aria-hidden="true">${isExpanded ? "▾" : "▸"}</span>
          </button>
          <div class="venue-sub">${subParts.map(escapeHtml).join(" · ")}</div>
        </div>
        <div class="venue-actions">
          <button
            type="button"
            class="chip-btn save-btn ${isSaved ? "saved" : ""}"
            data-id="${escapeHtml(venue.id)}"
            aria-label="Save venue"
          >${isSaved ? "★" : "☆"}</button>
          ${
            mapsUrl
              ? `<a class="chip-btn" href="${escapeHtml(mapsUrl)}" target="_blank" rel="noopener">Maps</a>`
              : ""
          }
        </div>
      </div>
      ${perks.length ? `<div class="venue-perks">${perks.join("")}</div>` : ""}
      ${bodyHtml}
    </article>
  `;
}

function render() {
  populateVenueDropdown();

  const listEl = document.getElementById("venue-list");
  const statusEl = document.getElementById("status-bar");
  if (!listEl) return;

  if (!state.data || !Array.isArray(state.data.venues)) {
    listEl.innerHTML = `<p class="empty-state">No tap list data loaded yet.</p>`;
    return;
  }

  const hasTapFilter =
    state.style !== "All" ||
    state.abv !== "all" ||
    state.toggles.newOnly ||
    state.toggles.houseOnly ||
    state.toggles.guestOnly ||
    Boolean(state.query.trim());

  const forceExpanded =
    state.venueId !== "All" || Boolean(state.query.trim()) || hasTapFilter;

  const enriched = state.data.venues
    .filter((v) => {
      if (state.venueId !== "All" && v.id !== state.venueId) return false;
      if (state.region !== "All" && v.region !== state.region) return false;
      if (state.savedOnly && !state.savedIds.has(v.id)) return false;
      if (state.toggles.dogOnly && !v.dog_friendly) return false;
      if (state.toggles.foodOnly && !v.has_food) return false;
      return true;
    })
    .map((v) => {
      const taps = Array.isArray(v.taps) ? v.taps : [];
      const matchingTaps = taps.filter((t) => matchesTapFilters(t, v));
      const dist = haversineMiles(state.origin.lat, state.origin.lng, v.lat, v.lng);
      return { venue: v, matchingTaps, dist };
    })
    .filter((entry) => {
      if (!hasTapFilter) return true;
      const q = state.query.trim().toLowerCase();
      const venueMatch =
        q &&
        `${entry.venue.name} ${entry.venue.branch || ""} ${entry.venue.region || ""}`
          .toLowerCase()
          .includes(q);
      return entry.matchingTaps.length > 0 || venueMatch;
    });

  enriched.sort((a, b) => {
    if (state.sortBy === "name") {
      return `${a.venue.name} ${a.venue.branch || ""}`.localeCompare(
        `${b.venue.name} ${b.venue.branch || ""}`
      );
    }
    if (state.sortBy === "taps") {
      return b.matchingTaps.length - a.matchingTaps.length;
    }
    const da = typeof a.dist === "number" ? a.dist : Number.POSITIVE_INFINITY;
    const db = typeof b.dist === "number" ? b.dist : Number.POSITIVE_INFINITY;
    return da - db;
  });

  listEl.innerHTML = enriched.length
    ? enriched
        .map((e) => renderVenueCard(e.venue, e.matchingTaps, e.dist, forceExpanded))
        .join("")
    : `<p class="empty-state">No venues or taps match your current filters.</p>`;

  if (statusEl) {
    const updatedLabel = state.data.last_updated
      ? `Updated ${new Date(state.data.last_updated).toLocaleTimeString([], {
          hour: "numeric",
          minute: "2-digit",
        })}`
      : "Tap list ready";
    statusEl.textContent = `${updatedLabel} · ${enriched.length} venues · From ${state.origin.label}`;
  }
}

async function loadTaplist(forceNetwork = false) {
  const statusEl = document.getElementById("status-bar");
  if (statusEl) statusEl.textContent = "Syncing tap lists...";
  try {
    const url = forceNetwork ? `${DATA_URL}?t=${Date.now()}` : DATA_URL;
    const resp = await fetch(url, { cache: forceNetwork ? "no-store" : "default" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    state.data = await resp.json();
    render();
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = `Offline or taplist.json unavailable (${err.message})`;
    }
  }
}

function bindEvents() {
  const searchInput = document.getElementById("search-input");
  const clearBtn = document.getElementById("clear-search-btn");

  searchInput?.addEventListener("input", (e) => {
    state.query = e.target.value;
    if (clearBtn) clearBtn.hidden = !state.query;
    render();
  });

  clearBtn?.addEventListener("click", () => {
    if (searchInput) searchInput.value = "";
    state.query = "";
    clearBtn.hidden = true;
    render();
  });

  document.querySelectorAll("#region-pills .pill[data-region]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document
        .querySelectorAll("#region-pills .pill[data-region]")
        .forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.region = btn.dataset.region;
      render();
    });
  });

  document.getElementById("venue-select")?.addEventListener("change", (e) => {
    state.venueId = e.target.value;
    render();
  });

  const savedPill = document.getElementById("saved-pill");
  savedPill?.addEventListener("click", () => {
    state.savedOnly = !state.savedOnly;
    savedPill.classList.toggle("active", state.savedOnly);
    render();
  });

  document.getElementById("toggle-filters-btn")?.addEventListener("click", () => {
    const drawer = document.getElementById("filter-drawer");
    if (drawer) drawer.hidden = !drawer.hidden;
  });

  document.querySelectorAll("#style-pills .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#style-pills .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.style = btn.dataset.style;
      render();
    });
  });

  document.querySelectorAll("#abv-pills .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#abv-pills .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.abv = btn.dataset.abv;
      render();
    });
  });

  document.querySelectorAll("[data-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.toggle;
      state.toggles[key] = !state.toggles[key];
      btn.classList.toggle("active", state.toggles[key]);
      render();
    });
  });

  document.getElementById("sort-select")?.addEventListener("change", (e) => {
    state.sortBy = e.target.value;
    render();
  });

  document.getElementById("reset-filters-btn")?.addEventListener("click", () => {
    state.query = "";
    if (searchInput) searchInput.value = "";
    if (clearBtn) clearBtn.hidden = true;
    state.region = "Long Beach";
    state.venueId = "All";
    state.style = "All";
    state.abv = "all";
    state.savedOnly = false;
    state.sortBy = "distance";
    state.collapsedIds.clear();
    Object.keys(state.toggles).forEach((k) => {
      state.toggles[k] = false;
    });

    document.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
    document.querySelector('#region-pills .pill[data-region="Long Beach"]')?.classList.add("active");
    document.querySelector('#style-pills .pill[data-style="All"]')?.classList.add("active");
    document.querySelector('#abv-pills .pill[data-abv="all"]')?.classList.add("active");
    const venueSel = document.getElementById("venue-select");
    if (venueSel) venueSel.value = "All";
    const sortSel = document.getElementById("sort-select");
    if (sortSel) sortSel.value = "distance";
    render();
  });

  document.getElementById("refresh-btn")?.addEventListener("click", () => {
    loadTaplist(true);
  });

  document.getElementById("gps-btn")?.addEventListener("click", () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        state.origin = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          label: "Current GPS",
        };
        render();
      },
      () => {
        state.origin = { ...BELLFLOWER, label: "Bellflower" };
        render();
      }
    );
  });

  document.getElementById("venue-list")?.addEventListener("click", (e) => {
    const toggleBtn = e.target.closest("[data-toggle-venue]");
    if (toggleBtn) {
      const id = toggleBtn.dataset.toggleVenue;
      if (!id) return;
      if (state.collapsedIds.has(id)) {
        state.collapsedIds.delete(id);
      } else {
        state.collapsedIds.add(id);
      }
      render();
      return;
    }

    const saveBtn = e.target.closest(".save-btn");
    if (!saveBtn) return;
    const id = saveBtn.dataset.id;
    if (!id) return;
    if (state.savedIds.has(id)) {
      state.savedIds.delete(id);
    } else {
      state.savedIds.add(id);
    }
    persistSavedIds();
    render();
  });
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  });
}

bindEvents();
loadTaplist(false);
