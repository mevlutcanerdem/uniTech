// Teknik ekip paneli: Go API'nin canlı akışını dinler, olay gelince listeyi tazeler.
(function () {
  const cfg = window.UNITECH;
  const body = document.getElementById("panel-body");
  const live = document.getElementById("live");
  const toast = document.getElementById("toast");
  const toastText = document.getElementById("toast-text");
  let toastTimer, refreshTimer, busy = false, pending = false, lastRun = 0, lastId = null;
  const MIN_GAP = 2000; // arıza yağmurunda listeyi en fazla 2 saniyede bir yenile

  function showToast(text, important) {
    toastText.textContent = text;
    toast.hidden = false;
    toast.classList.toggle("important", !!important);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toast.hidden = true), important ? 12000 : 5000);
  }

  // İş atanınca kısa bir uyarı sesi. Tarayıcı, sayfayla etkileşim olmadan sesi engelleyebilir; o zaman sessiz geçer.
  let audio;
  function chime() {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      const now = audio.currentTime;
      [880, 1175].forEach((f, i) => {
        const o = audio.createOscillator(), g = audio.createGain();
        o.frequency.value = f; o.type = "sine";
        g.gain.setValueAtTime(0.0001, now + i * 0.18);
        g.gain.exponentialRampToValueAtTime(0.2, now + i * 0.18 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.18 + 0.3);
        o.connect(g).connect(audio.destination);
        o.start(now + i * 0.18); o.stop(now + i * 0.18 + 0.32);
      });
    } catch (e) { /* ses desteklenmiyor */ }
  }

  // Not yazılırken veya personel seçilirken listeyi ezmemek için bekle.
  function typing() {
    const a = document.activeElement;
    return a && body.contains(a) && ((a.tagName === "INPUT" && a.value) || a.tagName === "SELECT");
  }

  // Olayları birleştir: art arda gelen olaylar tek bir yenilemeye dönüşür.
  function schedule(highlightId) {
    if (highlightId) lastId = highlightId;
    if (pending) return;
    pending = true;
    const wait = Math.max(300, MIN_GAP - (Date.now() - lastRun));
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(() => { pending = false; refresh(lastId); }, wait);
  }

  async function refresh(highlightId) {
    if (busy || document.hidden) { schedule(highlightId); return; }
    if (typing()) { clearTimeout(refreshTimer); pending = true; refreshTimer = setTimeout(() => { pending = false; refresh(highlightId); }, 3000); return; }
    busy = true; lastRun = Date.now();
    try {
      const res = await fetch(cfg.listUrl + location.search, { credentials: "same-origin" });
      if (res.redirected) { location.reload(); return; }
      if (res.ok) {
        body.innerHTML = await res.text();
        const el = highlightId && document.getElementById("t-" + highlightId);
        if (el) el.classList.add("flash-new");
      }
    } catch (e) { /* bağlantı yok; bir sonraki olayda tekrar denenir */ }
    finally { busy = false; }
  }

  const T = cfg.text || {};
  if (!("EventSource" in window)) { live.textContent = T.unsupported; return; }
  const es = new EventSource(cfg.streamUrl);
  es.onopen = () => { live.textContent = T.live; live.classList.add("on"); };
  es.onerror = () => { live.textContent = T.reconnecting; live.classList.remove("on"); };
  es.addEventListener("ticket", (ev) => {
    let d = {};
    try { d = JSON.parse(ev.data); } catch (e) {}
    if (d.type === "created") {
      showToast((d.priority === "acil" ? T.urgent + " · " : "") + T.newIssue + ": " + (d.title || d.code));
    } else if (d.type === "assigned" && d.assignee_id === cfg.meId && d.by_id !== cfg.meId) {
      showToast(T.assignedToYou + ": " + (d.title || d.code), true);
      chime();
    }
    schedule(d.ticket_id);
  });
  // Sekme arka plandayken birikenleri, öne gelince tek seferde getir.
  document.addEventListener("visibilitychange", () => { if (!document.hidden && lastId) schedule(lastId); });
})();
