// Brainrot Translator chat page. Plain JavaScript, no build step.
const chat = document.getElementById("chat");
const form = document.getElementById("composer");
const input = document.getElementById("text");
const micBtn = document.getElementById("mic");
const fileInput = document.getElementById("audioFile");
const tpl = document.getElementById("botMsg");

async function api(path, body, isForm = false) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

function addUser(text) {
  const div = document.createElement("div");
  div.className = "msg user";
  div.textContent = text;
  chat.appendChild(div);
  div.scrollIntoView({ behavior: "smooth" });
}

function addError(text) {
  const div = document.createElement("div");
  div.className = "msg bot";
  div.textContent = "⚠️ " + text;
  chat.appendChild(div);
}

function speak(text) {
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US";
  speechSynthesis.speak(u);
}

function addBot(result, original) {
  const node = tpl.content.firstElementChild.cloneNode(true);
  const q = (sel) => node.querySelector(sel);
  if (result.transcript) q(".heard").textContent = `Heard: "${result.transcript.text}"`;
  q(".output").textContent = result.output;

  for (const c of result.changes || []) {
    const li = document.createElement("li");
    const b = document.createElement("b");
    b.textContent = c.original;
    li.append(b, ` means ${c.meaning}`);
    q(".changes").appendChild(li);
  }

  const unknown = [...new Set(result.unknown || [])];
  if (unknown.length) {
    q(".unknown").append("I don't know these yet. Tap one to teach me: ");
    for (const word of unknown) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = word;
      btn.onclick = async () => {
        const meaning = prompt(`What does "${word}" mean?`);
        if (!meaning) return;
        await api("/api/teach", { term: word, meaning });
        btn.disabled = true;
        q(".note").textContent = `Learned "${word}" = "${meaning}". Try it again!`;
        refreshStats();
      };
      q(".unknown").appendChild(btn);
    }
  }

  q(".speak").onclick = () => speak(result.output);
  q(".good").onclick = async (e) => {
    e.target.disabled = true;
    const r = await api("/api/confirm", { text: original, translation_id: result.translation_id });
    q(".note").textContent = r.new_examples.length ? "Thanks, I'll remember those meanings." : "Thanks!";
    refreshStats();
  };
  q(".fix").onclick = () => {
    q(".fixform").hidden = false;
    q(".fixtext").value = result.output;
    q(".fixtext").focus();
  };
  q(".fixform").onsubmit = async (e) => {
    e.preventDefault();
    const corrected = q(".fixtext").value.trim();
    if (!corrected) return;
    const r = await api("/api/correct", { text: original, corrected, translation_id: result.translation_id });
    q(".fixform").hidden = true;
    const bits = [];
    if (r.learned_terms.length) bits.push("Learned " + r.learned_terms.map((t) => `"${t.term}" = "${t.replacement}"`).join(", "));
    if (r.pending.length) bits.push("Noted " + r.pending.map((t) => `"${t.term}" = "${t.replacement}"`).join(", ") + " (I'll switch after one more person agrees)");
    if (r.new_examples.length) bits.push("Retrained on this example");
    q(".note").textContent = bits.join(". ") || "Thanks, saved your fix.";
    refreshStats();
  };
  chat.appendChild(node);
  node.scrollIntoView({ behavior: "smooth" });
}

form.onsubmit = async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addUser(text);
  try {
    addBot(await api("/api/translate", { text }), text);
  } catch (err) {
    addError(err.message);
  }
};

async function sendAudio(blob, filename) {
  addUser(`🎙️ Voice message (${Math.round(blob.size / 1024)} KB)`);
  const fd = new FormData();
  fd.append("file", blob, filename);
  try {
    const r = await api("/api/voice", fd, true);
    addBot(r, r.transcript.text);
  } catch (err) {
    addError(err.message + (liveRecognition ? " You can also hold the mic to use your browser's speech recognition." : ""));
  }
}

fileInput.onchange = () => {
  const f = fileInput.files[0];
  if (f) sendAudio(f, f.name);
  fileInput.value = "";
};

// Recording: MediaRecorder sends the audio to the server (Whisper).
// If the server has no speech model, the browser's own speech recognition is a fallback.
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
const liveRecognition = !!SpeechRec;
let recorder = null;
let chunks = [];

async function startRecording() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  recorder = new MediaRecorder(stream);
  chunks = [];
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = () => {
    stream.getTracks().forEach((t) => t.stop());
    const type = recorder.mimeType || "audio/webm";
    const ext = type.includes("mp4") ? ".m4a" : type.includes("ogg") ? ".ogg" : ".webm";
    sendAudio(new Blob(chunks, { type }), "recording" + ext);
  };
  recorder.start();
  micBtn.classList.add("recording");
}

function stopRecording() {
  if (recorder && recorder.state === "recording") recorder.stop();
  micBtn.classList.remove("recording");
}

function browserRecognition() {
  const rec = new SpeechRec();
  rec.lang = "en-US";
  rec.interimResults = false;
  micBtn.classList.add("recording");
  rec.onresult = (e) => {
    input.value = e.results[0][0].transcript;
    form.requestSubmit();
  };
  rec.onend = () => micBtn.classList.remove("recording");
  rec.start();
}

micBtn.onclick = async () => {
  if (recorder && recorder.state === "recording") return stopRecording();
  const health = await api("/api/stats").catch(() => ({}));
  if (health.voice_ready === false && liveRecognition) return browserRecognition();
  try {
    await startRecording();
  } catch (err) {
    if (liveRecognition) browserRecognition();
    else addError("Microphone not available: " + err.message);
  }
};

async function refreshStats() {
  try {
    const s = await api("/api/stats");
    document.getElementById("stats").textContent =
      `${s.terms} words known · ${s.learned_terms} learned from people · ${s.translations} translations` +
      (s.model_trained ? "" : " · models not trained yet");
  } catch {}
}
refreshStats();
