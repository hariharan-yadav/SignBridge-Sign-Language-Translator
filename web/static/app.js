const $ = (id) => document.getElementById(id);
const api = (url, body, method) => fetch(url, {
  method: method || "POST", headers: {"Content-Type": "application/json"}, body: body ? JSON.stringify(body) : undefined
}).then(r => r.json());

const LANG_NAMES = {en: "English", hi: "हिन्दी", mr: "मराठी"};
const SPEECH_LANG = {en: "en-IN", hi: "hi-IN", mr: "mr-IN"};
let S = null, templates = {}, lastWordId = -1, lastSpeakId = -1, lastSosId = 0, lastRecMsg = null;

// ---------------------------------------------------------------- tabs
document.querySelectorAll(".tab").forEach(b => b.onclick = () => {
  document.querySelectorAll(".tab").forEach(x => x.classList.toggle("active", x === b));
  document.querySelectorAll(".pane").forEach(p => p.classList.add("hidden"));
  $("pane-" + b.dataset.t).classList.remove("hidden");
  if (b.dataset.t === "teach") loadSigns();
  if (b.dataset.t === "dash") loadMetrics();
  if (b.dataset.t === "s2s") loadTemplates();
});

// ---------------------------------------------------------------- speech output
let voices = [];
const loadVoices = () => { voices = speechSynthesis.getVoices(); };
if ("speechSynthesis" in window) { loadVoices(); speechSynthesis.onvoiceschanged = loadVoices; }
function pickVoice(code) {
  const pre = code.split("-")[0];
  return voices.find(v => v.lang.replace("_", "-") === code) || voices.find(v => v.lang.toLowerCase().startsWith(pre));
}
function speak(text, lang) {
  if (!text || !("speechSynthesis" in window)) return;
  let code = SPEECH_LANG[lang], v = pickVoice(code);
  if (!v && lang === "mr") { code = SPEECH_LANG.hi; v = pickVoice(code); }   // Marathi falls back to Hindi voice
  const u = new SpeechSynthesisUtterance(text);
  u.lang = code; if (v) u.voice = v; u.rate = 0.95;
  speechSynthesis.cancel(); speechSynthesis.speak(u);
}
function beep(n = 6) {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    for (let i = 0; i < n; i++) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "square"; o.frequency.value = i % 2 ? 660 : 880; g.gain.value = 0.15;
      o.connect(g); g.connect(ctx.destination);
      o.start(ctx.currentTime + i * 0.3); o.stop(ctx.currentTime + i * 0.3 + 0.25);
    }
  } catch (e) {}
}
const curLang = () => $("lang").value;
function fullSentence() {
  const t = S.translated[curLang()] || "";
  return t ? (t.charAt(0).toUpperCase() + t.slice(1)) + S.sentence.punct : "";
}

// ---------------------------------------------------------------- polling / render
async function tick() {
  try { S = await (await fetch("/api/state")).json(); render(); } catch (e) {}
  setTimeout(tick, 200);
}
function render() {
  const L = curLang(), sn = S.sentence;
  $("fps").textContent = "FPS " + S.fps; $("hands").textContent = "Hands " + S.hands;
  $("backend").textContent = S.models.backend ? "model: " + S.models.backend : "no model";
  $("noModel").classList.toggle("hidden", !!(S.models.static || S.models.dynamic));
  $("camErr").classList.toggle("hidden", !S.camera_error); $("camErr").textContent = S.camera_error || "";

  const lv = S.live || {};
  $("liveLabel").textContent = lv.label || "–";
  $("liveConf").style.width = Math.round((lv.conf || 0) * 100) + "%";
  $("liveMode").textContent = lv.moving ? "motion" : (lv.source || "idle");

  // sentence
  $("words").textContent = sn.sentence;
  $("inprog").textContent = sn.in_progress;
  $("punct").textContent = (sn.words.length && !sn.in_progress) ? sn.punct : "";
  $("trLabel").textContent = LANG_NAMES[L];
  $("trText").textContent = sn.words.length ? fullSentence() : "–";
  const sg = $("sugg");
  if (sg.dataset.k !== sn.suggestions.join("|")) {
    sg.dataset.k = sn.suggestions.join("|"); sg.innerHTML = "";
    sn.suggestions.forEach(w => {
      const c = document.createElement("span"); c.className = "chip sug"; c.textContent = w;
      c.onclick = () => api("/api/sentence", {action: "accept", word: w}); sg.appendChild(c);
    });
  }

  // speech triggers
  if (lastWordId < 0) { lastWordId = sn.word_id; lastSpeakId = sn.speak_id; lastSosId = S.sos.id; }
  if (sn.word_id !== lastWordId) {
    lastWordId = sn.word_id;
    if ($("auto").checked && S.last_word_tr[L]) speak(S.last_word_tr[L], L);
  }
  if (sn.speak_id !== lastSpeakId) { lastSpeakId = sn.speak_id; speak(fullSentence(), L); }

  // SOS
  if (S.sos.active) {
    $("sos").classList.remove("hidden"); $("sosText").textContent = S.sos.text[L];
    if (S.sos.id !== lastSosId) { lastSosId = S.sos.id; beep(); speak(S.sos.text[L], L); api("/api/sos/log"); }
  } else $("sos").classList.add("hidden");

  // recording
  const r = S.rec;
  $("recBox").classList.toggle("hidden", !r.active);
  if (r.active) {
    $("recBar").style.width = Math.round(r.progress * 100) + "%";
    $("recTxt").textContent = r.countdown > 0 ? `Get ready… ${Math.ceil(r.countdown)}` : `Recording “${r.label}” – ${r.samples} samples`;
  }
  if (r.result && r.result.msg !== lastRecMsg) { lastRecMsg = r.result.msg; $("recMsg").textContent = r.result.msg; loadSigns(); }

  renderDash();
}
$("sosAck").onclick = () => api("/api/sos/ack");
$("bSpeak").onclick = () => speak(fullSentence(), curLang());
$("bSpace").onclick = () => api("/api/sentence", {action: "space"});
$("bDel").onclick = () => api("/api/sentence", {action: "delete"});
$("bClear").onclick = () => api("/api/sentence", {action: "clear"});
$("lang").onchange = () => {
  const L = curLang(), miss = "speechSynthesis" in window && !pickVoice(SPEECH_LANG[L]);
  $("voiceNote").textContent = miss ? `No ${LANG_NAMES[L]} voice installed on this device – install one in your OS speech settings (Marathi falls back to Hindi).` : "";
};

// ---------------------------------------------------------------- dashboard
function renderDash() {
  $("kFps").textContent = S.fps;
  const lv = S.live || {}; $("kConf").textContent = lv.conf ? Math.round(lv.conf * 100) + "%" : "–";
  $("kCount").textContent = S.sentence.word_id + " words";
  const tb = $("hist").querySelector("tbody"), key = S.history.map(h => h.id).join();
  if (tb.dataset.k !== key) {
    tb.dataset.k = key;
    tb.innerHTML = S.history.map(h => `<tr><td>${h.t}</td><td><b>${h.label}</b></td><td>${h.source}</td><td>${Math.round(h.conf * 100)}%</td></tr>`).join("");
  }
  const c = $("trace"), g = c.getContext("2d"), w = c.width, h = c.height;
  g.clearRect(0, 0, w, h); g.strokeStyle = "#26325a"; g.beginPath(); g.moveTo(0, h * 0.2); g.lineTo(w, h * 0.2); g.stroke();
  g.strokeStyle = "#37d6a3"; g.lineWidth = 2; g.beginPath();
  S.trace.forEach((v, i) => { const x = i / Math.max(1, S.trace.length - 1) * w, y = h - v * (h - 8) - 4; i ? g.lineTo(x, y) : g.moveTo(x, y); });
  g.stroke();
}
async function loadMetrics() {
  const m = await (await fetch("/api/metrics")).json(), ks = Object.keys(m);
  if (!ks.length) return;
  $("metrics").innerHTML = ks.map(k => `<b>${k}</b>: ${(m[k].accuracy * 100).toFixed(1)}% validation accuracy · ${m[k].labels.length} signs · ${m[k].samples} samples · backend ${m[k].backend}`).join("<br>");
  const ts = Date.now();
  $("plots").innerHTML = ks.map(k => `<img src="/static/reports/${k}_confusion.png?${ts}"><img src="/static/reports/${k}_curves.png?${ts}">`).join("");
}

// ---------------------------------------------------------------- teach
$("tSec").oninput = () => $("tSecV").textContent = $("tSec").value + " s";
$("bRec").onclick = async () => {
  const r = await api("/api/record", {label: $("tLabel").value, kind: $("tKind").value, seconds: +$("tSec").value, hi: $("tHi").value, mr: $("tMr").value});
  $("recMsg").textContent = r.ok ? "Get ready – recording starts after the countdown." : (r.msg || "Could not start");
};
$("bStopRec").onclick = () => api("/api/record/stop");
async function loadSigns() {
  const d = await (await fetch("/api/signs")).json(), box = $("signList"); box.innerHTML = "";
  if (!d.signs.length) box.innerHTML = '<span class="hint">No signs yet – record your first one above.</span>';
  d.signs.forEach(s => {
    const c = document.createElement("span"); c.className = "chip";
    c.innerHTML = `${s.label} <small>${s.kind[0].toUpperCase()}·${s.samples}</small><span class="x">✕</span>`;
    c.querySelector(".x").onclick = async () => { if (confirm(`Delete sign "${s.label}"?`)) { await api(`/api/signs/${s.kind}/${encodeURIComponent(s.label)}`, null, "DELETE"); loadSigns(); } };
    box.appendChild(c);
  });
}
$("bTrain").onclick = async () => {
  const r = await api("/api/train", {}); if (!r.ok) { $("trainLog").textContent = r.msg; return; }
  $("bTrain").disabled = true;
  const poll = async () => {
    const s = await (await fetch("/api/train/status")).json();
    $("trainLog").textContent = s.log.join("\n"); $("trainLog").scrollTop = 1e6;
    if (s.running) return setTimeout(poll, 1000);
    $("bTrain").disabled = false; templates = {}; loadMetrics();
    $("trainLog").textContent += s.returncode === 0 ? "\n✔ Model ready – go to the live view and try it!" : "\n✖ Training failed – see messages above.";
  };
  poll();
};

// ---------------------------------------------------------------- speech -> sign
async function loadTemplates() { if (!Object.keys(templates).length) templates = await (await fetch("/api/templates")).json(); }
const CONN = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
const cv = $("sk"), cx = cv.getContext("2d");
let anim = null;

function findTpl(w) { return templates[w] || (w.length === 1 ? templates[w.toUpperCase()] : null); }
async function buildClips(text) {
  await loadTemplates();
  const r = await api("/api/to_english", {text, lang: curLang()}), clips = [];
  for (const w of r.words) {
    const t = findTpl(w);
    if (t) { clips.push({label: w, tpl: t}); continue; }
    const letters = [...w.replace(/[^a-z]/gi, "")];
    const spelled = letters.map(l => ({label: l.toUpperCase(), tpl: findTpl(l)})).filter(x => x.tpl);
    if (spelled.length && spelled.length === letters.length) clips.push(...spelled);
    else clips.push({label: w + " (no sign recorded)", tpl: null});
  }
  return clips;
}
function drawFrame(hands, offsets) {
  const W = cv.width, H = cv.height, S0 = 0.5 * H;
  cx.clearRect(0, 0, W, H);
  hands.forEach((h, i) => {
    const o = offsets[i] || {x: 0.5, y: 0.8}, wx = o.x * W + (o.dx || 0) * W, wy = o.y * H + (o.dy || 0) * H;
    const P = h.p.map(p => [wx + p[0] * S0, wy + p[1] * S0]);
    cx.lineWidth = 5; cx.lineCap = "round"; cx.strokeStyle = i ? "#ffb25b" : "#5b8cff";
    CONN.forEach(([a, b]) => { cx.beginPath(); cx.moveTo(...P[a]); cx.lineTo(...P[b]); cx.stroke(); });
    P.forEach((p, k) => { cx.beginPath(); cx.arc(p[0], p[1], k % 4 === 0 && k ? 6 : 4, 0, 7); cx.fillStyle = "#fff"; cx.fill(); });
  });
}
function clipDuration(c) { return c.tpl ? (c.tpl.kind === "dynamic" ? 2.6 : 1.4) : 1.0; }
function frameFor(c, t) {
  const fr = c.tpl.frames, n = fr.length;
  const idx = c.tpl.kind === "dynamic" ? Math.floor(t * 20) % n : 0;
  const hands = fr[idx];
  // centre the clip: use mean wrist of the whole clip as anchor, keep relative motion
  const nh = fr[0].length, offs = [];
  for (let k = 0; k < nh; k++) {
    let mx = 0, my = 0; fr.forEach(f => { if (f[k]) { mx += f[k].w[0]; my += f[k].w[1]; } }); mx /= n; my /= n;
    const base = nh === 1 ? 0.5 : (k ? 0.7 : 0.3);
    offs.push({x: base, y: 0.82, dx: hands[k] ? hands[k].w[0] - mx : 0, dy: hands[k] ? hands[k].w[1] - my : 0});
  }
  return [hands, offs];
}
function play(clips) {
  cancelAnimationFrame(anim);
  const q = $("skQueue"); q.innerHTML = clips.map((c, i) => `<span class="chip" id="q${i}">${c.label}</span>`).join("");
  let i = 0, t0 = performance.now();
  const step = (now) => {
    if (i >= clips.length) { $("skCap").textContent = "✔ done"; return; }
    const c = clips[i], t = (now - t0) / 1000;
    document.querySelectorAll("#skQueue .chip").forEach((e, k) => e.classList.toggle("on", k === i));
    $("skCap").textContent = c.label;
    if (c.tpl) { const [h, o] = frameFor(c, t); drawFrame(h, o); } else { cx.clearRect(0, 0, cv.width, cv.height); cx.fillStyle = "#8f9bb8"; cx.font = "20px sans-serif"; cx.fillText("No recorded sign – teach it in the Teach tab", 70, 170); }
    if (t > clipDuration(c)) { i++; t0 = now; }
    anim = requestAnimationFrame(step);
  };
  anim = requestAnimationFrame(step);
}
$("bPlay").onclick = async () => {
  const text = $("s2sText").value.trim(); if (!text) return;
  const clips = await buildClips(text);
  if (!Object.keys(templates).length) { $("skCap").textContent = "Train a model first (Teach tab) – the signs are your own recordings."; return; }
  play(clips);
};
$("s2sText").onkeydown = (e) => { if (e.key === "Enter") $("bPlay").click(); };
$("bMic").onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { alert("Speech recognition needs Google Chrome or Edge. You can type instead."); return; }
  const r = new SR(); r.lang = SPEECH_LANG[curLang()]; r.interimResults = false;
  $("bMic").textContent = "🎙 Listening…";
  r.onresult = (e) => { $("s2sText").value = e.results[0][0].transcript; $("bPlay").click(); };
  r.onend = () => $("bMic").textContent = "🎤 Speak";
  r.onerror = () => $("bMic").textContent = "🎤 Speak";
  r.start();
};

tick();
