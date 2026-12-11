# Akış Şeması: Line Up

Line Up istemcisinin uçtan uca akışı. Her faz tamamlandığında bu dosya güncellenir.
Kesikli çizgili / gri kutular henüz yapılmamış (planlanan) kısımlardır.

**Son güncelleme:** Faz 13 (çevrimdışı oyun) — 2026-12-11

---

## 1. Genel mimari

```mermaid
flowchart LR
    subgraph Mobil["Android (Flutter) · mobile_lineup"]
        UI[Ekranlar<br/>Başlangıç · Metin onayı · Giriş (Google / e-posta) · Ana ekran + enerji<br/>Profil · Hesabını kaydet]
        DEV[Geliştirici araçları<br/>test reklamı · push]
        MODES[Zaman Çizgisi · Seri · Günlük bulmaca<br/>sürükle-bırak · kaydır · dokun]
        SHARE[Paylaşım<br/>🟩🟨🟥 sonuç metni]
        CAT[Deste seçimi<br/>kategori › deste › parametre]
        OWN[Kendi destelerin<br/>düzenleyici · davetler]
        ADS[Ödüllü reklam · mağaza<br/>jeton paketleri · aylık Plus]
        SOC[Meydan okumalar<br/>link · kod · kullanıcı adı]
        LOCAL[Yerel hatırlatmalar<br/>enerji doldu · bulmaca 07:30]
        OFF[Çevrimdışı oyun<br/>sahip olunan desteler şifreli · jetonla joker/devam<br/>bitince yüklenir → rekor, meydan okuma]
        LATER[Canlı yarış]
        API[ApiClient<br/>JWT + yenileme + misafir girişi]
        STORE[(Şifreli depo<br/>token + misafir şifresi)]
        UI --> API
        MODES --> API
        CAT --> MODES
        OWN --> MODES
        CAT --> API
        OWN --> API
        MODES --> SHARE
        MODES --> ADS
        MODES --> SOC
        SOC --> API
        ADS --> API
        API --- STORE
        API -->|games/offline/ paketi| OFF
        OFF -->|offline/runs/ yükleme| API
        OFF --> MODES
    end

    subgraph Sunucu["Docker Compose (Saving ile ortak sunucu)"]
        ACC[accounts<br/>misafir hesap, hesabı kaydetme, giriş,<br/>metin onayı, dondurma / silme]
        NOTIF[notifications<br/>cihaz token'ları, FCM gönderimi]
        CARDS[lineup_cards<br/>kategori › 12'lik deste › kart<br/>içe aktarma: Excel / CSV / JSON]
        GAMES[lineup_games<br/>katalog, tur, hamle, enerji, ana ekran,<br/>günlük bulmaca, profil, kendi desteler + davetler]
        ENGINE[engine<br/>saf Python: dağıtım, eşitlik, kurallar, enerji]
        SUP[support<br/>kart hatası, deste şikâyeti]
        BILL[billing<br/>jeton defteri, ödül niyeti, SSV, Plus hakkı]
        SOCIAL[lineup_social<br/>meydan okuma, davet, sonuç]
        SOCIAL --> DB
        SOCIAL --> GAMES
        SOCIAL -->|notify| NOTIF
        WORKER[Celery worker] --> NOTIF
        BILL --> DB
        GAMES --> BILL
        DB[(PostgreSQL)]
        ACC --> DB
        CARDS --> DB
        GAMES --> DB
        GAMES --> ENGINE
        SUP --> DB
    end

    API -->|/api/v1/ · app=lineup| ACC
    API --> GAMES
    API -->|lineup.card · lineup.custom_deck| SUP
    NOTIF -->|firebase-admin| FCM[Firebase Cloud Messaging]
    FCM -->|bildirim| DEV
    FCM -->|meydan okuma / sonuç| SOC
    FCM -->|deste daveti| OWN
    LINK[Davet linki<br/>/lineup/c/KOD] -->|App Links| SOC
    SHARE -->|Android paylaş menüsü| WA[WhatsApp vb.]
    DEV -->|test reklam birimi| ADMOB[AdMob]
    ADS -->|reklam + SSV seçenekleri| ADMOB
    ADMOB -.->|SSV geri çağrısı: yayından sonra| BILL
    RC[RevenueCat] -.->|webhook: yayından sonra| BILL
    ADM[Django admin<br/>şablon → yükle → önizle → onay] --> CARDS

    classDef planned stroke-dasharray: 5 5,fill:#eee,color:#555
    class LATER planned
```

## 2. İlk açılış ve oturum

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (accounts)
    M->>M: Şifreli depoda oturum var mı?
    alt Oturum var
        M->>S: GET /auth/me/
        S-->>M: kullanıcı + onaylanmamış metinler + hesap durumu
        Note over M: Yeni metin sürümü varsa → onay ekranı → POST /auth/consents/
        Note over M: Dondurulmuş / silinmeyi bekliyor → "Yeniden aç" (POST /auth/account/reactivate/) ya da çıkış
    else Kayıtlı hesap vardı ama oturum yok (çıkış, dondurma, süre doldu)
        M->>M: Giriş ekranı (e-posta dolu) · ya da "Misafir olarak yeni başla"
    else İlk açılış
        M->>S: GET /legal/lineup/
        S-->>M: gizlilik + KVKK (güncel sürümler)
        M->>M: Onay ekranı (oku, işaretle, devam) · "Zaten hesabın var mı? Giriş yap"
        M->>S: POST /auth/guest/ {app, accepted_documents}
        S-->>M: kullanıcı + misafir şifresi (bir kez) + JWT
        M->>M: Şifre ve token'ları şifreli depoya yaz
    end
    Note over M,S: 401 → refresh token ile yenile; misafirse misafir şifresiyle yeniden giriş, kayıtlıysa giriş ekranı
    M->>M: Ana ekran
```

## 2b. Hesabı kaydetme ve başka cihazda giriş

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (accounts)
    M->>S: POST /auth/guest/claim/ {email, password, username?}
    S->>S: aynı kullanıcı satırı: e-posta + şifre, misafir değil · eski oturumlar kapanır
    S-->>M: kullanıcı + yeni JWT
    M->>M: misafir şifresini sil, giriş adını sakla
    Note over M,S: Yeni cihaz: onay ekranı → "Giriş yap" → POST /auth/login/ {app, identifier, password} → ilerleme geri gelir
    M->>S: Profil: çıkış (POST /auth/logout/) · dondur / sil (şifreyle; misafir saklı şifresiyle)
    Note over M,S: Google: ilk açılışta otomatik öneri → POST /auth/google/ (ID token sunucuda doğrulanır) · misafir hesaba da bağlanır
    Note over M,S: Satın almadan önce hesap (Google ya da e-posta + şifre) gerekir
```

## 3. Kart havuzu, desteler ve katalog

```mermaid
flowchart LR
    T[Kart türü<br/>nitelikler + ek alanlar] -->|Şablon indir| X[Excel / CSV / JSON<br/>deck + subject_key sütunları]
    X -->|Dosya yükle| V[Doğrulama<br/>tarih/sayı biçimi, eksik değer,<br/>Türkçe başlık, tekrar]
    V --> P[Önizleme<br/>yeni · güncelle · değişmedi · hata]
    P -->|İçe aktar| S[Onay bekliyor<br/>dış anahtar ile güncelleme]
    S -->|Onayla: eksiksiz + Türkçe başlık| A[Onaylı kartlar]
    V -.->|otomatik kontroller| K[Uyarılar<br/>aykırı değer, aynı başlık, MÖ tarih,<br/>farklı değerler, düşük tanınırlık]
    A -->|en çok bir desteye| D[Deste<br/>tam 12 kart · 1+ parametre · fiyat]
    D -->|yaprak kategoriye| C[Kategori ağacı<br/>Futbol › Galatasaray]
    D -->|yayın kontrolü: 12 onaylı kart,<br/>her parametrede değer| KAT[Katalog<br/>GET games/catalog/]
    DEMO[seed_lineup_demo<br/>6 uydurma deste] -.->|yayından önce --purge| D
    A --> R[Dağılım raporu]
    A -->|demo olmayanlar| GB[Günlük bulmaca havuzu]
```

```mermaid
flowchart TD
    Q{Ne oynanacak?} -->|Karışık| MIX[Rastgele parametre<br/>bütün desteler, ücretliler dahil]
    Q -->|Kategori| OWNED{Altında sahip olunan<br/>ya da ücretsiz deste var mı?}
    Q -->|Deste| ONE{Deste senin mi?}
    OWNED -->|hayır| BUY[Jetonla al: lineup.deck<br/>kalıcı, DeckUnlock]
    ONE -->|hayır| BUY
    OWNED -->|evet| ATTR[Ortak parametrelerden seç<br/>ya da rastgele]
    ONE -->|evet| ATTR
    BUY --> ATTR
    MIX --> ALLOC
    ATTR --> ALLOC[allocate: her katta dallara eşit pay<br/>2 deste 6+6 · 4 deste 3+3+3+3<br/>aynı kişi bir kez]
    ALLOC --> TL[Zaman Çizgisi: 12 kart<br/>1 başlangıç + 8 + 3 yedek]
    MIX --> ST
    ATTR --> ST[Seri: kapsamdaki bütün kartlar<br/>karışık, en çok 60]
```

## 4. Zaman Çizgisi turu

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (lineup_games)
    participant E as Motor (saf Python)
    M->>S: POST /lineup/games/runs/ {mode: timeline, category? / deck? / custom_deck?, attribute?}
    S->>S: enerji −1 (yoksa 409 no_energy) · deste kilitliyse 409 deck_locked · açık tur yarıda bırakılır
    S->>E: kapsam ağacı + tohum → donmuş 12 kart
    S-->>M: çizgi (değerleriyle) + yeni kart (değersiz)
    loop her kart (süre sınırı yok)
        opt Joker (jetonla, tur başına 3'er)
            M->>S: POST /billing/coins/spend/ {lineup.joker | lineup.swap, ref: tur}
            S-->>M: kartın yeri · ya da yeni kart (yedekten)
        end
        M->>S: POST moves/ {slot}
        S->>E: doğru boşluklar (eşitlikte iki taraf da doğru)
        S-->>M: doğru/yanlış + kartın değeri + yeni durum
    end
    alt Yanlış yer (can yok)
        M->>S: devam: 1 jeton ya da reklam (en çok 3; Plus'ta reklam yok, jetonla)
        S->>E: yanlış kart doğru yerine oturur ve puan verir
    else Turu bitir
        M->>S: POST runs/<id>/give-up/ (sonuç kesinleşir, meydan okuma açılır)
    end
    Note over M,S: 9 kartlık çizgi = kazandın · uzun kendi destesi bölüm bölüm (25 → 9+8+8), sonunda özet sayfası
```

## 5. Seri turu ve enerji

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (lineup_games)
    participant E as Motor (saf Python)
    M->>S: GET /lineup/games/home/
    S->>E: enerji = min(maks, kayıtlı + geçen süre / dolum)
    S-->>M: enerji · açık turlar · rekor · jeton · Plus hediyesi · bekleyen davetler
    M->>S: POST runs/ {mode: streak, kapsam?}
    alt Enerji yok
        S-->>M: 409 no_energy → "Enerjin bitti" (reklam / jetonla doldur / Plus)
    else Enerji var (Plus ya da ilk 3 gün sınırsız)
        S->>E: kapsamdaki kartlar + tohum → karışık deste
        S-->>M: açık kart (değeriyle) + sıradaki kart (değersiz)
        loop her tahmin
            M->>S: POST moves/ {guess: higher | lower}
            S->>E: karşılaştır (eşitse iki tahmin de doğru)
            S-->>M: doğru/yanlış + kartın değeri · açılan kart yeni açık kart olur
        end
    end
    Note over M,S: iki joker (cevabı göster, kartı değiştir) 3'er · hata durdurur, en çok 3 devam · rekor kapsam başına
    Note over M: Tur bitince bütün kartlar değer sırasıyla özet sayfasında
```

## 6. Günlük bulmaca ve paylaşım

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (lineup_games)
    participant E as Motor (saf Python)
    M->>S: GET /lineup/games/daily/
    alt Bulmaca gününün ilk isteği (her sabah 07:30, İstanbul)
        S->>E: rastgele nitelik + tohum → 6 kart (tanınmış, değerler arası boşluk, sıralı gösterilmez)
        S->>S: DailyPuzzle (tarih tekil, no +1, deste donar)
    end
    S-->>M: herkese aynı 6 kart (değersiz) · denemeler · yeni bulmacaya kalan süre
    loop en fazla 5 deneme (enerji harcamaz)
        M->>M: kartları sürükleyerek sırala (🚩 = kart hata bildirimi)
        M->>S: POST daily/attempts/ {number, order}
        S->>E: her yer: 🟩 doğru · 🟨 bir yer yanında · 🟥 daha uzakta (eşitlikte iki yer de doğru)
        S-->>M: işaretler + yeni durum
    end
    S-->>M: bitince: değerler + doğru sıra + paylaşım metni
    M->>M: "Sonucu paylaş" → Line Up · Günlük #12 (Nüfus) / 🟥🟨🟩… / 🟩🟩🟩… – 2. deneme
    Note over M,S: 07:30 geçtiyse 409 daily_expired → yeni bulmaca yüklenir · kart adları paylaşılmaz (spoiler yok)
```

## 7. Jeton, ödüllü reklam ve Plus

```mermaid
flowchart LR
    subgraph Kazan
        R1[Ödüllü reklam<br/>günlük sınır]
        R2[Hoş geldin]
        R3[Günlük bulmaca +3<br/>Plus: +3 daha]
        R4[Plus günlük hediye +5<br/>POST games/gift/]
        R5[Jeton paketi<br/>Google Play]
    end
    W[(Jeton defteri<br/>idempotent, sunucuda)]
    subgraph Harca
        H1[Yer gösterme jokeri]
        H2[Kart değiştirme jokeri]
        H3[Devam]
        H4[Arşiv bulmacası]
        H5[Enerji doldurma]
        H6[Deste · kalıcı]
    end
    R1 --> W
    R2 --> W
    R3 --> W
    R4 --> W
    R5 --> W
    W --> H1
    W --> H2
    W --> H3
    W --> H4
    W --> H5
    W --> H6
    PLUS[Plus: aylık abonelik<br/>reklamsız · sınırsız enerji · arşiv<br/>günlük hediye · bulmaca 2 kat · kendi destelerin] --> R4
    PLUS -.->|deste açmaz| H6
```

```mermaid
sequenceDiagram
    participant M as Mobil
    participant S as Sunucu (billing + lineup_games)
    participant A as AdMob
    M->>S: POST /billing/rewards/ {kind: lineup.energy | lineup.continue | lineup.coin, ref}
    S->>S: uygun mu? (enerji dolu değil / tur devam edebilir) · günlük sınır
    S-->>M: ödül niyeti (id, kullanıcı id)
    M->>M: UMP izni (AB/UK, ilk reklamdan önce)
    M->>A: ödüllü reklam (SSV: user_id + custom_data = niyet id)
    A-->>M: reklam izlendi
    alt Yayında
        A->>S: GET /billing/admob/ssv/?...&signature&key_id (Google anahtarıyla ECDSA doğrulama)
        S->>S: niyeti tekrar kontrol et → ödülü ver (işlem id ile bir kez)
        M->>S: GET /billing/rewards/<id>/ (birkaç saniye bekler)
    else Geliştirme (DEBUG)
        M->>S: POST /billing/dev/rewards/<id>/grant/ (aynı ödül yolu, imzasız)
    end
    S-->>M: verildi
    Note over M,S: Satın alma: RevenueCat → webhook → jeton / Plus bitiş tarihi (istemci hiçbir şey vermez, sunucuyu bekler)
```

## 7b. Kendi destelerin (Plus)

```mermaid
sequenceDiagram
    participant A as Sahibi (Plus)
    participant S as Sunucu (lineup_games)
    participant B as Arkadaşı (Plus)
    A->>S: POST games/decks/ (ad, sayı / tarih, en az 4 kart)
    S-->>A: hatalı değer varsa kart kart söylenir
    A->>S: POST decks/<id>/invites/ {username}
    S->>S: B Plus mı? engel var mı? daha önce reddetti mi?
    S->>B: push "Deste daveti"
    B->>S: GET decks/<id>/ (önizleme) → POST deck-invites/<id>/ {accept}
    Note over B,S: kabul = salt okunur, tekrar paylaşılamaz · şikâyet (support) · engelle (davet + meydan okuma kapanır)
    A->>S: DELETE deck-invites/<id>/ (erişimi geri al)
    B->>S: POST runs/ {custom_deck}
    Note over A,B: Rekor, jeton, meydan okuma yok · Plus biterse desteler kilitlenir, silinmez · admin "gizli" yapabilir
```

## 8. Meydan okuma ve push

```mermaid
sequenceDiagram
    participant A as Mobil (meydan okuyan)
    participant S as Sunucu (lineup_social + notifications)
    participant W as Celery + FCM
    participant B as Mobil (davet edilen)
    A->>S: tur kesin bitti (kazandı / devam hakkı yok / Turu bitir) → POST /lineup/social/challenges/ {run}
    S-->>A: kod (6 harf) + link /lineup/c/KOD (7 gün)
    alt Link / kod
        A->>B: WhatsApp vb. ile link (App Links uygulamayı açar) ya da kod
    else Kullanıcı adı
        A->>S: POST challenges/KOD/send/ {username}
        S->>W: notify(B, "Meydan okuma!")
        W->>B: push → dokununca meydan okuma ekranı
    end
    B->>S: POST challenges/KOD/accept/ (ücretsiz, enerji yok)
    S-->>B: meydan okuma turu: aynı donmuş deste, aynı kurallar (deste sahipliği gerekmez)
    loop hamleler (normal tur uç noktaları)
        B->>S: POST runs/<id>/moves/
    end
    S->>W: tur bitti (run_finished) → notify(A, "B: 5 – 7")
    W->>A: push "Meydan okuma sonucu"
    Note over A,B: Joker ve devam sayıları skorun yanında görünür · engellenen oyuncuya gönderilemez
    Note over A,B: Meydan okuma turları ana ekranda devam ettirilmez, rekorlara sayılmaz
    Note over B: Yerel hatırlatmalar (sunucusuz): enerji doldu · günlük bulmaca 07:30
```
