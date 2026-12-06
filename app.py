"""
İşletme Asistanı – Web Arayüzü
------------------------------
Tarayıcıda çalışan basit bir sohbet ekranı.

Çalıştırmak için:
    python app.py
Sonra tarayıcıda aç: http://127.0.0.1:5000
"""

from flask import Flask, jsonify, render_template_string, request

from asistan import ISLETME_ADI, Asistan

app = Flask(__name__)
asistan = Asistan()

# Arayüz tek dosyada dursun diye HTML'i burada tutuyoruz.
SAYFA = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ isletme }} Asistanı</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, sans-serif; background: #f3efe9;
         display: flex; justify-content: center; }
  .kutu { width: 100%; max-width: 560px; height: 100vh; display: flex;
          flex-direction: column; background: #fff; }
  header { background: #5b3a29; color: #fff; padding: 16px 20px; }
  header h1 { margin: 0; font-size: 18px; }
  header small { opacity: .8; }
  #mesajlar { flex: 1; overflow-y: auto; padding: 16px; display: flex;
              flex-direction: column; gap: 10px; }
  .mesaj { max-width: 80%; padding: 10px 14px; border-radius: 14px;
           line-height: 1.45; white-space: pre-wrap; }
  .kullanici { align-self: flex-end; background: #5b3a29; color: #fff;
               border-bottom-right-radius: 4px; }
  .asistan { align-self: flex-start; background: #f1ece6; color: #2b1d14;
             border-bottom-left-radius: 4px; }
  .kaynak { font-size: 11px; opacity: .6; margin-top: 4px; }
  .oneriler { display: flex; flex-wrap: wrap; gap: 6px; padding: 0 16px 8px; }
  .oneriler button { border: 1px solid #d9cfc4; background: #fff; border-radius: 16px;
                     padding: 6px 12px; cursor: pointer; font-size: 13px; }
  form { display: flex; gap: 8px; padding: 12px 16px; border-top: 1px solid #eee; }
  input { flex: 1; padding: 12px; border: 1px solid #d9cfc4; border-radius: 10px;
          font-size: 15px; }
  form button { background: #5b3a29; color: #fff; border: 0; border-radius: 10px;
                padding: 0 18px; font-size: 15px; cursor: pointer; }
</style>
</head>
<body>
<div class="kutu">
  <header>
    <h1>☕ {{ isletme }} Asistanı</h1>
    <small>{{ mod_aciklama }}</small>
  </header>
  <div id="mesajlar">
    <div class="mesaj asistan">Merhaba! {{ isletme }} hakkında merak ettiğiniz her şeyi sorabilirsiniz.</div>
  </div>
  <div class="oneriler">
    <button>Kaçta açılıyorsunuz?</button>
    <button>Latte ne kadar?</button>
    <button>Vegan tatlı var mı?</button>
    <button>Köpeğimle gelebilir miyim?</button>
  </div>
  <form id="form">
    <input id="soru" placeholder="Sorunuzu yazın..." autocomplete="off" autofocus>
    <button>Gönder</button>
  </form>
</div>
<script>
  const mesajlar = document.getElementById("mesajlar");
  const girdi = document.getElementById("soru");
  let gecmis = [];  // sohbet geçmişi (devam soruları için)

  function ekle(metin, kim, kaynaklar) {
    const div = document.createElement("div");
    div.className = "mesaj " + kim;
    div.textContent = metin;
    if (kaynaklar && kaynaklar.length) {
      const k = document.createElement("div");
      k.className = "kaynak";
      k.textContent = "Kaynak: " + kaynaklar.join(", ");
      div.appendChild(k);
    }
    mesajlar.appendChild(div);
    mesajlar.scrollTop = mesajlar.scrollHeight;
    return div;
  }

  async function gonder(soru) {
    if (!soru.trim()) return;
    ekle(soru, "kullanici");
    girdi.value = "";
    const bekle = ekle("...", "asistan");
    try {
      const yanit = await fetch("/sor", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({soru, gecmis})
      });
      const veri = await yanit.json();
      bekle.remove();
      ekle(veri.cevap, "asistan", veri.kaynaklar);
      gecmis.push({role: "user", content: soru}, {role: "assistant", content: veri.cevap});
    } catch (e) {
      bekle.textContent = "Bağlantı hatası, lütfen tekrar deneyin.";
    }
  }

  document.getElementById("form").addEventListener("submit", e => {
    e.preventDefault();
    gonder(girdi.value);
  });
  document.querySelectorAll(".oneriler button").forEach(b =>
    b.addEventListener("click", () => gonder(b.textContent)));
</script>
</body>
</html>
"""


@app.route("/")
def ana_sayfa():
    aciklama = {"groq": "Yapay zeka ile cevaplanıyor (Groq)",
                "claude": "Yapay zeka ile cevaplanıyor (Claude)"}.get(
                    asistan.mod, "Demo modu (API anahtarı olmadan)")
    return render_template_string(SAYFA, isletme=ISLETME_ADI, mod_aciklama=aciklama)


@app.route("/sor", methods=["POST"])
def sor():
    veri = request.get_json(silent=True) or {}
    soru = str(veri.get("soru", ""))[:500]  # çok uzun mesajları kes
    # Geçmişi güvenli hale getir: sadece doğru biçimli mesajları al
    gecmis = [m for m in veri.get("gecmis", [])
              if isinstance(m, dict) and m.get("role") in ("user", "assistant")
              and isinstance(m.get("content"), str)]
    return jsonify(asistan.cevapla(soru, gecmis))


if __name__ == "__main__":
    print(f"{ISLETME_ADI} asistanı {asistan.mod} modunda çalışıyor.")
    print("Tarayıcıda aç: http://127.0.0.1:5000")
    app.run(debug=False)
