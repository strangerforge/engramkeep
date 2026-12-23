# Komut Satırı Çıkış Kodları

> [English](EXIT_CODES.md) | **Türkçe**

Engramkeep, kabuk betiklerinin, CI işlem hatlarının ve kodlama ajanlarının
insanlar için yazılmış çıktıyı ayrıştırmadan güvenle karar verebilmesi için
belirli süreç çıkış kodları döndürür.

## Özet tablo

| Çıkış kodu | Anlamı |
| --- | --- |
| `0` | Başarılı (değişiklik yapmayan deneme çalıştırmaları ve boş arama/liste sonuçları dahil) |
| `1` | İşlem hatası, doğrulama hatası, eksik kaynak, güvenlik nedeniyle ret veya başarısız sağlık denetimi |
| `2` | `argparse` kaynaklı komut satırı argümanı ya da sözdizimi hatası (bilinmeyen komut, eksik zorunlu seçenek, geçersiz seçim) |
| `130` | Kullanıcı işlemi kesti (`Ctrl+C` / `KeyboardInterrupt`) |

## Komuta özgü notlar

| Komut | `0` döndürdüğü durum | `1` döndürdüğü durum |
| --- | --- | --- |
| `engramkeep show <project>` | Kart mevcut ve okunabilir | Kart bulunamadı veya proje kimliği geçersiz |
| `engramkeep forget <project> --yes` | Kart veya karar kaldırıldı (`trash/` dizinine taşındı) | Kart veya karar bulunamadı (`--yes` verilmezse `2`) |
| `engramkeep trash --purge --yes` | Çöp kutusu boşaltıldı | İşlem hatası (`--yes` verilmezse `2`) |
| `engramkeep restore <project>` | Kart `trash/` dizininden geri yüklendi | Çöp kutusunda kart yok veya etkin kart zaten mevcut ve `--force` verilmedi |
| `engramkeep merge <src> <dst>` | Kararlar ve etiketler `<dst>` kartında birleştirildi | Kaynak ya da hedef bulunamadı veya `<src> == <dst>` |
| `engramkeep search` / `fixes` / `list` / `context` | Sorgu sorunsuz tamamlandı (0 sonuç olsa bile) | Geçersiz argüman (örneğin `recent` için geçersiz `--since` değeri veya geçersiz depo yolu) |
| `engramkeep doctor` | Depo mevcut, kartlar geçerli, sızmış gizli bilgi yok ve denetim zinciri geçerli | Depo eksik, bozuk kart var, gizli bilgi saptandı, sembolik bağlantı veya junction hatası var ya da denetim zinciri bozuk |
| `engramkeep sync --status` / `--commit` | Git çalışma ağacı temiz veya izin verilen değişiklikler kaydedildi | Doctor denetimi başarısız, `git` eksik veya commit işlemi başarısız |
| `engramkeep migrate` | Deneme çalıştırması tamamlandı, `--apply` ile yükseltme başarılı oldu veya `--rollback` ile eski sürüm geri yüklendi | Geri alma dizini geçersiz (`<home>/backups/migrations/` dışında veya sembolik bağlantı) ya da geçiş hatası var |
| `engramkeep import` | `--discover` başarılı oldu veya dosya ayrıştırıldı (deneme çalıştırması / `--apply` / `--interactive`) | Dosya eksik ya da okunamıyor, yol sembolik bağlantı üzerinden geçiyor veya `--format` bilinmiyor (`--file` ve `--discover` seçeneklerinin ikisi de verilmezse `2`) |
| `engramkeep install` | Deneme çalıştırması, `--apply`, `--uninstall` veya `--restore` sorunsuz tamamlandı | Bilinmeyen ajan, geçersiz yedekleme kimliği, sembolik bağlantı hedefi veya ayrıştırılamayan yapılandırma dosyası (`--agent`, `--list` ve `--restore` seçeneklerinin hiçbiri verilmezse `2`) |
| `engramkeep encrypt` / `decrypt` | Deneme çalıştırması veya `--apply` başarılı oldu | İsteğe bağlı `engramkeep[crypto]` bağımlılığı eksik, parola yanlış veya şifreleme zarfı değiştirilmiş |
| `engramkeep mcp` / `dashboard` | `--status` başarılı oldu veya sunucu EOF/`SIGINT` ile sorunsuz kapandı | Depo hatası, geçersiz bağlantı noktası veya bağlantı noktası kullanımda |

## Makine tarafından okunabilen çıktı

Yapılandırılmış çıktıyı destekleyen komutlara `--json` verin (`search`, `show`,
`list`, `recent`, `fixes`, `context`, `doctor`, `import`, `install`, `mcp --status`,
`dashboard --status`). `engramkeep import` komutunda `--interactive` ve `--json`
birlikte kullanıldığında da etkileşimli istemler `stderr` akışına yazılır.
Böylece `stdout` çıktısı geçerli JSON olarak kalır.
