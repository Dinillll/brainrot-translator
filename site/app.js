// Brainrot Translator: a plain chat bot. Everything runs in the browser.
(function () {
  "use strict";
  const chat = document.getElementById("chat");
  const form = document.getElementById("form");
  const input = document.getElementById("text");
  const chips = document.getElementById("chips");
  const SUGGESTIONS = [
    "no cap that fit is bussin fr",
    "aye brah lowk u cooked w this one 💀🔥",
    "sybau gng u ain't him 😭",
    "iirc he was just larping the whole time 🧢",
  ];
  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let translator = null;

  function explain(result) {
    // One line per slang word or phrase, in the order they appeared.
    const seen = new Set();
    const lines = [];
    for (const c of result.changes) {
      const key = c.original.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      lines.push([c.original, c.meaning]);
    }
    return lines;
  }

  // Opens YouTube's own search for the word in a new tab: no API key, nothing sent from this page.
  function watchLink(word) {
    const a = document.createElement("a");
    a.className = "yt";
    a.href = "https://www.youtube.com/results?" +
      new URLSearchParams({ search_query: `what does ${word} mean slang` }).toString();
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = "\u25B6 Watch";
    a.setAttribute("aria-label", `Watch videos about what ${word} means on YouTube`);
    return a;
  }

  // "Watch & learn" panel: a YouTube card for each slang word, newest first.
  const cards = document.getElementById("cards");
  const watchSub = document.getElementById("watch-sub");
  const STARTERS = [["rizz", "charm, flirting skill"], ["no cap", "no lie, for real"], ["aura", "presence, coolness"]];
  const PALETTES = [["#ff2e88", "#a855f7"], ["#a855f7", "#22e1ff"], ["#ff8a3d", "#ff2e88"], ["#22e1ff", "#3dff9a"], ["#ff2e88", "#ff8a3d"]];
  let starterMode = true;

  function hashOf(str) { let h = 0; for (const c of str) h = (h * 31 + c.codePointAt(0)) >>> 0; return h; }

  function card(word, meaning) {
    const a = document.createElement("a");
    a.className = "card-yt";
    a.href = watchLink(word).href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.dataset.word = word.toLowerCase();
    a.setAttribute("aria-label", `Watch videos about what ${word} means on YouTube`);
    const [c1, c2] = PALETTES[hashOf(word) % PALETTES.length];
    const thumb = document.createElement("div");
    thumb.className = "thumb";
    thumb.style.background = `linear-gradient(135deg, ${c1}, ${c2})`;
    const big = document.createElement("span");
    big.className = "big";
    big.textContent = word;
    const play = document.createElement("span");
    play.className = "play";
    play.setAttribute("aria-hidden", "true");
    thumb.append(big, play);
    const title = document.createElement("span");
    title.className = "title";
    title.textContent = `What does "${word}" mean?`;
    const sub = document.createElement("span");
    sub.className = "sub";
    sub.textContent = meaning ? `${meaning} · YouTube` : "YouTube";
    a.append(thumb, title, sub);
    return a;
  }

  // A rule can match a whole phrase ("im so cooked"); the card should name the slang word itself ("cooked").
  let lexicon = null;
  function slangIn(phrase) {
    const p = phrase.toLowerCase();
    if (!lexicon || lexicon[p]) return phrase;
    const words = p.split(/\s+/);
    for (let n = Math.min(words.length - 1, 4); n >= 1; n--)
      for (let i = 0; i + n <= words.length; i++) {
        const k = words.slice(i, i + n).join(" ");
        if (lexicon[k] && !/^(i|im|so|the|a|u|you|he|she|is|it)$/.test(k)) return k;
      }
    return phrase;
  }

  // Only real slang gets a video card; everyday shorthand like "u" or "rn" doesn't need one.
  const KEEP_SHORTHAND = new Set(["lowk", "highk", "ngl", "icl", "fr", "frfr", "ong", "istg", "iykyk", "bffr", "fwiw", "iirc", "smh"]);
  const SKIP = new Set(["bro", "dude", "fam", "dawg", "nah", "yea", "ye"]);
  function worthAVideo(word) {
    const w = word.toLowerCase();
    if (SKIP.has(w)) return false;
    const e = lexicon && lexicon[w];
    if (!e) return true;
    const cat = e[0][3];
    return !(cat === "abbr" || cat === "tone") || KEEP_SHORTHAND.has(w);
  }

  function showCards(lines) {
    if (!cards) return;
    lines = lines.map(([p, m]) => [slangIn(p), m]).filter(([w]) => worthAVideo(w));
    if (!lines.length) return;
    if (starterMode) { starterMode = false; if (watchSub) watchSub.textContent = "Videos for the slang you've sent, newest first."; }
    for (const [word, meaning] of lines.slice().reverse()) {
      for (const c of [...cards.children]) if (c.dataset.word === word.toLowerCase()) c.remove();
      const c = card(word, meaning);
      c.classList.add("fresh");
      cards.prepend(c);
    }
    while (cards.children.length > 12) cards.lastElementChild.remove();
    cards.scrollTop = 0;
  }

  if (cards) for (const [w, m] of STARTERS) cards.appendChild(card(w, m));

  // "Trending slang" panel: tap a word to send an example message with it.
  const TRENDING = [
    ["rizz", "charm, flirting skill", "bro has unspoken rizz fr"],
    ["aura", "presence, coolness", "he got mad aura ngl"],
    ["cooked", "doomed, in big trouble", "im so cooked for the exam"],
    ["ong", "I swear (on god)", "ong that was the best day ever"],
    ["lowk", "kind of, secretly", "lowk i need sleep rn"],
    ["sybau", "be quiet (rude)", "sybau gng u ain't him 😭"],
    ["bet", "okay, sounds good", "bet see u at 8"],
    ["delulu", "delusional", "she's so delulu about him"],
    ["gng", "gang, friends", "aye gng wyd tn"],
    ["sigma", "cool and independent", "bro thinks he's sigma 💀"],
  ];
  const trend = document.getElementById("trend");
  if (trend) for (const [word, meaning, example] of TRENDING) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "trend-item";
    const w = document.createElement("b");
    w.textContent = word;
    const m = document.createElement("span");
    m.textContent = meaning;
    b.append(w, m);
    b.setAttribute("aria-label", `Try "${example}"`);
    b.onclick = () => send(example);
    trend.appendChild(b);
  }

  function addTools(row, text, result) {
    const msg = row.querySelector(".msg");
    const lines = explain(result);
    showCards(lines);
    const tools = document.createElement("div");
    tools.className = "tools";
    if (lines.length) {
      const why = document.createElement("button");
      why.type = "button";
      why.textContent = "Why?";
      why.setAttribute("aria-expanded", "false");
      const list = document.createElement("ul");
      list.className = "why";
      list.hidden = true;
      for (const [word, meaning] of lines) {
        const li = document.createElement("li");
        const b = document.createElement("b");
        b.textContent = word;
        li.append(b, ` means ${meaning}`);
        li.appendChild(watchLink(word));
        list.appendChild(li);
      }
      why.onclick = () => {
        list.hidden = !list.hidden;
        why.setAttribute("aria-expanded", String(!list.hidden));
        chat.scrollTop = chat.scrollHeight;
      };
      tools.appendChild(why);
      msg.appendChild(list);
    }
    const fix = document.createElement("a");
    fix.href = "suggest.html?" + new URLSearchParams({ text, got: result.output }).toString();
    fix.textContent = "Suggest a fix";
    tools.appendChild(fix);
    msg.appendChild(tools);
  }

  function bubble(who, text, note) {
    const row = document.createElement("div");
    row.className = `row ${who}`;
    if (who === "bot") {
      const img = document.createElement("img");
      img.className = "avatar";
      img.src = "logo.svg";
      img.alt = "";
      row.appendChild(img);
    }
    const msg = document.createElement("div");
    msg.className = "msg";
    msg.textContent = text;
    if (note) {
      const small = document.createElement("span");
      small.className = "note";
      small.textContent = note;
      msg.appendChild(small);
    }
    row.appendChild(msg);
    chat.appendChild(row);
    chat.scrollTop = chat.scrollHeight;
    return row;
  }

  function typing() {
    const row = bubble("bot", "");
    row.classList.add("typing");
    row.querySelector(".msg").innerHTML = "<i></i><i></i><i></i>"; // fixed markup, no user text
    return row;
  }

  function reply(text) {
    if (!translator) return bubble("bot", "Still loading, try again in a second.");
    const result = translator.translate(text);
    const plain = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
    const note = plain(result.output) === plain(text) ? "That's already plain English." : "";
    const show = () => addTools(bubble("bot", result.output, note), text, result);
    if (reduceMotion) return show();
    const dots = typing();
    setTimeout(() => { dots.remove(); show(); }, 450);
  }

  function send(text) {
    text = text.trim().slice(0, 1000);
    if (!text) return;
    if (chips) chips.remove();
    bubble("user", text);
    reply(text);
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    send(input.value);
    input.value = "";
    input.focus();
  });

  for (const s of SUGGESTIONS) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = s;
    b.onclick = () => send(s);
    chips.appendChild(b);
  }

  fetch("data.json", { cache: "no-cache" })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      translator = new Brainrot.Translator(data);
      lexicon = data.entries || null;
      const q = new URLSearchParams(location.search).get("q");
      if (q) send(q);
    })
    .catch(() => bubble("bot", "Couldn't load the dictionary. Refresh the page to try again."));
})();
