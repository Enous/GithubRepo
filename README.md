# EnpaiManage

[Türkçe](#türkçe) · [English](#english)

## Türkçe

Windows için sade bir GitHub depo yöneticisi. Depoları tek listeden klonla, ara, kategorilere ayır ve VS Code'da aç.

## Başlangıç

1. [Git](https://git-scm.com/downloads/win) kurulu olsun.
2. Kaynak koddan başlatmak için Python **3.10+** kur ve `baslat.bat` dosyasını aç. İlk açılışta gerekli paketler proje klasöründeki `.venv` ortamına kurulur.
3. GitHub bağlantısını veya `sahip/depo` biçimindeki adı yaz. Birden fazla depo eklemek için her satıra bir adres yaz.

Windows iş akışı başarılı olduğunda, **Actions → Windows test and portable build → Artifacts → EnpaiManage-Windows** altından taşınabilir paketi indirebilirsin. Arşivin tamamını çıkar, sonra `EnpaiManage.exe` dosyasını aç. Taşınabilir sürüm Python gerektirmez, ancak klonlama ve güncelleme için Git gerekir.

## Koleksiyon nasıl çalışır?

- Varsayılan koleksiyon klasörü ev dizinindeki `EnpaiRepos`. Ayarlardan değiştirebilirsin.
- Yeni klonlar `kategori/sahip/depo` altında tutulur. Önceki kayıtlar yerinde kalır.
- **Listeden Çıkar** yalnızca koleksiyon kaydını kaldırır; diskteki dosyaları silmez.
- **Güncelle**, yalnızca doğrudan ileri alınabilen Git güncellemelerini uygular. Yerel çalışma geçmişini birleştirmek için Git veya VS Code kullan.
- Groq analizi isteğe bağlıdır. Açıkça onayladığında seçili dosyalardan kısa metinler Groq'a gönderilir. Anahtar yerel ayar dosyasında düz metin olarak saklanır; bu dosyayı paylaşma.
- Uygulama başka depoların bağımlılıklarını otomatik kurmaz. Bir deponun kurulum adımlarını yalnızca kaynağına güveniyorsan kendin çalıştır.

## Geliştirme

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m tests.smoke_gui
```

Arayüz testi bir ekran oturumu gerektirir; geçici koleksiyon kullanır ve uzak klonlama çağrısını taklit eder.

MIT lisansı · Enous / Enpai Dev

## English

EnpaiManage is a Windows desktop app for cloning, browsing, and organizing GitHub repositories. Paste a GitHub URL or `owner/repo` to add a project. Open its folder in VS Code, or update it with a fast-forward-only Git pull. **Remove from list** leaves the files on disk.

- **From source:** Install Git and Python 3.10 or later, then launch `baslat.bat`.
- **Portable build:** Download **EnpaiManage-Windows** from the artifacts of a successful [Windows workflow run](https://github.com/Enous/GithubRepo/actions/workflows/windows.yml), extract the entire archive, and open `EnpaiManage.exe`. Python is not required; Git is still needed for repository operations.
- **Optional AI analysis:** Selected excerpts are sent to Groq after you confirm. The API key is stored locally in plain text; do not share the configuration file.
- **Tests:** Run `python -m unittest discover -s tests -v`, then `python -m tests.smoke_gui` in a desktop session.

MIT license · Enous / Enpai Dev
