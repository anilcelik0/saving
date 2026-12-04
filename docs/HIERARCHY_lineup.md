# Line Up kart hiyerarşisi

Kategori ağacının karar dosyası. Ağaç yukarıdan aşağıya kararlaştırılır.
Kart ve deste kuralları: [CARDS_lineup.md](CARDS_lineup.md).

- **Çizim:** https://claude.ai/artifact/T58aVtL623KriRxwaNnjAV (beyaz tahta; her karar oraya ve bu dosyaya birlikte işlenir)
- **Şu anki adım:** 2. Ana kategorilerin tek tek incelenmesi, inceleniyor: 1 Tarih (ağaç kararlı, oynanış parametreleri)
- Son güncelleme: 2026-12-04

## Ana kategoriler

| # | Kategori | Alt kategoriler | İnceleme |
|---|---|---|---|
| 1 | 📜 Tarih | Türk tarihi (İlk Türk devletleri ve Selçuklular · Osmanlı · Kurtuluş Savaşı ve Cumhuriyet), Dünya tarihi (İlk Çağ · Orta Çağ · Yeni Çağ · Yakın Çağ), Tarihî kişiler (Türk tarihinden · Dünya tarihinden) | ağaç kararlı; parametreler konuşuluyor |
| 2 | 🌍 Coğrafya | | bekliyor |
| 3 | 📚 Edebiyat | | bekliyor |
| 4 | 🎨 Sanat | | bekliyor |
| 5 | 🎭 Kültür | | bekliyor |
| 6 | 👥 Sosyal | | bekliyor |
| 7 | 🔬 Bilim | 📐 Matematik | bekliyor |
| 8 | ⚽ Spor | | bekliyor |
| 9 | 🎬 Sinema ve Dizi | | bekliyor |
| 10 | 🎵 Müzik | | bekliyor |
| 11 | 🐾 Doğa ve Hayvanlar | | bekliyor |
| 12 | 💡 Teknoloji ve İcatlar | | bekliyor |

## İncelerken hatırlatılacaklar

Karar değildir; sırası gelen kategoride konuşulur.

| Kategori | Konuşulacak |
|---|---|
| Coğrafya | Hazır kart: 81 il |
| Sanat | Mimari ve yapılar |
| Kültür | Yemek; Sosyal ile sınırı |
| Sosyal | Kullanıcının fikirleri: viral videolar (çıkış yılı), ünlü kişiler, toplumun ekonomik ve çevresel dağılımları (inanç tahtadan çıkarıldı). Öneri: markalar. Dikkat: ünlülerde sporcu / yazar / oyuncu ile çakışma; dağılım verisinde ölçüm yılı |
| Bilim | Matematik (karar verildi), uzay, insan vücudu |
| Spor | Hazır kart: 35 futbolcu |
| Sinema ve Dizi | Hazır kart: 25 film |
| Teknoloji ve İcatlar | Taşıtlar, video oyunları |

## Kategori ölçütleri

1. **Sıralanabilir değer:** tarih ya da sayı, kaynağı belli.
2. **Yeterli kart:** ana kategoride en az 4 deste (48 kart) hedeflenir. Karışık oyunda kartlar dallara eşit bölünür; küçük
   kategorinin kartları sık tekrar eder.
3. **Örtüşmeme:** bir konunun tek yeri olmalı, çünkü kart tek destede durur.
4. **Ortak parametre:** yalnızca en alt kategori oynanır; içindeki bütün destelerin en az bir ortak parametresi olur.
   Üst kategori seçilince rastgele bir en alt kategori gelir. Kategoriler arası ortak parametre gerekmez.

## Kararlar

- 2026-12-03: Kartlar resimli olabilir; resmi olmayan kartta emoji gösterilir.
- 2026-12-03: 12 ana kategori belirlendi. Oyunlar ve diğer isteğe bağlı öneriler ana kategori değil. Matematik, Bilim'in altında.
- 2026-12-03: Sosyal geniş kapsamlı kalır; içeriği sırası gelince belirlenir.
- 2026-12-04: Yalnızca en alt kategori oynanır; üst kategori rastgele bir en alt kategori seçer (CLAUDE.md). Sıra: önce kart toplama ve hiyerarşi, sonra backend + mobil, sonra kartlar DB'ye.
- 2026-12-04: Tarih ağacı: Türk tarihi / Dünya tarihi (çağlara göre) / Tarihî kişiler. Savaş ve antlaşmalar dönemine dağılır. Yaşayan siyasetçi ve güncel siyasi olay yok. Sosyal'den "Ünlü kişiler" çıkarıldı.
