// Suggest-a-word page. Checks the word against the dictionary as you type, then opens a
// pre-filled GitHub issue so every suggestion is reviewed before it's added.
(function () {
  "use strict";
  const REPO = "Dinillll/brainrot-translator";
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const asked = (params.get("text") || "").slice(0, 300);
  const got = (params.get("got") || "").slice(0, 400);
  let translator = null;

  if (asked) {
    $("fromChat").hidden = false;
    $("askText").textContent = asked;
    $("gotText").textContent = got;
    $("example").value = asked;
    $("betterWrap").hidden = false;
    $("better").placeholder = "How should it read?";
  }

  function checkTerm() {
    const term = $("term").value.trim().toLowerCase();
    const out = $("check");
    out.textContent = "";
    out.className = "check";
    if (!term || !translator) return;
    const entry = translator.lookup(term);
    if (entry) {
      const meanings = entry.senses.filter((s) => !s.literal).map((s) => `"${s.replacement || "(left out)"}"`);
      out.textContent = meanings.length
        ? `Already known: the bot reads it as ${meanings.join(" or ")}. Suggest a better meaning if that's wrong.`
        : "Already known, as an everyday word.";
      out.classList.add("known");
    } else {
      out.textContent = "New to the bot. Thanks for teaching it!";
      out.classList.add("new");
    }
  }

  function previewExample() {
    const text = $("example").value.trim();
    $("preview").textContent = text && translator ? `Right now the bot says: ${translator.translate(text).output}` : "";
  }

  function issueUrl() {
    const term = $("term").value.trim();
    const q = new URLSearchParams({
      template: "slang-suggestion.yml",
      title: `Slang: ${term}`,
      term,
      meaning: $("meaning").value.trim(),
      example: $("example").value.trim(),
      bot_said: got,
      better: $("better").value.trim(),
    });
    for (const [k, v] of [...q.entries()]) if (!v) q.delete(k);
    return `https://github.com/${REPO}/issues/new?${q.toString()}`;
  }

  $("term").addEventListener("input", checkTerm);
  $("example").addEventListener("input", previewExample);
  $("suggest").addEventListener("submit", (e) => {
    e.preventDefault();
    if (!$("term").value.trim() || !$("meaning").value.trim()) return;
    const url = issueUrl();
    const w = window.open(url, "_blank", "noopener");
    if (!w) {
      // Pop-up blocked: show a plain link instead.
      const a = $("sendLink");
      a.href = url;
      a.hidden = false;
      a.focus();
    }
  });

  fetch("data.json", { cache: "no-cache" })
    .then((r) => r.json())
    .then((data) => {
      translator = new Brainrot.Translator(data);
      checkTerm();
      previewExample();
    })
    .catch(() => {});
})();
