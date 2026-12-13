// Randevuyu gösterme ve iptal. Gizli anahtar adresin # sonrasında durur.
import { $, api, dayLabel } from "./ortak.js";

const LABELS = { aktif: "Bekleniyor", geldi: "Tamamlandı", gelmedi: "Gelinmedi", iptal: "İptal edildi" };
const token = location.hash.slice(1);

async function load() {
  if (!token) {
    $("#status").textContent = "Randevunuzu görmek için size verilen bağlantıyı açın.";
    return;
  }
  try {
    const a = await api("/api/appointments/view", { method: "POST", body: { token } });
    $("#status").hidden = true;
    $("#detail").hidden = false;
    $("#state").textContent = LABELS[a.status];
    $("#when").textContent = `${dayLabel(a.day)}, saat ${a.time}`;
    $("#what").textContent = `${a.shop}, ${a.barber}. ${a.service} (${a.price} TL). Ad: ${a.name}`;
    $("#cancel").hidden = !a.can_cancel;
  } catch (error) {
    $("#status").textContent = error.status === 422 ? "Randevu bulunamadı." : error.message;
  }
}

$("#cancel").addEventListener("click", async () => {
  if (!confirm("Randevunuzu iptal etmek istiyor musunuz?")) return;
  try {
    await api("/api/appointments/cancel", { method: "POST", body: { token } });
    await load();
  } catch (error) {
    $("#error").textContent = error.message;
  }
});

window.addEventListener("hashchange", () => location.reload());
load();
