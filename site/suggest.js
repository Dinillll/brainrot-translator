// Suggest-a-word page. Checks the word against the dictionary as you type, then saves the
// suggestion to the database (Supabase, or the self-hosted Python app). Nothing goes into
// the translator until it has been reviewed.
(function () {
  "use strict";
  const CONFIG = window.BRAINROT_CONFIG || {};
  const RATE_KEY = "brainrot.suggest.times";
  const MAX_PER_HOUR = 10;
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

  function configured() {
    return !!((CONFIG.supabaseUrl && CONFIG.supabaseAnonKey) || CONFIG.apiUrl);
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

  function recentCount() {
    try {
      const hourAgo = Date.now() - 3600e3;
      return JSON.parse(localStorage.getItem(RATE_KEY) || "[]").filter((t) => t > hourAgo).length;
    } catch { return 0; }
  }
  function noteSent() {
    try {
      const hourAgo = Date.now() - 3600e3;
      const times = JSON.parse(localStorage.getItem(RATE_KEY) || "[]").filter((t) => t > hourAgo);
      times.push(Date.now());
      localStorage.setItem(RATE_KEY, JSON.stringify(times));
    } catch { /* storage blocked */ }
  }

  function payload() {
    const p = {
      term: $("term").value.trim().slice(0, 60),
      meaning: $("meaning").value.trim().slice(0, 200),
      example: $("example").value.trim().slice(0, 300) || null,
      bot_said: got || null,
      better: $("better").value.trim().slice(0, 400) || null,
    };
    return p;
  }

  async function save(p) {
    if (CONFIG.supabaseUrl && CONFIG.supabaseAnonKey) {
      const res = await fetch(`${CONFIG.supabaseUrl.replace(/\/$/, "")}/rest/v1/suggestions`, {
        method: "POST",
        headers: {
          apikey: CONFIG.supabaseAnonKey,
          Authorization: `Bearer ${CONFIG.supabaseAnonKey}`,
          "Content-Type": "application/json",
          Prefer: "return=minimal",
        },
        body: JSON.stringify(p),
      });
      if (!res.ok) throw new Error(`database said ${res.status}`);
      return;
    }
    const res = await fetch(`${CONFIG.apiUrl.replace(/\/$/, "")}/api/suggest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(p),
    });
    if (!res.ok) throw new Error(`server said ${res.status}`);
  }

  function status(text, kind) {
    const s = $("status");
    s.textContent = text;
    s.className = `status ${kind || ""}`;
  }

  $("term").addEventListener("input", checkTerm);
  $("example").addEventListener("input", previewExample);
  $("suggest").addEventListener("submit", async (e) => {
    e.preventDefault();
    const p = payload();
    if (!p.term || !p.meaning) return status("Add the word and what it means.", "error");
    if ($("website").value) return status("Thanks! Your suggestion was sent.", "ok"); // bots fill the hidden field
    if (!configured()) return status("Suggestions aren't switched on yet. Please try again later.", "error");
    if (recentCount() >= MAX_PER_HOUR) return status("Thanks for all the suggestions! Please wait a bit before sending more.", "error");
    const btn = $("send");
    btn.disabled = true;
    status("Sending…");
    try {
      await save(p);
      noteSent();
      status(`Thanks! "${p.term}" was sent and will be checked before it's added.`, "ok");
      for (const id of ["term", "meaning", "better"]) $(id).value = "";
      checkTerm();
    } catch {
      status("Couldn't send that just now. Check your connection and try again.", "error");
    } finally {
      btn.disabled = false;
    }
  });

  if (!configured()) $("hint").textContent = "Suggestions aren't switched on yet.";

  fetch("data.json")
    .then((r) => r.json())
    .then((data) => {
      translator = new Brainrot.Translator(data);
      checkTerm();
      previewExample();
    })
    .catch(() => {});
})();
