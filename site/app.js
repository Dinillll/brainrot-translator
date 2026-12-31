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

  function addTools(row, text, result) {
    const msg = row.querySelector(".msg");
    const lines = explain(result);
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
      const q = new URLSearchParams(location.search).get("q");
      if (q) send(q);
    })
    .catch(() => bubble("bot", "Couldn't load the dictionary. Refresh the page to try again."));
})();
