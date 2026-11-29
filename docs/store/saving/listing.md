# Bütçe Defteri · Play Store sayfası (tr-TR)

Play Console > Büyüme > **Mağazadaki varlık > Ana mağaza girişi** alanlarına kopyalanacak metinler ve görseller.

| Alan | Değer |
|---|---|
| Uygulama adı (en fazla 30) | Bütçe Defteri: Harcama Takibi |
| Kısa açıklama (en fazla 80) | Gelir ve giderini takip et, kart ekstreni yükle, harcamaların otomatik eklensin. |
| Uygulama simgesi | `play_icon_512.png` (512×512) |
| Öne çıkan grafik | `feature_graphic_1024x500.png` (1024×500) |
| Telefon ekran görüntüleri | en az 2, en fazla 8; dikey, telefondan alınır (bkz. alt kısım) |
| Kategori | Finans |
| E-posta | geliştirici iletişim e-postası (Play Console hesabındaki) |
| Web sitesi | https://appmanager.com.tr (isteğe bağlı) |

## Tam açıklama (en fazla 4000)

```
Bütçe Defteri; gelirini, harcamalarını, ödemelerini ve birikimini tek yerde tutan sade bir bütçe defteri.

KART EKSTRENİ YÜKLE, HARCAMALAR KENDİLİĞİNDEN GELSİN
Bankandan indirdiğin PDF veya Excel ekstreyi yükle; işlemler satır satır okunur, kategorileri önerilir. Okunan
satırlar ekstrenin kendi toplamlarıyla karşılaştırılır: dönem borcu, harcamalar ve ödemeler tutuyorsa
"doğrulandı" görürsün, tutmuyorsa hangi satırı kontrol etmen gerektiği gösterilir. Neyin aktarılacağına sen
karar verirsin. Ekstre dosyası okunduktan sonra silinir; kart numarası okunmaz.

HESAPLAR VE BAKİYELER
Banka hesaplarını, kredi kartlarını ve nakdini ekle. Bakiyeler girdiğin işlemlerden hesaplanır; kartın kesim
gününü yazarsan harcamaları aylık özette ekstre dönemine göre görürsün.

DÜZENLİ ÖDEMELER VE TAKSİTLER
Kira, aidat, faturalar, abonelikler ve kredi taksitleri için ödeme planı oluştur. Yaklaşan ödemeleri gör,
istersen ödeme gününde otomatik işlensin.

BİRİKİM VE YATIRIM
Altın, gümüş, dolar ve euro birikimlerini kaydet; güncel fiyatlarla toplam değerini takip et.

AYLIK ÖZET VE RAPORLAR
Ay ay gelir, gider ve birikim oranını gör; harcamalarının kategorilere göre dağılımını ve önceki aylarla
karşılaştırmasını incele.

GİZLİLİK
Reklam yok. Verilerin yalnızca senin hesabına bağlıdır ve hiçbir üçüncü tarafla paylaşılmaz. Hesabını ve tüm
verilerini istediğin zaman uygulamadan silebilirsin.

Bütçe Defteri bir banka uygulaması değildir; bankana bağlanmaz, para transferi yapmaz. Yalnızca senin girdiğin ve
yüklediğin kayıtları düzenler.
```

## Ekran görüntüleri
Hazır: `screenshots/` (1080×1920, 9:16, açık tema, `seed_demo_data` örnek verisi, `inceleme` hesabı). Yükleme sırası
dosya adlarındaki numara: 1 Özet · 2 Ekle menüsü (ekstre yükle) · 3 Hareketler · 4 Otomatik ödemeler · 5 Kategori
dağılımı · 6 Aylık trend · 7 Yatırımlar.

Yeniden çekmek için: `flet run --web` (mobile/, `SAVING_API_URL` yerel API) + Playwright, 360×640 görünüm, ölçek 3.
Play kuralı: uzun kenar kısa kenarın en fazla 2 katı (20:9 tam ekran görüntüler reddedilir). Gerçek kişisel veri
içeren ekran görüntüsü kullanmayın.
