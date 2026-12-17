# EnpaiManage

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
