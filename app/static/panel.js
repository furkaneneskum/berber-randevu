// Dükkân paneli: kurulum, giriş, randevular ve ayarlar.
import { $, api, el, dayLabel } from "./ortak.js";

const WEEKDAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"];
const SHORT_DAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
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

// ---------- ciro ve istatistik ----------
function drawSummary(box, summary) {
  const rows = summary.services.map((s) => el("tr", {},
    el("td", {}, s.name), el("td", {}, `${s.count} adet`), el("td", {}, `${s.total} TL`)));
  box.replaceChildren(
    el("p", { className: "big revenue" }, `${summary.revenue} TL`),
    el("p", {}, `${summary.done} müşteri geldi. Bekleyen randevular: ${summary.expected} TL.`),
    rows.length
      ? el("table", { className: "stats" }, el("tbody", {}, ...rows))
      : el("p", { className: "muted" }, "Henüz “Geldi” işaretlenen randevu yok."),
    el("p", { className: "muted" }, "Ciro, “Geldi” olarak işaretlenen randevulardan hesaplanır."));
}

// ---------- takvim ----------
let month = null;          // "YYYY-MM"; boşsa sunucu bu ayı verir
let neighbours = {};

async function loadCalendar() {
  const data = await api("/api/panel/calendar" + (month ? "?month=" + month : ""));
  month = data.month;
  today = data.today;
  neighbours = data;
  $("#month-title").textContent = dayLabel(month + "-01", { month: "long", year: "numeric" });
  $("#month-prev").disabled = !data.prev;
  $("#month-next").disabled = !data.next;

  const [year, number] = month.split("-").map(Number);
  const length = new Date(year, number, 0).getDate();
  const lead = (new Date(year, number - 1, 1).getDay() + 6) % 7;   // hafta Pazartesi başlar
  const cells = SHORT_DAYS.map((d) => el("strong", {}, d));
  for (let i = 0; i < lead; i++) cells.push(el("span", {}));
  for (let d = 1; d <= length; d++) {
    const iso = `${month}-${String(d).padStart(2, "0")}`;
    const count = data.counts[iso] || 0;
    cells.push(el("button", {
      type: "button", className: iso === today ? "today" : "",
      "data-day": iso, "aria-label": `${dayLabel(iso)}: ${count} randevu`,
      onclick: () => { $("#day").value = iso; tab("list"); },
    }, el("span", {}, String(d)), el("b", {}, count ? String(count) : " ")));
  }
  $("#calendar").replaceChildren(...cells);
  drawSummary($("#month-summary"), data.summary);
}

function shiftMonth(target) {
  if (!target) return;
  month = target;
  run(loadCalendar);
}

// ---------- randevular ----------
async function loadDay() {
  const day = $("#day").value;
  const data = await api("/api/panel/appointments?day=" + day);
  today = data.today;
  $("#day-title").textContent = dayLabel(day) + (day === today ? " (bugün)" : "");
  drawSummary($("#day-summary"), data.summary);
  const list = $("#appointments");
  if (!data.items.length) {
    list.replaceChildren(el("p", { className: "muted" }, "Bu gün için randevu yok."));
    return;
  }
  list.replaceChildren(...data.items.map((a) => el("article", { className: "item" },
    el("p", { className: "big" }, `${a.time}-${a.end} `, el("span", { className: "tag" }, LABELS[a.status])),
    el("p", {}, `${a.name}, `, el("a", { href: "tel:" + a.phone }, a.phone)),
    el("p", { className: "muted" }, `${a.service}, ${a.price} TL. Berber: ${a.barber}`),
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
  $("#panel-title").textContent = data.shop.name;
  $("#p-name").value = data.shop.name;
  $("#p-area").value = data.shop.area;
  $("#p-phone").value = data.shop.phone;
  drawServices(data);
  drawBarbers(data);
  $("#hour-rows").replaceChildren(...data.hours.map(hourRow));
}

function tab(name) {
  for (const id of ["list", "calendar", "settings"]) {
    $("#view-" + id).hidden = id !== name;
    $("#tab-" + id).setAttribute("aria-pressed", String(id === name));
  }
  if (name === "list") return run(loadDay);
  if (name === "calendar") return run(loadCalendar);
  // Bilgiler gelene kadar ayar kutuları yazıya kapalı kalır.
  const view = $("#view-settings");
  view.inert = true;
  run(loadSettings).finally(() => { view.inert = false; });
}

async function openApp() {
  show("app");
  $("#panel-title").textContent = (await getSettings()).shop.name;
  if (!$("#day").value) {
    $("#day").value = new Date().toLocaleDateString("sv-SE");  // YYYY-MM-DD
    await loadDay();
    if ($("#day").value !== today) $("#day").value = today;    // dükkânın günü esas
  }
  await loadDay();
}

$("#tab-list").addEventListener("click", () => tab("list"));
$("#tab-calendar").addEventListener("click", () => tab("calendar"));
$("#month-prev").addEventListener("click", () => shiftMonth(neighbours.prev));
$("#month-next").addEventListener("click", () => shiftMonth(neighbours.next));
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
}, "Dükkân açıldı. Ayarlar'dan hizmet, berber ve saatleri düzenleyebilirsiniz.");

onSubmit("#login", async (form) => {
  await api("/api/panel/login", { method: "POST", body: values(form) });
  form.reset();
  await openApp();
});

onSubmit("#shop", async (form) => {
  await api("/api/panel/shop", { method: "PUT", body: values(form) });
  $("#panel-title").textContent = values(form).name;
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
}, "Berber eklendi.");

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

$("#show-setup").addEventListener("click", () => { say(""); show("setup"); });
$("#show-login").addEventListener("click", () => { say(""); show("login"); });

run(async () => {
  const state = await api("/api/panel/state");
  if (state.logged_in) await openApp();
  else show("login");
});
