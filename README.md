# Banka Müşteri Kaybı Tahmin Sistemi

Bu, sunumda göstermek için hazırlanmış bağımsız bir Python, makine öğrenmesi ve PostgreSQL projesidir. Önceki öğrenci projesinden ayrı olarak `banka_projesi` klasöründe bulunur.

## Uygulamayı açma

1. Docker Desktop'ı açıp çalışır hale gelmesini bekle.
2. PowerShell'de bu klasöre geç:

   ```powershell
   cd "$HOME\OneDrive\Resimler\Masaüstü\Veritabanıproje\banka_projesi"
   ```

3. İlk çalıştırmada imajları indirip uygulamayı oluştur:

   ```powershell
   docker compose up --build -d
   ```

4. Web uygulaması: http://localhost:5000
5. pgAdmin: http://localhost:5050

Bilgisayardaki pgAdmin 4 uygulamasını kullanmak istersen **Register > Server** ekranında Host `127.0.0.1`, Port `5433`, Database `banka`, Username `banka`, Password `banka123` bilgilerini gir.

İlk açılışta Docker Python paketlerini indirir, PostgreSQL veritabanını oluşturur ve 10.000 örnek müşteriyi ekler. Bu ilk hazırlık birkaç dakika sürebilir. Durumu görmek için `docker compose logs -f uygulama` komutunu kullan; başlangıç tamamlanınca `Ctrl+C` ile günlük ekranından çıkabilirsin (uygulama çalışmaya devam eder).

## PyCharm ile çalıştırma

`banka_projesi` klasörünü PyCharm'da aç. Python yorumlayıcısı olarak
`.venv/Scripts/python.exe` dosyasını seç. Gerekli paketleri kurmak için
`.venv` ortamında `pip install -r gerekenler.txt` komutunu kullanabilirsin.

Docker'da `docker compose up -d veritabani pgadmin` komutuyla veritabanını
başlat. PyCharm'da `uygulama.py` dosyasını çalıştırıp
http://127.0.0.1:5001 adresini aç. Docker'daki site 5000 portunu kullanır.

## pgAdmin bağlantısı

pgAdmin giriş ekranı:

- E-posta: `ogrenci@ornek.com`
- Şifre: `banka123`

Sunucu kaydı ekle:

1. Sol tarafta hazır gelen **Banka Veritabani** sunucusuna tıkla. İlk bağlantıda parola sorarsa `banka123` yazıp **Save Password** seç.
2. `Servers > Banka Veritabani > Databases > banka > Schemas > public > Tables > musteri_kayitlari` yolunda kayıtları görürsün.
3. Kayıtları sorgulamak için `banka` veritabanına sağ tıkla, **Query Tool** aç ve aşağıdaki sorguyu çalıştır:

   ```sql
   SELECT soyad, ulke, kredi_skoru, yas,
          ROUND(tahmin_olasiligi * 100, 1) AS ayrilma_yuzdesi,
          CASE WHEN ayrilma_gercek THEN 'Ayrılabilir' ELSE 'Kalabilir' END AS tahmin
   FROM musteri_kayitlari
   ORDER BY id DESC
   LIMIT 20;
   ```

4. Tablolar görünmiyorsa `Tables` üzerine sağ tıklayıp **Refresh** seç.

## Sunumda projeyi anlatma

1. **Amaç:** Banka, ayrılma ihtimali yüksek müşterileri erkenden fark edip onlarla iletişime geçebilir.
2. **Veri:** Örnek veri setinde 10.000 müşteri ve kredi skoru, ülke, yaş, bankada geçirilen yıl, bakiye, ürün sayısı, kart, aktiflik, maaş ve ayrılma bilgileri bulunur.
3. **Modeller:** Python, Rastgele Orman ve Lojistik Regresyon modellerini eğitir ve test kayıtları üzerinde doğruluk, kesinlik, duyarlılık ve F1 puanlarını hesaplar.
4. **Tahmin:** Formdan müşteri bilgilerini girince en yüksek F1 puanına sahip model ayrılma olasılığını hesaplar.
5. **Veritabanı:** Yeni sorgu PostgreSQL'deki `musteri_kayitlari` tablosuna kaydedilir; web ekranı son kayıtları gösterir.
6. **Docker:** Web uygulaması, veritabanı ve pgAdmin birbirinden ayrı servisler olarak aynı proje içinde çalışır.

## Önemli notlar

- Veriler eğitim ve test kümelerine ayrılır; model metrikleri test kümesinde ölçülür.
- Ekrandaki olasılık, modelin istatistiksel tahminidir; kesin karar değildir.
- Bu yapı sunum için yerel bilgisayarda çalışır. `localhost` adresleri internette yayın yapmaz.
- pgAdmin ve veritabanı parolaları yalnızca bu yerel demo içindir; gerçek kullanım için uygun değildir.
- Model tahminleri `ayrilma_gercek` alanında sonuç olarak saklanır; örnek veri satırlarında bu alan veri setindeki gerçek ayrılma bilgisini gösterir.

## Kapatma ve yeniden açma

Kapatmak için:

```powershell
docker compose down
```

Sonraki açılışta `docker compose up -d` yeterlidir; kayıtlar kalıcı Docker biriminde tutulur. Uygulamayı ve tüm veritabanı dosyalarını silmek istersen `docker compose down -v` komutu verileri de kalıcı olarak siler.

## Veri kümesinin kaynağı

Projede `musteriler.csv` dosyasıyla birlikte kullanılan 10.000 satırlık örnek veri: [Churn Modelling CSV](https://github.com/sharmaroshan/Churn-Modelling-Dataset/blob/master/Churn_Modelling.csv). Eğitim verisinde bulunan müşteri soyadı tahmin modeline girdi olarak verilmez.
