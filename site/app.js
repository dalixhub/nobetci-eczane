// Her şehrin verisi data/<slug>.json'da. Nöbetin bittiği saat (nobet_degisim) JSON'dan gelir
// (boşsa liste gece yarısı değişir);
// o saatten önce dünün listesi geçerlidir.
const CITIES = [
  { slug: "ankara", name: "Ankara", center: [39.93, 32.85] },
  { slug: "izmir", name: "İzmir", center: [38.42, 27.14] },
  { slug: "gaziantep", name: "Gaziantep", center: [37.066, 37.383] },
];
const NEAR_COUNT = 3;
const FAR_KM = 50; // en yakın eczane bundan uzaksa kullanıcı başka şehirde sayılır
const CITY_KEY = "nobetci-eczane:city";

const els = {
  city: document.getElementById("city"),
  district: document.getElementById("district"),
  locate: document.getElementById("locate"),
  locateLabel: document.getElementById("locate-label"),
  status: document.getElementById("status"),
  list: document.getElementById("list"),
  updated: document.getElementById("updated"),
  source: document.getElementById("source"),
};

const state = {
  city: null,
  cityChosen: false, // kullanıcı şehri kendisi seçtiyse konuma göre değiştirme
  data: null,
  day: null,
  district: "",
  user: null, // [lat, lng]
  geoError: null,
  selected: null,
};

const map = L.map("map", { zoomControl: true }).setView(CITIES[0].center, 11);
map.attributionControl.setPrefix(false);
// OpenStreetMap atfı lisans (ODbL) gereği zorunlu; kaldırılamaz.
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',
}).addTo(map);
const pinLayer = L.layerGroup().addTo(map);
let userMarker = null;
let markers = [];

// ---------- yardımcılar ----------

const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const trCollator = new Intl.Collator("tr");
const isMobile = matchMedia("(max-width: 760px)");

// İstanbul saatine göre şimdiki tarih ve dakika. Test için ?saat=2026-12-04T03:00 verilebilir.
function istanbulNow() {
  const override = new URLSearchParams(location.search).get("saat");
  if (override) {
    const [date, time = "12:00"] = override.split("T");
    const [h, m] = time.split(":").map(Number);
    return { date, minutes: h * 60 + m };
  }
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Istanbul",
      year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(new Date()).map((p) => [p.type, p.value])
  );
  return { date: `${parts.year}-${parts.month}-${parts.day}`, minutes: +parts.hour * 60 + +parts.minute };
}

function shiftDate(iso, days) {
  const d = new Date(iso + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function pickActiveDay(keys) {
  const now = istanbulNow();
  const [h = 0, m = 0] = (state.data.nobet_degisim || "").split(":").filter(Boolean).map(Number);
  const cutoff = h * 60 + m;
  const target = now.minutes < cutoff ? shiftDate(now.date, -1) : now.date;
  if (keys.includes(target)) return target;
  const earlier = keys.filter((k) => k <= target);
  return earlier.length ? earlier[earlier.length - 1] : keys[keys.length - 1];
}

function formatDay(iso, opts = { day: "numeric", month: "short", weekday: "short" }) {
  return new Date(iso + "T12:00:00Z").toLocaleDateString("tr-TR", { ...opts, timeZone: "UTC" });
}

function distanceKm([lat1, lng1], [lat2, lng2]) {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLng = (lng2 - lng1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.sqrt(a));
}

function formatDistance(km) {
  return km < 1 ? `${Math.round(km * 100) * 10} m` : `${km.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} km`;
}

function formatPhone(p) {
  return p.length === 11 ? `${p.slice(0, 4)} ${p.slice(4, 7)} ${p.slice(7, 9)} ${p.slice(9)}` : p;
}

// Konumu yaklaşık olan eczanelerde yol tarifi koordinat yerine ad + adresle aranır.
function actionsHtml(p) {
  const destination = p.approx ? encodeURIComponent(`${p.name}, ${p.address}, ${p.district}, ${state.data.city}`) : `${p.lat},${p.lng}`;
  const dir = `https://www.google.com/maps/dir/?api=1&destination=${destination}`;
  return `<div class="actions">
    <a class="primary" href="${dir}" target="_blank" rel="noopener">Yol tarifi</a>
    ${p.phone ? `<a href="tel:${esc(p.phone)}">Ara<span class="phone-num"> · ${esc(formatPhone(p.phone))}</span></a>` : ""}
  </div>`;
}

const distanceLabel = (p) => (p.approx ? "~" : "") + formatDistance(p.km);
const approxHtml = (p) => (p.approx ? `<p class="item-approx">Konum yaklaşık (ilçe merkezi). Yol tarifi adresle aranır.</p>` : "");

// ---------- veri ----------

function currentPharmacies() {
  const all = (state.data.days[state.day] || []).filter((p) => p.lat != null);
  const filtered = state.district ? all.filter((p) => p.district === state.district) : all;

  const rows = filtered.map((p, i) => ({ ...p, id: `${state.day}-${i}-${p.name}`, km: state.user ? distanceKm(state.user, [p.lat, p.lng]) : null }));
  if (state.user) rows.sort((a, b) => a.km - b.km);
  else rows.sort((a, b) => trCollator.compare(a.district, b.district) || trCollator.compare(a.name, b.name));
  rows.forEach((r, i) => (r.rank = state.user && i < NEAR_COUNT && r.km < FAR_KM ? i + 1 : null));
  return rows;
}

// ---------- çizim ----------

function renderDistricts() {
  const counts = {};
  for (const p of state.data.days[state.day] || []) counts[p.district] = (counts[p.district] || 0) + 1;
  const names = Object.keys(counts).sort(trCollator.compare);
  if (state.district && !counts[state.district]) state.district = "";
  els.district.innerHTML =
    `<option value="">Tüm bölgeler</option>` +
    names.map((n) => `<option value="${esc(n)}"${n === state.district ? " selected" : ""}>${esc(n)} (${counts[n]})</option>`).join("");
}

function renderStatus(rows) {
  const day = formatDay(state.day, { day: "numeric", month: "long", weekday: "long" });
  const until = state.data.nobet_degisim
    ? ` (${formatDay(shiftDate(state.day, 1), { day: "numeric", month: "long" })} ${state.data.nobet_degisim}'a kadar)`
    : "";
  els.status.innerHTML =
    `<strong>${esc(day)}</strong>${esc(until)} · ${rows.length} nöbetçi eczane` +
    (state.geoError ? `<br><span class="warn">${esc(state.geoError)}</span>` : "");
}

function render({ fit = false, animate = true } = {}) {
  if (!state.data) return;
  const rows = currentPharmacies();
  renderStatus(rows);

  pinLayer.clearLayers();
  const popupOptions = isMobile.matches ? { maxWidth: 230, autoPanPadding: [10, 10] } : { maxWidth: 300 };
  markers = rows.map((p) => {
    const icon = L.divIcon({
      className: "",
      html: `<div class="pin${p.rank ? " near" : ""}${p.approx ? " approx" : ""}"><span>${p.rank || (p.approx ? "~" : "E")}</span></div>`,
      iconSize: [28, 28],
      iconAnchor: [14, 28],
      popupAnchor: [0, -26],
    });
    const m = L.marker([p.lat, p.lng], { icon, title: p.name, zIndexOffset: p.rank ? 1000 - p.rank : 0 })
      .bindPopup(
        `<strong class="item-name">${esc(p.name)}</strong>
         <div class="item-district">${esc(p.district)}${p.km != null ? ` · ${distanceLabel(p)}` : ""}</div>
         ${approxHtml(p)}
         <p class="item-addr">${esc(p.address)}</p>
         ${p.note ? `<p class="item-note">${esc(p.note)}</p>` : ""}
         ${actionsHtml(p)}`,
        popupOptions
      )
      .on("click", () => select(p.id, { fromMap: true }));
    m.pharmacyId = p.id;
    return m.addTo(pinLayer);
  });

  els.list.innerHTML = rows.length
    ? rows
        .map(
          (p) => `<li class="item${p.rank ? " near" : ""}${p.id === state.selected ? " selected" : ""}" data-id="${esc(p.id)}">
        <div class="item-top">
          <span class="item-name">${p.rank ? `${p.rank}. ` : ""}${esc(p.name)}</span>
          ${p.km != null ? `<span class="item-dist">${distanceLabel(p)}</span>` : ""}
        </div>
        <div class="item-district">${esc(p.district)}</div>
        ${approxHtml(p)}
        <p class="item-addr">${esc(p.address)}</p>
        ${p.note ? `<p class="item-note">${esc(p.note)}</p>` : ""}
        ${actionsHtml(p)}
      </li>`
        )
        .join("")
    : `<li class="empty">Bu seçim için nöbetçi eczane bulunamadı.</li>`;

  if (fit) fitView(rows, animate);
}

function fitView(rows, animate) {
  if (!rows.length) return;
  let points = rows.map((p) => [p.lat, p.lng]);
  const userNearby = state.user && rows[0].km < FAR_KM;
  // Konum varken ve ilçe seçili değilken kullanıcıyı ve en yakınları göster.
  if (userNearby && !state.district) points = [state.user, ...rows.slice(0, NEAR_COUNT).map((p) => [p.lat, p.lng])];
  else if (userNearby) points.push(state.user);
  map.fitBounds(points, { padding: [40, 40], maxZoom: 15, animate });
}

function select(id, { fromMap = false } = {}) {
  state.selected = id;
  for (const li of els.list.querySelectorAll(".item")) li.classList.toggle("selected", li.dataset.id === id);
  const li = els.list.querySelector(`.item[data-id="${CSS.escape(id)}"]`);
  if (fromMap) {
    li?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  } else {
    const m = markers.find((x) => x.pharmacyId === id);
    if (m) {
      map.setView(m.getLatLng(), Math.max(map.getZoom(), 15));
      m.openPopup();
    }
  }
}

// ---------- konum ----------

function setLocateButton(label, { busy = false } = {}) {
  els.locateLabel.textContent = label;
  els.locate.disabled = busy;
}

// Konum izni yalnızca kullanıcı butona basınca istenir.
function locate() {
  if (!("geolocation" in navigator)) {
    state.geoError = "Tarayıcınız konum özelliğini desteklemiyor.";
    if (state.data) render();
    return;
  }
  setLocateButton("Konum alınıyor…", { busy: true });
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      state.user = [pos.coords.latitude, pos.coords.longitude];
      state.geoError = null;
      setLocateButton("Konumumu güncelle");
      els.locate.classList.add("active");
      if (userMarker) userMarker.setLatLng(state.user);
      else
        userMarker = L.marker(state.user, {
          icon: L.divIcon({ className: "", html: '<div class="me"></div>', iconSize: [18, 18], iconAnchor: [9, 9] }),
          zIndexOffset: 2000,
          title: "Konumunuz",
        }).addTo(map);
      const nearest = nearestCity(state.user);
      if (!state.cityChosen && nearest !== state.city) loadCity(nearest);
      else render({ fit: true });
    },
    (err) => {
      setLocateButton(state.user ? "Konumumu güncelle" : "En yakın eczaneleri göster");
      state.geoError =
        err.code === err.PERMISSION_DENIED
          ? "Konum izni verilmedi. Tarayıcı ayarlarından bu siteye konum izni verip tekrar deneyin."
          : "Konum alınamadı, lütfen tekrar deneyin.";
      render();
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
  );
}

function nearestCity(point) {
  return CITIES.reduce((a, b) => (distanceKm(point, a.center) <= distanceKm(point, b.center) ? a : b)).slug;
}

// ---------- şehir ----------

function loadCity(slug, { animate = true } = {}) {
  const city = CITIES.find((c) => c.slug === slug) || CITIES[0];
  state.city = city.slug;
  els.city.value = city.slug;
  history.replaceState(null, "", `#${city.slug}`);
  document.title = `Nöbetçi Eczane Haritası · ${city.name}`;

  return fetch(`data/${city.slug}.json`, { cache: "no-cache" })
    .then((r) => {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    })
    .then((data) => {
      if (state.city !== city.slug) return; // bu arada başka şehir seçildi
      state.data = data;
      state.day = pickActiveDay(Object.keys(data.days).sort());
      state.district = "";
      state.selected = null;
      els.source.href = data.source;
      els.source.textContent = data.source_name;
      els.updated.textContent =
        "Güncelleme: " +
        new Date(data.updated_at).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      renderDistricts();
      render({ fit: true, animate });
    })
    .catch(() => {
      els.status.textContent = "Veri yüklenemedi. Lütfen sayfayı yenileyin.";
      els.status.classList.add("warn");
    });
}

// ---------- olaylar ----------

els.city.addEventListener("change", () => {
  state.cityChosen = true;
  try {
    localStorage.setItem(CITY_KEY, els.city.value);
  } catch {}
  loadCity(els.city.value);
});

els.district.addEventListener("change", () => {
  state.district = els.district.value;
  state.selected = null;
  render({ fit: true });
});

els.locate.addEventListener("click", locate);

els.list.addEventListener("click", (e) => {
  if (e.target.closest("a")) return;
  const li = e.target.closest(".item");
  if (li) select(li.dataset.id);
});

// ---------- başlat ----------

els.city.innerHTML = CITIES.map((c) => `<option value="${c.slug}">${esc(c.name)}</option>`).join("");

let initialCity = location.hash.slice(1);
if (!CITIES.some((c) => c.slug === initialCity)) {
  try {
    initialCity = localStorage.getItem(CITY_KEY);
  } catch {
    initialCity = null;
  }
}
state.cityChosen = CITIES.some((c) => c.slug === initialCity);

// Kullanıcı daha önce izin verdiyse sormadan konumu kullan.
function locateIfAlreadyAllowed() {
  navigator.permissions
    ?.query({ name: "geolocation" })
    .then((status) => status.state === "granted" && locate())
    .catch(() => {});
}

loadCity(state.cityChosen ? initialCity : CITIES[0].slug, { animate: false }).then(locateIfAlreadyAllowed);
