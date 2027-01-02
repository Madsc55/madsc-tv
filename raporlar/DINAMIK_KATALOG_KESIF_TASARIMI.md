# Dinamik katalog kaynak keşfi (taslak)

2 Ocak 2027: Mevcut sistem 156 tanımlı katalogdan 14'ünü aktif olarak çekmektedir. Bu ek aşama, GitHub ve GitLab kamuya açık depo metadata aramasını son 90 güne göre yürütür. GitHub'da sınırlı sayıda depo ağacından M3U/M3U8 dosya yollarını keşfeder; GitLab için depo metadata adaylarını döndürür. İçerik, yayın adresi, medya, kimlik veya oynatma doğrulanmaz. Her sonuç SOURCE_CANDIDATE_NOT_VERIFIED olarak kalır.

Mevcut birleşik keşif iş akışı ile rapor aşaması aynı dalda hazırlanmıştır; yeni cron açılmaz; PR'a özel ağsız test ayrı workflow ile doğrulanır. Çıktı yalnız madsc_kesif/dynamic_catalogue_sources.json dosyasıdır. Mevcut listeler, kanal arşivleri, otomatik aktarım ve güvenlik şartları değişmez. Yeni bulunan kaynaklar mevcut canlı test motoruna otomatik verilmez. Hedef ilk aşamada güncel ve gelecekte değerlendirilebilecek katalog kaynaklarını görünür kılmaktır. Ağ veya rate-limit engelleri raporda görünür.

İzole 5/5 unittest başarılı: dosya yolu kapsamı, API sınırı, tekrar ve güncellik filtresi, rate-limit duruşu, kapsam dışı/özel depo ayıklama. Canlı iş akışı doğrulanmadı; MAIN değişmedi. Dünya çapında tüm kaynaklara erişim veya yeni kanal bulunduğu iddia edilmez.

2 Ocak 04:00 TSİ: Kaynak seçiminin 156/14 farkını görünür kılmak için mevcut Python kayıt tablosu ve seçim koşulu AST ile ağsız okunur; tüm kayıtlar seçilen/seçilmeyen olarak sınıflanır. Bozuk API yanıtı ve zaman aşımı raporlanır. PR için ayrı salt-okunur çevrimdışı kontrol eklendi; mevcut otomasyon saatleri değişmedi. Yeni kataloglar veya yayınlar otomatik alınmaz. Gerçek GitHub CI #53226511990 başarılı.
Ağsız gerçek denetim: 8/8 test başarılı; 156 kayıt, 156 farklı katalog adresi, 14 seçili, 142 seçilmemiş; ağ isteği 0. [GitHub PR testi #53226511990](https://github.com/Madsc55/madsc-tv/actions/runs/53226511990) başarılı.

2 Ocak 06:00 TSİ: GitLab'ın [kamuya açık depo ağacı API'si](https://docs.gitlab.com/api/repositories/) yalnız dosya adı metadata keşfine eklendi. GitHub/GitLab platform sınırları, süre bütçesi, sayfa kısmi sonuçları, atlanan ve rate-limit nedeniyle durdurulan depo durumları raporlanır. Diaspora ve Avrupa arama terimleri eklendi. Ülke/dil katalog dosya adları dahil edilir, tekil stream manifestleri dahil edilmez. İçerik, yayın adresi veya medya alınmaz. Önceki 8/8 CI başarısı güncel kapsam için tekrar doğrulanmalıdır.
11/11 çevrimdışı test başarıyla tamamlandı. Yeni GitHub PR CI bekleniyor.
