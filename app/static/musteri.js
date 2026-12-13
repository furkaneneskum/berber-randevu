// Müşteri sayfası: dükkân → berber → hizmet → gün ve saat → bilgiler.
import { $, api, el, dayLabel, store } from "./ortak.js";

let shops = [];
let shop = null;   // seçilen dükkânın ayrıntıları
let choice = {};   // barber, service, day, slot
let request = 0;   // geç gelen eski saat listesini yok saymak için
let shopRequest = 0;

const saved = store.get();
if (saved) {
  $("#mine").hidden = false;
  $("#mine-link").href = "/randevu#" + saved;
}

function buttons(container, items, selected, render, pick) {
  container.replaceChildren(...items.map((item) => {
    const { className = "", disabled = false, children } = render(item);
    return el("button", {
      type: "button", className, disabled,
      "aria-pressed": String(item === selected),
      onclick: () => pick(item),
    }, ...children);
  }));
}

function drawShops() {
  buttons($("#shops"), shops, null, (s) => ({
    className: "shop",
    children: [
      el("span", {}, el("b", {}, s.name), el("small", {}, s.area)),
      el("small", { className: "end" }, `${s.barbers} berber`),
    ],
  }), (s) => openShop(s.id));
}

async function openShop(id) {
  const mine = ++shopRequest;
  try {
    const data = await api("/api/shops/" + id);
    if (mine !== shopRequest) return;
    shop = data;
  } catch (error) {
    $("#status").hidden = false;
    $("#status").textContent = error.message;
    return;
  }
  $("#status").hidden = true;
  choice = { day: shop.days.find((d) => d.open) };
  if (shop.barbers.length === 1) choice.barber = shop.barbers[0];
  request++;
  draw();
}

function draw() {
  $("#shop-step").hidden = Boolean(shop);
  $("#chosen").hidden = !shop;
  $("#barber-step").hidden = !shop;
  $("#service-step").hidden = !(shop && choice.barber);
  $("#time-step").hidden = !(shop && choice.barber && choice.service);
  $("#form").hidden = !(shop && choice.slot);
  if (!shop) return;

  $("#shop-name").textContent = shop.name;
  $("#shop-info").replaceChildren(el("span", {}, shop.area), shop.phone ? " " : "",
    shop.phone ? el("a", { href: "tel:" + shop.phone.replace(/[^\d+]/g, "") }, shop.phone) : "");

  buttons($("#barbers"), shop.barbers, choice.barber, (b) => ({
    children: [el("i", { "aria-hidden": "true" }, b.name.charAt(0).toLocaleUpperCase("tr-TR")), el("span", {}, b.name)],
  }), (b) => { choice.barber = b; choice.slot = null; draw(); loadSlots(); });

  buttons($("#services"), shop.services, choice.service, (s) => ({
    children: [
      el("span", {}, el("b", {}, s.name), el("small", {}, `${s.minutes} dakika`)),
      el("span", { className: "end price" }, `${s.price} TL`),
    ],
  }), (s) => { choice.service = s; choice.slot = null; draw(); loadSlots(); });

  buttons($("#days"), shop.days, choice.day, (d) => ({
    disabled: !d.open,
    children: [
      el("div", {}, dayLabel(d.day, { weekday: "short" })),
      el("div", {}, dayLabel(d.day, { day: "numeric", month: "short" })),
    ],
  }), (d) => { choice.day = d; choice.slot = null; draw(); loadSlots(); });

  if (choice.slot) {
    $("#summary").textContent =
      `${shop.name}, ${choice.barber.name}. ${choice.service.name}, ${dayLabel(choice.day.day)} saat ${choice.slot.label}.`;
  }
}

async function loadSlots() {
  if (!(shop && choice.service && choice.barber && choice.day)) return;
  const mine = ++request;
  $("#slots").replaceChildren();
  $("#slot-note").textContent = "Boş saatler aranıyor…";
  try {
    const query = new URLSearchParams({
      service_id: choice.service.id, barber_id: choice.barber.id, day: choice.day.day,
    });
    const { slots } = await api("/api/slots?" + query);
    if (mine !== request) return;
    $("#slot-note").textContent = slots.length ? "" : "Bu gün dolu. Başka bir gün seçin.";
    drawSlots(slots);
  } catch (error) {
    if (mine === request) $("#slot-note").textContent = error.message;
  }
}

function drawSlots(slots) {
  buttons($("#slots"), slots, choice.slot, (s) => ({ children: [s.label] }), (s) => {
    choice.slot = s;
    $("#form-error").textContent = "";
    drawSlots(slots);
    draw();
    $("#form").scrollIntoView({ behavior: "smooth" });
  });
}

$("#form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = event.submitter;
  submit.disabled = true;
  $("#form-error").textContent = "";
  const summary = $("#summary").textContent;
  try {
    const { token } = await api("/api/appointments", { method: "POST", body: {
      service_id: choice.service.id, barber_id: choice.barber.id, day: choice.day.day,
      start_min: choice.slot.start_min, name: $("#name").value, phone: $("#phone").value,
    } });
    store.set(token);
    $("#flow").hidden = true;
    $("#mine").hidden = true;
    $("#done").hidden = false;
    $("#done-summary").textContent = summary;
    $("#done-link").href = "/randevu#" + token;
    window.scrollTo(0, 0);
  } catch (error) {
    $("#form-error").textContent = error.message;
    if (error.status === 409) loadSlots();
  } finally {
    submit.disabled = false;
  }
});

$("#copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("#done-link").href);
    $("#copy-note").textContent = "Bağlantı kopyalandı.";
  } catch {
    $("#copy-note").textContent = $("#done-link").href;
  }
});

$("#again").addEventListener("click", () => location.reload());

$("#change-shop").addEventListener("click", () => {
  shopRequest++;
  request++;
  shop = null;
  choice = {};
  $("#status").hidden = true;
  draw();
});

async function start() {
  let data;
  try {
    data = await api("/api/shops");
  } catch (error) {
    $("#status").textContent = error.message;
    return;
  }
  shops = data.shops;
  $("#demo").hidden = !data.demo;
  if (!shops.length) {
    $("#status").textContent = "Henüz randevu alınabilecek dükkân yok.";
    return;
  }
  $("#status").hidden = true;
  $("#flow").hidden = false;
  drawShops();
}

start();
