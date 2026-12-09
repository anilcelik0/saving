# Line Up kart kuralları

Kart ya da deste hazırlayan herkes (insan veya Claude) bu kurallara uyar. Kurallar değişirse önce bu dosya güncellenir.
Kullanıcının kendi destesi (Plus) bu dosyanın kapsamında değildir.
Kategori ağacı: [HIERARCHY_lineup.md](HIERARCHY_lineup.md).

## 1. Yapı

```
Kategori (Futbol)
└── Alt kategori (Galatasaray)
    ├── Deste (Galatasaray 1) → 12 kart
    └── Deste (Galatasaray 2) → 12 kart
```

- Kategoriler iç içe olabilir. Deste yalnızca **en alt** kategoriye bağlanır; altında kategori olan kategoriye deste eklenmez.
- Bir destede **tam 12 kart** vardır. 11 ya da 13 kartlı deste yayına alınamaz.
- **Deste serisi:** büyük bir set aynı adlı birkaç desteye bölünür (İller: 6 × 12 + son deste 9). Oyuncu tek deste görür
  ("İller · 81 kart") ve tek seferde alır. Yalnızca serinin son destesi 12'den az olabilir. Kartlar destelere
  **rastgele** dağıtılır; birbirine yakın ya da benzer kartlar aynı destede toplanmaz.
- Artan kartlar (ör. 81 ilden kalan 9) bir deste dolana kadar destesiz bekler; tek deste oyununda çıkmaz.
- Aynı kategoride 24 kart varsa iki deste olur: "Galatasaray 1", "Galatasaray 2".
- Satış, kilit açma ve (ileride) çevrimdışı indirme birimi destedir.

## 2. 12 nereden geliyor

| Kart | Ne için |
|---|---|
| 1 | Çizgiyi başlatan açık kart |
| 8 | Yerleştirilecek kartlar (çizgi 9 karta ulaşınca kazanılır) |
| 3 | Kart değiştirme jokeri için yedek |

12; 1, 2, 3, 4, 6 ve 12'ye bölündüğü için destelerden eşit kart çekilebilir: 1 desteden 12, 2 desteden 6+6, 4 desteden
3+3+3+3. Üst kategoride pay önce alt kategorilere, sonra destelere bölünür; artan kartlar rastgele dağılır.

## 3. Kart

- Kart **tek bir desteye** aittir.
- Başlık Türkçe, kısa ve tek başına anlaşılır olmalı (telefonda iki satırı geçmez). Alt başlık ayırt edici bilgi içindir
  (yıllar, sanatçı).
- Başlık ya da alt başlık **cevabı ele vermez** (ör. "1994 Dünya Kupası" tarih destesine konmaz).
- **Aynı kişi / şey iki destede** olacaksa iki ayrı kart yapılır ve ikisine aynı `subject_key` verilir. Oyun bir turda
  aynı `subject_key` değerini iki kez çıkarmaz.
  Örnek: iki takımda oynamış futbolcu → "Galatasaray golü" ve "Fenerbahçe golü" için iki kart, `subject_key: tanju-colak`.
- **Sınıf etiketleri** (ileride sınıflandırma modu için, şimdiden yazılır): kartın kaynaktan bilinen kategorik
  özellikleri `tags` içinde `Boyut: Değer` biçiminde yazılır, ör. `Dönem: İslamiyet öncesi`, `Tür: Roman`,
  `Su: Göl`. Boyut ve değer adları bütün setlerde aynıdır; kart bir boyutta tek değer alır; tahmin edilmez,
  bilinmiyorsa yazılmaz. Konu / deste adını tekrar eden etiket gerekmez (iki deste karşılaştırması desteden okunur).
- `external_key` kaynaktaki kimliktir ve kart türü içinde tektir (iki kartı olan kişide deste eki konur:
  `enwiki:Tanju Çolak@galatasaray`).

## 4. Parametre (nitelik)

- Destenin her parametresi için **12 kartın hepsinde** değer bulunur.
- Deste başına hedef **2-3 parametre**. Tek parametreli deste çabuk ezberlenir.
- Deste, bağlı olduğu **oynanış kategorisinin** (ör. Osmanlı) ortak parametrelerini taşır. Konu (ör. Savaşlar) bunlara ek parametre ekleyebilir; konu birden çok oynanış kategorisinde görünüyorsa hepsinin ortak parametrelerini taşır. Kategoriler arası ortak parametre gerekmez.
- Aynı anlama gelen değer aynı parametre anahtarını kullanır. "Galatasaray golü" ile "lig golü" farklı anlamdadır: ortak
  oynanacaksa tanım bir olmalı (ör. `club_goals` = kartın ait olduğu kulüpte atılan gol).
- **Zamanla değişen değer yazılmaz.** Yaş yerine doğum tarihi, "kaç yıldır" yerine başlangıç tarihi.
- **Yaş gösterimi:** yaşayan kişilerin destesinde doğum tarihi saklanır ama oyuncuya **yaş** gösterilir (o günün
  tarihinden sunucu hesaplar; "daha genç / daha yaşlı"). Destede vefat etmiş biri varsa doğum tarihi gösterilir.
- Değişmesi kaçınılmaz değerlerde (nüfus, aktif oyuncunun golü) ölçüm tarihi parametre adında ya da açıklamada durur
  ("Nüfus (2025)"). Mümkünse kariyeri bitmiş, sabit değerler seçilir.
- Birim, ondalık ve karşılaştırma etiketleri (`lower_label`, `higher_label`) parametrede tanımlanır.

## 5. Değer

- Değer **kaynaktan** gelir, tahmin edilmez. Kart ya da değer başına kaynak bağlantısı (`source_url`) yazılır.
- Aynı parametre için bütün destede **tek kaynak ve tek tarih** kullanılır; kaynak karıştırılmaz.
- İstisna, **işlem kartları** (Bilim > İşlem sıralama): değer kaynaktan değil, kartın kendi ifadesinden kesin
  hesapla (betik, `Fraction`) çıkar; `source_url` gerekmez. Sonuç tam sayıdır ve destenin tabanının (2 ya da 3) tam
  kuvvetine sadeleşir; ondalık ya da bilinmeyen (x) yok. Örnek: `2¹⁵ ÷ 8`, `√(2²⁶)`, `512 × 128`.
- Tarihi tartışmalı değerde (ör. doğum yılı) Türk resmî kaynakları (MEB, TTK, devlet arşivleri) esas alınır; onlarda da
  tartışmalıysa kart alınmaz.
- Tarihin bilinen kesinliği korunur: `1453`, `1453-05`, `1453-05-29`, MÖ için `-1200`. Bilinmeyen gün uydurulmaz.
- Eşit değerler serbesttir (oyun iki sırayı da kabul eder) ama bir destede **aynı değer en çok 2 kartta** olsun.
- Zorluk ayarı yok. Değerler birbirine yakın olabilir; yakınlık yüzünden kart elenmez ya da değiştirilmez (2026-12-09). Admin "değerler çok yakın" uyarısı yalnızca bilgi içindir.

## 6. Deste seçimi

- 12 kart **birbirine benzer tanınırlıkta** olsun: çoğunu ortalama bir oyuncu duymuş olmalı.
- Değerler destenin aralığına yayılsın; hepsi bir uçta toplanmasın.
- Destenin bir konusu olsun ("1990'lar", "Efsaneler", "Ege illeri"). Numara yalnızca konu ayrılamadığında kullanılır.
- Deste adı kısa: "Galatasaray 1", "Ege illeri".
- Hassas konular (güncel siyaset, trajedi, özel kişilerin verisi) deste olmaz.
- Kartta **resim** olabilir; resim bulunamazsa emoji gösterilir. Sıra (2026-12-07):
  1. **Kartın kendi resmi**, ücretsiz kaynaktan: Wikimedia Commons (kamu malı / CC), NASA, Unsplash, Pexels, Pixabay;
     aramak için Openverse (lisansa göre süzer). Lisans atıf istiyorsa (CC BY, CC BY-SA) sahibi ve lisansı yazılır;
     Unsplash / Pexels / Pixabay / kamu malı atıf istemez.
  2. Bulunamazsa **temsilî resim**: konuyu anlatan genel bir görsel (ör. savaş kartına kılıç ve kalkan çizimi, dağ
     kartına genel bir dağ fotoğrafı), aynı ücretsiz kaynaklardan ya da kendi çizimimiz / üretilmiş görsel. Temsilî
     resim başka bir **belirli** şeyi göstermez (Erciyes kartında Ağrı'nın fotoğrafı olmaz); kişi kartında başka birinin
     yüzü olmaz (silüet ya da emoji).
  3. Hiçbiri yoksa emoji.
- Google'da çıkan her resim serbest değildir: lisansı belirtilmemiş resim (haber sitesi, blog, film sitesi) kullanılmaz.
  Logo, arma, film afişi ve albüm kapağı (marka / telif) kullanılmaz; bu kartlarda temsilî resim ya da emoji.
- Resim cevabı ele vermez (üzerinde yıl ya da sayı görünmez).

## 7. Dosya biçimi (JSON seti)

```json
{
  "card_type": "footballer",
  "definition": {
    "key": "footballer", "name": "Futbolcu", "emoji": "⚽", "description": "...",
    "attributes": [
      {"key": "club_goals", "name": "Kulüpte atılan gol", "value_type": "number", "unit": "gol", "decimal_places": 0,
       "lower_label": "daha az gol", "higher_label": "daha çok gol", "required": true},
      {"key": "birth_date", "name": "Doğum tarihi", "value_type": "date", "unit": "", "decimal_places": 0,
       "lower_label": "daha yaşlı", "higher_label": "daha genç", "required": true}
    ],
    "fields": []
  },
  "decks": [
    {"key": "galatasaray-1", "name": "Galatasaray 1", "category": ["Futbol", "Galatasaray"],
     "attributes": ["club_goals", "birth_date"], "price": null}
  ],
  "cards": [
    {"external_key": "enwiki:Örnek Oyuncu@galatasaray", "subject_key": "ornek-oyuncu", "deck": "galatasaray-1",
     "title": "Örnek Oyuncu", "subtitle": "1990–2001", "popularity": 80, "source_url": "https://...",
     "club_goals": 120, "birth_date": "1971-09-01", "tags": ["Mevki: Forvet"]}
  ]
}
```

- `price`: jeton; `null` = genel deste fiyatı, `0` = ücretsiz.
- `club_goals` ve `birth_date` örnektir; parametre anahtarları bir kez seçilir ve bütün setlerde aynı kalır.
- Yükleme: `manage.py load_lineup_sets <set> --dry-run`, kontrol, sonra `--dry-run` olmadan. Tek tek Excel / CSV / JSON
  yüklemede de `deck` ve `subject_key` sütunları vardır.

## 8. Test kartları

`seed_lineup_demo` uydurma isim ve 1-12 arası değerlerle demo desteler kurar (`is_demo`). Günlük bulmacada çıkmazlar ve
yayından önce `seed_lineup_demo --purge` ile silinirler. Gerçek kartlara asla uydurma değer yazılmaz.

## 9. Yayın öncesi kontrol listesi

- [ ] Destede tam 12 onaylı kart var (serinin son destesi daha az olabilir), hiçbiri başka destede değil
- [ ] Deste en alt kategoride
- [ ] Her parametrede 12 değer var, tanımları ve kaynakları aynı
- [ ] Oynanış kategorisinin (konu birden çok yerdeyse hepsinin) ortak parametreleri var
- [ ] Yaş gibi eskiyen değer yok
- [ ] Başlıklar Türkçe, kısa, cevabı ele vermiyor
- [ ] Tekrar eden kişilerde `subject_key` aynı
- [ ] Aynı değer en çok 2 kartta
- [ ] Rastgele 3 kartın değeri kaynağından elle doğrulandı
