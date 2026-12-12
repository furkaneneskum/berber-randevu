// Dükkân paneli: kurulum, giriş, randevular ve ayarlar.
import { $, api, el, dayLabel } from "./ortak.js";

const WEEKDAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"];
const LABELS = { aktif: "Bekleniyor", geldi: "Geldi", gelmedi: "Gelmedi", iptal: "İptal" };
let today = "";

function say(text, kind = "ok") {
  const box = $("#message");
  box.hidden = !text;
  box.textContent = text;
  box.className = "card " + kind;
  if (text) box.scrollIntoView({ block: "nearest" });
}

// Tüm işlemler buradan geçer: hata mesajı gösterilir, oturum bittiyse giriş ekranı açılır.
async function run(action, success = "") {
  say("");
  try {
    await action();
    if (success) say(success);
  } catch (error) {
    if (error.status === 401 && !$("#app").hidden) show("login");
    say(error.message, "error");
  }
}

function show(screen) {
  for (const id of ["setup", "login", "app"]) $("#" + id).hidden = id !== screen;
}

const values = (form) => Object.fromEntries(new FormData(form));

function onSubmit(selector, handler, success) {
  $(selector).addEventListener("submit", (event) => {
    event.preventDefault();
    run(() => handler(event.target), success);
  });
}

// ---------- randevular ----------
async function loadDay() {
  const day = $("#day").value;
  const data = await api("/api/panel/appointments?day=" + day);
  today = data.today;
  $("#day-title").textContent = dayLabel(day) + (day === today ? " (bugün)" : "");
  const list = $("#appointments");
  if (!data.items.length) {
    list.replaceChildren(el("p", { className: "muted" }, "Bu gün için randevu yok."));
    return;
  }
  list.replaceChildren(...data.items.map((a) => el("article", { className: "item" },
    el("p", { className: "big" }, `${a.time} – ${a.end} `, el("span", { className: "tag" }, LABELS[a.status])),
    el("p", {}, `${a.name} · `, el("a", { href: "tel:" + a.phone }, a.phone)),
    el("p", { className: "muted" }, `${a.service} · ${a.price} TL · Usta: ${a.barber}`),
    a.status === "aktif" ? el("div", { className: "row" },
      statusButton(a, "geldi", "Geldi"),
      statusButton(a, "gelmedi", "Gelmedi"),
      statusButton(a, "iptal", "İptal et", "danger")) : null,
  )));
}

function statusButton(appointment, status, text, className = "") {
  return el("button", { type: "button", className, onclick: () => {
    if (status === "iptal" && !confirm(`${appointment.name} adlı kişinin randevusu iptal edilsin mi?`)) return;
    run(async () => {
      await api(`/api/panel/appointments/${appointment.id}/status`, { method: "POST", body: { status } });
      await loadDay();
    });
  } }, text);
}

function shiftDay(amount) {
  const date = new Date($("#day").value + "T12:00:00Z");
  date.setUTCDate(date.getUTCDate() + amount);
  $("#day").value = date.toISOString().slice(0, 10);
  run(loadDay);
}

// ---------- ayarlar ----------
function field(label, props) {
  const input = el("input", props);
  return [el("label", {}, label, input), input];
}

function removeButton(path, name, reload) {
  return el("button", { type: "button", className: "danger", onclick: () => {
    if (!confirm(`"${name}" silinsin mi?`)) return;
    run(async () => { await api(path, { method: "DELETE" }); await reload(); }, "Silindi.");
  } }, "Sil");
}

function serviceRow(service) {
  const [nameLabel, name] = field("Ad", { value: service.name, maxLength: 60 });
  const [minLabel, minutes] = field("Süre (dk)", { type: "number", value: service.minutes, min: 5, max: 240 });
  const [priceLabel, price] = field("Ücret (TL)", { type: "number", value: service.price, min: 0 });
  const save = el("button", { type: "button", onclick: () => run(async () => {
    await api("/api/panel/services/" + service.id, { method: "PUT",
      body: { name: name.value, minutes: Number(minutes.value), price: Number(price.value) } });
    await reloadServices();
  }, "Hizmet kaydedildi.") }, "Kaydet");
  return el("div", { className: "item" }, nameLabel,
    el("div", { className: "row" }, el("div", {}, minLabel), el("div", {}, priceLabel)),
    el("div", { className: "row" }, save, removeButton("/api/panel/services/" + service.id, service.name, reloadServices)));
}

const toTime = (min) => String(Math.floor(min / 60) % 24).padStart(2, "0") + ":" + String(min % 60).padStart(2, "0");
const toMin = (time) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));

function hourRow(day) {
  const name = WEEKDAYS[day.weekday];
  return el("fieldset", { className: "item", "data-weekday": day.weekday },
    el("legend", {}, el("strong", {}, name)),
    el("label", { className: "check" }, el("input", { type: "checkbox", checked: day.is_open }), "Açık"),
    el("div", { className: "row" },
      el("input", { type: "time", value: toTime(day.open_min), required: true, "aria-label": name + " açılış" }),
      el("input", { type: "time", value: toTime(day.close_min), required: true, "aria-label": name + " kapanış" })));
}

const getSettings = () => api("/api/panel/settings");

// Her bölüm ayrı çizilir: hizmet eklemek, diğer kutulardaki yarım kalmış yazıyı silmesin.
function drawServices(data) {
  $("#services").replaceChildren(...data.services.map(serviceRow));
}

function drawBarbers(data) {
  $("#barbers").replaceChildren(...data.barbers.map((b) => el("div", { className: "item row" },
    el("strong", {}, b.name), removeButton("/api/panel/barbers/" + b.id, b.name, reloadBarbers))));
}

const reloadServices = async () => drawServices(await getSettings());
const reloadBarbers = async () => drawBarbers(await getSettings());

async function loadSettings() {
  const data = await getSettings();
  $("#p-name").value = data.shop.name;
  $("#p-phone").value = data.shop.phone;
  drawServices(data);
  drawBarbers(data);
  $("#hour-rows").replaceChildren(...data.hours.map(hourRow));
}

function tab(name) {
  for (const id of ["list", "settings"]) {
    $("#view-" + id).hidden = id !== name;
    $("#tab-" + id).setAttribute("aria-pressed", String(id === name));
  }
  if (name === "list") return run(loadDay);
  // Bilgiler gelene kadar ayar kutuları yazıya kapalı kalır.
  const view = $("#view-settings");
  view.inert = true;
  run(loadSettings).finally(() => { view.inert = false; });
}

async function openApp() {
  show("app");
  if (!$("#day").value) {
    $("#day").value = new Date().toLocaleDateString("sv-SE");  // YYYY-MM-DD
    await loadDay();
    if ($("#day").value !== today) $("#day").value = today;    // dükkânın günü esas
  }
  await loadDay();
}

$("#tab-list").addEventListener("click", () => tab("list"));
$("#tab-settings").addEventListener("click", () => tab("settings"));
$("#prev").addEventListener("click", () => shiftDay(-1));
$("#next").addEventListener("click", () => shiftDay(1));
$("#today").addEventListener("click", () => { $("#day").value = today; run(loadDay); });
$("#day").addEventListener("change", () => { if ($("#day").value) run(loadDay); });
$("#logout").addEventListener("click", () => run(async () => {
  await api("/api/panel/logout", { method: "POST" });
  location.reload();
}));

onSubmit("#setup", async (form) => {
  await api("/api/panel/setup", { method: "POST", body: values(form) });
  form.reset();
  await openApp();
}, "Kurulum tamam. Ayarlar'dan hizmet ve saatleri düzenleyebilirsiniz.");

onSubmit("#login", async (form) => {
  await api("/api/panel/login", { method: "POST", body: values(form) });
  form.reset();
  await openApp();
});

onSubmit("#shop", async (form) => {
  await api("/api/panel/shop", { method: "PUT", body: values(form) });
}, "Dükkân bilgisi kaydedildi.");

onSubmit("#add-service", async (form) => {
  const data = values(form);
  await api("/api/panel/services", { method: "POST",
    body: { name: data.name, minutes: Number(data.minutes), price: Number(data.price) } });
  form.reset();
  await reloadServices();
}, "Hizmet eklendi.");

onSubmit("#add-barber", async (form) => {
  await api("/api/panel/barbers", { method: "POST", body: values(form) });
  form.reset();
  await reloadBarbers();
}, "Usta eklendi.");

onSubmit("#hours", async () => {
  const days = [...document.querySelectorAll("#hour-rows fieldset")].map((row) => {
    const [check, open, close] = row.querySelectorAll("input");
    return { weekday: Number(row.dataset.weekday), is_open: check.checked,
             open_min: toMin(open.value), close_min: toMin(close.value) };
  });
  await api("/api/panel/hours", { method: "PUT", body: { days } });
}, "Saatler kaydedildi.");

onSubmit("#password", async (form) => {
  await api("/api/panel/password", { method: "POST", body: values(form) });
  form.reset();
}, "Parola değiştirildi.");

run(async () => {
  const state = await api("/api/panel/state");
  if (state.setup_needed) show("setup");
  else if (state.logged_in) await openApp();
  else show("login");
});
