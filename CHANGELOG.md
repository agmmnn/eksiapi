# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.6.0] - 2026-12-30

### Changed

- 📱 Android parmak izi 2.5.2 / build 150'ye güncellendi (`Version`, `Build`, `User-Agent` ve `Api-Secret`).
- 🖼️ Kullanıcı görselleri ucu 2.5.2 sözleşmesine uygun tek slashlı `/v2/user/{nick}/images` yoluna taşındı.
- 📚 OpenAPI, Postman scriptleri ve dokümantasyon 2.5.2 sürüm bilgileri ve `entry/add` yanıt notuyla güncellendi.
- ⚙️ Sayfalama parametreleri, metin/sayı doğrulamaları ve login şifre boşlukları sync/async istemcilerde tutarlı hale getirildi.

### Fixed

- 🪟 `eksiapi health` sunucu zamanı satırı Windows'ta `tzdata` eksikliğinde hata vermiyor; Türkiye saati sabit UTC+3 ofsetiyle platformdan bağımsız biçimlendiriliyor.
- 🛡️ Retry-After, rate-limit header'ları, MCP throttle/TTL ve preview token değerleri NaN/sonsuz/geçersiz girdilere karşı sağlamlaştırıldı.
- 🧹 MCP preview deposu süresi dolmuş token'ları düzenli temizliyor; kapatılan servis istemcisi güvenli biçimde temizleniyor.

### Added

- 🧪 Edge-case, büyük payload, sayfalama ve prefix preview performans testleri ile `scripts/benchmark.py` eklendi.

## [1.5.0] - 2026-08-07

### Added

- 🧭 Başlık terimlerini numeric topic ID'lerine çözen `query_topic`, doğrudan topic sayfalarını okuyan `topic` ve typed `Topic` modeli eklendi.
- 🔎 Global başlık araması, topic içi basit ve gelişmiş entry araması, query/nick autocomplete ve canlı debe akışı sync/async SDK'ya eklendi.
- 🖥️ TUI ve diğer adaptörlerin `today`, `popular`, `debe` ve hesap oturumlu `agenda` akışlarını tek girişten çağırabilmesi için `feed()` eklendi.
- 🤖 MCP'ye topic çözümleme ve autocomplete araçları eklendi; feed aracı debe desteği kazandı.

### Fixed

- 🛠️ Çalışmayan varsayımsal topic, entry search ve autocomplete rotaları APK 2.4.10 Retrofit sözleşmeleri ve canlı anonim testlerle doğrulanan rotalarla değiştirildi.
- 🗞️ `agenda()` gerçek `/v2/index/olay/` rotasına taşındı ve bu akışın hesap oturumu gerektirdiği belgelendi.
- 📚 OpenAPI ve Postman koleksiyonu yeni doğrulanmış endpoint yapısıyla eşitlendi.

## [1.4.0] - 2026-08-07

### Added

- 🩺 Tek `eksiapi` komutu altında `auth`, `mcp` ve canlı anonim API kontrolleri yapan kompakt `health` komutları eklendi.
- 🟠 RSA kimlik doğrulaması, Local Vault oturumu ve mobil `User-Agent` desteği hazır gelen yayınlanabilir Postman koleksiyonu eklendi.
- 📚 88 endpoint'i açıklamalar, örnekler, auth modları ve standart hata yanıtlarıyla kapsayan genişletilmiş OpenAPI sözleşmesi eklendi.

### Changed

- ⚡ Codex ve Claude Code MCP kurulumu, JSON düzenlemeden çalışan tek satırlık `uvx` komutlarına geçirildi.
- 🧭 README; health kontrolü, MCP ekran görüntüsü, Postman başlangıç akışı ve public API dokümantasyonu bağlantısıyla güncellendi.
- 🧹 Eski `eksi-auth` ve `eksi-mcp` komutları kaldırıldı; tüm CLI işlemleri artık `eksiapi` altında.

### Fixed

- 📱 Postman'ın varsayılan `PostmanRuntime` başlığı yerine API'nin beklediği `eksisozluk-android/144` mobil `User-Agent` başlığı otomatik uygulanıyor.

## [1.3.0] - 2026-08-07

### Added

- 🧩 APK 2.4.10'dan doğrulanan yorumlar, entry etkileşim listeleri, kullanıcı ilişki listeleri, kanal/push ayarları, profil durumu ve mesaj arşivi endpoint'leri sync/async SDK'ya eklendi.
- 🗄️ Mesaj arşivini sayfalama ve arşiv kayıtlarını kalıcı silme desteği eklendi.

### Fixed

- 🪪 `me()` artık var olmayan `/v2/user/me` yoluna gitmiyor; login yanıtındaki nick ile gerçek profil endpoint'ini kullanıyor. Yeniden kullanılan token'lar için `account_nick`/`EKSI_NICK` desteği eklendi.
- 📄 Arşiv mesaj dizisinin eksik `p` parametresi ve entry oluşturma fixture'ındaki gerçekte dönmeyen `EntryId` düzeltildi.

### Changed

- ✨ `examples/explore.py`, kısa kalırken gerçek başlık, entry ve kullanıcı örnekleri gösterecek daha canlı bir terminal görünümüne geçirildi.
- 🎨 README ürün odaklı bir açılış, yeni logo, tutarlı modern badge'ler ve hızlı SDK/MCP demolarıyla yenilendi; ayrıntılı kullanım iki ayrı dokümana taşındı.

## [1.2.0] - 2026-08-07

### Added

- 🕵️ Automatic anonymous bearer-token bootstrap and renewal for sync and async clients, enabling credential-free public reads and MCP research.

### Changed

- ⚡ `EksiClient.anonymous()` now obtains a usable token immediately; the async counterpart obtains it lazily on its first read without changing its API.
- 🔒 Account mutations now fail locally with a clear authentication error when an anonymous client is used.

## [1.1.0] - 2026-08-07

### Added

- ⚡ Async client, typed response models, pagination iterators, anonymous mode, proxy/TLS/fingerprint configuration, rate-limit metadata and mock sessions.
- 🔄 Access-token expiry tracking and refresh-token exchange with safe read-only retry/backoff; mutating requests are never retried.
- 🛠️ Previewable Python account actions for entries, reactions, topic/user state, messages, drafts, settings and trash, with input validation and secret-free audit events.
- 🔬 APK 2.4.10/build 144 JADX analysis, sanitized fixtures, expanded OpenAPI contract and opt-in read-only live contract test.
- 🤖 MCP `interactive` mode with signed, expiring, single-use previews and client-side human elicitation for every exposed account write. Default mode remains read-only.

### Changed

- 📱 Android authentication fingerprint updated from 2.4.4/build 137 to 2.4.10/build 144.
- 📦 Direct and development dependencies refreshed to their latest compatible releases.

## [0.1.0] - 2026-08-07

### Added

- Standalone Ekşi Sözlük authentication and Python API client.
- Safe public exception types, request timeouts, and response normalization.
- Optional `mcp` dependency extra and read-only stdio MCP server with 11 tools.
- OS keychain and environment-based credential providers.
- `eksi-auth` and `eksi-mcp` console commands.
- Python 3.10–3.14 CI, coverage gate, clean wheel installation checks, and linting.
- Trusted Publishing workflows for TestPyPI and PyPI, artifact attestations, and GitHub Releases.

[Unreleased]: https://github.com/agmmnn/eksiapi/compare/v1.6.0...HEAD
[1.6.0]: https://github.com/agmmnn/eksiapi/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/agmmnn/eksiapi/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/agmmnn/eksiapi/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/agmmnn/eksiapi/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/agmmnn/eksiapi/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/agmmnn/eksiapi/compare/v0.1.0...v1.1.0
[0.1.0]: https://github.com/agmmnn/eksiapi/releases/tag/v0.1.0
