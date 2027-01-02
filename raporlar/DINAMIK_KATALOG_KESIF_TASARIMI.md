# Dinamik katalog kaynak keşfi (taslak)

2 Ocak 2027: Mevcut sistem 156 tanımlı katalogdan 14'ünü aktif olarak çekmektedir. Bu ek aşama, GitHub ve GitLab kamuya açık depo metadata aramasını son 90 güne göre yürütür. GitHub'da sınırlı sayıda depo ağacından M3U/M3U8 dosya yollarını keşfeder; GitLab için depo metadata adaylarını döndürür. İçerik, yayın adresi, medya, kimlik veya oynatma doğrulanmaz. Her sonuç SOURCE_CANDIDATE_NOT_VERIFIED olarak kalır.

Mevcut birleşik keşif iş akışı ile rapor aşaması aynı dalda hazırlanmıştır; yeni cron veya ayrı workflow açılmaz. Çıktı yalnız madsc_kesif/dynamic_catalogue_sources.json dosyasıdır. Mevcut listeler, kanal arşivleri, otomatik aktarım ve güvenlik şartları değişmez. Yeni bulunan kaynaklar mevcut canlı test motoruna otomatik verilmez. Hedef ilk aşamada güncel ve gelecekte değerlendirilebilecek katalog kaynaklarını görünür kılmaktır. Ağ veya rate-limit engelleri raporda görünür.

İzole 5/5 unittest başarılı: dosya yolu kapsamı, API sınırı, tekrar ve güncellik filtresi, rate-limit duruşu, kapsam dışı/özel depo ayıklama. Canlı iş akışı doğrulanmadı; MAIN değişmedi. Dünya çapında tüm kaynaklara erişim veya yeni kanal bulunduğu iddia edilmez.

2 Ocak 04:00 TSİ: Kaynak seçiminin 156/14 farkını görünür kılmak için mevcut Python kayıt tablosu ve seçim koşulu AST ile ağsız okunur; tüm kayıtlar seçilen/seçilmeyen olarak sınıflanır. Bozuk API yanıtı ve zaman aşımı raporlanır. PR için ayrı salt-okunur çevrimdışı kontrol eklendi; mevcut otomasyon saatleri değişmedi. Yeni kataloglar veya yayınlar otomatik alınmaz. Gerçek CI bekleniyor.
Ağsız gerçek denetim: 8/8 test başarılı; 156 kayıt, 156 farklı katalog adresi, 14 seçili, 142 seçilmemiş; ağ isteği 0. GitHub PR testi bekleniyor.
