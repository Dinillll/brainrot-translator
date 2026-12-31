// Brainrot Translator: a plain chat bot. Everything runs in the browser.
(function () {
  "use strict";
  const chat = document.getElementById("chat");
  const form = document.getElementById("form");
  const input = document.getElementById("text");
  let translator = null;

  function say(text, who) {
    const div = document.createElement("div");
    div.className = `msg ${who}`;
    div.textContent = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
  }

  function answer(text) {
    if (!translator) return say("Still loading, try again in a second.", "bot");
    const result = translator.translate(text);
    const same = result.output.toLowerCase().replace(/[^a-z0-9]/g, "") === text.toLowerCase().replace(/[^a-z0-9]/g, "");
    say(same ? `${result.output}\n(That's already plain English.)` : result.output, "bot");
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    say(text, "user");
    answer(text);
  });

  fetch("data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      translator = new Brainrot.Translator(data);
      const q = new URLSearchParams(location.search).get("q");
      if (q) { say(q.slice(0, 1000), "user"); answer(q.slice(0, 1000)); }
      input.focus();
    })
    .catch(() => say("Couldn't load the dictionary. Refresh the page to try again.", "bot"));
})();
