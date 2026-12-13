# Gizlilik Politikası

Bu politika, **{{app}}** mobil uygulamasını ve uygulamanın bağlandığı sunucu hizmetini ("Hizmet") kullanırken
kişisel verilerinizin nasıl toplandığını, kullanıldığını, saklandığını ve silindiğini açıklar.

**Veri sorumlusu:** {{controller}}
**İletişim:** {{email}}

## 1. Topladığımız veriler

| Veri | Örnek | Neden |
|---|---|---|
| Hesap bilgileri | Kullanıcı adı, e-posta, ad, soyad, şifre (yalnızca tek yönlü şifrelenmiş hâli); Google ile girişte Google hesap kimliğiniz ve e-postanız | Hesabınızı oluşturmak, giriş yapmanızı sağlamak |
| Finansal kayıtlar | Hesap adları ve bakiyeleri, gelir/gider kayıtları, kategoriler, düzenli ve taksitli ödemeler, yatırım, vadeli mevduat, fon ve diğer yatırım kayıtları | Bütçe, raporlama ve yatırım takibi özelliklerini sunmak |
| Banka/kart ekstreleri | Yüklediğiniz PDF/Excel dosyası; içinden çıkarılan tarih, açıklama ve tutar satırları | Hareketleri sizin yerinize içe aktarmak |
| Güvenlik ve onay kayıtları | IP adresi, oturum bilgileri, metinleri onayladığınız tarih ve cihaz bilgisi | Hesap güvenliği, kötüye kullanımın önlenmesi, yasal yükümlülükler |
| Fotoğraf ve sesle ekleme (isteğe bağlı) | Çektiğiniz/seçtiğiniz fotoğraf (fiş, fatura, ekran görüntüsü) veya söylediğiniz/yazdığınız cümlenin metni | Hareketleri sizin yerinize hazırlamak |
| Asistan sohbetleri (isteğe bağlı) | Aylık özet asistanına yazdığınız sorular ve aldığınız yanıtlar | Ay özetinizi yorumlamak, eski sohbetlerinizi göstermek |
| Plus aboneliği (isteğe bağlı) | Aboneliğinizin durumu, planı (aylık / yıllık), başlangıç ve yenilenme/bitiş tarihi, mağaza işlem kimliği | Plus özelliklerini sunmak, aboneliği doğrulamak |
| Sorun bildirimleri (isteğe bağlı) | Yazdığınız mesaj; uygulama sürümü, cihaz türü, açık olan ekran ve varsa hata mesajı; eklemeyi seçtiğiniz dosyalar (ekran görüntüsü, ekstre) | Bildirdiğiniz sorunu incelemek ve çözmek |

**Ekstreler:** Ekstrelerden kart numarası, adres veya kimlik bilgisi okunmaz; yalnızca harcama satırları çıkarılır.
Yüklenen dosya, işlendikten hemen sonra sunucudan silinir.

**Ekstrenin ikinci okuması (yapay zekâ):** Ekstre okuyucumuz bir ekstreyi okuyamazsa veya okuduğu satırlar
ekstrenin kendi toplamlarıyla tutmazsa, ekstrenin metni otomatik olarak ikinci bir okumaya gönderilir. Bu okuma
**Anthropic, PBC** (ABD) tarafından sunulan **Claude** yapay zekâ hizmetiyle yapılır. Göndermeden önce metindeki
ad-soyad, adres, kart, IBAN, hesap, müşteri ve T.C. kimlik numaraları, telefon ve e-posta adresleri maskelenir;
dosyanın kendisi gönderilmez. Giden metinde işlem tarihleri, tutarlar ve işlem açıklamaları (ör. iş yeri adları)
bulunur. İkinci okumanın sonucu yalnızca ekstrenin kendi toplamlarıyla doğrulanırsa kullanılır; doğrulanmazsa
okuyucumuzun sonucu gösterilir.

**Ekstre okuyucusunun geliştirilmesi:** İkinci okumaya giden ekstrelerin maskelenmiş metni, iki okumanın
sonuçları ve okuyucumuzun nerede hata yaptığına dair yapay zekâ analizi, okuyucuyu geliştirmek için hesabınızla
ilişkilendirilmeden en fazla **180 gün** saklanır ve sonra silinir. Ayrıca her ekstre okumasının anonim istatistiği
(banka, ekstre türü, dosya türü, doğrulama sonucu, satır sayısı; ekstre içeriği yok) tutulur.

**Aylık özet asistanı (yapay zekâ):** Asistanı yalnızca siz bir soru yazdığınızda kullanırız. Sorunuz, o sohbetteki
önceki mesajlar ve sorduğunuz ayın özeti (gelir, gider ve kategori toplamları, son aylarla kıyas, o ayın gider
satırlarının tarih, tutar, kategori ve açıklamaları, fon ve yatırım toplamları) yanıt üretmesi için **Anthropic,
PBC** (ABD) tarafından sunulan **Claude** hizmetine gönderilir. Göndermeden önce açıklamalardaki rakamlar (kart,
hesap, telefon numarası gibi) maskelenir, kişiler arası transferlerin açıklaması gönderilmez; adınız, e-postanız ve
hesap adlarınız gönderilmez. Sohbetler eski mesajlarınızı görebilmeniz için hesabınız açık olduğu sürece saklanır
ve hesabınız silinince birlikte silinir. Asistanın yanıtları yapay zekâ ile üretilir, hata içerebilir ve yatırım
ya da finansal danışmanlık değildir.

**Fotoğraf ve sesle ekleme (yapay zekâ):** Bir fotoğraf çektiğinizde ya da seçtiğinizde fotoğraf, sesle
eklemede ise söylediğiniz cümlenin metni; bugünün tarihi ve kategori adlarınızla birlikte, kaydedilecek hareketleri
önermesi için **Anthropic, PBC**'nin (ABD) **Claude** hizmetine gönderilir. Fotoğraf okunduktan hemen sonra
sunucudan silinir; önerilen hareketler siz onaylayıp kaydetmedikçe hesabınıza eklenmez. Hesap adlarınız, adınız
ve e-postanız gönderilmez. Lütfen kart numarası veya kimlik bilgisi görünen fotoğraflar göndermeyin.
**Ses:** Sesiniz telefonunuzun kendi ses tanıma hizmetiyle (Android'de genellikle Google) yazıya çevrilir; bu
işlem telefonunuzun ve o hizmetin ayarlarına tabidir. Ses kaydı bize gönderilmez ve saklanmaz, yalnızca ortaya
çıkan metin gönderilir. Uygulama mikrofon iznini yalnızca siz mikrofon düğmesine dokunduğunuzda kullanır.

**Plus aboneliği:** Plus, Google Play üzerinden satın alınan ve iptal edilene kadar yenilenen bir aboneliktir;
ödeme ve kart bilgileriniz bize ulaşmaz. Aboneliği doğrulamak ve durumunu takip etmek için **RevenueCat, Inc.**
(ABD) hizmeti kullanılır; RevenueCat'e hesabınızın rastgele kimliği ve satın alma bilgileri (ürün, tarih, mağaza
işlem kimliği) iletilir, adınız, e-postanız ve finansal kayıtlarınız iletilmez. Aboneliği Google Play >
Abonelikler'den iptal edebilirsiniz.

**PDF rapor:** Aylık özet PDF'i istediğiniz anda sunucuda üretilir, saklanmaz; indirme bağlantısı 10 dakika
geçerlidir.

**Sorun bildirimleri:** "Sorun bildir" ile yalnızca sizin yazdığınız mesaj ve yukarıdaki teknik bilgiler gönderilir.
Bir ekstreyle ilgili sorun bildirirken, onay vermeniz hâlinde o ekstre dosyası da inceleme için gönderilir; aksi
hâlde gönderilmez. Bildirime eklenen dosyalar sorun çözülünce, en geç **30 gün** içinde silinir. Bildirim mesajları
hesabınız açık olduğu sürece saklanır ve hesabınız silinince birlikte silinir.

**Cihazınızda kalan veriler:** Tema, varsayılan hesap gibi uygulama ayarları yalnızca cihazınızda tutulur ve
sunucuya gönderilmez. Oturum anahtarları cihazınızın şifreli deposunda saklanır.

Uygulamada **reklam, reklam kimliği, konum, rehber, kamera veya analiz/izleme aracı kullanılmaz.**

## 2. Verileri nasıl kullanırız
- Hizmetin temel işlevlerini sunmak (kayıt tutma, özetler, raporlar, ekstre içe aktarma).
- Hesabınızın ve Hizmetin güvenliğini sağlamak.
- Bildirdiğiniz sorunları incelemek, hataları gidermek ve size yanıt vermek.
- Ekstre okuyucusunun doğruluğunu ölçmek ve geliştirmek.
- İstediğinizde aylık özetinizi asistanla yorumlamak.
- İstediğinizde fotoğraftan veya sesten hareket önerileri hazırlamak.
- Plus aboneliğinizi doğrulamak ve Plus özelliklerini sunmak.
- Yasal yükümlülükleri yerine getirmek ve haklarınızla ilgili başvurularınızı yanıtlamak.

Verileriniz pazarlama amacıyla kullanılmaz ve satılmaz; yalnızca 3. bölümde sayılan hizmet sağlayıcılar
aracılığıyla, bu amaçlarla işlenir.

## 3. Verilerin saklandığı yer ve aktarım
- Verileriniz Türkiye'de bulunan sunucuda saklanır.
- Uygulama ile sunucu arasındaki tüm trafik şifreli (HTTPS/TLS) iletilir. Bu bağlantı hizmeti Cloudflare, Inc.
  altyapısı üzerinden sağlanır; trafik bu altyapıdan geçerken IP adresiniz ve iletilen veriler Cloudflare
  sunucularında işlenebilir.
- Okuyucumuzun doğrulayamadığı ekstrelerin maskelenmiş metni, ikinci okuma için Anthropic, PBC'nin (ABD)
  Claude hizmetine gönderilir (yurt dışına aktarım; ayrıntılar 1. bölümde). Anthropic bu veriyi kendi gizlilik
  koşulları çerçevesinde işler.
- Asistana sorduğunuz sorular ve ilgili ayın maskelenmiş özeti, yanıt üretilmesi için aynı hizmete gönderilir
  (yurt dışına aktarım; ayrıntılar 1. bölümde).
- Fotoğrafla / sesle eklemede gönderdiğiniz fotoğraf veya metin, hareket önerisi için aynı hizmete gönderilir
  (yurt dışına aktarım; ayrıntılar 1. bölümde).
- Google ile giriş yaparsanız oturum açma Google LLC (ABD) üzerinden yapılır; Google bize yalnızca hesap kimliğinizi,
  e-postanızı ve adınızı iletir. Şifreniz veya Google hesabınızdaki diğer veriler bize ulaşmaz.
- Plus aboneliği Google Play (Google LLC, ABD) üzerinden satın alınır; abonelik doğrulaması için RevenueCat, Inc.
  (ABD) hizmeti kullanılır (yurt dışına aktarım; ayrıntılar 1. bölümde).
- Altın, gümüş ve döviz fiyatları kamuya açık kaynaklardan (TCMB, Altınkaynak) alınır; bu kaynaklara sizinle
  ilgili hiçbir veri gönderilmez.
- Yasal zorunluluk hâlinde, yalnızca yetkili kamu kurumlarının usulüne uygun talepleri üzerine paylaşım yapılabilir.

## 4. Güvenlik
Şifreler geri döndürülemez biçimde saklanır, tüm iletişim şifrelidir, her kullanıcı yalnızca kendi verisine
erişebilir ve ekstre dosyaları işlendikten sonra silinir. Hiçbir sistem tamamen risksiz değildir; bir güvenlik
ihlali olması durumunda yasal süreler içinde bilgilendirme yapılır.

## 5. Saklama süresi, hesabı dondurma ve silme
- Verileriniz hesabınız açık olduğu sürece saklanır.
- **Hesabı dondurma:** Uygulamada hesabınızı dondurabilirsiniz. Verileriniz korunur; tekrar giriş yaptığınızda
  hesabınız yeniden açılır.
- **Hesabı silme:** Uygulamada **Diğer > Hesabı sil** bölümünden veya web üzerinden silme talebinde
  bulunabilirsiniz. Talepten sonra hesabınız kilitlenir ve **30 gün** içinde giriş yaparak talebinizi iptal
  edebilirsiniz. 30 günün sonunda hesabınız ve ona bağlı tüm veriler (finansal kayıtlar, ekstre satırları, onay
  kayıtları dâhil) kalıcı olarak silinir. Yedek kopyalardaki veriler yedekleme döngüsü içinde silinir.
- İkinci okumaya giden ekstrelerin maskelenmiş metni ve okuma sonuçları en fazla 180 gün saklanır.
- Güvenlik amaçlı sunucu erişim kayıtları sınırlı süre tutulur ve düzenli olarak silinir.

## 6. Haklarınız
6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK) kapsamındaki haklarınız ve başvuru yöntemi
**KVKK Aydınlatma Metni**'nde açıklanmıştır. Sorularınız ve talepleriniz için {{email}} adresine yazabilirsiniz;
başvurular en geç 30 gün içinde ücretsiz yanıtlanır.

## 7. Çocuklar
Hizmet 18 yaşından küçükler için tasarlanmamıştır ve bilerek bu yaştaki kişilerden veri toplanmaz.

## 8. Değişiklikler
Bu politika güncellendiğinde yeni sürüm uygulamada gösterilir ve devam etmeden önce onayınız istenir.
Her sürümün numarası ve yürürlük tarihi bu sayfanın başında yer alır.
