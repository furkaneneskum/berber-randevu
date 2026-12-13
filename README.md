# Berber Randevu

Küçük bir berber veya kuaför dükkânı için randevu sistemi. Müşteri telefonundan boş saati seçer, üyelik açmadan randevu alır; dükkân sahibi günün randevularını panelden yönetir.

Yazılım mühendisliği öğrencisi olarak backend konularını (veritabanı, API tasarımı, kimlik doğrulama) çalışmak için geliştirdim.

## Ekran görüntüleri

| Randevu alma | Onay | Randevum |
|---|---|---|
| <img src="docs/musteri.png" width="240" alt="Randevu alma ekranı"> | <img src="docs/onay.png" width="240" alt="Randevu onayı"> | <img src="docs/randevum.png" width="240" alt="Randevu görüntüleme ve iptal"> |

| Günün randevuları | Günün cirosu | Takvim | Ayarlar |
|---|---|---|---|
| <img src="docs/panel.png" width="200" alt="Dükkân paneli"> | <img src="docs/ciro.png" width="200" alt="Günlük ciro ve kesim istatistiği"> | <img src="docs/takvim.png" width="200" alt="Aylık takvim"> | <img src="docs/ayarlar.png" width="200" alt="Ayarlar"> |

## Özellikler

- Hizmet, usta, gün ve saat seçerek randevu alma (14 gün ileriye kadar)
- Kişiye özel bağlantıyla randevuyu görme ve iptal etme
- Panel: günün randevuları, geldi / gelmedi / iptal, hizmet, usta ve çalışma saati ayarları
- Günlük ve aylık ciro, hizmete göre kesim sayısı ("Geldi" işaretlenenlerden)
- Sade aylık takvim: yalnızca randevu sayısı, geçen ay ile gelecek ay arası
- Aynı ustaya üst üste randevu veritabanı seviyesinde engellenir
- Parolalar scrypt ile özetlenir, giriş denemeleri sınırlıdır, ilk kurulum kodla korunur

## Teknoloji

Python, FastAPI, SQLite, HTML/CSS ve sade JavaScript.

## Bilgisayarda çalıştırma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
COOKIE_SECURE=0 uvicorn app.main:app --reload
```

Windows PowerShell'de son satır yerine:

```powershell
$env:COOKIE_SECURE="0"; uvicorn app.main:app --reload
```

`http://localhost:8000/panel` adresini açın. Kurulum kodu terminalde yazar. Yönetici hesabını bu ekranda oluşturursunuz; hazır parola yoktur.

Parola unutulursa: `python -m app.reset_password`

## Testler

```bash
pytest
```

Tarayıcıda uçtan uca kontrol için `tests/browser_check.py` dosyasının başındaki adımlara bakın.

## Canlıya alma (Render, ücretsiz plan)

1. Bu depodan yeni bir Web Service oluşturun. Plan olarak **Free** seçin.
2. Derleme komutu `pip install -r requirements.txt`, başlatma komutu `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, sağlık kontrolü yolu `/saglik`.
3. Değişkenler: `TRUST_PROXY=1`, `CLIENT_IP_HEADER=cf-connecting-ip`, `SHOP_TZ=Asia/Nicosia`
4. `/panel` adresini açın, kurulum kodunu servis kayıtlarından (logs) alın. En son satırdaki kod geçerlidir.

**Dikkat:** Ücretsiz planda kalıcı disk yoktur. Site uykuya geçince, yeniden başlayınca veya güncellenince veritabanı silinir ve kurulum baştan yapılır. Bu haliyle yalnızca gösterim içindir; gerçek bir dükkân için kalıcı bir veritabanı gerekir.

## Bilinen sınırlar

- Telefon numarası SMS ile doğrulanmaz.
- Tek yönetici hesabı vardır.
- Öğle arası ve ustaya özel izin günü yoktur.
- Eski randevular (ad ve telefon) otomatik silinmez.
