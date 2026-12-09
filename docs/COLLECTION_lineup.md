# Line Up kart toplama (tam plan)

Ağaç: [HIERARCHY_lineup.md](HIERARCHY_lineup.md). Kurallar: [CARDS_lineup.md](CARDS_lineup.md) (bu dosya onlara ektir).
Başlangıç 2026-12-08; kullanıcı kararı: tam plan, Opus ajanlarıyla, onay beklemeden kategori sırasıyla, doğrudan DB'ye.

## Akış

1. Bir ajan bir **set** (bir oynanış kategorisi, bütün konuları ve desteleri) toplar ve
   `backend/lineup_cards/datasets/<set>.json` dosyasını yazar.
2. Ajan kontrol eder: `docker compose exec -T web python manage.py load_lineup_sets <set> --dry-run` hatasız.
3. Ana oturum gözden geçirir (örnek değerleri kaynakla karşılaştırır), `--dry-run` olmadan yükler, aşağıdaki tabloyu
   günceller. Tam 12 onaylı kartlı deste yükleyici tarafından yayına alınır.

## Set dosyası (ajan için)

CARDS §7 biçimi. Ek kurallar:

- `card_type` ve `definition.key` = set anahtarı (aşağıdaki tablo). `definition.attributes`: oynanış kategorisinin ortak
  parametreleri `required: true`, konu ek parametreleri `required: false`. Anahtar, ad, birim ve etiketler **aşağıdaki
  kayıttan aynen** alınır (parametre nesnesi bütün setlerde ortaktır; farklı yazılırsa diğer seti bozar). Kayıtta
  olmayan parametre gerekirse yeni, benzersiz bir anahtar açılır ve sonuçta bildirilir.
- `decks[]`: `key` (bütün setlerde benzersiz: `<set>-<konu>-<n>`, ör. `ottoman-wars-1`), `name` (kısa, konu adı;
  ikinci deste "… 2"; seride bütün desteler aynı ad), `category` = ağaçtaki yol
  `["Tarih", "Türk tarihi", "Osmanlı", "Savaşlar ve kuşatmalar"]` (konusuz oynanış kategorisinde 3 öğe),
  `attributes` = o destenin bütün parametreleri (ortak + konu eki; 12 kartın hepsinde değeri olanlar), `price: null`.
- Deste tam **12** kart (seride yalnızca son deste eksik olabilir). Konu başına hedef **2 deste**; iyi bilinen yeterli
  kart yoksa 1. HIERARCHY "1 deste" / "1–2 deste" / seri dediyse ona uyulur.
- **Çakışma yok:** aynı olay / kişi / şey iki sette kart olmaz (aynı parametreyle). Yazmadan önce
  `grep -il "<anahtar kelime>" backend/lineup_cards/datasets/*.json` ile diğer setlere bakılır; varsa yeni sete alınmaz.
- Kart: `external_key` (kaynak kimliği, ör. `enwiki:Battle of Mohács`, setler arası benzersiz), `subject_key` (aynı kişi
  / şey başka sette de kart olacaksa ortak, ör. `ayasofya`, `fatih-sultan-mehmet`), `deck`, `title` (Türkçe, kısa),
  `subtitle` (ayırt edici, cevabı ele vermeyen), `title_lang: "tr"`, `popularity` (0-100, ortalama Türk oyuncunun
  tanıma olasılığı; oyun ayarı, kaynak gerekmez), `tags` (sınıf etiketleri `Boyut: Değer`, HIERARCHY'deki boyutlar),
  `source_url` (kartın ana kaynağı), parametre değerleri, `sources` (`{param: url}`, ana kaynaktan farklıysa).
- **Değer kaynaktan okunur**: WebSearch / WebFetch ile açılan sayfadan. Hafızadan değer yazılmaz; açılamayan, tutarsız ya
  da tartışmalı değerin kartı alınmaz (tarihte Türk resmî kaynakları esas: MEB, TTK, TDK, devlet arşivleri). Liste
  sayfası (ör. Vikipedi listesi) birçok kartın kaynağı olabilir; deste içinde bir parametre için tek kaynak.
- Tarih: `"1453"`, `"1453-05-29"`, MÖ `"-490"`; bilinmeyen gün uydurulmaz. Sayı: düz sayı, `decimal_places` kadar.
- Bir destede aynı değer en çok 2 kartta; değerler aralığa yayılır; 12 kart benzer tanınırlıkta.
- Yaşayan kişi destesinde `birth_date` (oyuncuya yaş gösterilecek, 11.9); vefat etmiş kişide de `birth_date`.
- Resim bu turda toplanmaz (model alanı 11.9'da gelir).
- Ajan yalnızca kendi set dosyasını yazar; başka dosya, DB yazımı, commit yok. Sonuç raporu: desteler (ad, kart sayısı),
  alınmayan kartlar ve nedeni, yeni parametre anahtarları, şüpheli değerler.

## Parametre kaydı

`value_type` d = date, n = number. Etiketler: alt / üst.

| Anahtar | Ad | Tip | Birim | Ondalık | Alt etiket | Üst etiket |
|---|---|---|---|---|---|---|
| event_date | Tarih | d | | 0 | daha eski | daha yeni |
| end_date | Yıkılış tarihi | d | | 0 | daha eski | daha yeni |
| lifespan_years | Ömür | n | yıl | 0 | daha kısa | daha uzun |
| birth_date | Doğum tarihi | d | | 0 | daha yaşlı | daha genç |
| death_date | Ölüm tarihi | d | | 0 | daha önce | daha sonra |
| reign_start | Tahta çıkış | d | | 0 | daha önce | daha sonra |
| reign_years | Hüküm süresi | n | yıl | 0 | daha kısa | daha uzun |
| population | Nüfus | n | kişi | 0 | daha az nüfuslu | daha kalabalık |
| country_population | Nüfus (BM, 2024) | n | kişi | 0 | daha az nüfuslu | daha kalabalık |
| area | Yüzölçümü | n | km² | 0 | daha küçük | daha büyük |
| sunrise_minutes | Gün doğumu (21 Mart) | n | dk | 0 | daha erken | daha geç |
| elevation | Yükseklik | n | m | 0 | daha alçak | daha yüksek |
| length_km | Uzunluk | n | km | 0 | daha kısa | daha uzun |
| publication_year | Yayın yılı | d | | 0 | daha eski | daha yeni |
| author_age | Yazarın yaşı (yayımlandığında) | n | yaş | 0 | daha genç | daha yaşlı |
| award_year | Ödül yılı | d | | 0 | daha eski | daha yeni |
| completion_year | Yapım yılı | d | | 0 | daha eski | daha yeni |
| height_m | Yükseklik | n | m | 0 | daha alçak | daha yüksek |
| calories_100g | Kalori (100 g) | n | kcal | 0 | daha az kalorili | daha kalorili |
| protein_100g | Protein (100 g) | n | g | 1 | daha az | daha çok |
| fat_100g | Yağ (100 g) | n | g | 1 | daha az | daha çok |
| inscription_year | Listeye giriş yılı | d | | 0 | daha önce | daha sonra |
| speakers | Konuşan sayısı | n | kişi | 0 | daha az | daha çok |
| first_appearance | İlk çıkış yılı | d | | 0 | daha eski | daha yeni |
| release_year | Çıkış yılı | d | | 0 | daha eski | daha yeni |
| first_held | İlk düzenlenme yılı | d | | 0 | daha eski | daha yeni |
| unicode_year | Unicode'a eklenme yılı | d | | 0 | daha eski | daha yeni |
| founding_year | Kuruluş yılı | d | | 0 | daha eski | daha yeni |
| debut_year | İlk şarkı / albüm yılı | d | | 0 | daha eski | daha yeni |
| publish_date | Yayın tarihi | d | | 0 | daha eski | daha yeni |
| views_2026_12 | İzlenme (Aralık 2026) | n | | 0 | daha az izlenen | daha çok izlenen |
| life_expectancy | Ortalama yaşam süresi | n | yıl | 1 | daha kısa | daha uzun |
| gdp_per_capita | Kişi başı gelir (IMF, 2025) | n | $ | 0 | daha düşük | daha yüksek |
| co2_per_capita | Kişi başı CO₂ | n | t | 1 | daha az | daha çok |
| expression_value | Sonuç | n | | 0 | daha küçük | daha büyük |
| diameter_km | Çap | n | km | 0 | daha küçük | daha büyük |
| sun_distance_mkm | Güneş'e uzaklık | n | milyon km | 1 | daha yakın | daha uzak |
| planet_distance_km | Gezegenine uzaklık | n | km | 0 | daha yakın | daha uzak |
| launch_date | Fırlatma tarihi | d | | 0 | daha eski | daha yeni |
| atomic_number | Atom numarası | n | | 0 | daha küçük | daha büyük |
| discovery_year | Keşif yılı | d | | 0 | daha eski | daha yeni |
| club_goals | Kulüpte Süper Lig golü | n | gol | 0 | daha az gol | daha çok gol |
| national_goals | Milli takım golü | n | gol | 0 | daha az gol | daha çok gol |
| capacity | Kapasite | n | kişi | 0 | daha küçük | daha büyük |
| opening_year | Açılış yılı | d | | 0 | daha eski | daha yeni |
| grand_slams | Grand Slam (tekler) | n | | 0 | daha az | daha çok |
| nba_points | NBA sayısı (kariyer) | n | sayı | 0 | daha az | daha çok |
| f1_wins | F1 yarış galibiyeti | n | | 0 | daha az | daha çok |
| runtime_min | Süre | n | dk | 0 | daha kısa | daha uzun |
| box_office_usd | Gişe hasılatı (Aralık 2026) | n | $ | 0 | daha az | daha çok |
| first_air_year | İlk yayın yılı | d | | 0 | daha eski | daha yeni |
| episodes | Bölüm sayısı | n | | 0 | daha az | daha çok |
| eurovision_place | Eurovision sırası | n | | 0 | daha üst sıra | daha alt sıra |
| adult_weight_kg | Ortalama yetişkin ağırlığı | n | kg | 1 | daha hafif | daha ağır |
| top_speed_kmh | En yüksek hız | n | km/sa | 0 | daha yavaş | daha hızlı |
| avg_lifespan_years | Ortalama ömür | n | yıl | 0 | daha kısa | daha uzun |
| mya | Yaşadığı dönem | n | milyon yıl önce | 0 | daha yeni | daha eski |
| length_m | Uzunluk | n | m | 1 | daha kısa | daha uzun |
| invention_year | Yıl | d | | 0 | daha eski | daha yeni |
| tr_intro_year | Türkiye'ye giriş yılı | d | | 0 | daha önce | daha sonra |
| units_sold_m | Satış adedi | n | milyon | 1 | daha az | daha çok |

Eski setlerden kalan anahtarlar (`date`, `imdb_rating`, `superlig_goals`) yeni destelerde kullanılmaz.

## Setler ve durum

Durum: bekliyor · toplanıyor · yüklendi (deste / kart). Sıra = HIERARCHY sırası.

| # | Set | Oynanış kategorisi | Durum |
|---|---|---|---|
| 1.1 | tr_early | İlk Türk devletleri ve Selçuklular | yüklendi (5 / 60) |
| 1.2 | ottoman | Osmanlı | yüklendi (6 / 72) |
| 1.3 | tr_republic | Kurtuluş Savaşı ve Cumhuriyet | yüklendi (6 / 72) |
| 1.4 | ancient | İlk Çağ | yüklendi (4 / 48) |
| 1.5 | medieval | Orta Çağ | yüklendi (5 / 60) |
| 1.6 | early_modern | Yeni Çağ | yüklendi (6 / 72) |
| 1.7 | late_modern | Yakın Çağ | yüklendi (6 / 72) |
| 1.8 | world_wars | Dünya savaşları | yüklendi (4 / 48) |
| 1.9 | tr_figures | Türk tarihinden kişiler | yüklendi (5 / 60) |
| 1.10 | world_figures | Dünya tarihinden kişiler | yüklendi (4 / 48) |
| 2.1 | provinces | İller (seri 6 × 12 + 9) | yüklendi (6 + 1 / 81; son deste 11.9'u bekliyor) |
| 2.2 | tr_nature | Türkiye'nin dağları / gölleri ve barajları / nehirleri (3 set dosyası: tr_mountains, tr_lakes, tr_rivers) | yüklendi (3 / 36) |
| 2.3 | countries | Ülkeler | yüklendi (9 / 108) |
| 2.4 | world_nature | Dağlar / Nehirler / Göller / Adalar / Çöller (5 dosya: world_mountains, world_rivers, world_lakes, islands, deserts) | yüklendi (5 / 60) |
| 3.1 | tr_works | Türk edebiyatından eserler | yüklendi (7 / 84) |
| 3.2 | tr_writers | Türk şair ve yazarları | yüklendi (5 / 60) |
| 3.3 | world_works | Dünya edebiyatından eserler | yüklendi (8 / 96) |
| 3.4 | world_writers | Dünya şair ve yazarları | yüklendi (4 / 48) |
| 3.5 | nobel_lit | Nobel Edebiyat Ödülü | yüklendi (1 / 12) |
| 4.1 | artworks | Ünlü eserler | yüklendi (7 / 84) |
| 4.2 | artists | Ressam ve heykeltıraşlar | yüklendi (4 / 48) |
| 4.3 | tr_buildings | Türkiye'nin yapıları | yüklendi (4 / 48) |
| 4.4 | world_buildings | Dünyanın yapıları | yüklendi (5 / 60) |
| 5.1 | cuisine | Türk mutfağı + Dünya mutfağı (2 dosya: tr_cuisine, world_cuisine) | yüklendi (2 / 24) |
| 5.2 | unesco | UNESCO Dünya Mirası | yüklendi (3 / 36) |
| 5.3 | languages | Dünya dilleri | yüklendi (3 / 36; Türk dilleri ana dil, dünya L1+L2) |
| 5.4 | characters | Çizgi roman ve animasyon karakterleri | yüklendi (7 / 84) |
| 5.5 | toys / festivals / emojis | Oyuncaklar ve kutu oyunları, Festivaller, Emojiler (3 dosya) | yüklendi (6 / 72) |
| 6.1 | brands | Markalar | yüklendi (4 / 48) |
| 6.2 | viral_videos | Viral videolar | yüklendi (3 / 36; izlenme 2026-12-09) |
| 6.3 | living | Ülkelerde yaşam | yüklendi (3 / 36; Türkiye'nin komşuları 9 ülke, deste yok) |
| 7.1 | math_expr | İşlem sıralama (betikle üretilir, `build_math.py`) | yüklendi (6 / 72) |
| 7.2 | mathematicians | Matematikçiler | yüklendi (2 / 24) |
| 7.3 | celestial | Gök cisimleri | yüklendi (2 / 24) |
| 7.4 | space_missions | Uzay görevleri | yüklendi (5 / 60; tarihler UTC) |
| 7.5 | elements | Elementler (ilk 24, seri 2 × 12) | yüklendi (2 / 24) |
| 7.6 | scientists | Bilim insanları | yüklendi (5 / 60) |
| 7.7 | discoveries | Bilimsel keşifler | yüklendi (4 / 48) |
| 8.1 | footballers | Futbolcular (hazır 35 kart yeni yapıya) | yüklendi (10 / 120) |
| 8.2 | clubs | Kulüpler | yüklendi (4 / 48) |
| 8.3 | stadiums | Stadyumlar | yüklendi (4 / 48; kapasite 2026-11/12) |
| 8.4 | athletes | Sporcular | yüklendi (8 / 96) |
| 9.1 | films | Filmler (hazır 25 kart yeni yapıya) | yüklendi (9 / 108) |
| 9.2 | oscar | Oscar En İyi Film | yüklendi (2 / 24) |
| 9.3 | directors | Yönetmenler | yüklendi (4 / 48) |
| 9.4 | series | Diziler | yüklendi (4 / 48) |
| 9.5 | actors | Oyuncular | yüklendi (4 / 48) |
| 10.1 | songs | Şarkılar | yüklendi (14 / 168) |
| 10.2 | albums | Albümler | yüklendi (4 / 48) |
| 10.3 | singers | Şarkıcılar | yüklendi (4 / 48) |
| 10.4 | bands | Gruplar | yüklendi (4 / 48) |
| 10.5 | composers | Besteciler | yüklendi (2 / 24) |
| 11.1 | animals | Hayvanlar | yüklendi (6 / 72) |
| 11.2 | dinosaurs | Dinozorlar | yüklendi (2 / 24) |
| 12.1 | inventions | İcatlar | yüklendi (6 / 72) |
| 12.2 | video_games | Video oyunları | yüklendi (5 / 60) |
| 12.3 | consoles / apps / phones | Oyun konsolları, Uygulamalar ve sosyal medya, Cep telefonları (3 dosya) | yüklendi (1+2+1 / 48) |

## Notlar

- Şimdilik model sınırları (11.9'da gelir): ortak konu (Dünya savaşları yalnızca "Dünya savaşları" altında), seri tek
  deste görünmez (İller 7 ayrı deste; 9 kartlı son deste yayına alınmaz), yaş gösterimi, resim.
- Fiyat: bütün desteler `price: null` (genel fiyat). Ücretsiz desteler kullanıcı kararıyla sonra belirlenir.
