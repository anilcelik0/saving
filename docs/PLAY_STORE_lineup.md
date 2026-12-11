# Google Play · Uygulama içeriği beyanları (Line Up · slug `lineup`)

Play Console > uygulama > **Politika > Uygulama içeriği** altındaki formlar için hazır cevaplar (Bütçe Defteri'nin
karşılığı: `docs/PLAY_STORE.md`). Hesap tipi **kişisel**: üretimden önce 12+ test kullanıcısıyla 14 günlük kapalı test.

| Alan | Değer |
|---|---|
| Uygulama adı | Line Up |
| Paket adı | `tr.com.appmanager.lineup` (kesin, 2026-12-11; ilk yüklemeden sonra değiştirilemez) |
| Kategori | Oyun > **Bilgi yarışması** (Trivia) |
| Gizlilik politikası URL'si | https://appmanager.com.tr/legal/lineup/privacy/ |
| Hizmet şartları URL'si | https://appmanager.com.tr/legal/lineup/terms/ (yayınlandıktan sonra açılır) |
| KVKK aydınlatma metni | https://appmanager.com.tr/legal/lineup/kvkk/ |
| Hesap silme URL'si | https://appmanager.com.tr/account/delete/lineup/ |

> Güncel metinlerin sayfalarda görünmesi için sunucuda yayınlanmaları gerekir (9.3; yeni sürüm, herkes yeniden onaylar):
> `docker compose exec web python manage.py publish_legal_documents lineup`

---

## 1. Gizlilik politikası
URL: `https://appmanager.com.tr/legal/lineup/privacy/`

## 2. Uygulama erişimi (App access)
**Tüm işlevler özel erişim gerektirmeden kullanılabilir.** İlk açılışta Google ile giriş penceresi kapatılırsa misafir
hesap otomatik açılır. (Plus ve deste satın alma ödeme gerektirir; Google bunu kısıtlı erişim saymaz.)

## 3. Reklamlar
**Evet**, uygulamada reklam var (AdMob, yalnızca kullanıcının seçerek izlediği ödüllü reklamlar).

## 4. İçerik derecelendirmesi (IARC anketi)
- Kategori: **Oyun** (Bilgi yarışması / kelime değil)
- Şiddet, korku, cinsellik, küfür, uyuşturucu, ayrımcılık: **Hayır**
- Kumar / benzetimli kumar: **Hayır** (rastgele ödül kutusu yok; "Rastgele" yalnızca kategori seçer)
- Kullanıcılar birbirleriyle etkileşim kurabiliyor mu: **Evet** (meydan okuma, kullanıcı adıyla davet; serbest
  sohbet yok)
- Kullanıcılar içerik paylaşabiliyor mu: **Evet** (Plus: kendi destesini yalnızca davet ettiği Plus üyeleriyle;
  şikâyet + engelleme var)
- Konum paylaşımı: **Hayır** · Dijital ürün satın alma: **Evet**
- Beklenen sonuç: **3+ / Herkes**, ek bilgiler "Kullanıcılar etkileşimde bulunur", "Uygulama içi satın alma"

## 5. Hedef kitle ve içerik
- Hedef yaş grupları: **13-15, 16-17, 18 ve üzeri** (gizlilik politikası 13 yaş altını kapsamıyor; 13 altı seçilirse
  Aileler politikası ve Aileler için sertifikalı reklam SDK'sı zorunlu olur)
- Uygulama çocukların ilgisini çekecek şekilde tasarlandı mı: **Hayır**

## 6. Finansal özellikler
**Hiçbiri.** (Jeton yalnızca uygulama içi sanal para; paraya çevrilmez, transfer edilmez.)

## 7. Diğer beyanlar
Haber: **Hayır** · Sağlık: **Hayır** · Devlet: **Hayır** · Hassas izinler (konum, SMS, arama kaydı, tüm dosyalar,
tam zamanlı alarm): **Kullanılmıyor**. Bildirim izni (Android 13+) istenir.

**Reklam kimliği (Advertising ID) beyanı:** **Evet**, kullanılıyor. Amaç: **Reklam veya pazarlama** (AdMob).
`com.google.android.gms.permission.AD_ID` izni AdMob SDK'sıyla birleşik manifest'e gelir.

**Tacirlik durumu (AB DSA):** satış var (jeton, Plus) → **Evet, tacirim** cevabı beklenir; adres ve telefon AEA
kullanıcılarına mağazada gösterilir. Yalnızca Türkiye'de dağıtılsa da form doldurulur. *(Karar: senin.)*

## 8. Veri güvenliği (Data safety)

### Genel sorular
| Soru | Cevap |
|---|---|
| Uygulama gerekli kullanıcı veri türlerini topluyor veya paylaşıyor mu? | **Evet** |
| Toplanan tüm veriler aktarım sırasında şifreleniyor mu? | **Evet** (HTTPS) |
| Kullanıcıların verilerinin silinmesini isteyebileceği bir yol sunuyor musunuz? | **Evet** (uygulama içi + web URL'si) |

### Veri türleri
"Paylaşılır" yalnızca AdMob SDK'sının topladıkları için işaretlenir (Google'ın AdMob veri beyanı rehberine göre;
Firebase Cloud Messaging, RevenueCat ve Cloudflare bizim adımıza hizmet verir, "paylaşım" sayılmaz).

| Kategori > Veri türü | Toplanır / Paylaşılır | Zorunlu mu | Amaç |
|---|---|---|---|
| Kişisel bilgiler > **Ad** (Google ile girişte) | Toplanır | İsteğe bağlı | Hesap yönetimi |
| Kişisel bilgiler > **E-posta adresi** | Toplanır | İsteğe bağlı | Hesap yönetimi |
| Kişisel bilgiler > **Kullanıcı kimlikleri** (kullanıcı adı, hesap kimliği, Google hesap kimliği) | Toplanır | Zorunlu | Hesap yönetimi, Uygulama işlevselliği |
| Finansal bilgiler > **Satın alma geçmişi** (jeton paketleri, Plus, jeton hareketleri) | Toplanır | İsteğe bağlı | Uygulama işlevselliği |
| Uygulama etkinliği > **Uygulama etkileşimleri** (turlar, hamleler, skorlar) | Toplanır | Zorunlu | Uygulama işlevselliği |
| Uygulama etkinliği > **Diğer kullanıcı tarafından oluşturulan içerik** (kendi desteler, hata bildirimi ve şikâyet mesajları) | Toplanır | İsteğe bağlı | Uygulama işlevselliği |
| Uygulama bilgileri ve performansı > **Diğer uygulama performans verileri** (yalnızca bildirimle: sürüm, cihaz türü, ekran) | Toplanır | İsteğe bağlı | Uygulama işlevselliği |
| Cihaz veya diğer kimlikler > **Cihaz veya diğer kimlikler** (bildirim kimliği; AdMob: reklam kimliği) | Toplanır, **Paylaşılır** (reklam kimliği) | Zorunlu | Uygulama işlevselliği, Reklam veya pazarlama, Sahtekârlığı önleme |
| Konum > **Yaklaşık konum** (AdMob, IP adresinden) | **Paylaşılır** | Zorunlu | Reklam veya pazarlama |
| Uygulama bilgileri ve performansı > **Kilitlenme günlükleri**, **Tanılama** (AdMob SDK) | **Paylaşılır** | Zorunlu | Reklam veya pazarlama, Analiz |

Formu doldururken Google'ın güncel AdMob rehberine bir kez bakılmalı: https://developers.google.com/admob/android/privacy/play-data-disclosure

**Toplanmayanlar:** hassas konum, kişiler, fotoğraf/video, ses, takvim, SMS/arama, sağlık, web geçmişi.

## 9. Hesap silme
- Uygulama içi yol: **Profil > Hesap > Hesabı sil**
- Web bağlantısı: **https://appmanager.com.tr/account/delete/lineup/**
- İşleyiş: talep → hesap kilitlenir → **30 gün** içinde giriş yapılırsa iptal edilebilir → süre dolunca hesap ve
  bağlı tüm veriler (oyun kayıtları, jeton, desteler, kendi desteler, onay kayıtları) kalıcı olarak silinir.
  Google Play aboneliği ayrıca iptal edilmelidir.

## 10. Kapalı test
- AAB: `mobile_lineup\packaging\build.ps1 aab <n>` (Docker; yükleme anahtarı `~\keys\lineup\`, depoda değil; her
  yüklemede daha büyük `<n>`). Play App Signing açık kalır (Google'ın uygulama imzalama anahtarı).
- Test > **Kapalı test** kanalı, AAB, test kullanıcıları (e-posta listesi ya da Google Grubu), katılım bağlantısı.
- En az **12 test kullanıcısı**, **14 gün kesintisiz**. Sonra Kontrol paneli > **Üretim erişimi başvurusu**.
- Ödeme profili test sırasında gelirse: ürünler + RevenueCat, sonra satın almalı yeni AAB (test süresini sıfırlamaz).

---

### Açık noktalar (yayından önce)
- **Kullanıcı içeriği (UGC) politikası:** tamam (2026-12-11): ilk kendi desteden önce içerik kuralları onaylatılıyor;
  şikâyet ve engelleme var.
- **Kullanıcı adı:** tamam (2026-12-11): Google ile girişte rastgele ad (`oyuncu123456`), kayıtlı kullanıcı profilden
  değiştirebiliyor.
- **IMDb puanı:** lisansı ticari olmayan kullanım içindir; karar (2026-12-11): kalıyor.
- Yasal metinlerin bir hukukçuya gösterilmesi önerilir (KVKK md. 9 yurt dışı aktarım, VERBİS).
