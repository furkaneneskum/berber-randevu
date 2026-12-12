// Her sayfanın kullandığı küçük yardımcılar.
export const $ = (selector) => document.querySelector(selector);

// Sunucuya istek atar; hata olursa sunucunun Türkçe mesajıyla Error fırlatır.
export async function api(path, { method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json", "X-Requested-With": "randevu" },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("İnternet bağlantısı yok gibi görünüyor. Tekrar deneyin.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.detail || "Bir sorun oldu. Tekrar deneyin.");
    error.status = response.status;
    throw error;
  }
  return data;
}

// Öğe oluşturur. Yazılar textContent ile eklenir: kullanıcı metni HTML olarak çalışamaz (XSS).
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

export const dayLabel = (iso, options = { weekday: "long", day: "numeric", month: "long" }) =>
  new Date(iso + "T12:00:00").toLocaleDateString("tr-TR", options);

// Tarayıcı deposu kapalıysa sayfa yine çalışsın.
export const store = {
  get() { try { return localStorage.getItem("randevu"); } catch { return null; } },
  set(value) { try { localStorage.setItem("randevu", value); } catch { /* yok say */ } },
};
