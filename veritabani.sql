-- BANKA MÜŞTERİ KAYBI TAHMİN SİSTEMİ
-- Bu dosya banka veritabanında açılır.
-- Sorguları ayrı ayrı çalıştırmak için ilgili SELECT veya WITH bölümünü seç.
-- Tüm dosyayı çalıştırırsan son bölüm 20 örnek müşteriyi gösterir.

-- 1. Python uygulamasının kullandığı tablo yapısı
-- Tablo zaten varsa yeniden oluşturulmaz.
CREATE TABLE IF NOT EXISTS musteri_kayitlari (
    id BIGSERIAL PRIMARY KEY,
    soyad TEXT NOT NULL,
    kredi_skoru INT NOT NULL,
    ulke TEXT NOT NULL,
    cinsiyet TEXT NOT NULL,
    yas INT NOT NULL,
    banka_yili INT NOT NULL,
    bakiye NUMERIC(14, 2) NOT NULL,
    urun_sayisi INT NOT NULL,
    kredi_karti BOOLEAN NOT NULL,
    aktif BOOLEAN NOT NULL,
    tahmini_maas NUMERIC(14, 2) NOT NULL,
    ayrilma_gercek BOOLEAN NOT NULL,
    tahmin_olasiligi NUMERIC(6, 5) NOT NULL,
    tahmin_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    egitim_verisi BOOLEAN NOT NULL DEFAULT FALSE,
    ornek_mi BOOLEAN NOT NULL DEFAULT FALSE
);

-- 2. Eğitim, örnek ve yeni tahmin kayıtlarının sayılarını göster
SELECT
    COUNT(*) AS toplam_kayit,
    COUNT(*) FILTER (WHERE egitim_verisi) AS egitim_kaydi,
    COUNT(*) FILTER (WHERE ornek_mi) AS ornek_kaydi,
    COUNT(*) FILTER (WHERE NOT egitim_verisi AND NOT ornek_mi) AS yeni_tahmin
FROM musteri_kayitlari;

-- 3. Örnek müşterileri ülkelere göre karşılaştır
SELECT
    ulke,
    COUNT(*) AS musteri_sayisi,
    ROUND(AVG(kredi_skoru), 1) AS ortalama_kredi_skoru,
    ROUND(AVG(tahmin_olasiligi) * 100, 1) AS ortalama_ayrilma_yuzdesi,
    COUNT(*) FILTER (WHERE tahmin_olasiligi >= 0.5) AS yuksek_risk_sayisi
FROM musteri_kayitlari
WHERE ornek_mi
GROUP BY ulke
ORDER BY ortalama_ayrilma_yuzdesi DESC;

-- 4. Tahmin olasılıklarını üç risk aralığında say
WITH riskler AS (
    SELECT
        tahmin_olasiligi,
        CASE
            WHEN tahmin_olasiligi >= 0.5 THEN 'Yüksek'
            WHEN tahmin_olasiligi >= 0.3 THEN 'Orta'
            ELSE 'Düşük'
        END AS risk_duzeyi
    FROM musteri_kayitlari
    WHERE ornek_mi
)
SELECT
    risk_duzeyi,
    COUNT(*) AS musteri_sayisi,
    ROUND(AVG(tahmin_olasiligi) * 100, 1) AS ortalama_yuzde
FROM riskler
GROUP BY risk_duzeyi
ORDER BY ortalama_yuzde DESC;

-- 5. Ayrılma olasılığı en yüksek 5 örnek müşteriyi listele
SELECT
    soyad AS "Müşteri Adı Soyadı",
    ulke AS "Ülke",
    kredi_skoru AS "Kredi Skoru",
    ROUND(tahmin_olasiligi * 100, 1) AS "Ayrılma Olasılığı (%)"
FROM musteri_kayitlari
WHERE ornek_mi
ORDER BY tahmin_olasiligi DESC, id
LIMIT 5;

-- 6. Kredi skoru aralıklarına göre ortalama tahminleri göster
WITH skor_gruplari AS (
    SELECT
        kredi_skoru,
        tahmin_olasiligi,
        CASE
            WHEN kredi_skoru >= 700 THEN '700 ve üzeri'
            WHEN kredi_skoru >= 600 THEN '600-699'
            ELSE '600 altı'
        END AS skor_araligi
    FROM musteri_kayitlari
    WHERE ornek_mi
)
SELECT
    skor_araligi,
    COUNT(*) AS musteri_sayisi,
    ROUND(AVG(tahmin_olasiligi) * 100, 1) AS ortalama_ayrilma_yuzdesi
FROM skor_gruplari
GROUP BY skor_araligi
ORDER BY MIN(kredi_skoru);

-- 7. Kart ve aktiflik durumuna göre örnek müşteri dağılımı
SELECT
    CASE WHEN kredi_karti THEN 'Var' ELSE 'Yok' END AS kredi_karti_durumu,
    CASE WHEN aktif THEN 'Aktif' ELSE 'Pasif' END AS musteri_durumu,
    COUNT(*) AS musteri_sayisi,
    ROUND(AVG(tahmin_olasiligi) * 100, 1) AS ortalama_ayrilma_yuzdesi
FROM musteri_kayitlari
WHERE ornek_mi
GROUP BY kredi_karti, aktif
ORDER BY kredi_karti, aktif;

-- 8. Her ülkede ayrılma olasılığı en yüksek iki örneği bul
WITH siralama AS (
    SELECT
        id, soyad, ulke, tahmin_olasiligi,
        ROW_NUMBER() OVER (
            PARTITION BY ulke
            ORDER BY tahmin_olasiligi DESC, id
        ) AS sira
    FROM musteri_kayitlari
    WHERE ornek_mi
)
SELECT
    ulke,
    sira,
    soyad AS "Müşteri Adı Soyadı",
    ROUND(tahmin_olasiligi * 100, 1) AS "Ayrılma Olasılığı (%)"
FROM siralama
WHERE sira <= 2
ORDER BY ulke, sira;

-- 9. Örneklerin ortalamasından daha yüksek olasılığa sahip müşteriler
WITH ortalama AS (
    SELECT AVG(tahmin_olasiligi) AS deger
    FROM musteri_kayitlari
    WHERE ornek_mi
)
SELECT
    m.soyad AS "Müşteri Adı Soyadı",
    m.ulke AS "Ülke",
    ROUND(m.tahmin_olasiligi * 100, 1) AS "Ayrılma Olasılığı (%)"
FROM musteri_kayitlari AS m
CROSS JOIN ortalama AS o
WHERE m.ornek_mi AND m.tahmin_olasiligi > o.deger
ORDER BY m.tahmin_olasiligi DESC;

-- 10. Web formundan gelen son 10 yeni tahmini göster
SELECT
    soyad AS "Müşteri Adı Soyadı",
    ulke AS "Ülke",
    kredi_skoru AS "Kredi Skoru",
    ROUND(tahmin_olasiligi * 100, 1) AS "Ayrılma Olasılığı (%)",
    tahmin_zamani AS "Tahmin Zamanı"
FROM musteri_kayitlari
WHERE NOT egitim_verisi AND NOT ornek_mi
ORDER BY tahmin_zamani DESC, id DESC
LIMIT 10;

-- 11. Ana liste: 20 örnek müşteriyi tahminleriyle göster
SELECT
    soyad AS "Müşteri Adı Soyadı",
    ulke AS "Ülke",
    kredi_skoru AS "Kredi Skoru",
    yas AS "Yaş",
    ROUND(tahmin_olasiligi * 100, 1) AS "Ayrılma Olasılığı (%)",
    CASE
        WHEN tahmin_olasiligi >= 0.5 THEN 'Ayrılabilir'
        ELSE 'Kalabilir'
    END AS "Tahmin"
FROM musteri_kayitlari
WHERE ornek_mi
ORDER BY tahmin_olasiligi DESC, id
LIMIT 20;
