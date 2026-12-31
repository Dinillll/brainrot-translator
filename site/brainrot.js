/* Brainrot Translator, browser edition.
 *
 * A JavaScript port of the Python translator (brainrot/translator.py, grammar.py,
 * normalize.py and the meaning model). It reads site/data.json, which
 * scripts/build_site.py exports, so the two stay in step. tests/test_site.py checks
 * that both give the same output for every test message.
 *
 * Works in the browser (window.Brainrot) and in Node (require).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Brainrot = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const MAX_PHRASE = 6;
  // Same rule as the Python version: words in any script stay whole.
  const W = "[^\\s!-/:-@\\[-`{-~\\u2010-\\u206f\\u3000-\\u303f]";
  const TOKEN = new RegExp(`\u27e6\\d+\u27e7|${W}+(?:['/]${W}+)*/?|\\S`, "g");
  const PLACEHOLDER = /\u27e6(\d+)\u27e7/;
  const PLACEHOLDER_G = /\u27e6(\d+)\u27e7/g;
  const GROUP = /\\(\d)/g;
  const STRETCH = /([a-z])\1{2,}/gi;
  // Joiners only count inside emoji: Sinhala uses them inside ordinary words.
  const EMOJI = /(?:[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}](?:[\u{FE0F}\u{200D}]|[\u{1F3FB}-\u{1F3FF}])*)+/gu;
  const WORD = /[a-z0-9']+/g;
  const QUOTES = { "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u00b4": "'" };

  // ---------------------------------------------------------------- helpers
  const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\\/-]/g, "\\$&");
  const isAlpha = (s) => s.length > 0 && /^\p{L}+$/u.test(s);
  const isAlnumChar = (c) => /^[\p{L}\p{N}]$/u.test(c || "");
  const isUpperChar = (c) => !!c && c !== c.toLowerCase() && c === c.toUpperCase();
  const isUpperStr = (s) => s !== s.toLowerCase() && s === s.toUpperCase();
  const pySplit = (s) => s.split(/\s+/).filter(Boolean);
  const strip = (s, chars) => {
    let a = 0, b = s.length;
    while (a < b && chars.includes(s[a])) a++;
    while (b > a && chars.includes(s[b - 1])) b--;
    return s.slice(a, b);
  };
  const lastChar = (s) => s.slice(-1);
  const inPunct = (c, set) => set.includes(c); // c is never "" for non-empty words

  function words(text) {
    return text.toLowerCase().match(WORD) || [];
  }

  function normalizeKey(term) {
    return term.replace(/[\u2019\u2018]/g, "'").toLowerCase().trim().replace(/\s+/g, " ");
  }

  function squashVariants(word) {
    STRETCH.lastIndex = 0;
    if (!new RegExp(STRETCH.source, "i").test(word)) return [word];
    const two = word.replace(STRETCH, (m, c) => c + c);
    const one = word.replace(STRETCH, (m, c) => c);
    return [word, two, one];
  }

  // ---------------------------------------------------------------- grammar
  function makeGrammar(g) {
    const APOS = g.apostrophes;
    const RISKY = new Set(g.risky);
    const RISKY_NEXT = new Set(["be", "go", "do", "get", "have", "need", "love", "like", "rather", "say", "tell", "see"]);
    const LEAD = g.lead, TAIL = g.tail, VOC = g.vocatives;
    const PRON = new Set(g.pronoun_starts);
    const QSTARTS = g.question_starts;
    const YOURE = new Set(g.youre_next);
    const BE = g.be, BE_PLAIN = g.be_plain;
    const THIRD = new Set(g.third_person), PLURAL = new Set(g.plural);
    const SHORT = new Set(g.short_leads), CLAUSE = new Set(g.clause_starts);
    const NO_COMMA = new Set(g.no_comma_before);
    const ING_NOUNS = new Set(g.ing_nouns);
    const VOC_WORDS = new Set(g.voc_words), PERSONAL = new Set(g.personal);
    const ING_ADV = new Set(g.ing_adverbs), ING_NOT = new Set(g.ing_not_verbs);
    const isIng = (w) => w.endsWith("ing") && w.length > 4 && !ING_NOT.has(w);
    function startsClausePrev(out) {
      if (out.length < 2) return true;
      const before = out[out.length - 2];
      return inPunct(lastChar(before), ",.!?") ||
        ["and", "but", "because", "so", "if", "when"].includes(before.toLowerCase()) || VOC_WORDS.has(before.toLowerCase());
    }
    const VOC_FIRST = new Set(VOC.map((v) => v.split(" ")[0].toLowerCase()));
    const VOC_SORTED = VOC.slice().sort((a, b) => b.length - a.length);
    const AN_EXC = /^(uni|use|usu|one|once|eu|ur)/i;
    const AN_H = /^(hour|honest|honor|heir)/i;
    const INNER_Q = /^(?:\w+,? )?(?:because|but|and|so|like) (?:why|how|what|who) (?:is|are|do|does|did|was|were|would|can)\b/;
    const LEAD_SET = new Set(LEAD.concat(VOC).map((p) => p.toLowerCase()));
    const bySizeDesc = (arr) => arr.slice().sort((a, b) => b.length - a.length);
    const LEAD_SORTED = bySizeDesc(LEAD);
    const TAILVOC_SORTED = bySizeDesc(TAIL.concat(VOC));
    const tails = bySizeDesc(TAIL).map(escapeRe).join("|");
    const prons = bySizeDesc([...PRON]).map(escapeRe).join("|");
    const RUN_ON = new RegExp(`\\b(${tails})\\s+(?=(?:${prons})\\b)`, "gi");

    function fixApostrophes(ws) {
      return ws.map((w, i) => {
        const low = w.toLowerCase();
        const nxt = i + 1 < ws.length ? ws[i + 1].toLowerCase() : "";
        if (Object.prototype.hasOwnProperty.call(APOS, low) && (!RISKY.has(low) || RISKY_NEXT.has(nxt))) return APOS[low];
        return w;
      });
    }
    function fixYour(ws) {
      const out = ws.slice();
      for (let i = 0; i < out.length - 1; i++) {
        const nxt = strip(out[i + 1].toLowerCase(), ",.!?");
        if (out[i].toLowerCase() === "your" && (YOURE.has(nxt) || (nxt.endsWith("ing") && nxt.length > 4 && !ING_NOUNS.has(nxt)))) {
          out[i] = isUpperChar(out[i][0]) ? "You're" : "you're";
        }
      }
      return out;
    }
    function fixMissingBe(ws) {
      const out = [];
      ws.forEach((w, i) => {
        const low = w.toLowerCase();
        const nxt = i + 1 < ws.length ? ws[i + 1].toLowerCase() : "";
        const prev = out.length ? strip(out[out.length - 1].toLowerCase(), ",") : "";
        const startsClause = !out.length || inPunct(lastChar(out[out.length - 1]), ",.!?") ||
          ["and", "but", "cuz", "because", "so", "if", "when", "why", "how"].includes(prev) || VOC_WORDS.has(prev);
        const nxt2 = i + 2 < ws.length ? ws[i + 2].toLowerCase() : "";
        const ingNext = (isIng(nxt) || (ING_ADV.has(nxt) && isIng(nxt2))) && PERSONAL.has(low);
        if (Object.prototype.hasOwnProperty.call(BE, low) && (["so", "too", "not"].includes(nxt) || ingNext) && startsClause) {
          if (["why", "how", "where"].includes(prev)) { out.push(w); return; }
          const rep = BE[low];
          out.push(isUpperChar(w[0]) ? rep[0].toUpperCase() + rep.slice(1) : rep);
          return;
        }
        const prev2 = out.length > 1 ? out[out.length - 2].toLowerCase() : "";
        if (low === "be" && (Object.prototype.hasOwnProperty.call(BE_PLAIN, prev) || (prev === "all" && prev2 === "you")) &&
            !["", "able", "like"].includes(nxt)) {
          out.push(Object.prototype.hasOwnProperty.call(BE_PLAIN, prev) ? BE_PLAIN[prev] : "are", "always");
          return;
        }
        if (low === "been" && ["i", "you", "we", "they"].includes(prev) && startsClausePrev(out)) {
          out[out.length - 1] = out[out.length - 1] + "'ve";
          out.push(w);
          return;
        }
        out.push(w);
      });
      return out;
    }
    function fixAgreement(ws) {
      const out = ws.slice();
      for (let i = 1; i < out.length; i++) {
        const prev = out[i - 1].toLowerCase(), low = out[i].toLowerCase();
        if (low === "don't" && THIRD.has(prev)) out[i] = "doesn't";
        else if (low === "was" && PLURAL.has(prev)) out[i] = "were";
        else if (low === "is" && ["they", "we", "you"].includes(prev)) out[i] = "are";
        else if (low === "isn't" && ["they", "we", "you"].includes(prev)) out[i] = "aren't";
      }
      return out;
    }
    function fixSomeone(t) {
      return t.replace(/\b(?:a|an|the) (someone|something)\b/gi, "$1");
    }
    function commaAfterVocative(s, start) {
      const rest = s.slice(start);
      for (const voc of VOC_SORTED) {
        const m = new RegExp(`^(\\s*${escapeRe(voc)})\\s+(?![,.!?])(?=\\S)`, "i").exec(rest);
        if (m) return s.slice(0, start + m[1].length) + "," + s.slice(start + m[1].length);
      }
      return s;
    }
    function squashPunctuation(t) {
      t = t.replace(/([!?])\1+/g, "$1");
      t = t.replace(/\.{4,}/g, "...");
      return t.replace(/(?<!\.)\.\.(?!\.)/g, ".");
    }
    function fixArticles(ws) {
      const out = ws.slice();
      for (let i = 0; i < out.length - 1; i++) {
        const nxt = out[i + 1];
        if (!["a", "an"].includes(out[i].toLowerCase()) || !isAlpha(nxt.slice(0, 1))) continue;
        const vowel = ("aeiou".includes(nxt[0].toLowerCase()) && !AN_EXC.test(nxt)) || AN_H.test(nxt);
        const want = vowel ? "an" : "a";
        out[i] = isUpperChar(out[i][0]) ? want[0].toUpperCase() + want.slice(1) : want;
      }
      return out;
    }
    function dropRepeats(ws) {
      const out = [];
      for (const w of ws) {
        const bare = strip(w, ",.!?").toLowerCase();
        if (out.length && bare === strip(out[out.length - 1], ",.!?").toLowerCase() && isAlpha(bare) &&
            !["very", "so", "ha"].includes(bare)) {
          if (inPunct(lastChar(w), ",.!?") && !inPunct(lastChar(out[out.length - 1]), ",.!?")) out[out.length - 1] += lastChar(w);
          continue;
        }
        out.push(w);
      }
      return out;
    }
    function splitSentences(t) {
      return t.split(/(?<=[.!?])\s+|\n+/).map((p) => (p || "").trim()).filter(Boolean);
    }
    function breakRunOns(sentence) {
      const pieces = [];
      let last = 0;
      RUN_ON.lastIndex = 0;
      let m;
      while ((m = RUN_ON.exec(sentence)) !== null) {
        const end1 = m.index + m[1].length;
        const before = sentence.slice(last, end1).trim();
        if (pySplit(before).length > pySplit(m[1]).length) {
          pieces.push(before);
          last = m.index + m[0].length;
        }
      }
      pieces.push(sentence.slice(last).trim());
      return pieces.filter(Boolean);
    }
    function addCommas(sentence) {
      let s = sentence;
      for (const lead of LEAD_SORTED) {
        const m = new RegExp(`^(${escapeRe(lead)})\\s+(?![,.!?])(\\S+)`, "i").exec(s);
        const second = m ? strip(m[2].toLowerCase(), ",.!?") : "";
        if (m && ["hi", "hey", "hello"].includes(lead.toLowerCase()) && second === "there") break;
        if (m && SHORT.has(lead.toLowerCase()) && !CLAUSE.has(second) && !VOC_FIRST.has(second)) break;
        if (m) {
          s = s.slice(0, m[1].length) + "," + s.slice(m[1].length);
          s = commaAfterVocative(s, m[1].length + 1);
          break;
        }
      }
      for (const tail of TAILVOC_SORTED) {
        const m = new RegExp(`(?<![,])\\s+(${escapeRe(tail)})\\s*([.!?]*)$`, "i").exec(s);
        const before = m ? pySplit(s.slice(0, m.index)) : [];
        const lastWord = before.length ? before[before.length - 1].toLowerCase() : "";
        if (m && before.length >= 2 && !NO_COMMA.has(lastWord) &&
            !(VOC.includes(tail) && /(ing|ed)$/.test(lastWord))) {
          s = s.slice(0, m.index) + ", " + m[1] + m[2];
          break;
        }
      }
      return s;
    }
    function startsWithQ(low) {
      return QSTARTS.some((q) => low.startsWith(q));
    }
    function isQuestion(sentence) {
      const low = sentence.toLowerCase();
      if (startsWithQ(low) || INNER_Q.test(low)) return true;
      let parts = low.split(", ");
      while (parts.length > 1 && LEAD_SET.has(parts[0])) {
        parts = parts.slice(1);
        if (startsWithQ(parts.join(", "))) return true;
      }
      return false;
    }
    function finish(sentence) {
      let s = strip(sentence, " ,");
      if (!s) return s;
      s = s[0].toUpperCase() + s.slice(1);
      if (!".!?)".includes(lastChar(s))) s += isQuestion(s) ? "?" : ".";
      return s;
    }
    function tidySpacing(t) {
      t = t.replace(/\s+([,.!?;:])/g, "$1");
      t = t.replace(/(\w)\s+('(?:s|re|ve|ll|d|m))\b/g, "$1$2");
      t = t.replace(/(\d)\s+%/g, "$1%");
      t = t.replace(/([,;:])(?=\S)/g, "$1 ");
      t = t.replace(/,\s*,/g, ",");
      t = t.replace(/\(\s+/g, "(");
      t = t.replace(/\s+\)/g, ")");
      return t.replace(/[ \t]+/g, " ").trim();
    }
    function polish(ws) {
      ws = pySplit(ws.filter(Boolean).join(" "));
      ws = fixApostrophes(dropRepeats(ws));
      ws = fixAgreement(fixMissingBe(fixArticles(fixYour(ws))));
      const text = fixSomeone(squashPunctuation(tidySpacing(ws.join(" "))));
      const sentences = [];
      for (const chunk of splitSentences(text)) {
        for (const piece of breakRunOns(chunk)) sentences.push(finish(addCommas(piece)));
      }
      return sentences.filter(Boolean).join(" ");
    }
    return { polish };
  }

  // ---------------------------------------------------------------- meaning model
  function makeSenseModel(m, stopwords) {
    const labelIndex = new Map(m.labels.map((l, i) => [l, i]));
    const slang = new Set(m.slang_vocab);
    const binary = m.intercept.length === 1;

    function features(term, sw) {
      const t = term.split(" ");
      const f = new Map();
      f.set(`term=${term}`, 1.0);
      let pos = null;
      for (let i = 0; i < sw.length; i++) {
        if (sw.slice(i, i + t.length).join("\u0000") === t.join("\u0000") && sw.slice(i, i + t.length).length === t.length) { pos = i; break; }
      }
      let end;
      if (pos === null) { pos = sw.length; end = sw.length; } else end = pos + t.length;
      for (const k of [1, 2, 3]) {
        const left = pos - k >= 0 ? sw[pos - k] : "<s>";
        const right = end + k - 1 < sw.length ? sw[end + k - 1] : "</s>";
        f.set(`${term}|L${k}=${left}`, 1.0);
        f.set(`${term}|R${k}=${right}`, 1.0);
        f.set(`L${k}=${left}`, 0.5);
        f.set(`R${k}=${right}`, 0.5);
      }
      for (const w of sw) {
        if (t.includes(w) || stopwords.has(w)) continue;
        f.set(`${term}|ctx=${w}`, 1.0);
        f.set(`ctx=${w}`, 0.3);
      }
      f.set(`${term}|len=${Math.min(sw.length, 8)}`, 1.0);
      f.set(`len=${Math.min(sw.length, 8)}`, 0.5);
      const others = sw.filter((w) => slang.has(w) && !t.includes(w));
      if (others.length) f.set("other_slang", Math.min(others.length, 3) / 3);
      return f;
    }

    function proba(f) {
      const n = m.intercept.length;
      const scores = m.intercept.slice();
      for (const [name, value] of f) {
        const w = m.weights[name];
        if (!w) continue;
        for (let r = 0; r < n; r++) scores[r] += w[r] * value;
      }
      if (binary) {
        const p1 = 1 / (1 + Math.exp(-scores[0]));
        return [1 - p1, p1];
      }
      const mx = Math.max(...scores);
      const ex = scores.map((s) => Math.exp(s - mx));
      const sum = ex.reduce((a, b) => a + b, 0);
      return ex.map((e) => e / sum);
    }

    function senseLabel(term, sense, names) {
      if (names.has("literal") && names.size === 2) return sense === "literal" ? "literal" : "slang";
      return `${term}::${sense}`;
    }

    function resolve(entry, context) {
      if (entry.senses.length < 2) return [entry.senses[0], 1.0];
      const probs = proba(features(entry.term, context));
      const names = new Set(entry.senses.map((s) => s.sense));
      const known = [];
      for (const s of entry.senses) {
        const idx = labelIndex.get(senseLabel(entry.term, s.sense, names));
        if (idx !== undefined) known.push([probs[idx], s]);
      }
      if (!known.length) return [entry.senses[0], 0.5];
      const total = known.reduce((a, [p]) => a + p, 0) || 1.0;
      let best = known[0];
      for (const ps of known) if (ps[0] > best[0]) best = ps;
      return [best[1], best[0] / total];
    }
    return { resolve };
  }

  // ---------------------------------------------------------------- translator
  class Translator {
    constructor(data) {
      this.data = data;
      this.emoji = data.emoji; // [emoji, meaning], longest first
      this.emojiMap = new Map(data.emoji);
      this.templates = data.templates.map(([p, r, note]) => ({ pattern: new RegExp(p, "gi"), replacement: r, note }));
      this.common = new Map(data.common.map((w, i) => [w, i]));
      this.stopwords = new Set(data.stopwords);
      this.grammar = makeGrammar(data.grammar);
      this.model = makeSenseModel(data.sense_model, this.stopwords);
      this.learned = {};
      this.meme = { words: new Set(data.meme.words), filler: new Set(data.meme.filler), text: data.meme.text };
      this.reload();
    }

    reload() {
      this.entries = new Map();
      const add = (term, rows) => {
        this.entries.set(term, {
          term,
          senses: rows.map(([sense, replacement, meaning, category]) =>
            ({ term, sense, replacement, meaning, category, literal: sense === "literal" })),
        });
      };
      for (const [term, rows] of Object.entries(this.data.entries)) add(term, rows);
      for (const [term, rows] of Object.entries(this.learned)) add(term, rows);
    }

    /** Teach a word in this browser only. */
    teach(term, replacement, meaning) {
      const key = normalizeKey(term);
      const existing = this.entries.get(key);
      let rows = [["main", replacement, meaning || replacement, "learned"]];
      if (existing) {
        rows = existing.senses.map((s) =>
          s.literal ? [s.sense, s.replacement, s.meaning, s.category] : null).filter(Boolean);
        rows.splice(0, 0, [existing.senses.find((s) => !s.literal)?.sense || "main", replacement, meaning || replacement, "learned"]);
        if (rows.length > 2) rows = rows.slice(0, 2);
      }
      this.learned[key] = rows;
      this.reload();
    }

    lookup(key) {
      for (const v of squashVariants(key)) if (this.entries.has(v)) return this.entries.get(v);
      return null;
    }

    knownWord(word) {
      const found = squashVariants(word.toLowerCase()).filter((v) => this.common.has(v));
      if (!found.length) return null;
      return found.reduce((a, b) => (this.common.get(b) < this.common.get(a) ? b : a));
    }

    isUnknownSlang(tok, atStart) {
      if (!/^[A-Za-z]+$/.test(tok) || tok.length < 3) return false;
      if (isUpperChar(tok[0]) && !atStart) return false;
      if (this.knownWord(tok)) return false;
      return this.common.size > 0;
    }

    choose(entry, context) {
      if (entry.senses.length < 2) return [entry.senses[0], 1.0];
      return this.model.resolve(entry, context);
    }

    clean(text) {
      text = text.normalize("NFC").replace(/[\u2019\u2018\u201c\u201d\u00b4]/g, (c) => QUOTES[c]);
      const original = text;
      const runs = original.match(EMOJI) || [];
      const found = [];
      for (const [emo] of this.emoji) {
        if (text.includes(emo)) {
          found.push([original.indexOf(emo), emo]);
          text = text.split(emo).join(" ");
        }
      }
      text = text.replace(EMOJI, " ");
      found.sort((a, b) => a[0] - b[0]);
      return { text: text.replace(/[ \t]+/g, " ").trim(), emoji: found.map(([, e]) => e), runs };
    }

    noteTemplate(matched, replacement, groups, changes) {
      const original = pySplit(matched).join(" ");
      const said = pySplit(replacement.replace(/\\(\d)/g, (_, n) => groups[Number(n) - 1] || "")).join(" ");
      const entry = this.lookup(original.toLowerCase());
      const meaning = entry ? entry.senses[0].meaning : said;
      changes.push({ original, replacement: said, meaning, sense: "template", category: "template", confidence: 1.0 });
    }

    applyTemplates(text, protectedList, fired, changes) {
      const protect = (s) => {
        protectedList.push(s);
        return ` \u27e6${protectedList.length - 1}\u27e7 `;
      };
      for (const t of this.templates) {
        t.pattern.lastIndex = 0;
        const next = text.replace(t.pattern, (...args) => {
          const groups = args.slice(1, args.findIndex((a) => typeof a === "number"));
          const out = [];
          let last = 0;
          GROUP.lastIndex = 0;
          let g;
          while ((g = GROUP.exec(t.replacement)) !== null) {
            const literal = t.replacement.slice(last, g.index);
            if (literal.trim()) out.push(protect(literal.trim()));
            out.push(` ${groups[Number(g[1]) - 1] || ""} `);
            last = g.index + g[0].length;
          }
          const tail = t.replacement.slice(last);
          if (tail.trim()) out.push(protect(tail.trim()));
          if (changes) this.noteTemplate(args[0], t.replacement, groups, changes);
          return out.join("");
        });
        if (next !== text) {
          fired.push(t.note || t.pattern.source);
          text = next;
        }
      }
      return text;
    }

    translate(text) {
      const cleaned = this.clean(text);
      let body = cleaned.text;
      if (isUpperStr(body)) body = body.toLowerCase();
      const protectedList = [], fired = [], changes = [];
      body = this.applyTemplates(body, protectedList, fired, changes);
      const context = words(body.replace(PLACEHOLDER_G, " "));
      const tokens = body.match(TOKEN) || [];
      const out = [], unknown = [], trailing = [];
      let plainWords = 0;
      let i = 0;
      while (i < tokens.length) {
        const tok = tokens[i];
        const ph = tok.match(new RegExp(`^${PLACEHOLDER.source}$`));
        if (ph) { out.push(protectedList[Number(ph[1])]); i++; continue; }
        if (!isAlnumChar(tok[0])) { out.push(tok); i++; continue; }

        let match = null;
        for (let n = Math.min(MAX_PHRASE, tokens.length - i); n > 0; n--) {
          const span = tokens.slice(i, i + n);
          if (span.some((t) => !isAlnumChar(t[0]))) continue;
          const entry = this.lookup(span.map((t) => t.toLowerCase()).join(" "));
          if (entry) { match = [n, entry, span.join(" ")]; break; }
        }
        if (match) {
          const [n, entry, original] = match;
          const [sense, conf] = this.choose(entry, context);
          let replacement = sense.literal ? original : sense.replacement;
          if (sense.literal && sense.replacement.toLowerCase() === original.toLowerCase()) replacement = sense.replacement;
          if (!sense.literal) changes.push({ original, replacement, meaning: sense.meaning, sense: sense.sense, category: sense.category, confidence: Math.round(conf * 1000) / 1000 });
          if (sense.category === "tone") { if (replacement) trailing.push(replacement); }
          else if (replacement) out.push(replacement);
          i += n;
          continue;
        }
        if (!this.meme.filler.has(tok.toLowerCase())) plainWords++;
        const fixed = this.knownWord(tok);
        if (fixed && fixed !== tok.toLowerCase()) out.push(fixed);
        else {
          if (this.isUnknownSlang(tok, out.length === 0)) unknown.push(tok.toLowerCase());
          out.push(tok);
        }
        i++;
      }
      let output = this.grammar.polish(out);
      if (changes.length >= 2 && plainWords === 0 && !fired.length &&
          changes.every((c) => this.meme.words.has(c.original.toLowerCase()))) output = this.meme.text;
      const tone = [...new Set(trailing)];
      if (tone.length) output = (output + " " + tone.join(" ")).trim();
      if (cleaned.runs.length) output = (output + " " + cleaned.runs.join(" ")).trim();
      if (!output) output = text.trim();
      return { input: text, output, changes, unknown, emoji: cleaned.emoji, templates: fired };
    }

    /** Word-by-word gloss tagged with the slang term each word came from (for fixes). */
    gloss(text) {
      const toks = words(this.clean(text).text);
      const out = [];
      let i = 0;
      while (i < toks.length) {
        let matched = false;
        for (let n = Math.min(MAX_PHRASE, toks.length - i); n > 0; n--) {
          const entry = this.lookup(toks.slice(i, i + n).join(" "));
          if (entry) {
            const [sense] = this.choose(entry, toks);
            const rep = sense.literal ? entry.term : sense.replacement;
            const ws = words(rep);
            (ws.length ? ws : [""]).forEach((w) => out.push([w, entry.term]));
            i += n;
            matched = true;
            break;
          }
        }
        if (!matched) { out.push([this.knownWord(toks[i]) || toks[i], null]); i++; }
      }
      return out.filter(([w, o]) => w || o);
    }
  }

  return { Translator, words, normalizeKey };
});
