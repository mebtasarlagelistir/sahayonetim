# GERİ DÖNÜŞTÜR OYUN KILAVUZU — Düzenleme Önerileri

İncelenen sürüm: Rev.28.09.2026 (Google Doc, 22.10.2026 19:00 itibarıyla; metin ilk okumadan beri değişmemiş, 3 yorum eklenmiş).

Her madde iki türden biridir:

- **[ÖNERİ]** → Öneri modunda doğrudan metne işlenebilir (mevcut → önerilen).
- **[YORUM]** → Komite kararı gerekir; ilgili cümleye yorum olarak eklenir, seçenekler yazılır.

Madde kodları: G = genel/yapısal, T = tanımlar (Bölüm 1), O = oyun (Bölüm 2), R = robot (Bölüm 3), E = etkinlik (Bölüm 4), P = turnuva/playoff (Bölüm 5), J = jüri/ödül (Bölüm 6), Y = yazım/dil.

---

## G — Genel ve yapısal

**G-01 [ÖNERİ] Madde numaralandırması bozuk.**
Gövdedeki numaralar içindekiler tablosuyla uyuşmuyor: "11. Pet Şişeler" (2.2.1 olmalı), "12.–15." (2.2.2–2.2.5), "16. OYUN" (2.4.2), "17. SORU KUTUSU" (2.4.4), "18. Başlangıç konfigürasyonu" (3.1.1), "3. Robot Yapım Kuralları" yerine "2.", "4. Turnuva" yerine "5." vb. "2.4.2 Oyun" başlığı altında "2.4.1.1 OKS" ve "2.4.1.2 SKS" geçiyor. Puan Tabloları başlığı (2.4.3) gövdede numarasız.
→ Tüm başlıklar Google Docs başlık stiliyle (Başlık 1/2/3) yeniden numaralandırılsın; içindekiler tablosu otomatik üretilsin. Hakemler ve takımlar madde numarasıyla atıf yapacağı için bu şart.

**G-02 [ÖNERİ] Kural kodları eklensin.**
Her kurala kısa kod verilsin: S-xx (saha/oyun), R-xx (robot), E-xx (etkinlik), T-xx (turnuva). Örn. "S-07 Saha dışına çıkarma: +5". Hakem tableti ve soru kutusu görüşmelerinde bu kodlar kullanılır.

**G-03 [ÖNERİ] Revizyon tablosu eklensin.**
Son sayfadaki "Rev.28.09.2026" yerine kapak arkasına tablo: Rev | Tarih | Değişen madde | Açıklama. Takımlar hangi kuralın ne zaman değiştiğini görebilmeli.

**G-04 [YORUM] Eksik görseller ve ölçüler.**
"RESİM OLACAK-ÖLÇÜLER OLACAK" 6 yerde, "OYUN ALANI 3D RESMİ OLACAK", "üstten görünüm olacak ölçüler olacak". Otonom program yazmak için şunlar şart: saha planı (ölçülü üstten görünüm), 28 şişenin tam konumu, RBA/park alanı konumu, GDT ağzı ölçüsü ve yüksekliği, İDP pota çapı/yüksekliği, Fırlatma Tesisi konumu. Yarışmaya ~9 hafta var; görsel paketinin yayın tarihi takvime eklenmeli.

**G-05 [ÖNERİ] Terim birliği.** Dokümanda aynı kavram için farklı sözcükler kullanılıyor:

| Karışan terim | Önerilen tek kullanım |
|---|---|
| "Takım" (hem okul takımı hem "Kırmızı Takım") | Okul takımı = TAKIM; renk tarafı = İTTİFAK (Kırmızı İttifak / Mavi İttifak) |
| "ittifak alanı" (saha yarısı / sürücü alanı) | Saha yarısı = İTTİFAK SAHASI; sürücülerin durduğu yer = SÜRÜCÜ ALANI |
| "Eleme maçları" (sıralama / playoff) | Sıralama turu = SIRALAMA MAÇI; sonrası = PLAY-OFF MAÇI |
| "ATM" (Atık Toplama Merkezi) ve "ATM sigorta" | Sigorta için "ATO/ATC bıçak sigorta" yazılsın |
| "sürüş istasyonu" / "operatör konsolu" | OPERATÖR KONSOLU |
| "mentör / danışman / koç / takım sorumlusu" | DANIŞMAN (öğretmen); sahadaki kişi = KOÇ |
| "park alanı / başlangıç alanı / RBA / ATM" | bkz. O-10 |

**G-06 [ÖNERİ] FTC kılavuzundan kalan ifadeler temizlensin.**
"OpMode" → "robot yazılımı"; "Android Cihazlar" → sil; "AprilTag'leri taklit eden görüntüler" → sahada AprilTag yoksa sil (varsa saha bölümünde tanımla); "B de açıklanan yatay boyut sınırı" → "2. maddede açıklanan"; "Bilinçli Profesyonellik" bölümündeki "ROBOT'un veya SAHANIN uzaktan algılama yeteneklerini bozmak" ifadesi kalabilir.

---

**G-07 [ÖNERİ] Ölçü birimi kuralı.** Giriş bölümüne eklensin: "Bu kılavuzdaki tüm ölçüler metriktir (mm, cm, m, mm², g). Kablo kesitleri mm² ile verilir; AWG veya inç kullanılmaz." Dönüştürülen değerler için M bölümüne bakınız.

---

## M — Metrik ölçüler (inç kaynaklı değerlerin yuvarlanması)

Kılavuzdaki bazı ölçüler inç cinsinden kurallardan çevrilmiş. Bu yüzden bir kısmı aşağı, bir kısmı yukarı yuvarlanmış (16,5 / 15,2 aşağı; 6,4 / 5,1 yukarı) ya da hatalı (117). Tek kural uygulandı: **gerçek değer, 0,5 birimlik adımla bir üst yuvarlak metrik değere tamamlanır** (cm ölçülerinde 0,5 cm, mm ölçülerinde 0,5 mm). Böylece hiçbir değer kaynağının altına düşmüyor.

| Kod | Yer | Kılavuzdaki | Gerçek metrik karşılık | **Önerilen** |
|---|---|---|---|---|
| M-01 | 3.1.1 Başlangıç küpü | 460 mm | 457,2 mm | **460 mm** (değişiklik yok ✓) |
| M-02 | 3.1.1 Bağlantı elemanı taşması | 6,5 mm | 6,35 mm | **6,5 mm** (değişiklik yok ✓) |
| M-03 | 3.1.3 Yatay genişleme (3 geçiş) | 51 × 117 cm | 50,8 × 106,7 cm | **51 × 107 cm** (R-01) |
| M-04 | 3.3.1 / 3.3.2 Robot işareti zemini (en az) | 16,5 × 6,4 cm | 16,51 × 6,35 cm | **17 × 6,5 cm** |
| M-05 | 3.3.3 Takım numarası yazısı | ~15,2 × 5,1 cm | 15,24 × 5,08 cm | **rakam yüksekliği en az 5,5 cm; numara genişliği ~15,5 cm** |
| M-06 | 2.4 Oyun alanı | 3,65 × 3,65 m | 365,8 cm | **3,66 × 3,66 m** (gerçek kurulu sahanın iç ölçüsü ölçülerek ±3 cm toleransla yazılsın) |
| M-07 | 2.4 Robot Başlangıç Alanı | 60 × 60 cm | 1 EVA karo = 60,96 cm | **61 × 61 cm**, "bant dış kenarları dâhil" (RBA bir karoya denk geliyorsa) |

M-04/M-05 için önerilen metin (3.3.2–3.3.3):
> "Robot işaretleri en az 17 cm × 6,5 cm ölçülerinde, düz kırmızı veya düz mavi, tamamen opak bir zemin üzerine yazılır. Takım numarası beyaz, rakam yüksekliği en az 5,5 cm ve okunaklı, sade bir yazı tipiyle yazılmalıdır. İşaret bu oran korunarak büyütülebilir."
> (Rakam yüksekliği 5,5 cm, 6,5 cm'lik zeminde her iki yanda 0,5 cm boşluk bırakır. Bölümün sonundaki "16,5 × 6,4 ile 15,2 × 5,1 minimum boyutlardır" cümlesi de yeni değerlerle güncellenir.)

Değiştirilmeyenler: Bunlar zaten metrik ve yuvarlak. Pit alanı 3 × 3 × 3 m. Bayrak 90 × 150 cm / 900 g ve direk 240 cm / 1300 g (üst sınır oldukları için yukarı yuvarlama kuralı gevşetir; olduğu gibi kalsın). Duvar yüksekliği 29,5 cm ve şişe, top, delik çapı ölçüleri.

---

## T — Bölüm 1: Giriş ve Tanımlar

**T-01 [ÖNERİ] 1.2.1 TAKIM tanımı ile 4.1.1 çelişiyor / anlaşılmıyor.**
Mevcut (1.2.1): "Takımlar farklı sınıf kademe seviyesinde birden fazla lise öğrencilerinden oluşacaktır. Ayrıca takımlar en az 3 ortaokul seviyesindeki öğrenci de içermelidir."
Mevcut (4.1.1): "...1(bir)'den fazla lise öğrencisinden oluşacaktır..."
→ Önerilen (her iki yerde aynı): "Takım en az 5, en fazla 20 öğrenci ve en fazla 3 danışman öğretmenden oluşur. Takımda en az 2 lise öğrencisi (farklı sınıf düzeylerinden olması tavsiye edilir) ve en az 3 ortaokul öğrencisi bulunmalıdır."

**T-02 [YORUM] 4.1.1 "ortaöğretim kurumlarına ... kayıtlı öğrenciler".**
Ortaokul, ortaöğretim kapsamında değil; ama takımda en az 3 ortaokul öğrencisi zorunlu. Ayrıca BİLSEM öğrencisi hangi okul üzerinden kayıt olacak (1.3: kayıt lise kurumu yapar)? Öneri: "İstanbul İl MEM'e bağlı resmi/özel liseler kayıt yapar; takımdaki ortaokul öğrencileri aynı ilçedeki/bağlı ortaokullardan veya BİLSEM'den olabilir; ortaokul öğrencileri için ortaokul müdürlüğünün onay yazısı gerekir."

**T-03 [ÖNERİ] 1.2.4 SÜRÜCÜ EKİBİ tanımı netleşsin.**
Mevcut: "Robotu süren ve koçuda içeren ekibin tümüdür. Sahaya çıkacak 3 öğrenci ve 1 takım sorumlusu mentörden oluşan ekibin adıdır."
→ "SÜRÜCÜ EKİBİ: Her takım için sahaya çıkan en fazla 3 öğrenci (en fazla 2 SÜRÜCÜ + 1 İNSAN OYUNCU) ve 1 KOÇ (danışman öğretmen). Koç robota ve kumandaya dokunamaz."

**T-04 [YORUM] 1.2.5 İNSAN OYUNCU sayısı çelişkili.**
1.2.5: "Her ittifakta sadece 1 insan oyuncu". Oyun bölümü: "1. insan oyuncu" (GDT arkası) ve "2. insan oyuncu" (Fırlatma Tesisi).
Seçenekler: (a) İttifak başına 2 insan oyuncu, her takımdan 1 (öneri — T-03 ile tutarlı, sayılar oturuyor). (b) 1 kişi her iki görevi yapar (GDT ile Fırlatma Tesisi yan yana ise mümkün; saha planı belli değil). Hangisi seçilirse 1.2.5, OKS ve SKS metinleri birlikte düzeltilmeli. "Anlaşmazlık durumunda listedeki ilk takım karar verir" cümlesi (a) seçilirse silinir.

**T-05 [ÖNERİ] 1.2.6 MAÇ tanımı.**
→ "MAÇ: Hakemin başlatma işaretiyle başlayan, 30 sn Otonom Kontrol Süreci (OKS) ve 120 sn Sürücü Kontrol Süreci (SKS) olmak üzere toplam 150 sn süren oyun dilimidir."

**T-06 [ÖNERİ] Eksik tanımlar eklensin (1.2'ye):**
- KONTROL/TAŞIMA: "Bir robot, bir oyun parçasını şasesi içinde, üzerinde veya mekanizmasıyla tutarak hareket ettiriyorsa ya da robot geri çekildiğinde parça robotla birlikte geliyorsa o parçayı TAŞIYOR sayılır. Parçanın yalnızca şaseyle itilmesi taşıma değildir." (O-06'nın temeli)
- İZDÜŞÜM: "Robotun veya oyun parçasının yer matına dik izdüşümü."
- FAUL / SARI KART / KIRMIZI KART: bkz. O-14.
- PARK ALANI: bkz. O-10.

---

## O — Bölüm 2: Oyun Kuralları

**O-01 [ÖNERİ] 2.2.1 Pet şişe.**
- "Ağırlığı ….gr.dır." → değer yazılsın (köpük dolu şişe tartılıp ± tolerans).
- "Pet şişelerin ortasına 5cm. çapında ittifak renginde bant sarılacaktır." → "...5 cm genişliğinde ittifak renginde (kırmızı/mavi) bant sarılır."
- "6 cm.(+- 5mm) çap ve 20cm. (+-3 cm)" → "çap 60 mm ±5 mm, yükseklik 200 mm ±30 mm".

**O-02 [ÖNERİ] 2.2.2 Plastik top.**
Mevcut: "13-15 cm çapında ... (+2cm,-2 cm.)" → bu 11–17 cm demek.
→ "Çap 14 cm ±2 cm, ağırlık 150 g ±10 g."
**[YORUM]** Topların rengi tanımlı değil; ama "rakip ittifakın toplarına sahip olamaz" kuralı var. Toplar ittifak renginde mi olacak? Değilse "rakip top" kavramı silinmeli ve yanlış potaya giren topun durumu (O-12) belirlenmeli.

**O-03 [ÖNERİ] 2.2.5 İDP.**
"polikarbon bir parçaya (panya)" → "polikarbon bir ayırıcı panele".
"her ittifak alanı için 1 adet" ile 2.4'teki "Her takım alanında 1 adet İleri Dönüşüm Potası" çelişiyor → 2.4'teki üç maddede "takım alanında" → "ittifak sahasında".

**O-04 [ÖNERİ] 2.2.3 GDT tarifi iki yerde farklı.**
2.2.3: "sınırları çizgilerle belirlenmiş özel istasyon" ve aynı maddede "saha iç duvarına bitişik ... şişe tesisin içinden geçerek saha dışına çıkar".
→ "GDT: İttifak sahasının duvarına bitişik, saha içinden şişe bırakılan bir ağzı olan istasyondur. Ağızdan bırakılan şişe tesis içinden geçerek saha dışına çıkar. Şişe, saha dışındaki toplama bölmesine düştüğü anda GDT'ye ulaşmış sayılır; insan oyuncu şişeyi delikli platforma dizer." (Sayılma anı netleşir; çizgili alan tarifi silinir.)

**O-05 [ÖNERİ] 2.4.2 OYUN — ittifak renkleri.**
"İttifaklar Kırmızı Takım ve Mavi Takım olarak ayrılırlar." → "İttifaklar Kırmızı İttifak ve Mavi İttifak olarak adlandırılır."

**O-06 [YORUM] Taşıma / itme ayrımı ve ceza.**
"aynı anda sadece 1 pet şişe taşıyabilir. Ancak 1'den fazla pet şişeyi robotlarının şasesi ile iterek sürükleyebilirler." + SKS'de "Robotlar 1 den fazla pet şişesi taşıyamaz." (ceza yok).
Sorular: (1) T-06'daki KONTROL tanımı kabul edilirse huni/çukur önlükle 3 şişe sürüklemek taşıma sayılır mı? (2) İhlalin cezası ne? Öneri: "Aynı anda birden fazla şişe taşıyan robot, fazla her şişe için FAUL (+5 rakibe) alır; hakem uyarısına rağmen devam ederse SARI KART." (3) Tekrarlanan cümle silinsin.

**O-07 [ÖNERİ] OKS başlangıç şişesi.**
"Üzerinde pet şişe tutmak istemeyen robotlar kendilerine verilen pet şişeyi başlangıç çizgileri üzerinde herhangi bir noktaya koyabilirler."
**[YORUM]** RBA = ATM olduğundan bu şişe maç sonuna kadar orada kalırsa bedava +1 ATM puanı olur. Seçenekler: (a) Önceden yüklenmemiş şişe sahaya değil, insan oyuncuya verilir. (b) Başlangıçta RBA içinde duran şişeler maç sonu ATM sayımında hariç tutulur (hakem için zor). Öneri (a).

**O-08 [ÖNERİ] Alandan ayrılma puanı — madde ve şart birleşsin.**
→ "Alandan Ayrılma (+4, robot başına): OKS sırasında robot izdüşümünün RBA çizgilerini tamamen terk etmesi."

**O-09 [YORUM] Rakip alana geçme (OKS).**
"Robotların otonom süreçte rakip ittifakın alanına geçmeleri yasaktır. Aksi durum karşı ittifaka +5."
"Alan" = saha yarısı mı? "Geçme" = izdüşümün bir kısmı mı, tamamı mı? Orta çizgi sahada işaretli mi? Öneri: "OKS'de robot izdüşümünün herhangi bir kısmının saha orta çizgisini geçerek rakip ittifak sahasına girmesi FAUL'dür (+5)." Kaç kez uygulanır (her giriş mi, OKS başına 1 mi)?

**O-10 [YORUM] PARK ALANI tanımlı değil — kritik.**
"Park alanı" hiçbir yerde tanımlanmıyor; "park alanına dönen" ifadesinden RBA kastedildiği anlaşılıyor. Üç sorun:
1. RBA ise hiç hareket etmeyen robot OKS park +4 ve SKS park +5 alır.
2. RBA = ATM; 60×60 cm'de hem park etmiş robot (46 cm) hem ATM şişeleri sığacak mı?
3. Tanım olmadan hakem kararı veremez.
Öneri: "PARK ALANI = RBA" diye açıkça yazılsın; OKS park için "önce Alandan Ayrılma puanını kazanmış olma" şartı eklensin; SKS park için "robot maç bitiş sinyalinde hareketsiz olmalı" şartı eklensin. ATM için ayrı/bitişik 60×60 alan düşünülebilir.

**O-11 [YORUM] OKS 5 şişe bonusu ve top hakkı hesabı.**
"OKS'de 5 adet şişeyi GDT'ye ulaştırabilen ittifak 1 top ve +1 SP" / SKS: "GDT'ye başarı ile bırakılan her 5 pet şişe ... 1 top".
Netleşmesi gerekenler:
1. Sayaç kümülatif mi? (OKS 3 + SKS 2 = 1 top mu?) Öneri: tek sayaç, top hakkı = ⌊toplam GDT şişesi ÷ 5⌋, en fazla 6.
2. OKS'de 10 şişe olursa 2 top ve +2 SP mi, yoksa bonus 1 kez mi? Öneri: SP bonusu 1 kez (eşik ≥5), top hakkı sayaçtan.
3. Rakip ittifakın şişesi bizim GDT'ye girerse sayaca girer mi? Öneri: girmez, +1 rakibe (mevcut kural), insan oyuncu ayrı sıraya dizer.
4. Hakem OKS şişelerini SKS şişelerinden nasıl ayıracak? Öneri: "OKS bitiş sinyalinde hakem platformdaki şişe sayısını kaydeder" veya platformda OKS şişeleri için ayrı renkli sıra.
5. Saha dışına çıkıp Fırlatma Tesisi'nden tekrar sokulan top yeni hak harcar mı? Öneri: harcamaz; hakem "geri sokma" olarak kaydeder. Aksi hâlde "fazla top" cezası haksız yere verilir.

**O-12 [YORUM] Yanlış potaya giren top.**
Topun rakip potaya girmesi durumu yazılmamış. Seçenekler: (a) puan yok, top maç sonuna kadar orada kalır; (b) rakibe +10 (rakip sayılır). Öneri (a); toplar ittifak renginde ise hakem sayımda ayırır.

**O-13 [ÖNERİ] SKS park puanı referansı yanlış.**
"Park puanı şartı yukarıdaki tablolarda belirtilmiştir." → "Park puanı şartı 'PARK PUANLARI ŞARTI' başlığında belirtilmiştir." (tablolar aşağıda).

**O-14 [YORUM] Ceza/kart sistemi tutarsız — kritik.**
Mevcut: Sarı kart = +5 rakibe; Kırmızı kart = +5 rakibe + robot durdurulur; 4.1.2'de kırmızı kart "teftişsiz maça çıkma" anlamında; "her rakip şişe için sarı kart" ifadesi aslında puan cezası.
Sorunlar: kırmızı kart puan olarak sarıyla aynı (caydırıcı değil); sarı kart hem puan cezası hem disiplin aracı; kartların SP/sıralama etkisi yok.
Öneri (FRC/FTC pratiği):
- FAUL: +5 rakibe (puan cezası; her ihlalde tekrarlanır).
- SARI KART: disiplin uyarısı, maç puanına ek etki yok; aynı etkinlikte 2. sarı = kırmızı.
- KIRMIZI KART: takım o maçta 0 puan + 0 SP alır (ittifak ortağı etkilenmez — playoff'ta ittifak etkilenir), robot durdurulur.
Bu kabul edilirse tüm "+5 sarı kart" ifadeleri "FAUL (+5)" olur; tablolar güncellenir.

**O-15 [YORUM] Engelleme kuralı.**
"Robotların rakip tesislerin önünde park etmesi ve 5 saniyeden fazla tesis kullanımını engellemeleri yasaktır... her 5 saniye için +5."
"Tesis önü" sahada işaretli değil; hangi tesisler (GDT, Fırlatma, İDP?); sayım ne zaman başlar; "park" mı yoksa hareket hâlinde engelleme de dahil mi?
Öneri: Her GDT ve Fırlatma Tesisi önüne işaretli KORUNAN BÖLGE (örn. 60×60 cm) çizilsin. "Rakip robotun izdüşümü rakip KORUNAN BÖLGE'ye girerse hakem sesli sayar; 5 sn'de FAUL, sonraki her 5 sn'de yeni FAUL." İDP için: rakip robota kasıtlı temasla atışı engellemek FAUL.

**O-16 [YORUM] Savunma kuralı ile Savunma Ödülü çelişiyor.**
"rakibin toplarına ulaşmasını direk olarak engellemeleri ... sarı kart" vs. 6.2.2 Savunma Ödülü. Yasal savunmanın sınırı tanımlanmalı. Öneri: "Robotlar rakip robotun yolunu kesebilir ve pozisyon alabilir (yasal savunma). Yasak olanlar: KORUNAN BÖLGE ihlali (O-15), rakip robota kasıtlı/tekrarlı sert temas, rakibi sıkıştırıp 5 sn'den uzun hareketsiz bırakma (pinning), rakip oyun parçasını taşıma/kontrol etme." Ayrıca Savunma Ödülü notu "SADECE savunma" → "savunma stratejisi de uygulayan" (J-07).

**O-17 [ÖNERİ] Saha dışına çıkan parça.**
"Oyun alanı dışına çıkan toplar ya da pet şişeler Fırlatma Tesisi platformundan tekrar oyun alanına sokulabilir."
→ "Saha dışına çıkan top veya şişe saha görevlisi tarafından o ittifakın insan oyuncusuna verilir; insan oyuncu parçayı Fırlatma Tesisi'nden sahaya geri sokar. Bu geri sokma top hakkından düşülmez." (O-11/5 ile bağlantılı)

**O-18 [ÖNERİ] Arızalı robot ve güvenlik.**
"...SKS bitimine kadar robota müdahale edilemez." → sonuna ekle: "Duman, kıvılcım, yangın gibi güvenlik riski oluşursa hakem maçı durdurur ve robotun gücü kesilir."

**O-19 [ÖNERİ] Eksik oyun-akışı kuralları (yeni maddeler):**
- "OKS sırasında sürücüler kumandaya dokunamaz; ihlal: o robotun tüm OKS puanları silinir." (software: otonom puan iptali)
- "OKS bitiş sinyalinde robotlar durur. SKS, hakemin işaretiyle başlar." **[YORUM]** OKS–SKS arasına 8–10 sn geçiş süresi konulsun mu? (Mevcut yazılım 10 sn kullanıyor; sürücülerin kumandayı almasına zaman tanır.)
- "Maç bitiş sinyalinden sonra robot hareketiyle elde edilen puan sayılmaz. Puanlar tüm robotlar ve oyun parçaları durduktan sonra sayılır."
- "Hakem kararı kesindir; itiraz yalnızca Soru Kutusu yoluyla yapılır."
- "Saha arızası (örn. GDT tıkanması) nedeniyle maç tekrarı kararını baş hakem verir."
- "Maça çıkmayan takım o maçta 0 puan ve 0 SP alır; ittifak ortağı tek robotla oynar."
- "Oyun parçalarını maç öncesi saha görevlileri yerleştirir; sürücü ekibi yalnızca kendi robotuna ve ön yüklü şişeye dokunabilir."

**O-20 [ÖNERİ] Puan tabloları — eksik satırlar.**
- OKS tablosuna "Hatalı Şişe Teslimi (+1 rakibe)" satırı: OKS'de de geçerli mi? (metin yalnızca SKS'de yazıyor) → netleşsin.
- SKS tablosuna "Fazla şişe taşıma" (O-06) ve "Rakip oyun parçasını taşıma" satırları (şu an sarı kart satırının içinde).
- "Sarı Kart İhlali" satırının "hatalı top besleme" kısmı ayrı satır olsun: "Erken/Fazla Top Sürme: +5".
- O-14 kabul edilirse "Ceza" sütun başlığı "FAUL (rakibe +5)" olur.

**O-21 [ÖNERİ] Soru Kutusu süre çelişkisi.**
"maç sonuçları açıklandıktan sonra" + "maç bitiminden itibaren en geç 5 dakika" → "Soru Kutusu, maç sonuçlarının seyirci ekranında açıklanmasından itibaren en geç 5 dakika içinde kullanılmalıdır."
"Baş Hakem ile iletişime geçecek kişinin takımın öğrencisi olması zorunludur" + "Takım Kaptanı veya yetkilendirilmiş 1 kişi" → birleştir: "takımın öğrencilerinden biri (takım kaptanı veya yetkilendirilmiş öğrenci)".

---

## R — Bölüm 3: Robot Yapım Kuralları

**R-01 [YORUM] 3.1.3 Yatay genişleme sınırı 51 × 117 cm.**
Değer FTC kuralından alınmış; oradaki sınırın metrik karşılığı 50,8 × 106,7 cm. Yukarı tamamlanınca **51 × 107 cm** oluyor, yani 117 büyük olasılıkla yazım hatası. 3,65 m'lik sahada 117 cm'lik uzantı da çok büyük. Önerilen: 3.1.3'teki üç geçişte de "51 cm × 107 cm". Komite bilerek daha büyük bir değer istiyorsa değeri teyit etsin. Ayrıntılar M bölümünde.

**R-02 [ÖNERİ] 3.1.1 "dış etkenlerden bağımsız buluna bilmelidir"** → "kendi kendine (dış destek olmadan) durabilmelidir". "İstisnai durumlar" maddesi 2: "6.5mm kadar çıkıntılar" → "en fazla 6,5 mm taşabilir".

**R-03 [ÖNERİ] 3.1.2 "OpMode"** → "Robot yazılımı, başlangıç konfigürasyonunu korumak için motor ve servoları sabit konumda tutabilir."

**R-04 [ÖNERİ] 3.1.3 madde 5 "B de açıklanan"** → "2. maddede açıklanan".

**R-05 [ÖNERİ] 3.3.2 Robot işareti — iki renk zorunluluğu açık yazılsın.** (Ölçüler için M-04/M-05.)
→ Sonuna ekle: "Her takım hem kırmızı hem mavi işaret setini yanında bulundurmalı ve maç programındaki ittifak rengine göre maç öncesi takmalıdır. Yanlış renkli veya eksik işaretle sahaya çıkan robot maça başlatılmaz."

**R-06 [YORUM] 3.4.1 DC motor — "8000 RPM (redüktörlü-süz)".**
Anlaşılmıyor: motor milinin boşta devri mi, redüktör çıkışı mı? 550 sınıfı motorlar boşta ~19.000 RPM döner; "motor mili 8000 RPM" denirse 550'lerin çoğu elenir. Öneri: "Motorun kendi (redüktörsüz) boşta devri ≤ 8000 RPM" veya sınırı kaldırıp güç sınırına (144 W) güvenmek. Mevcut yorum [a] ile birlikte ele alınsın.

**R-07 [YORUM] 3.4.2 Servo — iki kriter birbirini tutmuyor.**
8 W / 4 A kuralı ile "tork kapasitesi 30 kg'ın altında" kuralı farklı sonuç veriyor: 35 kg·cm, 0,17 s/60° servo → ≈5,3 W (geçer) ama "30 kg" kuralına takılır. Ayrıca birim eksik (kg·cm olmalı). Öneri: tek kriter — "Üretici verisine göre durma torku ≤ 30 kg·cm @6 V ve durma akımı ≤ 4 A" (teftişte kolay); W hesabı bilgi notu olarak kalsın.

**R-08 [ÖNERİ] 3.4.4 ile 3.5.1/3.5.2 çelişkisi.**
3.4.4: "co-processor veya harici işlem birimleriyle aktüatör kontrolü yapılamaz"; 3.5.1: "daha fazla motor sürebilmek için birden fazla mikrodenetleyici kullanabilirsiniz".
→ 3.4.4'ü şöyle düzelt: "Motor sürücüler yalnızca 3.5.1'deki listeden bir mikrodenetleyici tarafından kumanda edilebilir (birden fazla olabilir). 3.5.2'deki yardımcı işlemciler (Raspberry Pi, Jetson, Arduino vb.) aktüatör süremez."

**R-09 [ÖNERİ] 3.5.1 "NodeMCU"** → model netleşsin: "NodeMCU (ESP8266 veya ESP32 tabanlı)". ESP8266 kabul ediliyorsa ayrı satır.

**R-10 [ÖNERİ] 3.5.3 Motor sürücü — "her bir motor sürücüye sadece bir motor".**
Çift kanallı kartlar (L298N, çift BTS7960 modül vb.) yasak mı? → "Her sürücü kanalına yalnızca bir motor bağlanabilir; çok kanallı sürücü kartları kullanılabilir." Ayrıca "Sürekli akım 10-20 A aralığında olmalıdır" → "Sürekli akım kapasitesi en az 10 A, en fazla 20 A".

**R-11 [ÖNERİ] 3.5.5 Sensörler "plastik ya da metal bir kapta muhafaza"** → uygulanamaz (algılama yüzeyi açık olmalı). → "Sensör kartlarının elektronik devresi (PCB) kapalı olmalı; algılama yüzeyi açık kalabilir. Bağlantılar sağlam konnektörle yapılmalıdır."

**R-12 [YORUM] 3.5.6 Pil — tek model.**
"12 V NiMH 3000 mAh, XT30, 20 A ATM sigorta" tek bir üreticiye işaret ediyor; mevcut yorum [b]/[c] de bunu soruyor. Öneri: "12 V nominal NiMH, 2000–3300 mAh, XT30 konnektör" aralığı verilsin; 3.5.11'deki 20 A sigorta zaten zorunlu olduğundan "pilde sigorta" ifadesi kaldırılsın (çift sigorta karışıklığı).

**R-13 [ÖNERİ] 3.5.7 başlık** "Pilleri güvenli bir hızda şarj edilmelidir." → "Piller güvenli bir hızda şarj edilmelidir."

**R-14 [ÖNERİ] 3.5.13 "Tüm kabloları izole edilmeli ve robot şasesi ile teması olmamalıdır."** → "Tüm kablolar yalıtılmalı; hiçbir iletken robot şasesine elektriksel olarak bağlı olmamalıdır (şase toprak hattı olarak kullanılamaz)."

**R-15 [ÖNERİ] 3.5.15 Kablo kesitleri — AWG kaldırılsın, Türkiye'de standart satılan metrik kesitler yazılsın.**
Kılavuzdaki AWG değerleri ile yanlarındaki mm² karşılıkları uyuşmuyor (22 AWG = 0,33 mm², 0,5 değil). AWG tamamen kaldırılıp, her değerin gerçek kesiti **yukarı tamamlanarak** piyasada standart satılan en yakın üst kesit yazılsın (NYAF / H05V-K, silikon kablo, LiYY). Değerler **en az** kesittir; daha kalın kablo serbesttir.

Önerilen metin (3.5.15 yerine):
> "Kullanılan kablolar aşağıdaki en küçük kesitlerin altında olamaz:
>
> | Devre | En az kesit | Örnek kablo |
> |---|---|---|
> | Ana pil hattı (pil → ana şalter → 20 A sigorta → dağıtım) | 1,0 mm² (tavsiye: 1,5 mm²) | NYAF (H05V-K) 1 mm², silikon kablo 1 mm² |
> | DC motor güç kabloları ve 10–20 A sigortalı devreler | 1,0 mm² | NYAF 1 mm², silikon kablo 1 mm² |
> | Servo güç, PWM ve en fazla 10 A sigortalı devreler | 0,5 mm² | NYAF 0,5 mm², LiYY 0,5 mm² |
> | En fazla 1 A çeken sinyal ve sensör devreleri | 0,14 mm² | LiYY 0,14 mm², şerit (yassı) kablo |
>
> Sensör, servo ve modüllerin üreticiden gelen orijinal kabloları ile hazır jumper (Dupont) kablolar, en fazla 1 A çeken devrelerde bu tablodan muaftır."

Dönüşüm gerekçesi:

| Kılavuzdaki | Gerçek kesit | Önerilen (yukarı tamamlanmış) |
|---|---|---|
| 18 AWG / "~1 mm²" | 0,82 mm² | **1,0 mm²** |
| 22 AWG / "~0,5 mm²" | 0,33 mm² | **0,5 mm²** (0,35 mm² otomotiv kesiti de var ama elektronik tedarikçilerinde yaygın değil; 10 A devre için 0,5 mm² daha güvenli) |
| 28 AWG / "0,08 mm²" | 0,08 mm² | **0,14 mm²** |

Kılavuza "Bilgi" kutusu olarak eklenmesi önerilir. Robot mağazaları silikon kabloyu hâlâ AWG ile satıyor ve teftişte en çok bu sorulacak:
> "AWG ile satılan kablolarda karşılıklar: 1,0 mm² için en az **16 AWG** (1,31 mm²) alınmalıdır; **18 AWG (0,82 mm²) yetmez**. 0,5 mm² için **20 AWG** (0,52 mm²) yeterlidir; 22 AWG yetmez. 0,14 mm² için **24 AWG** (0,21 mm²) yeterlidir; 26 AWG (0,13 mm²) yetmez."

Not: Muafiyet cümlesi şart. Olmazsa takımların çoğunun kullandığı 26–28 AWG jumper ve sensör kabloları kural dışı kalır.

**R-16 [YORUM] 3.5.17 Wi-Fi ile 4.1.3 kablosuz yasağı çelişiyor — kritik.**
3.5.17 robotun Wi-Fi ile bilgisayara bağlanmasını şart koşuyor; 4.1.3 takımların kendi Wi-Fi/erişim noktası/2.4-5 GHz sistem kurmasını yasaklıyor. Öneri:
"Robot, kendi mikrodenetleyicisinin oluşturduğu Wi-Fi erişim noktası (AP) üzerinden operatör konsoluna bağlanır. SSID takım numarası ile başlamalı (örn. TG-1234), WPA2 şifreli olmalı, kanal etkinlik öncesi organizasyon tarafından atanır. Bunun dışında takımlar erişim noktası, ad-hoc ağ veya başka 2,4/5 GHz sistem kuramaz. 4.1.3'teki yasak bu bağlantıyı kapsamaz."
Ayrıca eksik güvenlik şartı (zorunlu olmalı): "Robot, konsolla bağlantı kesildiğinde en geç 0,5 sn içinde tüm aktüatörleri durdurmalıdır. Operatör konsolunda tüm aktüatörleri durduran bir DURDUR tuşu bulunmalıdır. Teftişte test edilir." (Kırmızı karttaki 'robot durdurulur' ancak böyle uygulanabilir.)

**R-17 [ÖNERİ] 3.5.17 "robotta sadece bir tane mikrodenetleyici operatör konsolu ile haberleşebilir"** — 3.5.1'de de yazıyor; tek yerde kalsın.

**R-18 [ÖNERİ] 3.1.11 numaralandırma** — "11." maddesi içindekilerde yok; eklensin.

---

## E — Bölüm 4: Etkinlik Kuralları

**E-01 [ÖNERİ] 4.1.2 "Eleme MAÇ'ları oynamadan önce"** → "Sıralama maçları...". "bir eleme ya da Play-off MAÇINA" → "bir sıralama ya da play-off MAÇINA".

**E-02 [ÖNERİ] 4.1.2 İhlal: "...takım o MAÇ için KIRMIZI KART alır."** → O-14 kabul edilirse uygun; aksi hâlde "o maçta DİSKALİFİYE edilir (0 puan, 0 SP)".

**E-03 [ÖNERİ] 4.1.2 C: "(motorlar, servolar, Android Cihazlar, vb.)"** → "(motorlar, servolar, mikrodenetleyiciler vb.)".

**E-04 [YORUM] 4.1.3 "12 yaşından küçük çocuklara pitlerde her zaman bir yetişkin eşlik etmelidir."**
5. sınıf öğrencileri 10–11 yaşında; takımların çoğunda bu durum olacak. Kural kalacaksa "takımın danışman öğretmeni" diye netleşsin; pitte danışman zaten zorunlu (4.1.1).

**E-05 [ÖNERİ] 4.1.3 Kablosuz yasağı** → R-16'daki istisna cümlesi eklensin.

**E-06 [ÖNERİ] 4.1.5 "SAHA da kullanılan AprilTag'leri taklit eden görüntüleri kullanmak."** → sahada AprilTag yoksa sil; varsa saha bölümünde tanımlansın (G-06).

**E-07 [ÖNERİ] 4.1.6 Lehim çelişkisi.**
"Lehimleme ve kaynak makinesi getirmek, lehim ya da kaynak yapmak yasaktır. Lehimleme sadece elektrikli havya/tabanca kullanılarak yapılabilir."
→ "Kaynak makinesi getirmek ve kaynak yapmak yasaktır. Lehimleme yalnızca elektrikli havya ile, havya standı kullanılarak yapılabilir."

**E-08 [ÖNERİ] 4.1.6 "Koridolar"** → "Koridorlar".

**E-09 [ÖNERİ] 4.1.1 "en geç maç başlangıcından 45 dakika önce"** → "etkinlik programında belirtilen takım girişi saatinde" (ilk maç herkes için farklı; teftiş 45 dk'da bitmez).

---

## P — Bölüm 5: Turnuva

**P-01 [ÖNERİ] 5.1 "Eleme maçlarında her takımın mümkün olduğunca fazla maça çıkması"** → "Sıralama maçlarında...".

**P-02 [YORUM] Sıralama Puanı (SP) sistemi tanımlı değil — kritik.**
Dokümanda yalnızca "OKS'de 5 şişe → +1 SP" var. Şunlar yazılmalı (yazılım bunlar olmadan sıralama üretemez):
- Galibiyet / beraberlik / yenilgi SP: öneri 2 / 1 / 0.
- Bonus SP: OKS ≥5 şişe (+1, mevcut). İsteğe bağlı 2. bonus: iki robot da park (+1) veya ≥4 top potada (+1).
- Kırmızı kart: o maç 0 SP.
- Sıralama kriteri: toplam SP → eşitlikte: (1) cezasız ortalama maç puanı, (2) ortalama OKS puanı, (3) ortalama pota puanı, (4) kura.
- Takım başına sıralama maçı sayısı: "Her takım eşit sayıda (en az 5) sıralama maçı oynar; sayı takım sayısına ve programa göre etkinlik öncesi duyurulur."

**P-03 [YORUM] İttifak seçimi detayı yok.**
Yazılması gerekenler: ittifak 2 takımdan oluşur (3. takım/yedek var mı?); kaptan sıralaması 1→6; seçim sırası (1'den 6'ya tek tur); daveti reddeden takım kaptan olamaz / başka davet alabilir mi; kaptan başka kaptanı seçebilir mi (seçerse alt sıradaki kaptan yukarı kayar); seçim süresi; seçimi kimin yapacağı (öğrenci temsilci).

**P-04 [ÖNERİ] Çift eleme açıklaması hatalı — düzeltilmiş metin:**
Mevcut: "Üst Kademe (M1–M7): 6 ittifak 3 maçla 2 ittifaka düşer... Alt Kademe (M5–M9)..."
→ Önerilen:
"**Üst Kademe:** 1. ve 2. sıradaki ittifaklar ilk turu bay geçer.
M1: İttifak 4 – İttifak 5 · M2: İttifak 3 – İttifak 6
M3: İttifak 1 – M1 Kazananı · M4: İttifak 2 – M2 Kazananı
M7 (Üst Kademe Finali): M3 Kazananı – M4 Kazananı
**Alt Kademe:** Üst kademede yenilen ittifaklar buraya düşer; burada yenilen elenir.
M5: M3 Kaybedeni – M2 Kaybedeni · M6: M4 Kaybedeni – M1 Kaybedeni
M8: M6 Kazananı – M5 Kazananı
M9 (Alt Kademe Finali): M7 Kaybedeni – M8 Kazananı
**Büyük Final:** M10: M7 Kazananı – M9 Kazananı. M7 kazananı M10'u kazanırsa şampiyondur. M9 kazananı M10'u kazanırsa her iki ittifakın da 1 yenilgisi olur ve M11 oynanır; M11'i kazanan şampiyondur.
Toplam 10 veya 11 maç oynanır."
(Bu yapı mevcut yazılımla birebir uyumlu.)

**P-05 [YORUM] Playoff'ta beraberlik.**
Play-off maçı berabere biterse ne olur? Öneri: (1) ceza puanı az olan, (2) OKS puanı yüksek olan, (3) pota puanı yüksek olan kazanır; hâlâ eşitse maç tekrarlanır.

**P-06 [ÖNERİ] Maçlar arası dinlenme.**
Yeni madde: "Bir ittifak art arda iki maça çıkacaksa iki maç arasında en az 8 dakika verilir."

**P-07 [ÖNERİ] "Hangi ittifakın kırmızı/mavi olacağı turnuva fikstüründe bilgisayar kurası ile"** — playoff'ta hangi taraf kırmızı? → "Play-off'ta braketde önce yazılan ittifak (üst sıra) kırmızıdır."

---

## J — Bölüm 6: Jüri ve Ödüller

**J-01 [ÖNERİ] 1.2.10 / 6.1.1 "PORTFOLYO ... Jüri değerlendirmesinde kullanılacak tek materyaldir."** ile "göster ve anlat", "destekleyici belgeler", Takım Ruhu'nda "video" çelişiyor; jüri ise bağlantı/video açmaz.
→ "Yazılı değerlendirmenin tek materyali PORTFOLYO'dur. Pit görüşmesinde takım, robotunu ve fiziki materyallerini (günlük, prototip, poster) gösterebilir; dijital bağlantı ve video jüri tarafından açılmaz." Takım Ruhu ödülündeki "kısa videolar" ifadesi → "fotoğraf/yazılı anekdot (portfolyoda)".

**J-02 [ÖNERİ] 6.1 "JÜRİLER, jüri ödüllerinde ROBOT performansı dikkate almazlar"** ile Kontrol ("MAÇLAR sırasında tutarlı çalışmalı"), Kalite ("görevleri istikrarlı tamamlayabilmeli"), İlham Verici ("teknik başarıları") kriterleri çelişiyor.
→ "JÜRİLER, jüri ödüllerinde maç sonuçlarını ve sıralamayı dikkate almaz; robotun tasarım ve işlev kalitesini pit görüşmesi ve portfolyo üzerinden değerlendirir."

**J-03 [ÖNERİ] 6.1.2 Portfolyo teslimi: fiziki zorunlu + "dijital gönderiliyorsa 15 MB".**
→ Tek kural: "PORTFOLYO pit görüşmesinde 1 basılı kopya olarak teslim edilir. Ayrıca kayıt sistemine PDF (≤15 MB) olarak [tarih]'e kadar yüklenir." (Dijital kopya organizasyon arşivi için.)

**J-04 [ÖNERİ] "PORTFOLYO 15 sayfadan fazla olmamalıdır. (Önlü arkalı yazdırılıyorsa, kapak sayfası dahil 8 sayfa olmalıdır.)"** → "PORTFOLYO kapak dahil en fazla 15 sayfadır (önlü arkalı basımda 8 yaprak)."

**J-05 [ÖNERİ] "Jüri Özel Ödülü ... Jüri sayısının en %80'ninin"** → "jüri üyelerinin en az %80'inin".

**J-06 [YORUM] Otonom Mod Ödülü ile Hızlı Başlangıç Ödülü örtüşüyor.**
İkisi de "otonom süreçte puan/avantaj"ı ödüllendiriyor. Öneri: birleştirip "Otonom Ödülü" yapmak, ya da Hızlı Başlangıç'ı "maçın ilk 60 saniyesinde en yüksek puan ortalaması" gibi ölçülebilir hâle getirmek (yazılım bunu hesaplayabilir).

**J-07 [ÖNERİ] Savunma Ödülü notu.**
"NOT: Maçlarda SADECE savunma stratejisi uygulayan takımlar değerlendirmeye alınacaktır." → "NOT: Savunma, kurallara (O-16) uygun olmalıdır; faul/kart alan savunma değerlendirmeye alınmaz."

**J-08 [ÖNERİ] 6.2.2 Otonom Mod / Hızlı Başlangıç / Savunma ödülleri "jüri tarafından incelenir"** — bu ödüllerin verisi hakem puan kayıtlarından gelecekse yazılsın: "Hakem puan kayıtları (OKS puanı ortalaması) ve jüri gözlemi birlikte değerlendirilir."

**J-09 [ÖNERİ] "Takım PORTFÖYLERİNİN"** → "PORTFOLYOLARININ" (terim birliği).

---

## Bölüm 7

**B7-01 [ÖNERİ] "YAKINDA YAYINLANACAK"** → yayın tarihi yazılsın (teftiş kontrol listesi takımların tasarımını belirler; en geç kasım başı).

---

## Y — Yazım ve dil (hepsi [ÖNERİ])

| Yer | Mevcut | Önerilen |
|---|---|---|
| 1.2.4 | koçuda içeren | koçu da içeren |
| 1.2.2 | "duvar dışında yerde işaretlemek amacıyla ile sınırlı" | "duvarlarla sınırlı, dikeyde sınırsız yükseklikteki hacimdir" |
| 2.2.1 | "Şişelerin içi inşaat köpük malzemesi ile" | "poliüretan köpük ile" |
| 3.1.1 | buluna bilmelidir | bulunabilmelidir |
| 3.1.3 | "Robot uzantısının yer matı zeminine göre dikey genişleme sınırı yoktur." | "Dikey genişleme sınırı yoktur." |
| 3.4.1 | "Kabul Edilebilir Maksimum RPM(redüktörlü-süz)" | bkz. R-06 |
| 3.5.6 | dokuman | doküman |
| 3.5.7 | Pilleri ... edilmelidir | Piller ... edilmelidir |
| 3.5.11 | "Robot bataryasını Ana Enerji Anahtarıyla güvenli bir şekilde bağlanmalıdır" | "Robot bataryası Ana Enerji Anahtarı ile bağlanmalıdır" |
| 4.1.3 | "Takımların, şüpheli kablosuz güvenlik açıklarını etkinlik direktörüne bildirmelidir." | "Takımlar, şüpheli ... bildirmelidir." |
| 4.1.6 | Koridolar | Koridorlar |
| 5.2 | "Çifte Eleme" | "Çift Eleme" |
| 5.2 | "Büyük finalde ise toplamda 2 yenilgisi olan takım elenir. Diğer takım turnuva birincisi" | "...ittifak elenir. Diğer ittifak..." |
| 6.1.1 | "Portfolya'da" | "PORTFOLYO'da" |
| 6.2.1 | "en %80'ninin" | "en az %80'inin" |
| 6.2.1 | "Daha farklı çalışmalarda yapılabilir" | "Farklı çalışmalar da sunulabilir" |
| Tören | "Tören faaliyeti sırasında onay göstergesi olmadığı sürece" | "Tören sırasında, sunucu işaret vermedikçe" |
| Genel | "Pet şişe", "pet şişe", "PET şişe" | tek yazım: "PET şişe" |
| Genel | "İttifak" / "ittifak" | tanımlı terim olarak büyük harf: İTTİFAK (diğer tanımlı terimlerle tutarlı) |

---

## Komite karar listesi (özet — yorum olarak eklenecekler)

| # | Konu | Madde |
|---|---|---|
| 1 | SP sistemi: galibiyet/beraberlik SP, bonuslar, eşitlik bozma, maç sayısı | P-02 |
| 2 | Park alanı tanımı + hareketsiz robot açığı | O-10 |
| 3 | İnsan oyuncu sayısı (1 mi 2 mi) | T-04 |
| 4 | Wi-Fi: kim kurar, nasıl; bağlantı kopunca durma + DURDUR tuşu | R-16 |
| 5 | Top rengi / yanlış potaya giren top | O-02, O-12 |
| 6 | Top hakkı hesabı (kümülatif, rakip şişe, geri sokma, OKS/SKS ayrımı) | O-11 |
| 7 | Faul / sarı / kırmızı kart ayrımı ve SP etkisi | O-14 |
| 8 | Taşıma vs itme tanımı, fazla şişe cezası | O-06 |
| 9 | Savunma sınırı ve Savunma Ödülü | O-16, J-07 |
| 10 | Engelleme: korunan bölge, sayım | O-15 |
| 11 | OKS rakip alana geçme tanımı | O-09 |
| 12 | OKS–SKS geçiş süresi | O-19 |
| 13 | İttifak seçimi kuralları | P-03 |
| 14 | Playoff beraberlik | P-05 |
| 15 | Yatay genişleme 117 cm doğru mu (107?) | R-01 |
| 16 | DC motor RPM sınırı anlamı | R-06 |
| 17 | Servo tek kriter | R-07 |
| 18 | Pil tek model / sigorta | R-12 |
| 19 | Ortaöğretim/ortaokul/BİLSEM kayıt | T-02 |
| 20 | Otonom Mod vs Hızlı Başlangıç ödülü | J-06 |
| 21 | Saha çizimleri ve Bölüm 7 yayın tarihi | G-04, B7-01 |

---
---

# İKİNCİ TUR — Ayrıntılı kontrol (22.10.2026, akşam)

Birinci turdaki maddeler geçerli. Aşağıdakiler ikinci okumada bulunan **ek** maddelerdir; kodlar birinci turdan devam eder. Yeni kategoriler: **H** = insan oyuncu / sürücü ekibi kuralları (kılavuzda hiç yok), **Z** = eksik bölümler, **W** = yazılım (MEMSKOR) için kılavuza girmesi gereken hususlar.

## Teknik doğrulamalar (ikinci turda hesaplandı)

| Konu | Kılavuz | Doğru / hesap |
|---|---|---|
| 18 AWG | ~1 mm² | 0,82 mm² → metrik öneri **1,0 mm²** (R-15) |
| 22 AWG | ~0,5 mm² | 0,33 mm² → metrik öneri **0,5 mm²** (R-15) |
| 28 AWG | 0,08 mm² | 0,08 mm² → metrik öneri **0,14 mm²** (R-15) |
| Yatay genişleme | 51 × 117 cm | FTC kaynağının metrik karşılığı 50,8 × 106,7 cm → **51 × 107 cm** (M-03) |
| Başlangıç küpü | 460 mm | 457,2 mm → 460 mm ✓ (M-01) |
| Saha | 3,65 m | 365,8 cm → 366 cm (M-06) |
| Servo 35 kg·cm, 0,17 s/60° | "30 kg altı" ile çelişir | 5,3 W → 8 W kuralını geçer; 8 W sınırı bu hızda ≈53 kg·cm'ye kadar izin verir |
| BTS7960 (IBT-2) sürücü | "tepe ≤ 40 A" | Veri sayfası 43 A → **yasak** olur; en yaygın hobi sürücüsü. Kasıt bu mu? |
| L298N | "sürekli ≥ 10 A" | 2 A → yasak (muhtemelen kasıtlı) |
| 550 motor boşta devri | "≤ 8000 RPM" | RS-550 @12 V ≈ 19.000 RPM → mil devri kastediliyorsa 550 sınıfı elenir |
| Tahmini maks. puan | — | OKS ≈ 40, SKS ≈ 120, toplam ≈ 160 + cezalar (ekran 3 hane yeter) |
| Maç sayısı / süre | — | 24 takım × 5 maç ÷ 4 = 30 sıralama maçı; 9 dk döngü ≈ 4,5 saat (+11 playoff ≈ 1,5 saat). Saha sıfırlama 56 şişe + 12 top → döngü 8 dk altına inmez. |

---

## T — Tanımlar (ek)

**T-07 [ÖNERİ] Eksik rol tanımları.** Metinde kullanılıp tanımlanmayanlar: BAŞ HAKEM, BAŞ ROBOT MÜFETTİŞİ, SAHA YÖNETİCİSİ (1.2.6), ETKİNLİK DİREKTÖRÜ (4.1.6), SAHA GÖREVLİSİ, PUANLAMA GÖREVLİSİ. 1.2'ye birer cümle eklensin. "Baş HAKEM / BAŞ HAKEM / Baş Hakem" üç farklı yazım → tek.

**T-08 [ÖNERİ] Eksik alan tanımları.** SÜRÜCÜ ALANI (sürücülerin durduğu, saha dışı), İNSAN OYUNCU ALANI (GDT ve Fırlatma Tesisi arkası), SAHA ORTA ÇİZGİSİ, KORUNAN BÖLGE (O-15). 4.1.2'deki "İTTİFAK ALANINDA ise maça katılmıştır" cümlesi aslında SÜRÜCÜ ALANI'nı kastediyor.

**T-09 [ÖNERİ] 1.2.2 OYUN ALANI cümlesi bozuk.**
Mevcut: "Saha çevre duvarları ve duvar dışında yerde işaretlemek amacıyla ile sınırlı dikeyde sonsuz yüksekliğe sahip hacimdeki alandır."
→ "OYUN ALANI: Saha duvarlarıyla sınırlı, dikeyde sınırsız yükseklikteki hacimdir. GDT ve Fırlatma Tesisi'nin duvar dışındaki kısımları ile insan oyuncu alanları OYUN ALANI'na dâhil değildir."

**T-10 [ÖNERİ] 1.2.5 döngüsel tanım.** "insan oyuncu tarafından kullanılacak mekanizmayı kontrol edecek insan" → "İNSAN OYUNCU: Sürücü ekibinin, saha dışında kalarak GDT'den çıkan şişeleri platforma dizen ve/veya topları Fırlatma Tesisi'nden sahaya süren üyesidir."

**T-11 [ÖNERİ] 1.3 "Bu tarihlerden sonra"** → "30 Kasım 2026'dan sonra". Ayrıca takım üyesi (öğrenci) listesinin son değişiklik tarihi yazılsın.

**T-12 [ÖNERİ] 1.1 iletişim cümlesi** → "Kılavuzda yer almayan konular için resmî soru-cevap kanalı: … mail grubu / … e-posta. Verilen yanıtlar kural yorumu niteliğindedir ve kılavuz eki olarak yayımlanır." (Resmî Q&A mekanizması tanımlansın; şu an yanıtların bağlayıcılığı yok.)

**T-13 [YORUM] Takvim eksikleri.** Takım numarası duyurusu, saha görsellerinin yayını, Bölüm 7 (teftiş listesi) yayını, kural dondurma tarihi (son revizyon), etkinlik programı yayını, portfolyo dijital teslim tarihi, 2 günün dağılımı (1. gün teftiş + deneme + sıralama? 2. gün sıralama + playoff?).

---

## O — Oyun (ek)

**O-22 [YORUM] Rakip şişe kuralları birbiriyle çelişiyor.**
(a) "Karşı ittifakın pet şişesini kendi ATM/GDT'sine bırakan robot karşı ittifaka +1" — (b) "Robotlar rakip ittifakın pet şişelerine sahip olamaz ve taşıyamaz; her rakip şişe için sarı kart (+5)". Rakip şişeyi GDT ağzına bırakmak taşımayı gerektirir → aynı eylem hem +1 hem +5 mi? Öneri: tek kural — "Rakip renkli bir şişe, hangi robot taşırsa taşısın, bir GDT'ye girerse veya maç sonunda bir ATM'de bulunursa şişenin sahibi ittifaka +1 yazılır; ayrıca rakip şişeyi TAŞIYAN (T-06) robot FAUL alır. İtme faul değildir."
Ek boşluk: bizim robotumuz bizim şişemizi yanlışlıkla rakip GDT'ye bırakırsa? Yukarıdaki tek kural bunu da kapsar (+1 bize, faul yok).

**O-23 [YORUM] Şişe savunması serbest mi?**
"rakip pet şişe ve toplara dokunmaları ve çarpmaları herhangi bir cezayı gerektirmez" → SKS'de rakip sahaya geçip rakibin 28 şişesini köşeye süpürmek (itmek) kurallara göre serbest. Bu kasıtlı mı? Seçenekler: (a) serbest (güçlü savunma oyunu); (b) "rakip şişeleri kasıtlı olarak dağıtmak/köşeye yığmak FAUL"; (c) rakip sahaya geçiş SKS'de de yasak. Komite karar vermeli; (b) öneririm, hakem takdiriyle.

**O-24 [ÖNERİ] SKS'de rakip sahaya geçiş açıkça yazılsın.** OKS'de yasak; SKS için hiçbir şey yazmıyor. → "SKS'de robotlar tüm sahada hareket edebilir." (veya O-23/c seçilirse yasak).

**O-25 [YORUM] İnsan oyuncu topu doğrudan potaya sokabilir mi?**
Fırlatma Tesisi'nin konumu belli değil; potaya yakınsa insan oyuncunun "sürdüğü" top potaya girebilir. → "İnsan oyuncunun sahaya sürdüğü top, bir robot tarafından kontrol edilmeden potaya girerse sayılmaz ve hakem tarafından çıkarılır." Ayrıca "sürme" tanımı: top yer seviyesinden mi (yuvarlanarak) sokulur, atılabilir mi? → "Top yalnızca Fırlatma Tesisi'nden, yer seviyesinde yuvarlanarak sahaya sokulur; atılamaz."

**O-26 [ÖNERİ] Hatalı sokulan topun akıbeti.** OKS'de veya hak edilmeden sokulan top için ceza var ama topun ne olacağı yok. → "Hatalı sokulan top hakem tarafından sahadan alınıp Fırlatma Tesisi'ne geri konur; bu topla kazanılan pota puanı sayılmaz."

**O-27 [ÖNERİ] Potaya giriş zamanlaması ve geçersiz toplar.** → "Maç bitiş sinyalinden önce robottan ayrılmış ve potaya giren top sayılır. Pota üstünde, ayırıcı panel üzerinde veya kutu dışında kalan toplar sayılmaz."

**O-28 [ÖNERİ] ATM'deki şişe sayım şartı.** "Pet şişe izdüşümü ATM çizgisi üzerinde" — robot üzerinde taşınan şişenin izdüşümü de ATM'ye düşer. → ekle: "Şişe yer matına temas etmeli ve bir robot tarafından taşınıyor olmamalıdır."

**O-29 [ÖNERİ] Otonom park — hangi RBA?** "park alanına dönen" → "kendi ittifakının herhangi bir RBA'sına". Aynı RBA'ya iki robot park edebilir mi? → "Edebilir."

**O-30 [ÖNERİ] Başlangıç konumu kuralı yok.** → "Maç başında her robotun izdüşümü (ön yüklü şişe hariç) tamamen kendi RBA'sı içinde olmalıdır. Robot yönü serbesttir. Kurallara uygun konumlanmayan robot hakem uyarısıyla düzeltilir; düzeltilmezse maça başlatılmaz."

**O-31 [ÖNERİ] "takıma +4 puan" → "ittifaka".** OKS Geri Dönüşüm Puanı cümlesinde "takıma" yazıyor; tüm puanlar ittifak puanıdır. SP cümlesi de: "+1 SP ittifaktaki her iki takıma yazılır."

**O-32 [ÖNERİ] GDT çıkışı ve tıkanma.** → "GDT'de şişe sıkışırsa yalnızca insan oyuncu, saha dışından, tesisin çıkış ağzından müdahale edebilir; saha içine uzanamaz. Sıkışma saha arızası sayılmaz."

**O-33 [ÖNERİ] Platform sayımı bağlayıcı mı?** "Bu platform ... sayısını kontrol edebilmesini sağlar" → netleştir: "Maç sonunda GDT puanı, platformdaki şişe sayısı + henüz dizilmemiş çıkış bölmesindeki şişeler üzerinden hakemce sayılır. Rakip renkli şişeler platforma dizilmez, ayrı tutulur." (30 delik tam 30 şişe için; rakip şişe delik işgal etmemeli.)

**O-34 [YORUM] Atış güvenliği.** "Fırlatılan bir cismin ... zarar verme riski yüksektir ... kırmızı kart" cümlesi top atışını da kapsıyor gibi okunuyor; oysa oyun top fırlatmayı gerektiriyor. Netleştir: "Topların potaya fırlatılması serbesttir. Robot parçası fırlatmak veya topu kasıtlı olarak saha dışına/kişilere fırlatmak kırmızı karttır." Ek karar: pota yüksekliği + 29,5 cm duvar → kaçan toplar seyirciye gidebilir; **koruma ağı** düşünülmeli. Ayrıca "atış sırasında kazara saha dışına çıkan top +5 faul" oyunu çok cezalandırır → "atıştan kaynaklı ilk çıkış uyarı, sonrakiler faul" ya da atışlar muaf (komite).

**O-35 [ÖNERİ] Saha dışı sorumluluğu.** → "Parçayı saha dışına çıkaran, parçaya son temas eden robottur; rakip robotun ittiği robot sorumlu değildir."

**O-36 [YORUM] GDT +2 ile ATM +1 dengesi ve park çatışması.** Aynı şişe GDT'de 2 (+top hakkı), ATM'de 1 puan; ATM maç sonu "boşaltma" seçeneği olarak mantıklı. Fakat ATM = RBA = park alanı: son 10 saniyede park etmek isteyen robotlar ATM'deki şişeleri ezer/dağıtır → ATM'yi RBA'nın bitişiğinde ayrı 60×60 alan yapmak (O-10) bu çatışmayı da çözer.

---

## H — İnsan oyuncu ve sürücü ekibi kuralları (kılavuzda yok; yeni bölüm önerisi)

**H-01 [ÖNERİ] İnsan oyuncu kuralları (yeni madde):**
- Maç boyunca İNSAN OYUNCU ALANI'nda kalır; saha içine giremez, uzanamaz, robotlara dokunamaz.
- Şişeleri yalnızca GDT çıkış bölmesinden alır ve platforma dizer; sahadan şişe alamaz.
- Topları yalnızca Fırlatma Tesisi'nden, hakkı kadar sokar (O-11).
- Saha dışına çıkan parçaları yalnızca saha görevlisinden alır (O-17).
- İhlal: FAUL (+5); tekrarında SARI KART.

**H-02 [ÖNERİ] Sürücü kuralları (yeni madde):**
- Sürücüler SÜRÜCÜ ALANI'nı maç bitene kadar terk edemez; sahaya ve oyun parçalarına dokunamaz.
- OKS sırasında kumandaya dokunamaz (hakem sinyaliyle "Otonom Başlat" dokunuşu hariç).
- KOÇ robota, kumandaya ve konsola dokunamaz; yalnızca sözlü yönlendirme yapar.
- İhlal: FAUL; OKS'de kumandaya müdahale → o robotun tüm OKS puanları iptal.

**H-03 [ÖNERİ] Maç öncesi/sonrası akış:** "Robotlar, saha görevlisinin çağrısıyla sahaya konur (kurulum süresi 2 dk). Maç bitiminde puanlama tamamlanıp hakem izin verene kadar robotlara ve oyun parçalarına dokunulamaz."

---

## R — Robot (ek)

**R-19 [YORUM] Boost regülatörle motor besleme açığı.** 3.5.4 robotta 24 V'a izin veriyor, sürücüler 9–18 V çalışıyor, motor kuralı "nominal 12 V". Hiçbir kural motora uygulanan gerilimi sınırlamıyor → 12 V motor 18 V ile sürülürse 144 W sınırı anlamsız. → "DC motorlara ve servolara uygulanan gerilim, üretici nominal geriliminden (DC motor 12 V, servo 6 V) yüksek olamaz; motorlar yükseltici (boost) regülatör üzerinden beslenemez."

**R-20 [YORUM] 3.5.3 tepe akımı 40 A → BTS7960 yasak.** Takımların elinde en yaygın sürücü IBT-2/BTS7960 (43 A tepe). Kasıt değilse sınır "≤ 45 A" yapılsın; kasıtsa açıkça "BTS7960 modülleri kullanılamaz" yazılsın (teftişte tartışma çıkar).

**R-21 [ÖNERİ] Ek pil/powerbank yasağı açık yazılsın.** 3.5.6 "tek pil paketi" diyor; kamera/Raspberry Pi için powerbank kullanımı sorulacak. → "Robot üzerinde ana pil dışında hiçbir pil, powerbank veya süper kapasitör bulunamaz. Yardımcı işlemciler ana pilden regülatörle beslenir."

**R-22 [ÖNERİ] Yasak bileşen listesi (yeni madde).** Kılavuzda dağınık: fırçasız motor, pnömatik, röle. Tek listede toplansın + eksikler: step motor (yazılmamış → yasak mı?), lazer (Sınıf 1 hariç), yanıcı/sıvı madde, cam, flaşlı/stroboskopik ışık, LiPo/Li-ion pil (NiMH dışı), hoparlörden yüksek ses. Lineer aktüatör (DC motorlu) → DC motor sayılır, yazılsın.

**R-23 [ÖNERİ] Ana Enerji Anahtarı erişilebilirliği (R-16 ile).** → "Ana Enerji Anahtarı robotun dışından, araç gerektirmeden ulaşılabilir, görünür ve 'ANA ŞALTER' etiketli olmalıdır. Hakem veya saha görevlisi acil durumda anahtarı kapatabilir." (Kablosuz DURDUR çalışmazsa fiziksel yedek.)

**R-24 [ÖNERİ] 3.1.13 elektronik kutuları ↔ 3.5.14 teftiş edilebilirlik.** Kutular teftişte açılabilir olmalı. → 3.1.13 sonuna: "Kapaklar teftiş için elle veya basit aletle açılabilir olmalıdır." Ayrıca "kapan v.b." → "kapak vb.".

**R-25 [ÖNERİ] 3.1.7 çekiş tekerleği.** → ekle: "Çivili, metal dişli veya EVA zemini kesebilecek tekerlek/palet kullanılamaz."

**R-26 [ÖNERİ] 3.1 "Robotun tamamını satın alarak"** → hazır kit tanımı: "Şase, mekanizma ve elektroniği tek üründe birleştiren hazır robot kitleri kullanılamaz. Şase kiti, tekerlek kiti gibi alt sistem kitleri HAP sayılır."

**R-27 [ÖNERİ] 3.2.4** "örneğin; 0,5 lt.Pet Şişe" → "(PET şişe, plastik top)".

**R-28 [ÖNERİ] 3.4 giriş** → ekle: "Sürekli dönüş (360°) servolar servo sayılır ve 12 servo sınırına dâhildir."

**R-29 [ÖNERİ] 3.5.19 konsol cihazı.** "bir bilgisayara" → "bir bilgisayar, tablet veya telefona (OPERATÖR KONSOLU)". Ekle: "Konsol, SÜRÜCÜ ALANI'ndaki masada durur; DURDUR tuşu hakem tarafından görülebilir olmalıdır. Kumandalar konsola kabloyla veya konsolun kendi Bluetooth'uyla bağlanır (4.1.3 yasağından muaf)." (Kablosuz gamepad'ler Bluetooth → mevcut yasakla çelişir; muafiyet yazılmalı.)

**R-30 [ÖNERİ] 3.3 Takım numarası.** Numaraların nasıl verileceği hiçbir yerde yok. → Takvime: "Takım numaraları kesin kayıt sonrası [tarih] duyurulur." İşaret kuralına: "Numara [X] haneli olacaktır."

**R-31 [ÖNERİ] 4.1.2 "başlangıç ve tam ROBOT teftişi"** — iki aşamalı teftiş hiçbir yerde tanımlı değil. Bölüm 7'de tanımlanacaksa oraya atıf; değilse "ROBOT teftişini geçmişse".

**R-32 [ÖNERİ] 3.1.3 ağırlık.** "Ağırlık sınırı yoktur" kalabilir; ama taşıma güvenliği için öneri: "Robotun iki kişi tarafından güvenle taşınabilir olması gerekir (tavsiye: ≤ 20 kg)."

---

## E — Etkinlik (ek)

**E-10 [ÖNERİ] 4.1.3 FTC çevirileri.** "FABRİKASYON ÜRÜNLERİ üretebilirler" → "parça imalatı yapabilirler"; "Yer sopaları" → "şişme tezahürat çubukları"; "Dronelar" → "Dronlar / insansız hava araçları".

**E-11 [ÖNERİ] 4.1.5 kart sonuçları etkinlik düzeyinde.** "Takımlar sarı veya kırmızı kart görebilir." → O-14 ile tutarlı: "Sarı kart uyarıdır; aynı etkinlikte ikinci sarı kart kırmızı kart sayılır. Kırmızı kart alan takım o maçta 0 puan ve 0 SP alır. İki kırmızı kart alan takım etkinlik yönetimince turnuvadan çıkarılabilir."

**E-12 [ÖNERİ] 4.1.1 "en geç maç başlangıcından 45 dakika önce"** (E-09 ile) → ayrıca "Takımlar teftişe, programda belirtilen teftiş saatinde hazır olmalıdır."

**E-13 [ÖNERİ] Deneme maçları.** 4 girişinde "deneme maçları" geçiyor, kural yok. → "Her takım en az 1 deneme maçı oynar; deneme maçları puanlanmaz ve sıralamayı etkilemez. Deneme maçına çıkmak için teftiş zorunlu değildir / zorunludur (karar)."

**E-14 [ÖNERİ] Sonuç ilanı ve kesinlik.** → "Maç puanları hakemlerce sayılır, puanlama yazılımına girilir ve seyirci ekranında ilan edilir. İlan edilen sonuç, Soru Kutusu süreci dışında kesindir." (W-01 ile)

---

## P — Turnuva (ek)

**P-08 [ÖNERİ] 5.1 "her defasında farklı takımlarla ittifak kuracak şekilde"** → "mümkün olduğunca farklı takımlarla ittifak kuracak ve farklı rakiplerle karşılaşacak şekilde; kırmızı/mavi dağılımı dengelenir". (Takım ve maç sayısına göre "her defasında" garanti edilemez.)

**P-09 [ÖNERİ] Fikstür yayını.** → "Sıralama fikstürü etkinlik sabahı takım girişinden sonra, play-off braketi ittifak seçiminden hemen sonra ilan edilir ve ekranlarda gösterilir."

**P-10 [ÖNERİ] Play-off'ta ekip değişikliği.** → "Play-off maçlarında sürücü ekibi ve insan oyuncu değiştirilebilir; robot değiştirilemez (teftişli aynı robot)."

**P-11 [YORUM] Play-off'ta faul/kart.** Kırmızı kart play-off'ta tüm ittifakı etkiler (0 puan) — açıkça yazılsın.

**P-12 [ÖNERİ] "MEM Tasarla Geliştir Yarışması — Eleme Sistemi" başlığı** → "Play-off Sistemi"; "Eleme maçları sonunda 1 ittifak ayakta kalır" → "Alt kademe maçları sonunda".

**P-13 [ÖNERİ] Sıralama maçında beraberlik** açıkça: "Berabere biten sıralama maçında her takım 1 SP alır; maç tekrarlanmaz."

---

## J — Jüri ve ödül (ek)

**J-10 [ÖNERİ] 6.1.2 "PORTFOLYO ... içindekiler tablosu, takım organizasyonları, takım çalışma planı, sponsorlar, logo, slogan ... içermelidir."** 15 sayfa sınırıyla birlikte format dayatması oluyor. → "içerebilir"; zorunlu olanlar: kapak, robot tasarım süreci, takım organizasyonu.

**J-11 [YORUM] Bir takım kaç jüri ödülü alabilir?** Yazılmamış. Öneri: "Bir takım en fazla bir jüri ödülü alır (Jüri Özel Ödülü hariç); robot performansı ödülleri bundan bağımsızdır." Ödüllerin öncelik sırası (hangisi 'büyük ödül') belirtilsin.

**J-12 [ÖNERİ] İletişim Ödülü "Takım, mühendisleri takım bünyesine katmalı"** → "Takım, mentor mühendis/teknik uzmanlarla iş birliği yapmalı".

**J-13 [ÖNERİ] Sıralama Birincisi Ödülü (öneri).** Sıralama turunu 1. bitiren takıma ödül, FTC/FRC'de standart; yazılım otomatik verir.

**J-14 [ÖNERİ] 6.2.2 Otonom Mod Ödülü verisi.** → "Sıralama maçlarındaki ortalama OKS puanı (yazılımdan) ve jüri gözlemi birlikte değerlendirilir." (Ölçülebilir hale gelir, J-06 örtüşmesi azalır.)

---

## Z — Kılavuzda tamamen eksik bölümler (yeni başlık önerileri)

1. **Etkinlik programı taslağı** (2 gün: giriş, teftiş, deneme, sıralama, jüri, ittifak seçimi, play-off, tören).
2. **Saha ses/ışık sinyalleri** — takımlar otonom kodlarını sinyale göre test eder: maç başlangıcı (OKS), OKS bitişi, SKS başlangıcı, son 30 sn uyarısı, maç sonu. (MEMSKOR'daki mevcut ses akışı buraya yazılabilir.)
3. **İnsan oyuncu & sürücü kuralları** (H-01/02/03).
4. **Maç öncesi/sonrası prosedür** (robot yerleştirme, puanlama, saha sıfırlama).
5. **Yasak bileşen listesi** (R-22).
6. **Sözlük** — tüm BÜYÜK HARFLİ terimler tek listede.
7. **Soru-cevap / kural yorumu mekanizması** (T-12).
8. **Takım numarası sistemi** (R-30).

---

## W — Yazılım (MEMSKOR) için kılavuza girmesi gereken hususlar

- **W-01** Sonuçlar seyirci ekranında ilan edilir; Soru Kutusu süresi bu andan başlar (O-21, E-14).
- **W-02** OKS bitişinde (30. sn) hakem GDT şişe sayısını kaydeder → tablet alanı "OKS şişe" (O-11/4).
- **W-03** Top hakkı sayacı = ⌊GDT şişe ÷ 5⌋ − sokulan top; ekranda insan oyuncuya görünür (fazla top faulünü önler).
- **W-04** Faul (+5) ile sarı/kırmızı kart ayrı kayıt (O-14); kırmızı kart → 0 puan / 0 SP otomatik.
- **W-05** SP kuralı ve eşitlik bozma sırası (P-02) netleşmeden sıralama modülü yazılamaz.
- **W-06** Hızlı Başlangıç / Otonom Mod ödülü için ortalama OKS puanı raporu (J-14).
- **W-07** Fikstür adaleti: "mümkün olduğunca farklı ortak/rakip, renk dengesi" (P-08) — mevcut adalet ayarları uyarlanır.
- **W-08** Maç döngü süresi ≥ 8 dk (saha sıfırlama 56 şişe + 12 top) → program planlaması.
- **W-09** Ses sinyalleri listesi kılavuza (Z-2).

---

## Y — Yazım ve dil (ek)

| Yer | Mevcut | Önerilen |
|---|---|---|
| Giriş | "Bu oyun kılavuzu ... bir robot yarışması olarak tasarlanmıştır" | "Bu yarışma, ortaokul ve lise öğrencilerinin birlikte katılabileceği şekilde tasarlanmıştır" |
| 1.1 | "yarışma iletişim bilgi ... mail grubundan ya da ... mail atarak ulaşabilirsiniz" | "… mail grubu veya … e-posta adresi üzerinden ulaşabilirsiniz" |
| 2.2.2 | siboplu | subaplı (valfli) |
| 2.2.5 | "çıkamaz.Potaların" | boşluk |
| SKS | "Maç sonu itibari ile" (2 yer) | "itibarıyla" |
| SKS | "1 den fazla" | "1'den fazla" |
| Cezalar | "direk olarak" | "doğrudan" |
| Soru Kutusu | "karenin içindedir.." | tek nokta |
| 3.1.1 | "bağlantı elemanları parçaları 6.5mm kadar çıkıntılar" | "bağlantı elemanları en fazla 6,5 mm taşabilir" |
| 3.4.4 | gearbox'ını / encoder'ını | redüktörünü / enkoderini |
| 3.1 | datasheet | teknik veri sayfası (datasheet) |
| 3.4.5 | co-processor | yardımcı işlemci |
| 3.5.17 | "güvenliği açıdan" / "Robotlarınız kullanmanız gereken" | "açısından" / "Robotlarınızda kullanmanız gereken" |
| Genel | Wi-fi | Wi-Fi |
| 4 giriş | "İstanbul Milli Eğitim Müdürlüğü" / 4.1.1 "İstanbul İl Milli Eğitime Müdürlüğüne" | "İstanbul İl Millî Eğitim Müdürlüğü(ne)" |
| 4.1.3 | 12(on iki) | 12 (on iki) |
| 4.1.6 | zımparalar | zımpara makineleri |
| 6.1.1 | "göster ve anlat" | "göster-anlat" |
| 6.2.2 | "Finalist İttifak Ödülü" (çift boşluk) | tek boşluk |
| Genel | "Pet/pet/PET şişe", "İttifak/ittifak", "Play-off/Play-Off/playoff" | tek yazım |
