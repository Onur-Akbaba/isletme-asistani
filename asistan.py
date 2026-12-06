"""
İşletme Asistanı (çekirdek)
---------------------------
Bir işletmenin bilgi bankasına (bilgi_bankasi.md) göre müşteri sorularını cevaplar.

Üç şekilde çalışabilir (.env dosyasındaki anahtara göre otomatik seçilir):
  1) GROQ (ÜCRETSİZ): GROQ_API_KEY varsa ücretsiz Groq API'si ile doğal cevaplar üretir.
  2) CLAUDE (ÜCRETLİ): ANTHROPIC_API_KEY varsa Claude ile cevaplar üretir.
  3) DEMO: Hiç anahtar yoksa yapay zekasız çalışır; en ilgili bilgiyi doğrudan gösterir.

Her iki modda da cevaplanamayan sorular "cevaplanamayan_sorular.csv" dosyasına kaydedilir.
Bu dosya işletme sahibi için değerlidir: müşterilerin neyi sorup cevap alamadığını gösterir.

Terminalden denemek için:
    python asistan.py
"""

import csv
import os
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

load_dotenv()  # .env dosyasındaki ayarları okur

KLASOR = Path(__file__).parent
BILGI_DOSYASI = KLASOR / "bilgi_bankasi.md"
KAYIT_DOSYASI = KLASOR / "cevaplanamayan_sorular.csv"

GROQ_ANAHTARI = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODELI = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
CLAUDE_ANAHTARI = os.getenv("ANTHROPIC_API_KEY", "").strip()
CLAUDE_MODELI = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")

# Hangi anahtar varsa o kullanılır. İkisi de varsa ücretsiz olan (Groq) önceliklidir.
if GROQ_ANAHTARI:
    SAGLAYICI = "groq"
elif CLAUDE_ANAHTARI:
    SAGLAYICI = "claude"
else:
    SAGLAYICI = "demo"
ISLETME_ADI = os.getenv("ISLETME_ADI", "Kahve Durağı")

# Bu benzerlik puanının altındaki eşleşmeler "alakasız" sayılır.
# Çok düşük olursa saçma cevaplar verir, çok yüksek olursa her şeye "bilmiyorum" der.
ESIK = 0.10

CEVAP_YOK = ("Bu konuda bilgim yok, kusura bakmayın. "
             "Detaylı bilgi için 0212 000 00 00 numaralı telefondan bize ulaşabilirsiniz.")


# ---------------------------------------------------------------------------
# 1) BİLGİ BANKASINI OKUMA
# Dosyayı "## Başlık" bölümlerine ayırıyoruz. Her bölüm bir bilgi parçası.
# ---------------------------------------------------------------------------
def bilgi_bankasini_yukle(dosya: Path = BILGI_DOSYASI) -> list[dict]:
    metin = dosya.read_text(encoding="utf-8")
    bolumler = []
    for parca in re.split(r"^## ", metin, flags=re.MULTILINE)[1:]:
        baslik, _, govde = parca.partition("\n")
        # "Anahtar kelimeler:" satırını ayır: aramada kullanılır, cevapta gösterilmez
        anahtar = " ".join(s.split(":", 1)[1] for s in govde.splitlines()
                           if s.startswith("Anahtar kelimeler:"))
        icerik = "\n".join(s for s in govde.splitlines()
                           if not s.startswith("Anahtar kelimeler:")).strip()
        bolumler.append({"baslik": baslik.strip(), "icerik": icerik, "anahtar": anahtar})
    if not bolumler:
        raise ValueError("Bilgi bankasında '## ' ile başlayan bölüm bulunamadı.")
    return bolumler


def kucult(metin: str) -> str:
    """Türkçe'ye uygun küçük harf: 'İ' -> 'i', 'I' -> 'ı'."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


# ---------------------------------------------------------------------------
# 2) İLGİLİ BİLGİYİ BULMA (RAG'in "R" kısmı: Retrieval)
# TF-IDF ile soruya en çok benzeyen bölümleri buluyoruz.
# "char_wb" yani harf grupları kullanıyoruz; böylece "rezervasyon", "rezervasyonu",
# "rezervasyon yaptırmak" gibi Türkçe ekli kelimeler de birbirine benziyor.
# ---------------------------------------------------------------------------
class BilgiArayici:
    def __init__(self, bolumler: list[dict]):
        self.bolumler = bolumler
        metinler = [kucult(f"{b['baslik']} {b['baslik']} {b['anahtar']} {b['anahtar']} {b['icerik']}")
                    for b in bolumler]
        self.vektorlestirici = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        self.matris = self.vektorlestirici.fit_transform(metinler)

    def ara(self, soru: str, kac_tane: int = 3) -> list[tuple[dict, float]]:
        soru_vektoru = self.vektorlestirici.transform([kucult(soru)])
        puanlar = cosine_similarity(soru_vektoru, self.matris)[0]
        sirali = puanlar.argsort()[::-1][:kac_tane]
        return [(self.bolumler[i], float(puanlar[i])) for i in sirali]


# ---------------------------------------------------------------------------
# 3) CEVAP ÜRETME
# ---------------------------------------------------------------------------
SISTEM_TALIMATI = """Sen {isletme} adlı işletmenin müşteri asistanısın.
Kurallar:
- SADECE aşağıdaki <bilgiler> içindeki bilgilere dayanarak cevap ver.
- Bilgilerde cevap yoksa uydurma; tam olarak şu cümleyle başla: "Bu konuda bilgim yok"
  ve müşteriyi telefonla iletişime yönlendir.
- Kısa, samimi ve nazik cevap ver (en fazla 3-4 cümle). Türkçe yaz.
- Fiyat, saat gibi bilgileri bilgilerde yazdığı gibi aynen ver.

<bilgiler>
{bilgiler}
</bilgiler>"""


def groq_ile_cevapla(sistem: str, mesajlar: list[dict]) -> str:
    """Groq'un ücretsiz API'si. OpenAI ile aynı formatı kullanır, ek paket gerekmez."""
    import requests

    yanit = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_ANAHTARI}"},
        json={
            "model": GROQ_MODELI,
            # gpt-oss "düşünen" bir model; düşünme payı da bu sınıra dahil
            "max_completion_tokens": 1024,
            "reasoning_effort": "low",  # basit sorular için uzun düşünmeye gerek yok
            "temperature": 0.3,  # düşük = daha tutarlı, daha az "yaratıcı" cevaplar
            "messages": [{"role": "system", "content": sistem}] + mesajlar,
        },
        timeout=30,
    )
    if yanit.status_code == 429:
        # Ücretsiz kotanın dolması: para kesilmez, sadece bir süre cevap gelmez
        raise RuntimeError("Groq ücretsiz kullanım sınırı doldu, biraz sonra tekrar deneyin")
    if yanit.status_code in (400, 404) and "model" in yanit.text.lower():
        # Model kapatılmış veya adı yanlış: kullanılabilir modelleri listele
        raise RuntimeError(f"'{GROQ_MODELI}' modeli kullanılamıyor. "
                           f"Kullanılabilir modeller: {groq_modelleri()}. "
                           f".env dosyasındaki GROQ_MODEL satırını bunlardan biriyle değiştir.")
    if yanit.status_code == 401:
        raise RuntimeError("Groq API anahtarı geçersiz. .env dosyasındaki anahtarı kontrol et.")
    yanit.raise_for_status()

    cevap = (yanit.json()["choices"][0]["message"].get("content") or "").strip()
    if not cevap:
        raise RuntimeError("Model boş cevap döndürdü")
    return cevap


def groq_modelleri() -> str:
    """Hesabın erişebildiği Groq modellerinin listesini döndürür."""
    import requests
    try:
        yanit = requests.get("https://api.groq.com/openai/v1/models",
                             headers={"Authorization": f"Bearer {GROQ_ANAHTARI}"}, timeout=15)
        return ", ".join(sorted(m["id"] for m in yanit.json().get("data", [])))
    except Exception:
        return "(liste alınamadı, console.groq.com/docs/models sayfasına bak)"


def claude_ile_cevapla(sistem: str, mesajlar: list[dict]) -> str:
    """Anthropic Claude API'si (ücretli)."""
    import anthropic

    istemci = anthropic.Anthropic(api_key=CLAUDE_ANAHTARI)
    yanit = istemci.messages.create(model=CLAUDE_MODELI, max_tokens=400,
                                    system=sistem, messages=mesajlar)
    return yanit.content[0].text.strip()


def yapay_zeka_ile_cevapla(soru: str, ilgili: list[dict], gecmis: list[dict]) -> str:
    """İlgili bilgileri talimatla birleştirip seçili yapay zekaya gönderir."""
    bilgiler = "\n\n".join(f"### {b['baslik']}\n{b['icerik']}" for b in ilgili)
    sistem = SISTEM_TALIMATI.format(isletme=ISLETME_ADI, bilgiler=bilgiler)
    # Son birkaç mesajı da gönderiyoruz ki "peki hafta sonu?" gibi devam soruları anlaşılsın
    mesajlar = gecmis[-6:] + [{"role": "user", "content": soru}]
    if SAGLAYICI == "groq":
        return groq_ile_cevapla(sistem, mesajlar)
    return claude_ile_cevapla(sistem, mesajlar)


def demo_cevap(ilgili: list[tuple[dict, float]]) -> str:
    """API anahtarı yokken: en ilgili bölümü doğrudan göster."""
    bolum = ilgili[0][0]
    return f"{bolum['baslik']} hakkında: {bolum['icerik']}"


def cevaplanamayani_kaydet(soru: str):
    yeni = not KAYIT_DOSYASI.exists()
    with open(KAYIT_DOSYASI, "a", newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f)
        if yeni:
            yazici.writerow(["Tarih", "Soru"])
        yazici.writerow([datetime.now().strftime("%d.%m.%Y %H:%M"), soru])


class Asistan:
    def __init__(self):
        self.arayici = BilgiArayici(bilgi_bankasini_yukle())
        self.mod = SAGLAYICI

    def cevapla(self, soru: str, gecmis: list[dict] | None = None) -> dict:
        soru = soru.strip()
        if not soru:
            return {"cevap": "Size nasıl yardımcı olabilirim?", "kaynaklar": []}

        sonuclar = self.arayici.ara(soru)
        ilgili = [(b, p) for b, p in sonuclar if p >= ESIK]

        if self.mod != "demo":
            try:
                # Eşik altında kalsa bile en iyi eşleşmeyi gönder; Claude alakasızsa
                # kendisi "bilgim yok" diyecek.
                bolumler = [b for b, _ in (ilgili or sonuclar[:1])]
                cevap = yapay_zeka_ile_cevapla(soru, bolumler, gecmis or [])
            except Exception as hata:
                print(f"[HATA] Yapay zeka çağrısı başarısız: {hata}")
                cevap = demo_cevap(ilgili) if ilgili else CEVAP_YOK
        else:
            cevap = demo_cevap(ilgili) if ilgili else CEVAP_YOK

        if cevap.startswith("Bu konuda bilgim yok"):
            cevaplanamayani_kaydet(soru)
            kaynaklar = []
        else:
            kaynaklar = [b["baslik"] for b, _ in ilgili]
        return {"cevap": cevap, "kaynaklar": kaynaklar}


# ---------------------------------------------------------------------------
# Terminalden sohbet
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    asistan = Asistan()
    print(f"{ISLETME_ADI} asistanı ({asistan.mod} modu). Çıkmak için 'q' yazın.\n")
    gecmis = []
    while True:
        soru = input("Siz: ")
        if soru.strip().lower() in ("q", "çık", "cik"):
            break
        sonuc = asistan.cevapla(soru, gecmis)
        print(f"Asistan: {sonuc['cevap']}\n")
        gecmis += [{"role": "user", "content": soru},
                   {"role": "assistant", "content": sonuc["cevap"]}]
