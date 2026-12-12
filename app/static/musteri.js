// Müşteri sayfası: hizmet → usta → gün ve saat → bilgiler.
import { $, api, el, dayLabel, store } from "./ortak.js";

let shop;
let choice = {};   // service, barber, day, slot
let request = 0;   // geç gelen eski saat listesini yok saymak için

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

function draw() {
  const single = shop.barbers.length === 1;
  buttons($("#services"), shop.services, choice.service, (s) => ({
    className: "choice",
    children: [el("span", {}, s.name), el("small", {}, `${s.minutes} dk · ${s.price} TL`)],
  }), (s) => { choice.service = s; choice.slot = null; draw(); loadSlots(); });

  $("#barber-step").hidden = !choice.service || single;
  buttons($("#barbers"), shop.barbers, choice.barber, (b) => ({ className: "choice", children: [b.name] }),
    (b) => { choice.barber = b; choice.slot = null; draw(); loadSlots(); });

  $("#time-title").textContent = `${single ? 2 : 3}. Ne zaman?`;
  $("#form-title").textContent = `${single ? 3 : 4}. Bilgileriniz`;
  $("#time-step").hidden = !(choice.service && choice.barber);
  buttons($("#days"), shop.days, choice.day, (d) => ({
    disabled: !d.open,
    children: [
      el("div", {}, dayLabel(d.day, { weekday: "short" })),
      el("div", {}, dayLabel(d.day, { day: "numeric", month: "short" })),
    ],
  }), (d) => { choice.day = d; choice.slot = null; draw(); loadSlots(); });

  $("#form").hidden = !choice.slot;
  if (choice.slot) {
    $("#summary").textContent =
      `${choice.service.name} · ${choice.barber.name} · ${dayLabel(choice.day.day)} ${choice.slot.label}`;
  }
}

async function loadSlots() {
  if (!(choice.service && choice.barber && choice.day)) return;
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

async function start() {
  try {
    shop = await api("/api/shop");
  } catch (error) {
    $("#status").textContent = error.message;
    return;
  }
  if (!shop.ready) {
    $("#status").textContent = "Dükkân henüz randevu almaya hazır değil.";
    return;
  }
  $("#status").hidden = true;
  $("#flow").hidden = false;
  $("#shop-name").textContent = shop.name;
  document.title = shop.name + " · Randevu";
  if (shop.phone) {
    $("#shop-phone").hidden = false;
    $("#shop-phone").replaceChildren(el("a", { href: "tel:" + shop.phone.replace(/[^\d+]/g, "") }, shop.phone));
  }
  if (shop.barbers.length === 1) choice.barber = shop.barbers[0];
  choice.day = shop.days.find((d) => d.open);
  draw();
}

start();
