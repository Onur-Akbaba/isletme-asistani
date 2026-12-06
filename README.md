# İşletme Asistanı (Yapay Zeka Destekli Müşteri Asistanı)

Küçük işletmeler (kafe, restoran, kuaför, klinik, dükkan...) için **müşteri sorularını 7/24 cevaplayan** bir yapay zeka asistanı. İşletmenin bilgilerini tek bir metin dosyasından okur, **sadece bu bilgilere dayanarak** cevap verir ve bilmediği konularda uydurmak yerine müşteriyi telefona yönlendirir.

![Asistan ekranı](ekran-goruntusu.png)

## Özellikler

- **Bilgi bankasına bağlı cevaplar (RAG):** Soruya en uygun bilgileri bulur, yapay zekaya sadece onları verir. Böylece asistan fiyat, saat gibi konularda uydurma yapmaz.
- **Uydurmama kuralı:** Bilgi bankasında olmayan sorulara "Bu konuda bilgim yok" der ve iletişim bilgisi verir.
- **Cevaplanamayan sorular raporu:** Müşterilerin sorup cevap alamadığı her soru `cevaplanamayan_sorular.csv` dosyasına kaydedilir. İşletme sahibi bu listeye bakıp bilgi bankasını geliştirir.
- **Sohbet geçmişi:** "Peki hafta sonu?" gibi devam soruları anlaşılır.
- **Üç çalışma modu:** Ücretsiz Groq API, ücretli Claude API veya hiç anahtar olmadan demo modu. Ücretsiz kota dolarsa asistan çökmez, demo moduna geçer.
- **Kolay uyarlama:** Başka bir işletme için sadece `bilgi_bankasi.md` dosyasını değiştirmek yeterli. Kod değişmez.

## Nasıl çalışır?

1. `bilgi_bankasi.md` dosyası `## Başlık` bölümlerine ayrılır.
2. Müşterinin sorusu TF-IDF (harf grupları) ile bölümlerle karşılaştırılır. Harf grupları kullanıldığı için Türkçe ekli kelimeler ("rezervasyon", "rezervasyonu") de eşleşir.
3. En ilgili bölümler, "sadece bunlara göre cevap ver" talimatıyla birlikte yapay zekaya gönderilir.
4. Benzerlik çok düşükse soru "cevaplanamayan" olarak kaydedilir.

## Kurulum

```bash
pip install -r requirements.txt
```

### Yapay zeka modunu açmak (ücretsiz)

1. [console.groq.com](https://console.groq.com) adresinden ücretsiz hesap aç (kredi kartı istemez) ve **API Keys** bölümünden bir anahtar oluştur.
2. `.env.example` dosyasının adını `.env` yap ve `GROQ_API_KEY=` satırına anahtarı yapıştır.
3. Uygulamayı yeniden başlat. Ekranda "Yapay zeka ile cevaplanıyor (Groq)" yazısını göreceksin.

İstersen Claude da kullanılabilir: `ANTHROPIC_API_KEY` satırını doldur ve `pip install anthropic` çalıştır (ücretli).

Anahtar yoksa asistan demo modunda çalışır.

> ⚠️ `.env` dosyasını asla GitHub'a yükleme. İçinde gizli anahtarın var. `.gitignore` bunu engeller.

## Kullanım

```bash
python app.py          # web arayüzü: http://127.0.0.1:5000
python asistan.py      # terminalden sohbet
```

## Başka bir işletmeye uyarlamak

`bilgi_bankasi.md` dosyasını o işletmenin bilgileriyle doldur. Her konu `## ` ile başlamalı. İstersen her bölüme müşterilerin kullanabileceği kelimeleri içeren bir satır ekle:

```markdown
## Randevu
Randevu için 0212 000 00 00 numarasını arayabilirsiniz...
Anahtar kelimeler: randevu, sıra, yer ayırtmak, ne zaman gelebilirim
```

`.env` içindeki `ISLETME_ADI` değerini de değiştir.

## Kullanılan teknolojiler

Python, Flask, scikit-learn (TF-IDF), Groq API (gpt-oss), Anthropic Claude API

*Not: "Kahve Durağı" hayali bir işletmedir; adres ve telefon bilgileri örnektir.*
