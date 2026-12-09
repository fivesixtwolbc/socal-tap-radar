const BELLFLOWER_COORDS = { lat: 33.8817, lng: -118.1170 };
const NEW_TAP_HOURS = 48;

const state = {
  venues: [],
  lastUpdated: null,
  search: "",
  region: "All",
  style: "All",
  abv: "all",
  houseOnly: false,
  guestOnly: false,
  newlyTappedOnly: false,
  dogFriendlyOnly: false,
  foodOnly: false,
  userCoords: null,
  savedIds: new Set(JSON.parse(localStorage.getItem("saved_venues") || "[]")),
  collapsedIds: new Set()
};

function haversineMiles(lat1, lon1, lat2, lon2) {
  if (lat1 == null || lon1 == null || lat2 == null || lon2 == null) return null;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const R = 3958.8;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function isNewlyTapped(firstSeenIso) {
  if (!firstSeenIso) return false;
  const diffHours = (Date.now() - new Date(firstSeenIso).getTime()) / 36e5;
  return diffHours >= 0 && diffHours <= NEW_TAP_HOURS;
}

function matchesStyle(tap, selectedStyle) {
  if (selectedStyle === "All") return true;
  const tags = tap.style_tags || [tap.normalized_style];
  if (tags.includes(selectedStyle)) return true;

  // Fallback mapping for legacy single-tag JSON entries
  const norm = (tap.normalized_style || "").toLowerCase();
  const raw = `${tap.raw_style || ""} ${tap.notes || ""}`.toLowerCase();
  const abv = parseFloat(tap.abv) || 0;

  if (selectedStyle === "Hoppy") {
    return norm === "wcipa" || norm === "hazy" || /\bipa\b|\bpale ale\b|\bhop/.test(raw);
  }
  if (selectedStyle === "Light & Crispy") {
    return norm === "pilsner / lager" || /\bpils|\blager|\bhelles|\bkolsch|\bkölsch|\bblonde/.test(raw);
  }
  if (selectedStyle === "Dark & Malty") {
    return norm === "stout / dark" && abv < 8.0;
  }
  if (selectedStyle === "Dark & Heavy") {
    return (norm === "stout / dark" && abv >= 8.0) || /\bimperial stout|\bbarrel|\bbarleywine/.test(raw);
  }
  return false;
}

function matchesAbv(tap, abvFilter) {
  if (abvFilter === "all") return true;
  const val = parseFloat(tap.abv);
  if (Number.isNaN(val)) return false;
  if (abvFilter === "session") return val < 5.5;
  if (abvFilter === "standard") return val >= 5.5 && val < 8.0;
  if (abvFilter === "heavy") return val >= 8.0;
  return true;
}

function updateBadgeCount() {
  let count = 0;
  if (state.abv !== "all") count++;
  if (state.houseOnly) count++;
  if (state.guestOnly) count++;
  if (state.newlyTappedOnly) count++;
  if (state.dogFriendlyOnly) count++;
  if (state.foodOnly) count++;

  const badge = document.getElementById("filter-badge");
  badge.textContent = count;
  badge.classList.toggle("hidden", count === 0);
}

function render() {
  updateBadgeCount();
  const container = document.getElementById("venue-list");
  const origin = state.userCoords || BELLFLOWER_COORDS;
  const query = state.search.trim().toLowerCase();

  const processed = state.venues
    .filter((v) => {
      if (state.region === "Saved" && !state.savedIds.has(v.id)) return false;
      if (state.region !== "All" && state.region !== "Saved" && v.region !== state.region) return false;
      if (state.dogFriendlyOnly && !v.dog_friendly) return false;
      if (state.foodOnly && !v.has_food) return false;
      return true;
    })
    .map((v) => {
      const dist = haversineMiles(origin.lat, origin.lng, v.lat, v.lng);
      const filteredTaps = (v.taps || []).filter((tap) => {
        if (!matchesStyle(tap, state.style)) return false;
        if (!matchesAbv(tap, state.abv)) return false;
        if (state.houseOnly && tap.is_guest) return false;
        if (state.guestOnly && !tap.is_guest) return false;
        if (state.newlyTappedOnly && !isNewlyTapped(tap.first_seen)) return false;

        if (query) {
          const hay = `${tap.beer} ${tap.brewery} ${tap.raw_style} ${tap.notes} ${v.name} ${v.branch}`.toLowerCase();
          if (!hay.includes(query)) return false;
        }
        return true;
      });

      return { ...v, dist, filteredTaps };
    })
    .filter((v) => {
      // Hide venues with 0 matching taps when a beer filter or search is active
      const hasBeerFilter =
        query ||
        state.style !== "All" ||
        state.abv !== "all" ||
        state.houseOnly ||
        state.guestOnly ||
        state.newlyTappedOnly;
      return hasBeerFilter ? v.filteredTaps.length > 0 : true;
    })
    .sort((a, b) => {
      if (a.dist != null && b.dist != null) return a.dist - b.dist;
      if (a.dist != null) return -1;
      if (b.dist != null) return 1;
      return a.name.localeCompare(b.name);
    });

  if (!processed.length) {
    container.innerHTML = `<div class="empty-state">No matching taps or venues found. Try clearing a filter.</div>`;
    return;
  }

  container.innerHTML = processed
    .map((v) => {
      const isSaved = state.savedIds.has(v.id);
      const isCollapsed = state.collapsedIds.has(v.id);
      const mapsHref = v.maps_url || `https://maps.google.com/?q=${encodeURIComponent(`${v.name} ${v.branch}`)}`;
      const distLabel = v.dist != null ? `${v.dist.toFixed(1)} mi` : v.region;

      const tapRowsHtml = v.filteredTaps.length
        ? v.filteredTaps
            .map((t) => {
              const isNew = isNewlyTapped(t.first_seen);
              const guestBadge = t.is_guest ? ` · Guest (${t.brewery})` : "";
              const newBadge = isNew ? `🆕 ` : "";
              return `
                <div class="tap-row">
                  <div>
                    <div class="tap-name">${newBadge}${t.beer}</div>
                    <div class="tap-sub">${t.raw_style || t.normalized_style}${guestBadge}</div>
                  </div>
                  <div class="tap-right">
                    <span class="style-tag">${t.normalized_style || "Beer"}</span>
                    ${t.abv != null && t.abv !== "" ? `<span class="abv-text">${t.abv}%</span>` : ""}
                  </div>
                </div>
              `;
            })
            .join("")
        : `<div class="tap-sub" style="padding: 8px 0;">No live taps scraped yet (${v.status}).</div>`;

      return `
        <article class="venue-card">
          <div class="venue-header" data-toggle-card="${v.id}">
            <div>
              <h2 class="venue-title">${v.name}${v.branch ? ` – ${v.branch}` : ""}</h2>
              <div class="venue-meta">
                <span class="meta-chip">${distLabel}</span>
                <span class="meta-chip">${v.filteredTaps.length} taps</span>
                ${v.dog_friendly ? `<span class="meta-chip">🐕 Dog OK</span>` : ""}
                ${v.has_food ? `<span class="meta-chip">🍔 Food</span>` : ""}
              </div>
            </div>
            <div class="venue-controls">
              <button class="star-btn ${isSaved ? "saved" : ""}" data-star="${v.id}" aria-label="Save Venue">
                ${isSaved ? "★" : "☆"}
              </button>
              <a class="maps-link" href="${mapsHref}" target="_blank" rel="noopener">Maps</a>
            </div>
          </div>
          <div class="tap-table ${isCollapsed ? "hidden" : ""}">
            ${tapRowsHtml}
          </div>
        </article>
      `;
    })
    .join("");
}

async function loadTaplists(bustCache = false) {
  const statusEl = document.getElementById("sync-status");
  try {
    const url = bustCache ? `./data/taplist.json?t=${Date.now()}` : "./data/taplist.json";
    const res = await fetch(url);
    const data = await res.json();
    state.venues = data.venues || [];
    state.lastUpdated = data.last_updated;

    if (state.lastUpdated) {
      const mins = Math.max(1, Math.round((Date.now() - new Date(state.lastUpdated).getTime()) / 60000));
      const rel = mins < 60 ? `${mins}m ago` : `${Math.round(mins / 60)}h ago`;
      statusEl.textContent = `Updated ${rel} · ${state.venues.length} venues`;
    } else {
      statusEl.textContent = `${state.venues.length} venues loaded`;
    }
    render();
  } catch (err) {
    statusEl.textContent = "Offline or taplist.json unavailable";
  }
}

document.getElementById("search-input").addEventListener("input", (e) => {
  state.search = e.target.value;
  render();
});

document.getElementById("drawer-toggle").addEventListener("click", () => {
  document.getElementById("filter-drawer").classList.toggle("hidden");
});

document.getElementById("region-pills").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-region]");
  if (!btn) return;
  document.querySelectorAll("#region-pills .pill").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  state.region = btn.dataset.region;
  render();
});

document.getElementById("style-pills").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-style]");
  if (!btn) return;
  document.querySelectorAll("#style-pills .pill").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  state.style = btn.dataset.style;
  render();
});

document.getElementById("abv-pills").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-abv]");
  if (!btn) return;
  document.querySelectorAll("#abv-pills .pill").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  state.abv = btn.dataset.abv;
  render();
});

function bindToggle(id, key) {
  document.getElementById(id).addEventListener("click", (e) => {
    state[key] = !state[key];
    e.currentTarget.classList.toggle("active", state[key]);
    render();
  });
}

bindToggle("toggle-house", "houseOnly");
bindToggle("toggle-guest", "guestOnly");
bindToggle("toggle-new", "newlyTappedOnly");
bindToggle("toggle-dog", "dogFriendlyOnly");
bindToggle("toggle-food", "foodOnly");

document.getElementById("reset-filters").addEventListener("click", () => {
  state.search = "";
  state.region = "All";
  state.style = "All";
  state.abv = "all";
  state.houseOnly = false;
  state.guestOnly = false;
  state.newlyTappedOnly = false;
  state.dogFriendlyOnly = false;
  state.foodOnly = false;

  document.getElementById("search-input").value = "";
  document.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
  document.querySelector('#region-pills [data-region="All"]').classList.add("active");
  document.querySelector('#style-pills [data-style="All"]').classList.add("active");
  document.querySelector('#abv-pills [data-abv="all"]').classList.add("active");
  render();
});

document.getElementById("gps-btn").addEventListener("click", (e) => {
  const btn = e.currentTarget;
  if (state.userCoords) {
    state.userCoords = null;
    btn.textContent = "📍 Bellflower";
    btn.classList.remove("active-gps");
    render();
    return;
  }
  if (!navigator.geolocation) return;
  btn.textContent = "Locating...";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      state.userCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      btn.textContent = "📍 Near Me";
      btn.classList.add("active-gps");
      render();
    },
    () => {
      btn.textContent = "📍 Bellflower";
    }
  );
});

document.getElementById("reload-btn").addEventListener("click", () => loadTaplists(true));

document.getElementById("venue-list").addEventListener("click", (e) => {
  if (e.target.closest(".maps-link")) return;

  const starBtn = e.target.closest("[data-star]");
  if (starBtn) {
    const id = starBtn.dataset.star;
    if (state.savedIds.has(id)) state.savedIds.delete(id);
    else state.savedIds.add(id);
    localStorage.setItem("saved_venues", JSON.stringify([...state.savedIds]));
    render();
    return;
  }

  const header = e.target.closest("[data-toggle-card]");
  if (header) {
    const id = header.dataset.toggleCard;
    if (state.collapsedIds.has(id)) state.collapsedIds.delete(id);
    else state.collapsedIds.add(id);
    render();
  }
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").catch(() => {});
}

loadTaplists();
