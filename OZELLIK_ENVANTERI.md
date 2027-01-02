# MADSC-TV — Özellik Envanteri ve Tekrar Önleme Kapısı
Güncelleme: 13 Ekim 2026. **Bu dosya bir özellik icat etmez; mevcut kod/iş akışı kanıtlarını gösterir.** Başarı durumu her zaman son Actions koşusu ile doğrulanır.

| İşlev | Mevcut uygulama | Kapsam ve sınır |
|---|---|---|
| Günde iki kez kanal keşfi | `.github/workflows/madsc-birlesik-kesif.yml`, `madsc_akilli_kesif.py` | UTC 06:00, 18:00; aday tarama ve yayın testleri |
| Aday logo PNG hazırlığı | `scripts/candidate_logo_report.py`, `scripts/automatic_png_logos.py` | Hazırlık görsel kanal kimliğini kanıtlamaz |
| Aday logo + EPG birleşik raporu | `scripts/candidate_epg_logo_join.py`, birleşik keşif workflow | Bağımsız test #38321948143 SUCCESS; tam günlük keşif koşusu henüz doğrulanmadı; beş kanallık pilot EPG ile sınırlı |
| Tam ana liste EPG üretimi | `scripts/build_epg.py`, `.github/workflows/epg-gunluk.yml` | Her gün UTC 03:25; son bilinen rapor: 1039 giriş, 728 eşleşme, 17811 program; bu IBO cihazında görüntülendiği anlamına gelmez |
| EPG Pages yayını | `.github/workflows/epg-pages.yml` | XMLTV yayımlar ve yayımlanan içeriği doğrular |
| IBO 5 kanallı EPG pilotu | `scripts/build_ibo_epg_test.py`, `epg/ibo-test-epg.xml` | Sadece cihaz uyumluluk denemesi; üretim EPG'siyle karıştırma |
| Günde iki kez IBO EPG kimlik denetimi | `scripts/ibo_epg_kimlik_denetimi.py`, `.github/workflows/ibo-epg-kimlik-denetimi.yml` | UTC 06:23, 18:23; pilot karşılaştırması; run #38321599549 SUCCESS |
| Logo/EPG kalite uyarıları | `tools/logo_epg_audit.py`, `.github/workflows/test-15-logo-epg.yml` | Eksik logo/kimlik ve şüpheli URL uyarıları |
| Aday son kontrol | `.github/workflows/madsc-son-kontrol.yml` | Teknik başarı ile cihaz/kanal kimlik onayı ayrıdır |
| Ayda iki kez merkezi otomasyon denetimi | `.github/workflows/madsc-aylik-merkezi-denetim.yml`, `scripts/central_workflow_inventory.py`, `test_central_workflow_inventory.py` | 1/15 UTC 07:00; cron, concurrency, izin, kategori ve risk raporları; kod değişince main push testi. Salt okunur; tam orkestrasyon değildir, gerçek Actions sonucu ayrıca gerekir. |
| Altı konu tek merkezi rapor | `scripts/central_six_area_audit.py`, `.github/workflows/madsc-aylik-merkezi-denetim.yml` | Tek Actions koşusunda altı alanın salt okunur kanıt ve eksiklerini toplar; sorunları otomatik çözmez, IBO cihaz testi değildir. |
| Sekiz görev tek merkezi rapor | `scripts/central_eight_task_audit.py`, `test_central_eight_task_audit.py`, merkezi workflow | Sekiz işin kanıtını ve açık eksiklerini tek koşuda raporlar; henüz eksikleri otomatik çözmez. |
| Korunan listeler | `AGENTS.md`, `GUVENLIK_KURALLARI.md` | Ana liste, YENİLER, HEPSİ, favoriler, yedekler izinsiz değişmez |

## Her yeni işten ÖNCE zorunlu karar
1. `AGENTS.md`, `DEVAM_NOTU.md` ve bu envanteri oku.
2. İlgili script, workflow ve son Actions run'unu kontrol et; yalnız dosya varlığına bakarak **çalışıyor** deme.
3. **VAR + TEST BAŞARILI:** yeniden yazma; sıradaki eksik işe geç.
4. **VAR + EKSİK/ARIZALI:** mevcut sistemin sadece eksik bölümünü düzelt; eski başarılı işlevi ve veriyi koru.
5. **YOK:** önce mevcut araçlarla aynı işin yapılıp yapılmadığını ara; ancak gerçekten yoksa bağımsız, geri alınabilir geliştirme yap.
6. **CİHAZDA DOĞRULANMADI:** GitHub testini IBO Player gerçek yayın/EPG/kimlik onayı gibi sunma.
7. Her geliştirmeden sonra gerçek GitHub run ID, sonuç, değişen dosyalar ve kalan sınırlamaları `DEVAM_NOTU.md`ye kaydet. Başarısız/çalışan geçmişi silme.
8. Otomatik keşif ve raporlar kullanıcı onayı yerine geçmez; ana liste, YENİLER, logo ve yedekleri değiştirme.

## Önemli
Bu envanter **tekrar önleme kayıt kapısıdır**, tek başına tüm gelecekteki kod değişikliklerini teknik olarak bloke eden bir güvenlik mekanizması değildir. Değişiklik öncesi kontrol ve Actions kanıtı zorunlu çalışma prosedürüdür.

- **Merkezi logo/EPG/kimlik/geçmiş kanıt raporu:** `scripts/central_identity_epg_logo_audit.py` ve `test_central_identity_epg_logo_audit.py`; mevcut merkezi Actions testine bağlıdır. IBO cihaz onayı vermez, korunan listeleri değiştirmez.

- **Tek merkezi yönetim özeti:** `scripts/central_management_summary.py`, `test_central_management_summary.py`; yedi mevcut kanıt raporunu tek JSON içinde birleştirir, eksikleri açık gösterir. Canlı panel veya IBO onayı değildir.

- **Kısa durum özeti:** `scripts/central_short_status.py`, `test_central_short_status.py`; merkezi Actions artifact içinde `madsc_kisa_durum_ozeti.md` üretir. Günlük cron eklenmemiştir; mevcut zamanlama korunur.

- **Açık işler ve eksik kanıtlar:** `scripts/central_open_gaps.py`, `test_central_open_gaps.py`; merkezi Actions artifact içinde `acik_isler_ve_eksik_kanitlar.json` üretir. Rapor bulunması işi bitmiş saymaz.

- **Kalan sekiz iş tek koşu karar tablosu:** `scripts/central_all_remaining_tasks.py` ve `test_central_all_remaining_tasks.py`, `kalan_isler_tek_kosu_karar_tablosu.json`. Kanıt, eksik ve dış bağımlılıkları birlikte gösterir; tamamlanma sertifikası değildir.

- **İzole Git HEAD geri yükleme doğrulaması:** `scripts/central_isolated_git_restore.py` ve `test_central_isolated_git_restore.py`; üç korunan dosyanın Git HEAD sürümünü geçici dizinde geri açar, SHA256 ile doğrular. Harici veya tarihsel yedek kurtarma kanıtı değildir.

- **IBO aday inceleme kuyruğu:** `scripts/central_ibo_review_queue.py`, `test_central_ibo_review_queue.py`; aday kanıtı varsa tekrarsız CSV üretir, IBO onayı ve liste aktarımı yapmaz. Kaynak mutabakatında ham kaynak adı tekrarları da denetlenir.

- 2 Ocak 2027 MAIN: EPG çevrimdışı PR/manuel testleri korunarak çift push kaldırıldı; keşif istek dosyası istisnası ve tam durum kodlu onay ret regresyonu doğrulandı. Yerel 143/143; GitHub CI bekleniyor.

- 2 Ocak 2027: `scripts/protected_playlist_audit.py` 39 numaralı salt-okunur denetimde HEPSİ/YEDEKLER birebir aktarım tekrarını da tespit eder. Grup dışındaki tüm metadata/program/URL eşit olmalıdır; farklı alternatif korunur, otomatik silme yoktur. İki yeni ağsız regresyon; GitHub sonucu bekleniyor.

- 2 Ocak 2027, taslak #84: dinamik GitHub/GitLab kamuya açık katalog dosya adı metadata keşfi ve 156 kayıt envanteri (`scripts/dynamic_catalogue_sources.py`). Önceki 8/8 ağsız test ve PR CI #53226511990 başarılı; genişletilmiş 11/11 yerel test başarılı, yeni PR CI bekleniyor. MAIN'e alınmadı; katalog içeriği veya yayın/oynatma doğrulaması değildir.

- 2 Ocak 2027 08:00: #84 bağımsız gerçek metadata kabul işi eklendi. Önceki 11/11 ağsız test PR CI #53239035711 başarılı. Birleşik canlı keşif workflow dosyası MAIN ile birebir aynı; gerçek metadata koşusu bekleniyor.

- 2 Ocak 2027: #84 önceki gerçek kabul #53251692134 başarısız (47 depo, 0 dosya adı). Salt-okunur public metadata ve sınırlı sorgu bütçesi 13/13 ağsız testle geliştirildi; yeni CI bekleniyor. MAIN canlı keşif workflow dosyası değişmedi.

- 2 Ocak 2027: #84 gerçek metadata kabulü #53263185229 2/2 başarılı (39 depo, 19 dosya adı, 0 API hatası). Güncel MAIN ile uyum çalışması yalnız taslakta; kanal listesi korunur ve yeni CI beklenir.

- 2 Ocak 16:44: 20 terimli kaynak keşfi, günlük istek sınırları korunarak döngüsel tam sorgu kapsamı ve Türkçe dosya adı önceliği. Taslak #84; yeni gerçek metadata kabulü bekleniyor.

- 2 Ocak 18:00 TSİ #84 taslak: 306 katalog hedefi için kayıt sayısı/depo ailesi ipucunu ayıran salt-okunur büyüme raporu. Bilinen proje/fork/kayıtsız metadata adayları ayrı; bağımsızlık ve yayın doğrulaması yok, registry yazmaz. CI bekleniyor.

- 2 Ocak 18:20 TSİ #84: Türkçe alfabe karakter/sade yazım çiftleri ve dosya adı önceliği (33 arama terimi); yayın dili/izin/oynatma kanıtı değildir. CI bekleniyor.

- 2 Ocak 18.27 TSİ #84: katalog dosyası güncelliği ayrı commit-tarih metadata örneklemesi, en fazla altı istek; yeni dosya/izin/oynatma kanıtı değildir. CI bekleniyor.

- 2 Ocak 18.32 TSİ #84: kalan tarih kontrolü kapsamında 30 istek (120s) bounded metadata; aday kümesi özeti, 29 tekil yol testi; ortak 300s, 401/403/429 duruşu korunur. CI bekleniyor.

- 2 Ocak 18.44 TSİ #84: mevcut upstream beyanı, fork ve bilinen depo ailelerini ayrı gösterip diğer Türkçe adayları ağaç bütçesinde önceliklendirir. CI bekleniyor.

- 2 Ocak 18.54 TSİ #84: --query-batch 0..10 açık arama rotasyonu; ayrı PR denetimi ikinci grup ile aynı bütçeleri korur. CI bekleniyor.

- 2 Ocak 19:24 TSİ: kullanıcı 306 hedefi için devam istedi. GitHub ağaç sha/GitLab id metadata ile 40/64 hex Git blob eşitlikleri aynı içeriğin kopyası olarak ayrılır; hatalı/eksik/çelişkili veya symlink kimlikleri gruplandırılmaz. Her yol ve dosya güncelliği korunur; farklı blob üst sınırı ile bağımsız kaynak/yayın onayı ayrıdır. 3 yeni ağsız regresyon, açık sorgu grubu 2 (önceki 1 yerine), aynı istek/süre bütçeleri. MAIN, kaynak kayıtları ve playlist değişmez; gerçek CI bekleniyor.

- 2 Ocak 20:03 TSİ: kullanıcı 306 hedefli çalışmayı sürdürdü. 49 dosya / 19 depo köken incelemesi ledger'ı açık platform+depo kimliği ve sayım doğrulaması ile salt metadata sıralamasına bağlandı. Daha önce incelenenler silinmez, ancak sınırlı 12 ağaç isteğinde yeni depolar öne alınır. Sorgu grubu3, 4/9 arama, 12 ağaç ve 30 tarih sınırı aynı; iki yeni ağsız regresyon. Kaynak/playlist/medya alınmaz veya değiştirilmez; CI bekleniyor.

- 2 Ocak 22:00 TSİ: #53334707949 34/34, 81 aday/32 depo ledger, 156 kayıt ve 306 hedef. Yeni uygun kayıt yok. Grup 7 salt metadata, CI bekleniyor.
