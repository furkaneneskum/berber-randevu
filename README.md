# Barber Appointment System (Berber Randevu)

Berber ve kuaför dükkânları için randevu sitesi. Müşteri dükkânı ve berberi seçer, boş saatten üyelik açmadan randevu alır; her dükkân kendi randevularını kendi panelinden yönetir.

Yazılım mühendisliği öğrencisi olarak backend konularını (veritabanı, API tasarımı, kimlik doğrulama) çalışmak için geliştirdim.

**Canlı demo:** https://berber-randevu-nav6.onrender.com (dükkânlar örnektir; gerçek ad ve numara yazmayın. Site uyku modundaysa ilk açılış yaklaşık bir dakika sürebilir.)

## Ekran görüntüleri

| Dükkân seçimi | Randevu alma | Onay | Randevum |
|---|---|---|---|
| <img src="docs/dukkanlar.png" width="240" alt="Dükkân listesi"> | <img src="docs/musteri.png" width="240" alt="Randevu alma ekranı"> | <img src="docs/onay.png" width="240" alt="Randevu onayı"> | <img src="docs/randevum.png" width="240" alt="Randevu görüntüleme ve iptal"> |

| Günün randevuları | Günün cirosu | Takvim | Ayarlar |
|---|---|---|---|
| <img src="docs/panel.png" width="200" alt="Dükkân paneli"> | <img src="docs/ciro.png" width="200" alt="Günlük ciro ve kesim istatistiği"> | <img src="docs/takvim.png" width="200" alt="Aylık takvim"> | <img src="docs/ayarlar.png" width="200" alt="Ayarlar"> |

## Özellikler

- Dükkân, berber, hizmet, gün ve saat seçerek randevu alma (14 gün ileriye kadar)
- Birden çok dükkân: her birinin ayrı hizmetleri, berberleri, saatleri ve paneli var; biri diğerinin verisini göremez
- Kişiye özel bağlantıyla randevuyu görme ve iptal etme
- Panel: günün randevuları, geldi / gelmedi / iptal, hizmet, berber ve çalışma saati ayarları
- Günlük ve aylık ciro, hizmete göre kesim sayısı ("Geldi" işaretlenenlerden)
- Sade aylık takvim: yalnızca randevu sayısı, geçen ay ile gelecek ay arası
- Aynı berbere üst üste randevu veritabanı seviyesinde engellenir
- Parolalar scrypt ile özetlenir, giriş denemeleri sınırlıdır, yeni dükkân yalnızca açma koduyla eklenir

## Teknoloji

Python, FastAPI, SQLite, HTML/CSS ve sade JavaScript.

## Bilgisayarda çalıştırma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
DEMO=1 COOKIE_SECURE=0 uvicorn app.main:app --reload
```

Windows PowerShell'de son satır yerine:

```powershell
$env:DEMO="1"; $env:COOKIE_SECURE="0"; uvicorn app.main:app --reload
```

`DEMO=1`, veritabanı boşsa üç örnek dükkân yükler (hayalidir, yönetici hesapları yoktur). Kendi dükkânınız için `http://localhost:8000/panel` adresinde "Yeni dükkân ekle"ye basın. Dükkân açma kodu terminalde yazar; hazır parola yoktur.

Parola unutulursa: `python -m app.reset_password KULLANICI_ADI`

## Testler

```bash
pytest
```

Tarayıcıda uçtan uca kontrol için `tests/browser_check.py` dosyasının başındaki adımlara bakın.

## Canlıya alma (Render, ücretsiz plan)

1. Bu depodan yeni bir Web Service oluşturun. Plan olarak **Free** seçin.
2. Derleme komutu `pip install -r requirements.txt`, başlatma komutu `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, sağlık kontrolü yolu `/saglik`.
3. Değişkenler: `TRUST_PROXY=1`, `CLIENT_IP_HEADER=cf-connecting-ip`, `SHOP_TZ=Asia/Nicosia`, gösterim için `DEMO=1`
4. Dükkân açmak için `/panel` adresinde "Yeni dükkân ekle"; kod servis kayıtlarındadır (logs). En son satırdaki kod geçerlidir.

**Dikkat:** Ücretsiz planda kalıcı disk yoktur. Site uykuya geçince, yeniden başlayınca veya güncellenince veritabanı silinir: örnek dükkânlar yeniden yüklenir, elle açılan dükkânlar ve randevular kaybolur. Bu haliyle yalnızca gösterim içindir; gerçek bir dükkân için kalıcı bir veritabanı gerekir.

## Bilinen sınırlar

- Telefon numarası SMS ile doğrulanmaz.
- Her dükkânın tek yönetici hesabı vardır.
- Öğle arası ve berbere özel izin günü yoktur.
- Eski randevular (ad ve telefon) otomatik silinmez.
