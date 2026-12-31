// Brainrot Translator demo page. Everything runs in the browser; words you teach are
// kept in this browser's localStorage only.
(function () {
  "use strict";
  const REPO_URL = ""; // set to the GitHub repo address once it's public
  const STORE = "brainrot.learned.v1";
  const EXAMPLES = [
    "no cap that fit is bussin fr she ate",
    "bro thinks he's sigma 💀",
    "lowkey that rizzler is cooked",
    "why u so salty",
    "this soup is salty",
    "chat is this real",
    "not me crying at a cartoon",
    "lmk if ur free tn",
    "he fanum taxed my fries smh",
  ];

  const $ = (id) => document.getElementById(id);
  const form = $("form"), text = $("text"), micBtn = $("mic");
  let translator = null;
  let last = null; // { input, result }
  let teaching = null; // { word, input } while the teach box is open

  // ------------------------------------------------------------ learned words
  function loadLearned() {
    try { return JSON.parse(localStorage.getItem(STORE) || "{}"); } catch { return {}; }
  }
  function saveLearned(map) {
    try { localStorage.setItem(STORE, JSON.stringify(map)); } catch { /* private mode */ }
  }
  function teach(term, replacement) {
    const map = loadLearned();
    map[term.toLowerCase().trim()] = replacement.trim();
    saveLearned(map);
    translator.teach(term, replacement.trim());
    showLearned();
  }
  function showLearned() {
    const n = Object.keys(loadLearned()).length;
    $("learnedCount").textContent = n;
    $("learnedLine").hidden = n === 0;
  }

  // ------------------------------------------------------------ word diff for "Fix it"
  // Longest-common-subsequence alignment, giving the spans that changed.
  function changedSpans(a, b) {
    const n = a.length, m = b.length;
    const dp = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--)
      for (let j = m - 1; j >= 0; j--)
        dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    const spans = [];
    let i = 0, j = 0, si = 0, sj = 0;
    const flush = () => { if (i > si && j > sj) spans.push([si, i, sj, j]); };
    while (i < n && j < m) {
      if (a[i] === b[j]) { flush(); i++; j++; si = i; sj = j; }
      else if (dp[i + 1][j] >= dp[i][j + 1]) i++;
      else j++;
    }
    i = n; j = m; flush();
    return spans;
  }

  function learnFromFix(input, corrected) {
    const gloss = translator.gloss(input);
    const said = gloss.map(([w]) => w);
    const target = Brainrot.words(corrected);
    const learned = [];
    for (const [i1, i2, j1, j2] of changedSpans(said, target)) {
      if (j2 - j1 > 8) continue;
      const units = [];
      for (const [w, origin] of gloss.slice(i1, i2)) {
        const unit = origin || w;
        if (!units.length || units[units.length - 1] !== unit || !origin) units.push(unit);
      }
      const term = units.join(" ");
      if (!term || term.split(" ").length > 4) continue;
      if (units.every((u) => translator.common.has(u) && !translator.entries.has(u))) continue;
      const replacement = target.slice(j1, j2).join(" ");
      teach(term, replacement);
      learned.push(`"${term}" = "${replacement}"`);
    }
    return learned;
  }

  // ------------------------------------------------------------ rendering
  function render(input, result) {
    last = { input, result };
    $("result").hidden = false;
    $("output").textContent = result.output;
    $("note").textContent = "";
    $("fixForm").hidden = true;
    $("teachForm").hidden = true;

    const list = $("changes");
    list.textContent = "";
    const seen = new Set();
    for (const c of result.changes) {
      const key = c.original.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      const li = document.createElement("li");
      const b = document.createElement("b");
      b.textContent = c.original;
      li.append(b, ` means ${c.meaning}`);
      list.appendChild(li);
    }
    for (const e of result.emoji) {
      const li = document.createElement("li");
      li.textContent = `${e} means "${translator.emojiMap.get(e).replace(/[.]$/, "")}"`;
      list.appendChild(li);
    }

    const unk = $("unknown");
    unk.textContent = "";
    const unknown = [...new Set(result.unknown)];
    unk.hidden = unknown.length === 0;
    if (unknown.length) {
      unk.append("New to me. Tap a word to teach it: ");
      for (const word of unknown) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = word;
        btn.onclick = () => {
          teaching = { word, input };
          $("teachLabel").textContent = `What does "${word}" mean?`;
          $("teachForm").hidden = false;
          $("teachText").value = "";
          $("teachText").focus();
        };
        unk.appendChild(btn);
      }
    }
  }

  function run(input) {
    const clean = input.trim();
    if (!clean || !translator) return;
    render(clean, translator.translate(clean));
  }

  // ------------------------------------------------------------ actions
  form.addEventListener("submit", (e) => { e.preventDefault(); run(text.value); });
  text.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); run(text.value); }
  });

  $("speak").onclick = () => {
    if (!last || !("speechSynthesis" in window)) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(last.result.output);
    u.lang = "en-US";
    speechSynthesis.speak(u);
  };
  $("copy").onclick = async () => {
    if (!last) return;
    try { await navigator.clipboard.writeText(last.result.output); $("note").textContent = "Copied."; }
    catch { $("note").textContent = "Couldn't copy here; select the text instead."; }
  };
  $("fix").onclick = () => {
    if (!last) return;
    $("fixForm").hidden = false;
    $("fixText").value = last.result.output;
    $("fixText").focus();
  };
  $("fixForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const corrected = $("fixText").value.trim();
    if (!corrected || !last) return;
    const learned = learnFromFix(last.input, corrected);
    $("fixForm").hidden = true;
    run(last.input);
    $("note").textContent = learned.length ? `Learned ${learned.join(", ")}.` : "Thanks. Nothing slang changed, so there was nothing new to learn.";
  });
  $("teachForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const meaning = $("teachText").value.trim();
    if (!meaning || !teaching) return;
    const { word, input } = teaching;
    teach(word, meaning);
    teaching = null;
    run(input);
    $("note").textContent = `Learned "${word}" = "${meaning}".`;
  });
  $("forget").onclick = () => {
    saveLearned({});
    translator.learned = {};
    translator.reload();
    showLearned();
    if (last) run(last.input);
  };

  // ------------------------------------------------------------ voice (browser speech recognition)
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  if (!SpeechRec) {
    micBtn.disabled = true;
    $("micNote").hidden = false;
    $("micNote").textContent = "Voice input needs Chrome, Edge or Safari.";
  }
  micBtn.onclick = () => {
    if (!SpeechRec) return;
    if (rec) { rec.stop(); return; }
    rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    micBtn.setAttribute("aria-pressed", "true");
    micBtn.textContent = "⏹ Stop";
    let finalText = "";
    rec.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript;
        else interim += e.results[i][0].transcript;
      }
      text.value = (finalText + interim).trim();
    };
    rec.onerror = (e) => {
      $("micNote").hidden = false;
      $("micNote").textContent = e.error === "not-allowed"
        ? "Microphone access was blocked. Allow it in the browser's address bar to use voice."
        : "Couldn't hear that. Try again.";
    };
    rec.onend = () => {
      micBtn.setAttribute("aria-pressed", "false");
      micBtn.textContent = "🎙️ Speak";
      rec = null;
      if (text.value.trim()) run(text.value);
    };
    rec.start();
  };

  // ------------------------------------------------------------ start
  for (const ex of EXAMPLES) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = ex;
    b.onclick = () => { text.value = ex; run(ex); };
    $("examples").appendChild(b);
  }
  if (REPO_URL) {
    const a = document.createElement("a");
    a.href = REPO_URL;
    a.textContent = "Source code on GitHub";
    a.rel = "noopener";
    $("repoLink").appendChild(a);
  }

  fetch("data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      translator = new Brainrot.Translator(data);
      for (const [term, rep] of Object.entries(loadLearned())) translator.teach(term, rep);
      showLearned();
      const m = data.sense_model.metrics || {};
      $("stats").textContent = `${Object.keys(data.entries).length} words and phrases known.` +
        (m.train_accuracy ? "" : "");
      const q = new URLSearchParams(location.search).get("q");
      if (q) { text.value = q.slice(0, 1000); run(q); }
    })
    .catch(() => {
      $("stats").textContent = "Couldn't load the dictionary. Refresh the page to try again.";
    });
})();
