import os
import csv
import io
from datetime import datetime

import psycopg
from flask import Flask, render_template, request
from psycopg.rows import dict_row
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

app = Flask(__name__, template_folder="sablonlar", static_folder="static")
DB = dict(host=os.getenv("DB_HOST", "127.0.0.1"), dbname=os.getenv("DB_NAME", "banka"),
          user=os.getenv("DB_USER", "banka"), password=os.getenv("DB_PASSWORD", "banka123"),
          port=int(os.getenv("DB_PORT", "5433")))
VERI_URL = "https://raw.githubusercontent.com/sharmaroshan/Churn-Modelling-Dataset/master/Churn_Modelling.csv"
SAYISAL = ["kredi_skoru", "yas", "banka_yili", "bakiye", "urun_sayisi", "kredi_karti", "aktif", "tahmini_maas"]
KATEGORIK = ["ulke", "cinsiyet"]
OZELLIKLER = SAYISAL + KATEGORIK
ETIKETLER = {"kredi_skoru": "Kredi skoru", "yas": "Yaş", "banka_yili": "Banka müşteri süresi (yıl)",
             "bakiye": "Hesap bakiyesi", "urun_sayisi": "Ürün sayısı", "kredi_karti": "Kredi kartı var mı?",
             "aktif": "Aktif müşteri mi?", "tahmini_maas": "Tahmini yıllık maaş", "ulke": "Ülke", "cinsiyet": "Cinsiyet"}

def baglan():
    return psycopg.connect(**DB, row_factory=dict_row)

def veri_oku():
    """CSV dosyası varsa onu, yoksa kaynak adresini kullanır."""
    yol = os.path.join(os.path.dirname(__file__), "musteriler.csv")
    if os.path.exists(yol):
        with open(yol, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    import urllib.request
    with urllib.request.urlopen(VERI_URL, timeout=30) as cevap:
        return list(csv.DictReader(io.TextIOWrapper(cevap, encoding="utf-8")))

def veritabaniyi_hazirla():
    with baglan() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS musteri_kayitlari (
            id BIGSERIAL PRIMARY KEY, soyad TEXT NOT NULL, kredi_skoru INT NOT NULL,
            ulke TEXT NOT NULL, cinsiyet TEXT NOT NULL, yas INT NOT NULL, banka_yili INT NOT NULL,
            bakiye NUMERIC(14,2) NOT NULL, urun_sayisi INT NOT NULL, kredi_karti BOOLEAN NOT NULL,
            aktif BOOLEAN NOT NULL, tahmini_maas NUMERIC(14,2) NOT NULL, ayrilma_gercek BOOLEAN NOT NULL,
            tahmin_olasiligi NUMERIC(6,5) NOT NULL, tahmin_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            egitim_verisi BOOLEAN NOT NULL DEFAULT FALSE, ornek_mi BOOLEAN NOT NULL DEFAULT FALSE)""")
        conn.execute("ALTER TABLE musteri_kayitlari ADD COLUMN IF NOT EXISTS egitim_verisi BOOLEAN NOT NULL DEFAULT FALSE")
        conn.execute("ALTER TABLE musteri_kayitlari ADD COLUMN IF NOT EXISTS ornek_mi BOOLEAN NOT NULL DEFAULT FALSE")
        conn.execute("UPDATE musteri_kayitlari SET egitim_verisi=TRUE WHERE tahmin_olasiligi=0 AND egitim_verisi=FALSE")
        sayi = conn.execute("SELECT COUNT(*) AS adet FROM musteri_kayitlari").fetchone()["adet"]
        if sayi == 0:
            kayitlar = veri_oku()
            for r in kayitlar:
                conn.execute("""INSERT INTO musteri_kayitlari
                (soyad,kredi_skoru,ulke,cinsiyet,yas,banka_yili,bakiye,urun_sayisi,kredi_karti,aktif,tahmini_maas,ayrilma_gercek,tahmin_olasiligi,egitim_verisi)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,TRUE)""",
                ("Canberk Tez", int(r["CreditScore"]), {"France":"Fransa", "Germany":"Almanya", "Spain":"İspanya"}[r["Geography"]], {"Female":"Kadın", "Male":"Erkek"}[r["Gender"]], int(r["Age"]), int(r["Tenure"]),
                 float(r["Balance"]), int(r["NumOfProducts"]), bool(int(r["HasCrCard"])), bool(int(r["IsActiveMember"])),
                 float(r["EstimatedSalary"]), bool(int(r["Exited"]))))

def modelleri_egit():
    with baglan() as conn:
        rows = conn.execute("SELECT kredi_skoru, ulke, cinsiyet, yas, banka_yili, bakiye, urun_sayisi, kredi_karti, aktif, tahmini_maas, ayrilma_gercek FROM musteri_kayitlari WHERE egitim_verisi=TRUE ORDER BY id").fetchall()
    import pandas as pd
    df = pd.DataFrame(rows)
    # Veri dosyasındaki ülke ve cinsiyet adlarını arayüzdeki Türkçe karşılıklarıyla eşleştir.
    df["ulke"] = df["ulke"].replace({"France": "Fransa", "Germany": "Almanya", "Spain": "İspanya"})
    df["cinsiyet"] = df["cinsiyet"].replace({"Female": "Kadın", "Male": "Erkek"})
    X = df[OZELLIKLER]
    y = df["ayrilma_gercek"].astype(int)
    x_egitim, x_test, y_egitim, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    on_isleme = ColumnTransformer([("sayisal", StandardScaler(), SAYISAL), ("kategorik", OneHotEncoder(handle_unknown="ignore"), KATEGORIK)])
    adaylar = {
        "Rastgele Orman": RandomForestClassifier(n_estimators=160, min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=-1),
        "Lojistik Regresyon": LogisticRegression(solver="liblinear", max_iter=1500, class_weight="balanced", random_state=42)
    }
    modeller, metrikler = {}, []
    for ad, siniflayici in adaylar.items():
        model = Pipeline([("hazirlik", on_isleme), ("model", siniflayici)])
        model.fit(x_egitim, y_egitim)
        tahmin = model.predict(x_test)
        modeller[ad] = model
        metrikler.append({"ad": ad, "dogruluk": accuracy_score(y_test, tahmin),
                          "kesinlik": precision_score(y_test, tahmin, zero_division=0),
                          "duyarlilik": recall_score(y_test, tahmin, zero_division=0),
                          "f1": f1_score(y_test, tahmin, zero_division=0)})
    secilen = max(metrikler, key=lambda m: m["f1"])["ad"]
    olasiliklar = modeller[secilen].predict_proba(X)[:, 1]
    with baglan() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM musteri_kayitlari WHERE egitim_verisi=TRUE ORDER BY id").fetchall()]
        with conn.cursor() as imlec:
            imlec.executemany("UPDATE musteri_kayitlari SET tahmin_olasiligi=%s WHERE id=%s",
                              [(float(p), int(kayit_id)) for p, kayit_id in zip(olasiliklar, ids)])
    return modeller, metrikler, secilen

veritabaniyi_hazirla()
MODELLER, METRIKLER, SECILEN = modelleri_egit()

def ornek_musterileri_ekle():
    """Gösterim için farklı Türkçe adlarla 20 tahmin kaydı hazırlar."""
    ornekler = [
        ("Ali Yılmaz", 690, "Fransa", "Erkek", 31, 4, 12500, 1, 1, 1, 62000),
        ("Ayşe Kaya", 580, "Almanya", "Kadın", 52, 8, 142000, 3, 1, 0, 84000),
        ("Mehmet Demir", 730, "İspanya", "Erkek", 28, 3, 68000, 2, 1, 1, 51000),
        ("Zeynep Şahin", 610, "Almanya", "Kadın", 44, 1, 97000, 1, 0, 0, 105000),
        ("Canberk Tez", 780, "Fransa", "Erkek", 36, 7, 0, 2, 1, 1, 93000),
        ("Elif Çelik", 650, "Fransa", "Kadın", 29, 2, 35000, 2, 1, 1, 72000),
        ("Mustafa Aydın", 540, "Almanya", "Erkek", 58, 9, 168000, 3, 1, 0, 110000),
        ("Fatma Özdemir", 720, "İspanya", "Kadın", 33, 6, 84000, 2, 1, 1, 67000),
        ("Burak Arslan", 600, "Fransa", "Erkek", 41, 1, 20000, 1, 0, 0, 91000),
        ("Ece Yıldız", 810, "Almanya", "Kadın", 26, 2, 0, 1, 1, 1, 58000),
        ("Ahmet Doğan", 675, "İspanya", "Erkek", 47, 10, 122000, 2, 1, 0, 124000),
        ("Merve Kılıç", 560, "Fransa", "Kadın", 39, 5, 73000, 3, 1, 1, 76000),
        ("Emre Koç", 745, "Almanya", "Erkek", 34, 4, 99000, 2, 1, 1, 88000),
        ("Deniz Kurt", 625, "İspanya", "Kadın", 50, 7, 154000, 3, 0, 0, 97000),
        ("Selin Aslan", 700, "Fransa", "Kadın", 32, 3, 47000, 1, 1, 1, 63000),
        ("Kerem Polat", 830, "Almanya", "Erkek", 45, 9, 180000, 2, 1, 1, 135000),
        ("Derya Şimşek", 590, "Fransa", "Kadın", 55, 6, 56000, 2, 0, 0, 78000),
        ("Onur Yalçın", 690, "İspanya", "Erkek", 37, 1, 112000, 3, 1, 1, 116000),
        ("Buse Aksoy", 760, "Fransa", "Kadın", 30, 8, 25000, 2, 1, 1, 102000),
        ("Hakan Erdem", 615, "Almanya", "Erkek", 43, 5, 131000, 1, 0, 0, 99000),
    ]
    import pandas as pd
    with baglan() as conn:
        mevcut_adlar = {r["soyad"] for r in conn.execute(
            "SELECT soyad FROM musteri_kayitlari WHERE ornek_mi=TRUE"
        ).fetchall()}
    for ad, skor, ulke, cinsiyet, yas, yil, bakiye, urun, kart, aktif, maas in ornekler:
        if ad in mevcut_adlar:
            continue
        satir = dict(zip(OZELLIKLER, [skor, yas, yil, bakiye, urun, kart, aktif, maas, ulke, cinsiyet]))
        olasilik = float(MODELLER[SECILEN].predict_proba(pd.DataFrame([satir]))[0][1])
        with baglan() as conn:
            conn.execute("""INSERT INTO musteri_kayitlari
                (soyad,kredi_skoru,ulke,cinsiyet,yas,banka_yili,bakiye,urun_sayisi,kredi_karti,aktif,tahmini_maas,ayrilma_gercek,tahmin_olasiligi,ornek_mi)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE)""",
                (ad, skor, ulke, cinsiyet, yas, yil, bakiye, urun, bool(kart), bool(aktif), maas, olasilik >= 0.5, olasilik))

ornek_musterileri_ekle()

@app.route("/", methods=["GET", "POST"])
def ana_sayfa():
    sonuc = None
    hata = None
    if request.method == "POST":
        try:
            giris = {k: request.form[k] for k in OZELLIKLER}
            soyad = request.form["soyad"].strip()
            if not soyad:
                raise ValueError("Lütfen müşteri soyadını yazın.")
            degerler = {k: int(giris[k]) if k in ("kredi_skoru", "yas", "banka_yili", "urun_sayisi", "kredi_karti", "aktif") else float(giris[k]) if k in ("bakiye", "tahmini_maas") else giris[k] for k in OZELLIKLER}
            if not 350 <= degerler["kredi_skoru"] <= 850 or not 18 <= degerler["yas"] <= 100 or not 0 <= degerler["banka_yili"] <= 10 or not 1 <= degerler["urun_sayisi"] <= 4:
                raise ValueError("Kredi skoru 350–850, yaş 18–100, banka süresi 0–10 ve ürün sayısı 1–4 aralığında olmalı.")
            import pandas as pd
            satir = {k: degerler[k] for k in OZELLIKLER}
            olasilik = float(MODELLER[SECILEN].predict_proba(pd.DataFrame([satir]))[0][1])
            ayrilabilir = olasilik >= 0.5
            with baglan() as conn:
                conn.execute("""INSERT INTO musteri_kayitlari
                    (soyad,kredi_skoru,ulke,cinsiyet,yas,banka_yili,bakiye,urun_sayisi,kredi_karti,aktif,tahmini_maas,ayrilma_gercek,tahmin_olasiligi)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (soyad, degerler["kredi_skoru"], degerler["ulke"], degerler["cinsiyet"], degerler["yas"], degerler["banka_yili"],
                     degerler["bakiye"], degerler["urun_sayisi"], bool(degerler["kredi_karti"]), bool(degerler["aktif"]), degerler["tahmini_maas"], ayrilabilir, olasilik))
            sonuc = {"ayrilabilir": ayrilabilir, "olasilik": olasilik, "soyad": soyad, "model": SECILEN}
        except Exception as e:
            hata = str(e)
    with baglan() as conn:
        son_kayitlar = conn.execute("SELECT soyad, ulke, kredi_skoru, yas, tahmin_olasiligi, tahmin_olasiligi >= 0.5 AS ayrilma_gercek, tahmin_zamani FROM musteri_kayitlari ORDER BY id DESC LIMIT 20").fetchall()
    for kayit in son_kayitlar:
        kayit["ulke"] = {"France": "Fransa", "Germany": "Almanya", "Spain": "İspanya"}.get(kayit["ulke"], kayit["ulke"])
    return render_template("ana.html", sonuc=sonuc, hata=hata, kayitlar=son_kayitlar, metrikler=METRIKLER,
                           secilen=SECILEN, etiketler=ETIKETLER, tarih=datetime.now())

if __name__ == "__main__":
    app.run(host=os.getenv("APP_HOST", "127.0.0.1"), port=int(os.getenv("APP_PORT", "5001")))
