# Ekşi Sözlük Android 2.5.2 API analizi

Bu belge `other/ek-i-s-zl-k-2-5-2.apk` dosyasının statik analiz kaydıdır. APK SHA-256 değeri `ad72b05e3ae6f227e44083aed15a4420ef27e1ae9bb3f0676eee7ac90ff0c6f9`, `versionName=2.5.2`, `versionCode=150`, target/compile SDK 36 ve analiz aracı JADX 1.5.7'dir. 2.4.10 ile farkların ayrıntılı karşılaştırması `other/apk-2.5.2-comparison.md` içinde; eski sürüm çıktıları `other/jadx-2.4.10/`, yeni sürüm çıktıları `other/jadx-2.5.2/` altındadır. Tekrar üretmek için:

```console
python scripts/analyze_apk.py other/ek-i-s-zl-k-2-5-2.apk
```

JADX 92 decompile uyarısı verdi. Retrofit arayüzü, istek modelleri, auth sabitleri ve aşağıdaki çağrı noktaları okunabildi; uyarılar bu bulguları etkilemedi. Dinamik trafik gözlemi hesapta gerçek değişiklik yaratacağı için otomatik yapılmadı. `tests/test_live_contract.py` yalnız açık opt-in ile güvenli okuma sözleşmesini sınar.

## Retrofit eşlemesi

| Obfuscated annotation (2.5.2) | Anlamı |
|---|---|
| `InterfaceC3375zx` | GET |
| `AP` | POST |
| `InterfaceC0233Ct` | form-urlencoded |
| `InterfaceC0205Br` | field map |
| `InterfaceC3363zr` | field |
| `US` | query |
| `AQ` | path |
| `InterfaceC1618hz` | header |
| `U8` | JSON body |
| `InterfaceC2726tL` | multipart |
| `InterfaceC3123xQ` | part map |
| `InterfaceC3025wQ` | part |
| `InterfaceC2543rY` | JSON alanı (`value`, `alternate`) |

Ana Retrofit arayüzü `other/jadx-2.5.2/sources/p000_/InterfaceC0798Yn.java` içinde 165 HTTP metodu içeriyor. Araştırma kapsamındaki doğrulanmış uçlar aşağıdadır.

## Hesap eylemleri ve risk sınıfları

| İşlem | HTTP uç / gövde | İstemci metodu | MCP riski |
|---|---|---|---|
| entry oluştur | `POST v2/entry/add`, `Title`, `Content`; dönüş `GenericResponse<Long>` | `create_entry` | kritik, yayın öncesi insan onayı |
| entry düzenle | `POST v2/entry/edit`, `Title=""`, `Id`, `Content` | `edit_entry` | kritik/destructive |
| entry sil | `POST v2/entry/delete`, `Id` | `delete_entry` | kritik/destructive |
| favori / kaldır | `POST v2/entry/favorite|unfavorite`, `Id` | `favorite_entry`, `unfavorite_entry` | orta |
| oy / oyu kaldır | `POST v2/entry/vote`, `Id`, `Rate=1|-1`; `vote/remove` | `vote_entry`, `remove_entry_vote` | orta |
| başlık takip / bırak | `POST v2/topic/follow|unfollow`, `Id` | `follow_topic`, `unfollow_topic` | orta |
| kullanıcı engelle / aç | `POST v2/user/block|unblock`, `nick` | `block_user`, `unblock_user` | yüksek |
| mesaj gönder | `POST v2/message/sendmessage`, JSON `message,to,threadId` | `send_message` | kritik, dış iletişim |
| mesaj dizisi | `GET v2/message/thread/Nick/{username}?p=` | `message_thread` | hassas okuma |
| arşiv mesaj dizisi | `GET v2/message/archivethread/Nick/{username}?p=` | `archived_message_thread` | hassas okuma |
| mesaj arşivi | `GET v2/message/archive?p=` | `message_archives` | hassas okuma |
| arşivden kalıcı sil | `POST v2/message/deleteprocessarchive`, `ArchiveIdList` | `delete_message_archives` | kritik/destructive |
| okundu işaretle | `POST v2/message/markread/nick`, `nick` | `mark_message_thread_read` | düşük yazma |
| taslak kaydet / sil | `POST v2/topic/savedraft|deletedraft`, `Title`, opsiyonel `Content` | `save_draft`, `delete_draft` | orta/yüksek |
| düzenlenebilir içerik | `GET v2/entry/edit/{entryId}` | `editable_entry` | hassas okuma |
| destek kategorileri | `GET v2/support/categories?scope=c|m|g` | yeni (`P1`) | düşük okuma |
| destek onayı | `GET v2/support/confirm?token=` | yeni (`P2`, token tüketir) | yüksek |
| içerik/iletişim şikâyeti | `POST v2/support/complaint|contact`, multipart + `files` | yeni (`P2`) | kritik, dış iletişim/dosya yükleme |
| mesaj şikâyeti | `POST v2/support/messagecomplaint|archivedmessagecomplaint`, JSON `ReasonId`, `MessageIds` | yeni (`P2`) | yüksek |
| şikâyet tekrar gönder | `POST v2/support/resend`, JSON `ContentType`, `Email`, `TargetId` | yeni (`P2`) | yüksek |
| mesaj dizisi sabitle | `POST v2/message/thread/pin|unpin`, JSON `ThreadId` | yeni (`P2`) | orta |

Ek olarak SDK; yorumlar, entry beğeni/favori listeleri, takipçi/takip listeleri, rozetler, görseller, buddy/block/mute listeleri, sabitlenmiş entry, index-title block, push tercihleri, mesaj arşivleme/silme batch modelleri ve profil biyografisini kapsar. Hesap kapatma, ödeme, MFA ve sosyal hesap bağlama uçları geri döndürülmesi zor etkileri ve ek güvenlik sözleşmeleri nedeniyle yüksek seviye SDK/MCP yüzeyine kasıtlı olarak açılmamıştır.

## Mesaj batch modelleri

- `v2/message/deleteprocessthread`: JSON `ThreadIdList` öğeleri `{ThreadId, MaxMessageId}`.
- `v2/message/archiveprocessthread`: aynı thread tanımlayıcı modeli.
- `v2/message/deleteprocessarchive`: JSON `ArchiveIdList` öğeleri `{ArchiveId}`.

## 2.5.2 model değişiklikleri

- `MessageResponseData` yeni `IsPinned` ve `StatusBadge` alanlarına sahip.
- `ClientInfoResponseData` yeni `signalRVersion` alanına sahip (alternatif JSON adı `SignalRVersion`); değer 1 ise legacy SignalR, varsayılan 2 ise `v2/chat/` tabanlı yeni CoreSignalR bağlantısı seçiliyor.
- `v2/user/{username}/images` yolu çift slash hatasından arındırıldı; `v2/message/reportmessages` ve `v2/message/reportarchivedmessages` kaldırılıp destek şikâyet uçlarına taşındı.

## Güvenlik kararı

Python istemcisindeki bütün yazmalar `dry_run=True` ile deterministik bir `WritePreview` üretir, otomatik retry kullanmaz ve kimlik bilgisi içermeyen audit olayı bırakır. MCP varsayılan olarak salt okunurdur. Interactive modda preview token'ı istek alanlarını bağlar; publish aşamasında MCP istemcisinin insan elicitation callback'i onay vermeden eylem yürütülmez. Modelin gönderdiği bir `confirm=true` alanı onay yerine geçmez.
