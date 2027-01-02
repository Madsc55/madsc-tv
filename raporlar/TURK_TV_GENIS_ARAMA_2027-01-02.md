# 2 Ocak 2027 — Türk TV kaynak araması

## Arama kapsamı
- iptv-org/database: 32.402 kanal adı, 46.138 yayın feed'i, Türkçe etiketli 461 kanal kimliği, kapanış/NSFW filtresinden sonra 436; 18 ön eşleşme dışı kayıt (ücretli, radyo, yabancı/dublaj dahil olabileceği için aday sayısı değildir).
- 9 ayrı M3U kataloğunun **yalnız liste metadata'sı** (1.441 kayıt; tekrarlar dahil):
- iptv-turk-tc/iptv/list.m3u: 181 kayıt
- Efeisot/iptv/Ulusal_Yerel.m3u: 197 kayıt
- Roblabs-Teknoloji/iptv/index.m3u: 115 kayıt
- Lunedor/iptvTR/index.m3u: 436 kayıt
- discevisita/iptv/tr.m3u: 85 kayıt
- ugur-demirci/tele/tr_legal_channels.m3u: 40 kayıt
- baycuman-hub/turk-tv/Turk-Kanallari.m3u: 189 kayıt
- iptv-org/iptv/streams/tr.m3u: 182 kayıt
- Free-TV/IPTV/playlists/playlist_turkey.m3u8: 16 kayıt
- Türksat frekans dizini; RTÜK uydu yayıncı dizini; KKTC Enformasyon Dairesi/YYK; yayıncıların kendi sayfaları, doğrulanabilir resmî YouTube kanalları; Türkiye, Avrupa, Irak ve KKTC Türkçe yayın aramaları.
- Sorgu örnekleri: “Akit TV resmi canlı yayın”, “Sözcü TV canlı yayın”, “Türkiye Türkçe TV kanalları M3U M3U8”, “TR IPTV”, “Türkçe uydu televizyon kanalları”, “Avrupa Türkçe TV”, “Irak Türkmen TV”, “KKTC Türkçe TV”, “IP TV LİNK M3U8”, “resmi IPTV HLS yayın adresi”.
- Kanal adı/ID/alternatif ad normalizasyonu; mevcut HEPSİ ve YEDEKLER ile tam URL karşılaştırması. Aynı URL/kimlik kopyası eklenmez; farklı adres ayrı tutulur. Yabancı, şifreli, radyo, belirsiz/proxy kaynaklar aktarılmaz. Teknik HTTP/manifest ile oynatıcıdaki gerçek görüntü ayrıdır.

## Sonuç
- 61SAAT TV — [yayıncının açık IPTV duyurusu](https://www.61saat.com/video/61saat-tv-canli-yayin). Yayıncı direkt adresi açıkça paylaşıyor; son metadata isteği HTTP403. Kullanıcı 02:59'da YEDEKLER'de kendisi denemeyi istediğinden test adayı olarak eklendi, çözünürlük uydurulmadı; 61saat resmî uygulama emblemi kullanıldı (görsel HTTP200). Oynatma teyidi yok.
- Akit/Sözcü: dokuz katalogda 10 benzersiz kayıt adresi; 3'ü mevcut/önceden başarısız, 7'si farklı katalog adresi veya web/YouTube/proxy. Yayıncı kendi sitesindeki [Akit](https://www.akittv.com.tr/canli-izle) ve [Sözcü](https://www.szctv.com.tr/canli-yayin-izle) oynatma sayfaları bulundu; yeni doğrudan IPTV kaynağı doğrulanmadı. Eski MADSC teknik raporlarında bu iki kanalın tarihsel kayıtları da başarısız; bu yüzden eski ölü kayıtlar tekrar eklenmedi.
- ASF TV: kendi sitesinde IPTV/HLS açıkça destekleniyor, bağlantı kutusu otomatik tarayıcı kontrolüne takıldı; ham adres elde edilemedi.
- TEBA TV, Bartın TV, Edirne TV, Şehir Ekranı, TÜRSAB TV, LAÜ TV: yayıncı/kurum sayfası var, doğrudan dış oynatıcıya açık doğrulanmış IPTV adresi bulunmadı. Web sayfası M3U kaydı gibi eklenmedi.
- HEPSİ 368, YEDEKLER 145→146, 526 fiziksel kayıt, 514 farklı URL. Kullanıcının diğer liste kayıtları korunmuştur. Bu çalışma canlı medya veya müzik indirmez; oynatma doğrulama yapılmadı.

## 03:08 TSİ ek bulgu
- TEBA TV: resmî sayfadaki 'Canlı izle' bağlantısı doğrudan `https://yayin.tebamedia.com/live/index.m3u8`; logo resmî sayfadan. Kullanıcı onayıyla YEDEKLER'e deneme kaydı eklendi. Web oynatıcısında yayın açılamadı uyarısı; cihaz oynatma/kalite henüz doğrulanmadı.
