// Sitenin genel davranışları. Satır içi betik yok (İçerik Güvenliği Politikası).
(function () {
  // API'yi uyandır: ücretsiz sunucuda API, sunucudan gelen isteklerle uyanmaz; tarayıcıdan gelen bir istekle uyanır.
  // Öğrenci formu doldururken API arka planda hazır hale gelir. Yanıt okunmaz (no-cors).
  var api = document.body.dataset.api;
  if (api && window.fetch) {
    try { fetch(api + "/api/health", { mode: "no-cors", cache: "no-store", keepalive: true }).catch(function () {}); } catch (e) {}
  }

  // Çerez bilgilendirme çubuğu: yalnızca zorunlu çerez var, onay değil bilgilendirme.
  // Kapatıldığı tarayıcının yerel depolamasında hatırlanır (sunucuya gitmez).
  var bar = document.querySelector("[data-cookie-bar]");
  if (bar) {
    var KEY = "unitech-cerez-bilgi";
    var seen = false;
    try { seen = window.localStorage.getItem(KEY) === "1"; } catch (e) {}
    if (!seen) {
      bar.hidden = false;
      document.body.classList.add("has-cookie-bar");
      bar.querySelector("[data-cookie-ok]").addEventListener("click", function () {
        try { window.localStorage.setItem(KEY, "1"); } catch (e) {}
        bar.hidden = true;
        document.body.classList.remove("has-cookie-bar");
      });
    }
  }

  document.querySelectorAll("[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form && el.form.submit(); });
  });

  // Fotoğraf seçimi: önizleme, en fazla N dosya, boyut kontrolü
  document.querySelectorAll("[data-photo-input]").forEach(function (input) {
    var max = parseInt(input.dataset.max || "3", 10);
    var maxBytes = 8 * 1024 * 1024;
    var box = document.getElementById(input.dataset.preview);
    var err = document.getElementById(input.dataset.error);
    var urls = [];
    input.addEventListener("change", function () {
      urls.forEach(URL.revokeObjectURL); urls = [];
      if (box) box.innerHTML = "";
      if (err) { err.hidden = true; err.textContent = ""; }
      var files = Array.prototype.slice.call(input.files || []);
      var problem = "";
      if (files.length > max) problem = input.dataset.msgCount;
      files.forEach(function (f) {
        if (f.size > maxBytes) problem = input.dataset.msgSize;
        else if (!/^image\/(jpeg|png)$/i.test(f.type)) problem = input.dataset.msgType;
      });
      if (problem) {
        input.value = "";
        if (err) { err.textContent = problem; err.hidden = false; }
        return;
      }
      files.forEach(function (f) {
        var u = URL.createObjectURL(f); urls.push(u);
        var img = document.createElement("img");
        img.src = u; img.alt = ""; img.className = "thumb";
        box && box.appendChild(img);
      });
    });
  });

  // Gönderilen formlarda butonu kilitle (çift tıklamayla iki kayıt oluşmasın)
  document.querySelectorAll("form[data-lock]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var b = form.querySelector("button[type=submit]");
      if (b) { b.disabled = true; b.classList.add("busy"); }
    });
  });

  // Seçime göre alan göster/gizle: data-reveal="id" gösterir, data-conceal="id" gizler.
  // JavaScript yoksa alanlar hep görünür kalır (data-hidden sadece burada uygulanır).
  document.querySelectorAll("[data-hidden]").forEach(function (el) { el.hidden = true; });
  document.querySelectorAll("[data-reveal], [data-conceal]").forEach(function (input) {
    input.addEventListener("change", function () {
      if (!input.checked) return;
      var show = input.dataset.reveal, hide = input.dataset.conceal;
      if (show) { var s = document.getElementById(show); if (s) s.hidden = false; }
      if (hide) { var h = document.getElementById(hide); if (h) h.hidden = true; }
    });
  });

  // Malzeme tablosuna satır ekle: son satırı kopyalar, alan adlarındaki sırayı artırır.
  document.querySelectorAll("[data-add-row]").forEach(function (btn) {
    var table = document.getElementById(btn.dataset.addRow);
    if (!table) return;
    var max = parseInt(table.dataset.max || "30", 10);
    function rows() { return table.querySelectorAll(".mat-row:not(.head)"); }
    function sync() { btn.hidden = rows().length >= max; }
    btn.addEventListener("click", function () {
      var all = rows(), last = all[all.length - 1];
      if (!last || all.length >= max) return;
      var row = last.cloneNode(true), i = all.length;
      row.querySelector(".num").textContent = i + 1;
      row.querySelectorAll("input").forEach(function (inp) {
        inp.value = "";
        inp.name = inp.name.replace(/_\d+$/, "_" + i);
        inp.setAttribute("aria-label", inp.getAttribute("aria-label").replace(/\d+$/, String(i + 1)));
      });
      table.appendChild(row);
      row.querySelector("input").focus();
      sync();
    });
    sync();
  });

  // 6 haneli kod alanı: sadece rakam
  document.querySelectorAll("input[data-code]").forEach(function (el) {
    el.addEventListener("input", function () { el.value = el.value.replace(/\D/g, "").slice(0, 6); });
  });
})();
