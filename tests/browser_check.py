"""Tarayıcı kontrolü: her butona ve bağlantıya gerçek bir tarayıcıda tıklar.

Çalıştırmak için:  pip install playwright && playwright install chromium
                   python tests/browser_check.py
Kendi geçici veritabanını ve rastgele parolasını kullanır.
"""
import os, pathlib, secrets, subprocess, time, tempfile, sys, urllib.request
from playwright.sync_api import sync_playwright, expect

ROOT = str(pathlib.Path(__file__).resolve().parents[1])
BASE = "http://localhost:8765"
code, pw, pw2 = secrets.token_hex(8), secrets.token_urlsafe(16), secrets.token_urlsafe(16)
env = dict(os.environ, DB_PATH=tempfile.mktemp(suffix=".db"), SETUP_CODE=code)
server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8765", "--log-level", "warning"], cwd=ROOT, env=env)
for _ in range(50):
    try: urllib.request.urlopen(BASE + "/saglik"); break
    except Exception: time.sleep(0.2)
problems = []
done = []
def ok(t): done.append(t); print("OK ", t)
def watch(page):
    page.on("console", lambda m: m.type in ("error","warning") and problems.append(f"console {page.url}: {m.text}"))
    page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
    page.on("dialog", lambda d: d.accept())
def overflow(page):
    w = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if w > 0: problems.append(f"yatay taşma {w}px: {page.url} " + str(page.evaluate("[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>window.innerWidth+1).slice(0,6).map(e=>e.tagName+'#'+e.id+'.'+e.className)")))
try:
  with sync_playwright() as p:
    b = p.chromium.launch()
    owner = b.new_context(viewport={"width":390,"height":844}, locale="tr-TR", timezone_id="Asia/Nicosia", device_scale_factor=2).new_page(); watch(owner)
    cust_ctx = b.new_context(viewport={"width":390,"height":844}, locale="tr-TR", timezone_id="Asia/Nicosia", device_scale_factor=2, permissions=["clipboard-read","clipboard-write"])
    c = cust_ctx.new_page(); watch(c)

    c.goto(BASE); expect(c.get_by_text("Henüz randevu alınabilecek dükkân yok")).to_be_visible(); ok("dükkân yokken mesaj")
    c.get_by_role("link", name="Dükkân girişi").click(); expect(c.get_by_role("button", name="Giriş yap")).to_be_visible(); ok("Dükkân girişi bağlantısı")
    c.get_by_role("button", name="Yeni dükkân ekle").click(); expect(c.locator("#setup")).to_be_visible(); ok("Yeni dükkân ekle")
    c.get_by_role("button", name="Girişe dön").click(); expect(c.locator("#login")).to_be_visible(); ok("Girişe dön")
    c.get_by_role("link", name="Müşteri sayfası").click(); expect(c).to_have_url(BASE + "/"); ok("Müşteri sayfası bağlantısı")

    owner.goto(BASE + "/panel")
    owner.get_by_role("button", name="Yeni dükkân ekle").click()
    for label, val in [("Dükkân açma kodu", code), ("Dükkânın adı","Örnek Berber"), ("Semt","Dereboyu"), ("İlk berberin adı","Ali"), ("Kullanıcı adı","usta")]:
        owner.locator("#setup").get_by_label(label).fill(val)
    owner.locator("#s-pass").fill(pw)
    owner.get_by_role("button", name="Dükkânı aç").click()
    expect(owner.get_by_text("Dükkân açıldı.")).to_be_visible(); expect(owner.get_by_text("Bu gün için randevu yok")).to_be_visible(); ok("Dükkânı aç")

    owner.get_by_role("button", name="Ayarlar").click(); expect(owner.locator("#p-name")).to_have_value("Örnek Berber")
    owner.get_by_label("Telefon (müşteriler görür)").fill("0392 000 00 00")
    owner.locator("#shop button").click(); expect(owner.get_by_text("Dükkân bilgisi kaydedildi.")).to_be_visible(); ok("Dükkân bilgisi Kaydet")
    assert owner.evaluate("fetch('/api/shops/1').then(r=>r.json())")["phone"] == "0392 000 00 00"; ok("telefon gerçekten kaydedildi")
    owner.locator("#n-name").fill("Çocuk tıraşı"); owner.locator("#n-price").fill("200")
    owner.get_by_role("button", name="Hizmet ekle").click(); expect(owner.get_by_text("Hizmet eklendi.")).to_be_visible(); expect(owner.locator("#services .item")).to_have_count(4); ok("Hizmet ekle")
    last = owner.locator("#services .item").last
    last.get_by_label("Ücret (TL)").fill("250"); last.get_by_role("button", name="Kaydet").click()
    expect(owner.get_by_text("Hizmet kaydedildi.")).to_be_visible(); expect(owner.locator("#services .item").last.get_by_label("Ücret (TL)")).to_have_value("250"); ok("Hizmet Kaydet")
    owner.locator("#services .item").last.get_by_role("button", name="Sil").click(); expect(owner.locator("#services .item")).to_have_count(3); ok("Hizmet Sil")
    owner.locator("#b-name").fill("Veli"); owner.get_by_role("button", name="Berber ekle").click(); expect(owner.locator("#barbers .item")).to_have_count(2); ok("Berber ekle")
    owner.locator("#b-name").fill("Geçici"); owner.get_by_role("button", name="Berber ekle").click(); expect(owner.locator("#barbers .item")).to_have_count(3)
    owner.locator("#barbers .item").last.get_by_role("button", name="Sil").click(); expect(owner.locator("#barbers .item")).to_have_count(2); ok("Berber Sil")
    # pazar da açık, hepsi 00:00-23:45: deneme günün hangi saatinde yapılırsa yapılsın yer olsun
    rows = owner.locator("#hour-rows fieldset")
    for i in range(7):
        rows.nth(i).get_by_role("checkbox").check()
        rows.nth(i).locator("input[type=time]").nth(0).fill("00:00")
        rows.nth(i).locator("input[type=time]").nth(1).fill("23:45")
    owner.get_by_role("button", name="Saatleri kaydet").click(); expect(owner.get_by_text("Saatler kaydedildi.")).to_be_visible(); ok("Saatleri kaydet")
    overflow(owner)

    # ikinci dükkân: müşteri arasından seçebilsin, verileri karışmasın
    second = b.new_context(viewport={"width":390,"height":844}, locale="tr-TR").new_page(); watch(second)
    second.goto(BASE + "/panel"); second.get_by_role("button", name="Yeni dükkân ekle").click()
    for sel, val in [("#s-code", code), ("#s-shop", "Komşu Berber"), ("#s-barber", "Can"), ("#s-user", "komsu"), ("#s-pass", pw)]: second.locator(sel).fill(val)
    second.get_by_role("button", name="Dükkânı aç").click(); expect(second.locator("#panel-title")).to_have_text("Komşu Berber"); ok("ikinci dükkân")
    c.goto(BASE); expect(c.locator("#shops button")).to_have_count(2)
    c.locator("#shops button").nth(1).click(); expect(c.locator("#barbers button")).to_have_count(1); expect(c.locator("#shop-name")).to_have_text("Komşu Berber")
    c.get_by_role("button", name="Değiştir").click(); expect(c.locator("#shops")).to_be_visible(); expect(c.locator("#barber-step")).to_be_hidden(); ok("dükkân seç ve Değiştir")
    c.locator("#shops button").first.click(); expect(c.locator("#barbers button")).to_have_count(2); ok("berberler arasından seçim")

    def book(page, slot_index, name, phone, day_index=1):
        page.goto(BASE)
        page.locator("#shops button").first.click()
        page.locator("#barbers button").first.click()
        page.locator("#services button").first.click()
        page.locator("#days button").nth(day_index).click()
        expect(page.locator("#slots button").nth(slot_index)).to_be_visible()
        page.locator("#slots button").nth(slot_index).click()
        page.get_by_label("Adınız").fill(name); page.get_by_label("Telefon numaranız").fill(phone)

    book(c, 40, "Mehmet Yılmaz", "0533 000 00 01")
    expect(c.locator("#summary")).to_contain_text("10:00");
    overflow(c)
    c.get_by_role("button", name="Randevuyu al").click(); expect(c.get_by_text("Randevunuz alındı")).to_be_visible(); ok("dükkân/berber/hizmet/gün/saat ve Randevuyu al")
    c.get_by_role("button", name="Bağlantıyı kopyala").click(); expect(c.get_by_text("Bağlantı kopyalandı.")).to_be_visible()
    link = c.evaluate("navigator.clipboard.readText()"); assert "/randevu#" in link; ok("Bağlantıyı kopyala")
    c.get_by_role("button", name="Yeni randevu al").click(); expect(c.locator("#flow")).to_be_visible(); ok("Yeni randevu al")
    c.get_by_role("link", name="Aldığınız randevuyu görün").click(); expect(c.get_by_text("Bekleniyor")).to_be_visible(); ok("Aldığınız randevuyu görün")
    c.get_by_role("button", name="Randevuyu iptal et").click(); expect(c.get_by_text("İptal edildi")).to_be_visible(); expect(c.locator("#cancel")).to_be_hidden(); ok("Randevuyu iptal et")
    c.get_by_role("link", name="Ana sayfa").click(); expect(c).to_have_url(BASE + "/"); ok("Ana sayfa")
    book(c, 40, "Ayşe Kaya", "0533 000 00 02")
    c.get_by_role("button", name="Randevuyu al").click(); expect(c.get_by_text("Randevunuz alındı")).to_be_visible()
    c.get_by_role("link", name="Randevumu göster").click(); expect(c.get_by_text("Bekleniyor")).to_be_visible(); ok("Randevumu göster")
    for i, (n, ph) in enumerate([("Can Demir","05330000003"),("Ece Ak","05330000004")]):
        book(c, 44 + 4*i, n, ph); c.get_by_role("button", name="Randevuyu al").click(); expect(c.get_by_text("Randevunuz alındı")).to_be_visible()
    # aynı saat için yarışta kaybeden sayfa
    other = cust_ctx.new_page(); watch(other)
    book(c, 60, "Bir Kişi", "05330000005"); book(other, 60, "İki Kişi", "05330000006")
    c.get_by_role("button", name="Randevuyu al").click(); expect(c.get_by_text("Randevunuz alındı")).to_be_visible()
    n_before = len(problems)
    other.get_by_role("button", name="Randevuyu al").click(); expect(other.get_by_text("az önce doldu")).to_be_visible(); ok("dolu saat uyarısı")
    del problems[n_before:]   # 409 beklenen bir cevap

    owner.get_by_role("button", name="Randevular").click()
    owner.get_by_role("button", name="Sonraki gün").click(); expect(owner.locator("#appointments .item")).to_have_count(5); ok("Sonraki gün")
    owner.get_by_role("button", name="Önceki gün").click(); expect(owner.locator("#day-title")).to_contain_text("(bugün)"); ok("Önceki gün")
    owner.get_by_role("button", name="Sonraki gün").click()
    expect(owner.locator("#day-title")).not_to_contain_text("(bugün)")
    owner.get_by_role("button", name="Bugün").click(); expect(owner.locator("#day-title")).to_contain_text("(bugün)"); ok("Bugün")
    owner.get_by_role("button", name="Sonraki gün").click(); expect(owner.locator("#appointments .item")).to_have_count(5)
    assert owner.locator("#appointments a[href^='tel:']").count() == 5; ok("telefon bağlantıları")
    second.reload(); expect(second.locator("#appointments")).to_contain_text("Bu gün için randevu yok"); ok("diğer dükkân bu randevuları görmüyor")
    active = owner.locator("#appointments .item").filter(has_text="Bekleniyor")
    expect(active).to_have_count(4)
    for i, btn in enumerate(["Geldi", "Gelmedi", "İptal et"]):
        active.first.get_by_role("button", name=btn, exact=True).click(); expect(active).to_have_count(3 - i); ok(btn)
    expect(owner.locator("#day-summary .revenue")).to_have_text("300 TL"); expect(owner.locator("#day-summary .stats tr")).to_have_count(1); ok("günün cirosu ve istatistik")
    day = owner.locator("#day").input_value()
    owner.get_by_role("button", name="Takvim").click()
    cell = owner.locator(f'#calendar button[data-day="{day}"]')
    expect(cell.locator("b")).to_have_text("3"); expect(owner.locator("#month-summary .revenue")).to_have_text("300 TL"); overflow(owner); ok("Takvim")
    title = owner.locator("#month-title").inner_text()
    owner.get_by_role("button", name="Sonraki ay").click(); expect(owner.locator("#month-title")).not_to_have_text(title); expect(owner.locator("#month-next")).to_be_disabled(); ok("Sonraki ay")
    owner.get_by_role("button", name="Önceki ay").click(); expect(owner.locator("#month-title")).to_have_text(title)
    owner.get_by_role("button", name="Önceki ay").click(); expect(owner.locator("#month-prev")).to_be_disabled(); ok("Önceki ay")
    owner.get_by_role("button", name="Sonraki ay").click(); expect(cell).to_be_visible()
    cell.click(); expect(owner.locator("#appointments .item")).to_have_count(5); ok("takvimde güne dokunma")
    t = owner.locator("#day").input_value()
    owner.locator("#day").fill("2030-01-01"); owner.locator("#day").dispatch_event("change"); expect(owner.get_by_text("Bu gün için randevu yok")).to_be_visible(); ok("Gün seçici")

    owner.get_by_role("button", name="Ayarlar").click()
    expect(owner.locator("#view-settings:not([inert])")).to_be_visible()
    owner.locator("#c-old").fill(pw); owner.locator("#c-new").fill(pw2)
    owner.get_by_role("button", name="Parolayı değiştir").click(); expect(owner.get_by_text("Parola değiştirildi.")).to_be_visible(); ok("Parolayı değiştir")
    owner.get_by_role("button", name="Çıkış").click(); expect(owner.get_by_role("button", name="Giriş yap")).to_be_visible(); ok("Çıkış")
    owner.locator("#l-user").fill("usta"); owner.locator("#l-pass").fill(pw2)
    owner.get_by_role("button", name="Giriş yap").click(); expect(owner.locator("#app")).to_be_visible(); ok("Giriş yap")

    d = b.new_context(viewport={"width":1280,"height":800}, locale="tr-TR").new_page(); watch(d)
    d.goto(BASE); expect(d.locator("#shops button")).to_have_count(2); overflow(d)
    small = b.new_context(viewport={"width":320,"height":640}).new_page(); watch(small)
    for path in ["/", "/panel", "/randevu"]:
        small.goto(BASE + path); small.wait_for_timeout(500); overflow(small)
    owner.set_viewport_size({"width":320,"height":640}); overflow(owner)
    owner.get_by_role("button", name="Takvim").click(); owner.wait_for_timeout(500); overflow(owner)
    owner.get_by_role("button", name="Ayarlar").click(); owner.wait_for_timeout(500); overflow(owner)
    b.close()
finally:
    server.terminate()
print(len(done), "adım geçti"); print("SORUNLAR:", problems)
