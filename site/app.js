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
    if (reduceMotion) return bubble("bot", result.output, note);
    const dots = typing();
    setTimeout(() => { dots.remove(); bubble("bot", result.output, note); }, 450);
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

  fetch("data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      translator = new Brainrot.Translator(data);
      const q = new URLSearchParams(location.search).get("q");
      if (q) send(q);
    })
    .catch(() => bubble("bot", "Couldn't load the dictionary. Refresh the page to try again."));
})();
