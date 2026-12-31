# brainrot-translator

Turns Gen Z, Gen Alpha and brainrot slang, and short clipped texts, into proper sentences
that a millennial (or your parents) can read. Works on typed messages and voice notes, and
gets better as people correct it.

| You get | It says |
|---|---|
| no cap that fit is bussin fr she ate | Honestly, that outfit is really good, seriously. She did an amazing job. |
| bro thinks he's sigma 💀 | He thinks he's cool and independent. 💀 |
| brooooo wyd rn | Dude, what are you doing right now? |
| lowkey that rizzler is cooked 💀 | To be honest, that smooth talker is in big trouble. 💀 |
| skibidi toilet rizz ohio | That's just a string of meme words that doesn't actually mean anything. |
| y r u like this lol | Why are you like this? |
| why u so salty | Why are you so bitter? |
| this soup is salty | This soup is salty. |
| chat is this real | Everyone, is this actually happening? |
| not me crying at a cartoon | I can't believe I'm crying at a cartoon. |
| im tired af tbh | I'm extremely tired, to be honest. |
| messi is the goat | Messi is the greatest of all time. |

## Try it in the browser

`site/` is a plain chat bot that runs entirely in the browser: no server, no install,
nothing sent anywhere. Type a message, get plain English back. Open it with any static
file server:

```bash
python -m http.server --directory site 8080   # then open http://localhost:8080
```

It uses the same dictionary, templates, grammar repair and trained meaning model as the
Python app (exported by `scripts/build_site.py` into `site/data.json`). A test checks that
the browser version and the Python version give identical answers for about 250 messages,
so the two can't drift apart. Because it's plain static files, it can be hosted for free
(GitHub Pages, Netlify, Cloudflare Pages). Link to `?q=your+text` to open it with a message
already translated.

### Suggestions

Under every reply there's **Why?** (what each slang word meant) and **Suggest a fix**.
The suggest page (`site/suggest.html`) checks the word against the dictionary as you type
and shows what the bot says right now. Visitors need no account: suggestions are saved
to a database, and nothing reaches the translator until you approve it.

**Switching it on (free, about 5 minutes):**

1. Create a free project at supabase.com.
2. In the project, open SQL Editor, paste `supabase/schema.sql` and run it. This makes a
   `suggestions` table that visitors can add to but can't read, change or delete.
3. Under Project Settings > API, copy the Project URL and the `anon` public key into
   `site/config.js`. (The anon key is meant to be public. Never put the `service_role`
   key in the page.)

**Reviewing:** look at the table in Supabase, or from your computer:

```bash
export SUPABASE_URL=...  SUPABASE_SERVICE_KEY=...   # service key: keep it secret
python -m brainrot suggestions                 # list what's waiting
python -m brainrot suggestions --approve 12    # adds the word to data/lexicon.tsv
python -m brainrot suggestions --reject 13
python scripts/build_site.py                   # then commit, and the page has the new word
```

Running your own copy of the Python app instead? Put its address in `apiUrl` in
`site/config.js` and suggestions go to its SQLite database (`POST /api/suggest`).

## Quick start

```bash
pip install -r requirements.txt
python -m brainrot "no cap that fit is bussin fr"      # translate one message
python -m brainrot chat                                 # chat that learns from your fixes
python -m brainrot serve                                # web app on http://127.0.0.1:8000
```

The first run creates `data/brainrot.db` (SQLite) from the seed files and trains the two
models into `models/`, which takes a few seconds.

### Voice messages

```bash
pip install -r requirements-voice.txt      # faster-whisper, runs on your own machine
python -m brainrot voice note.opus         # WhatsApp .opus/.ogg, .m4a, .mp3, .wav, .webm
```

The web app has a 🎙️ button to record and a 📎 button to upload a voice note, and every
answer has 🔊 Read aloud. Speech is transcribed locally with Whisper, which is told to expect
slang words, and common mishearings are fixed afterwards ("riz" becomes "rizz", "dead ass"
becomes "deadass"; see `data/spoken_variants.tsv`). If faster-whisper isn't installed, the
page falls back to the browser's own speech recognition where the browser has it (Chrome,
Edge, Safari). Whisper downloads its model the first time (about 150 MB for `base`); pick
another size with `BRAINROT_WHISPER_MODEL=small`.

## How it works

```
text or voice ─▶ speech-to-text (Whisper) ─▶ clean up ("brooooo", quotes; emoji kept as typed)
   ─▶ sentence templates ("X af" → "extremely X", "it's giving", "not me ___ing")
   ─▶ phrase lookup in the database (longest match: "no cap" before "cap")
   ─▶ meaning model for two-meaning words (cap = lie or hat?)
   ─▶ grammar cleanup (I'm, a/an, commas, sentence breaks, ? or .)
   ─▶ plain sentences + a list of what each slang word meant
```

### The data

| File | What it is |
|---|---|
| `data/lexicon.tsv` | about 410 slang words and phrases, one row per meaning |
| `data/templates.tsv` | sentence patterns that need words moved around |
| `data/sense_examples.tsv` | about 290 labelled sentences for words with two meanings |
| `data/eval_set.tsv` | 70 messages with reference translations, for scoring |
| `data/spoken_variants.tsv` | slang that speech-to-text tends to misspell |
| `data/common_words.txt` | everyday English, for spotting slang it hasn't seen |

All of it is loaded into the SQLite database (and reloaded when the files change, without
touching anything people taught it), which also stores every translation, every
correction, and every new word learned. `python scripts/import_dataset.py file.csv` adds a
public slang dataset (any CSV with a word column and a meaning column).

### The models (scikit-learn)

1. **Meaning model** (`brainrot/models/sense_model.py`). Logistic regression over the words
   around a two-meaning word. "fire", "lit", "salty", "goat", "cooked" and the rest share
   one slang-vs-literal decision, so what it learns about one word helps the others. On
   held-out sentences it picks the right meaning **about 73% of the time vs 35% for
   always guessing the most common meaning** (5-fold cross-validation over 291 examples).
2. **Slang spotter** (`brainrot/models/detector.py`). Character n-grams on single words,
   trained on known slang against everyday English, to flag new slang ("rizzmaxxing") so
   the app can ask what it means. 95% accurate overall, but it's cautious and misses many
   slang words, so treat it as a hint. `python -m brainrot unknown` lists what it has seen.

`python -m brainrot train` retrains both and writes `models/training_report.json`.

### How it learns

- **Fix it**: correct a translation and the fix is lined up word by word against what the
  translator would have said. A new word is learned straight away. Changing the meaning of
  a word it already knows needs two matching fixes, so one odd correction can't spoil it.
- **Two-meaning words**: if the fix shows "cap" meant a hat, that sentence becomes a new
  training example and the meaning model retrains on the spot.
- **👍 Good**: the meanings it chose become training examples too.
- **Teach**: tell it a word directly (`python -m brainrot teach gyatt wow`, `/teach` in chat,
  or tap an unknown word in the web app).

### Scoring

```bash
python -m brainrot eval --show
```

Runs the 70 messages in `data/eval_set.tsv` and reports exact matches, word-level similarity
and how much slang was left untranslated. Today: 94% exact, 0.99 similarity, no slang left. Most of those
messages were written alongside the rules, so this is a check that nothing breaks rather
than a fair benchmark; the last ten were written before tuning and are the better guide
(they started at 2 of 10 exact and are now at 7 of 10). CI fails if the exact score drops below 85%.

## API

| Method | Path | Body |
|---|---|---|
| POST | `/api/translate` | `{"text": "..."}` |
| POST | `/api/voice` | multipart `file=@note.opus` |
| POST | `/api/correct` | `{"text", "corrected", "translation_id"}` |
| POST | `/api/confirm` | `{"text", "translation_id"}` |
| POST | `/api/teach` | `{"term", "meaning"}` |
| POST | `/api/train` | |
| POST | `/api/suggest` | `{"term", "meaning", "example", "better"}` (stored for review) |
| GET | `/api/lookup/{term}`, `/api/unknown`, `/api/stats` | |

## Quality testing

`python -m pytest` runs 103 tests, including:

- 1,500 random messages built from slang, emoji, punctuation, capitals and other scripts:
  no crashes, no stray spaces or punctuation, never an empty answer
- plain English passes through unchanged, and translating an answer a second time
  changes nothing
- Sinhala and Tamil words stay whole when mixed with slang
- a 2,000-character message translates in well under half a second
- the web API rejects oversized or empty input, stores odd text safely, and gives the
  right answers under 8 parallel requests
- the browser version matches the Python version, and `site/data.json` is up to date

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest -q
python scripts/build_wordlist.py   # rebuild data/common_words.txt
```

## Known rough edges

- Rule-based sentence repair is basic. Texts with no subject ("fanum taxed my fries")
  stay without one, dropped helper verbs are only partly restored ("he finna come" comes
  out as "he about to come"), and long run-on messages can come out choppy.
- Voice transcription was tested with sample audio files but not with a real Whisper model
  (the model couldn't be downloaded where this was built). Try a few real voice notes first.
- The meaning model has about 250 labelled sentences. It improves with every fix, but
  expect mistakes on unusual sentences.
- Slang changes fast. New words need teaching once; after that they're remembered.
