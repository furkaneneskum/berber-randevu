# Öğrenme Rehberi

Bu dosya projeyi okuyup **anlatabilmen** için. Önerilen sıra: bölüm 1, sonra kodu 2. bölümdeki sırayla aç.

## 1. Büyük resim

```
Telefon (HTML + JS)  --HTTP/JSON-->  FastAPI (Python)  --SQL-->  SQLite (tek dosya)
```

Tarayıcı hiçbir kuralın sahibi değildir. JavaScript yalnızca gösterir ve sorar; "bu saat boş mu", "bu kişi yönetici mi" kararlarını her zaman sunucu verir. Çünkü tarayıcıdaki kodu herkes değiştirebilir.

### Bir randevunun yolculuğu
1. `musteri.js` → `GET /api/shops`: dükkân listesi. Dükkân seçilince `GET /api/shops/{id}`: hizmetler, berberler, günler.
2. Gün seçilince `GET /api/slots`: sunucu boş saatleri **hesaplar** (tabloda "boş saat" diye bir şey saklanmaz).
3. "Randevuyu al" → `POST /api/appointments`.
4. `schemas.Booking` verinin şeklini kontrol eder (yanlışsa 422).
5. `public.book` hız sınırına bakar, işlem (transaction) açar, saati **yeniden** kontrol eder, kaydeder.
6. Müşteriye gizli bir anahtar döner; bağlantı `/randevu#anahtar` olur.

## 2. Hangi dosya ne yapıyor (okuma sırası)

| Sıra | Dosya | Görevi |
|---|---|---|
| 1 | `app/slots.py` | Boş saat hesabı. Saf Python, web yok. Buradan başla. |
| 2 | `app/db.py` | Tablolar, bağlantı, `transaction` |
| 3 | `app/schemas.py` | Gelen verinin kuralları (Pydantic) |
| 4 | `app/public.py` | Müşteri API'si |
| 5 | `app/security.py` | Parola özeti, oturum, hız sınırı |
| 6 | `app/panel.py` | Dükkân açma, giriş, yönetim API'si |
| 6b | `app/shops.py` | Yeni dükkân oluşturma ve örnek dükkânlar |
| 7 | `app/main.py` | Parçaları birleştirir, güvenlik başlıkları |
| 8 | `app/stats.py` | Ciro ve kesim istatistiği (saf Python) |
| - | `app/config.py` | Ortam değişkenleri ve sabitler |
| - | `app/setup_code.py`, `app/reset_password.py` | Dükkân açma kodu, parola sıfırlama |
| - | `app/static/` | Arayüz: her sayfanın bir `.html` ve bir `.js` dosyası, ortak `ortak.js` ve `style.css` |
| - | `tests/` | Otomatik testler ve tarayıcı kontrolü |

## 3. Tablolar

- `shops`: dükkânlar. `barbers`, `services`, `hours`, `admins`, `sessions` satırlarının her biri `shop_id` ile bir dükkâna bağlı.
- `appointments`: asıl tablo. Dükkânını berberinden bilir. `barbers` ve `services` tablolarına yabancı anahtarla bağlı.
- `barbers`, `services`: silinmez, `active = 0` yapılır. Eski randevular onlara bağlı olduğu için.
- `appointments.service_name` ve `price`: kopya saklanır. Fiyat değişince geçmiş randevunun fiyatı değişmemeli.
- Saatler "gece yarısından beri dakika" (09:30 = 570). Toplama ve karşılaştırma kolaylaşır.
- `admins`, `sessions`, `attempts`, `hours`: adları görevlerini söylüyor.

## 4. Kararlar ve nedenleri

**Dükkânları birbirinden ayırma.** Tek veritabanında birden çok dükkân var (multi-tenant). Kural: yönetim tarafında dükkân numarası **istekten asla alınmaz**, oturumdan bulunur (`require_admin` → `shop_id`). Ve her sorgu `WHERE shop_id = ?` taşır. Numara istekten alınsaydı, biri sayıyı değiştirip başka dükkânın müşteri telefonlarını okuyabilirdi (buna IDOR denir). `tests/test_api.py` bunu dener.

**Çakışma kontrolü.** İki aralık `[a,b)` ve `[c,d)`, ancak `a < d` ve `c < b` ise çakışır. `slots.py` içinde bu tek satır var.

**Yarış durumu (race condition).** İki kişi aynı anda aynı saate basarsa ikisi de "boş" görebilir. Çözüm: kontrol ve kayıt aynı işlemde, `BEGIN IMMEDIATE` ile. Yazma kilidi baştan alınır, ikinci istek bekler. Üstüne veritabanında bir tetikleyici (`no_overlap`) var: kodda hata olsa bile çakışan satır yazılamaz. Testi: `test_ayni_anda_iki_istek_tek_randevu`.

**Ciro.** Ayrı bir "kasa" tablosu yok; randevulardan her seferinde hesaplanır, böylece iki yerde tutulan bilgi birbiriyle çelişmez. Yalnızca `geldi` sayılır: bekleyen ve gelmeyen müşteri para değildir. Randevusuz gelen müşteri bu hesaba girmez.

**Takvim.** `GET /api/panel/calendar` yalnızca gün başına sayı ve toplam döner, ad ve telefon göndermez. "Gizlemek" arayüzde değil sunucuda yapılır: gönderilmeyen veri sızmaz. Üç ay sınırı da sunucuda kontrol edilir. `stats.shift_month`, Aralık'tan Ocak'a geçişi ay numarasına çevirerek çözer.

**Parola.** Saklanan şey parola değil, `scrypt` özeti. Özet geri çevrilemez. Tuz (salt) aynı parolaların farklı görünmesini sağlar. scrypt bilerek yavaştır; tahmin saldırısı pahalı olur.

**Oturum.** Girişte rastgele bir anahtar üretilir, çereze konur; veritabanında yalnızca özeti durur. JWT yerine bunu seçtim: çıkışta veya parola değişince oturumu silmek tek satır.

**Çerez bayrakları.** `HttpOnly` (JavaScript okuyamaz), `Secure` (yalnızca HTTPS), `SameSite=Strict` (başka siteden gönderilmez).

**CSRF.** Başka bir site senin adına istek attıramasın diye veri değiştiren her istek `X-Requested-With: randevu` başlığı ister. Yabancı bir site bu başlığı izinsiz ekleyemez.

**XSS.** Müşteri adı gibi yazılar `innerHTML` ile değil `textContent` ile basılır. Ayrıca CSP başlığı sayfada yalnızca kendi dosyalarımızın çalışmasına izin verir.

**Hız sınırı.** Giriş: aynı adresten 15 dakikada 5 deneme (doğru giriş sayacı sıfırlar), toplamda 50. Randevu: aynı adresten saatte 8, bir telefonla en fazla 2 açık randevu. Bedeli: biri bilerek 50 yanlış deneme yaptırırsa dükkân sahibi de 15 dakika bekler.

**Dükkân açma kodu.** Kod olmasa adresi bulan herkes listeye dükkân ekleyebilirdi. Kod her açılışta yeniden üretilip sunucu kayıtlarına yazılır; yalnızca siteyi işleten görür.

**Örnek veri.** `DEMO=1` ve veritabanı boşsa hayali dükkânlar yüklenir. Yönetici hesabı oluşturulmaz, böylece kodda parola olmaz. Sayfada bunların örnek olduğu yazar.

**Randevu anahtarı adresin `#` sonrasında.** Tarayıcı bu kısmı sunucuya göndermez, böylece sunucu kayıtlarına düşmez.

**SQLite.** Bu ölçek için yeterli, kurulumu yok. Birden çok sunucu gerekirse PostgreSQL'e geçilir.

**Framework'süz JavaScript.** Ekran az; React öğrenmeden önce tarayıcının kendisini anlamak için.

## Canlıya alma nasıl yapıldı

- **Render:** GitHub'daki kodu alır, `requirements.txt` ile paketleri kurar, başlatma komutunu çalıştırır.
- **Kalıcı disk yok:** Ücretsiz planda site uykuya geçince veya yeniden başlayınca veritabanı silinir. Gösterim için kabul edildi; gerçek dükkânda kalıcı bir veritabanı şart.
- **Ortam değişkenleri:** `TRUST_PROXY`, `CLIENT_IP_HEADER`, `SHOP_TZ`, `DEMO`. Aynı kod bilgisayarında ve sunucuda farklı ayarla çalışsın diye koda yazılmadı.
- **`TRUST_PROXY=1`:** Sunucuda istekler önce sağlayıcının vekil sunucusuna gelir. Gerçek ziyaretçi adresi bir başlıkta taşınır (Render'da `CF-Connecting-IP`); hız sınırı onu kullanır. Yanlış başlığa güvenilirse biri sahte adres yazıp sınırı atlatabilir.
- **`$PORT`:** Hangi kapıdan dinleneceğini Render söyler.
- **Sağlık kontrolü `/saglik`:** Yeni sürüm cevap vermezse yayına alınmaz.
- **Otomatik yükleme:** `main` dalına `git push` yapınca Render yeni sürümü kendisi kurar.

## 5. Kendini sına

Cevaplayamadığın soru, o dosyaya dönmen gereken yer.

1. `GET` istekleri neden CSRF başlığı istemiyor?
2. `_available` neden hem listelerken hem kaydederken çağrılıyor?
3. `transaction` içinde hata fırlarsa ne olur?
4. Tetikleyiciyi silersen hangi test kırılır? (Deneyip gör.)
5. `TRUST_PROXY` açık olmaması gereken bir yerde açılırsa ne olur?
6. Parola değişince diğer telefondaki oturum neden kapanıyor?

## 6. Kendin ekle (kolaydan zora)

1. Randevu süresi adımını 15'ten 10 dakikaya çevir, hangi testler etkileniyor bak.
2. Dükkân listesine semte göre arama kutusu ekle.
3. Öğle arası ekle: `hours` tablosuna iki sütun, `free_starts`'a bir dolu aralık, bir test.
4. Berbere izin günü ekle: yeni tablo, yeni panel adresi, test.
