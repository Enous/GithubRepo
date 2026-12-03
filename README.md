# 🌌 EnpaiManage (Enpai Dev)

**EnpaiManage**, GitHub repolarınızı tek tıkla organize eden, yapay zeka destekli, modern arayüzlü ve akıllı bir yönetim aracıdır.

---

## 🚀 Temel Özellikler

- **🎨 Gece Mavisi Tema & Kar Animasyonu**: CustomTkinter ile hazırlanmış, arka planında kar yağan şık ve modern "Night Blue" premium tasarım.
- **🤖 AI Kod Analizi**: Groq Cloud entegrasyonu (Llama 3.3-70B) ile indirilen repoların ne işe yaradığını saniyeler içinde Türkçe olarak analiz edin.
- **📊 Canlı GitHub İstatistikleri**: Depoların anlık Yıldız (Star), Fork, Açık Issue ve Dil bilgilerini doğrudan arayüzden görüntüleyin.
- **📂 Akıllı Kategorizasyon**: Repoları otomatik olarak AI, Web, Security, Python gibi klasörlere ayırır.
- **🔄 Canlı Senkronizasyon & Hızlı Arama**: Klasörden sildiğiniz bir dosya uygulamadan da anında silinir. İsme veya kategoriye göre anında filtreleme yapabilirsiniz.
- **📝 Profil README Oluşturucu**: Koleksiyonunuzu şık bir Markdown listesi olarak dışa aktarın ve GitHub profilinizde sergileyin.
- **💻 VS Code & Git Entegrasyonu**: Repoları tek tıkla VS Code'da açın veya `git pull` ile anında güncelleyin.

---

## 🛠️ Kurulum

Windows’ta Python 3 (Tkinter ile), pip ve Git gerekir. Proje klasöründe **`baslat.bat`** dosyasına çift tıklayın. İlk açılışta `.venv` klasörü oluşturulur ve gereken paketler oraya kurulur. Sonraki açılışlarda aynı ortam kullanılır. Elle kurulum veya onarım için `kurulum.bat` dosyasını çalıştırabilirsiniz. [Python bağımlılıkları](requirements.txt)

## Kullanım

1. **Ayarlar** bölümünden depoların indirileceği ana klasörü seçin.
2. Ana ekrana GitHub depo bağlantısını yapıştırın. Birden fazla bağlantı için her adresi ayrı satıra yazın. Örnek bağlantı olarak `https://github.com/Enous/Enpai-Analiz` kullanabilirsiniz.
3. **İndirmeye Başla** düğmesine basın. Uygulama indirilen depoyu kategorisine göre klasörler ve listeler.
4. Listeden depoyu seçerek ayrıntıları açabilir, Git ile güncelleyebilir veya VS Code kuruluysa editörde açabilirsiniz.

Klonlama başarısız olursa sonuç alanında hata görünür. Aynı bağlantıyla tekrar deneme yapabilirsiniz. Uygulama mevcut dolu hedef klasörün üzerine yazmaz.

## İsteğe bağlı yapay zekâ analizi

Klonlama için Groq anahtarı gerekmez. Yapay zekâ özeti için [Groq Cloud](https://console.groq.com/) anahtarını **Ayarlar** bölümüne ekleyin, ardından bir deponun ayrıntılarından analizi başlatın. Bu işlem, seçili proje dosyalarından kısa metin parçalarını özetlenmek üzere Groq’a gönderir.

---

## 🔒 Güvenlik ve Yetki
Groq anahtarı yerel `~/.config/enpaimanage/config.json` dosyasında düz metin olarak saklanır.

---

**Company:** [Enpai Dev](https://github.com/Enous)  
**Developer:** **Enous**  
**License:** MIT
