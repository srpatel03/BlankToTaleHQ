# 📖 BlankToTaleHQ

**Fill-in-the-Blank Story Studio — 350 Stories + Keyless Neural Read Out Loud**

![Stories](https://img.shields.io/badge/Stories-350-amber)
![Genres](https://img.shields.io/badge/Genres-14-indigo)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Streamlit](https://img.shields.io/badge/Built%20with-Streamlit-ff4b4b)
![API Keys](https://img.shields.io/badge/API%20Keys-Zero%20Required-brightgreen)

**BlankToTaleHQ** is a polished, family-friendly fill-in-the-blank story web app built with Python and Streamlit. It ships with **350 original, hilarious stories** across **14 genres** and **3 length tiers**, plus a built-in **Read Out Loud** neural narrator powered by `edge-tts` that requires **zero API keys**.

---

## ✨ Key Features

- **350 Original, Trademark-Clean Stories** across **14 genres** (`25` stories per genre) with zero boilerplate templates.
- **3 Length Tiers** for any group or mood:
  - ⚡ **Quick Round** (`6–9` words, `2–3` paragraphs) — **72** stories
  - 📖 **Standard Tale** (`10–14` words, `3–5` paragraphs) — **226** stories
  - 🏆 **Epic Tale** (`15–20` words, `4–6` paragraphs) — **52** stories
- **Interactive Story Browser Sidebar:**
  - Title search (`Search titles`) at the top
  - Genre dropdown (`All Categories` + all 14 genres)
  - `Story length` tier filter (`All Lengths`, Quick Round, Standard Tale, Epic Tale)
  - Auto-scaled `Words to fill in` range slider (`6–20`)
  - Word counts shown right inside the `Choose a story` selector
  - Live genre & unique story counts powered by automatic disk-change cache fingerprinting (drop in new JSON files and counts update automatically!)
  - `🎲 Random Story` button at the bottom of the sidebar
- **Dynamic 2-Column Form + Pass-and-Play Party Mode:**
  - **Classic Form:** part-of-speech labels with helpful `e.g., ...` placeholders, required-field validation, and 1-click `🤪 Auto-Fill Silly Words` + `🧹 Clear Fields`
  - **🎉 Pass-and-Play Party Mode:** one full-width prompt card at a time with a progress bar, optional rotating player names, Previous Word / Silly Word / Restart Round controls, and hidden previous answers until the big reveal
- **Played History & Favorites:**
  - Toggle `⭐ Favorite` / `🌟 Favorited` right beside any story title
  - Sidebar `⭐ Favorites only` and `🙈 Hide played stories` filters plus `⭐`/`✓` status markers in the story selector
  - Unplayed-first `🎲 Random Story` picks and a collapsible **Played History** panel with `Revisit` and `Clear History`
- **Styled Story Reveal Card:**
  - Safely HTML-escaped prose with every user-supplied word **bolded and visually highlighted**
  - Length-tier, category, word-count, ID, and played badges on every story header
- **Keyless Neural Read Out Loud (`edge-tts`):**
  - **10 English Neural Voice Personas** across 5 accents:
    - US: `Dramatic Storyteller`, `Cheerful Narrator`, `Energetic Kid`, `Smooth News Anchor`
    - UK: `British Gentleman`, `British Storyteller`
    - Australia: `Australian Explorer`, `Aussie Adventure Host`
    - Ireland: `Irish Folktale Voice`
    - India: `Expressive Indian Narrator`
  - **5 Voice Pitch / Style Presets:** Deep Movie Trailer (`-15Hz`), Spooky Villain (`-10Hz`), Normal (`0Hz`), Playful High (`+12Hz`), Silly Chipmunk (`+25Hz`)
  - **7 Playback Speeds:** `0.5x`, `0.75x`, `1.0x`, `1.25x`, `1.5x`, `1.75x`, `2.0x`
  - Plays directly inside the app via `st.audio` (stored in `st.session_state`)
- **Exports & Replay:**
  - `⬇️ Download Audio (.mp3)` (`blanktotalehq_<story_id>.mp3`)
  - `📄 Download Story (.txt)` (`blanktotalehq_<story_id>.txt`)
  - `🎲 Play Another Story` button for seamless back-to-back rounds

---

## 📚 Story Library (350 Stories)

| File | Category | Quick (6–9) | Standard (10–14) | Epic (15–20) | Total | Blanks Range |
|---|---|---:|---:|---:|---:|---:|
| `data/stories/everyday_chaos.json` | Everyday Chaos | 3 | 20 | 2 | 25 | 7–18 |
| `data/stories/fantasy_magic.json` | Fantasy & Magic | 3 | 20 | 2 | 25 | 6–19 |
| `data/stories/food_cooking_disasters.json` | Food & Cooking Disasters | 3 | 20 | 2 | 25 | 7–18 |
| `data/stories/holidays_celebrations.json` | Holidays & Celebrations | 3 | 20 | 2 | 25 | 7–19 |
| `data/stories/mystery_heist.json` | Mystery & Heist | 3 | 20 | 2 | 25 | 7–18 |
| `data/stories/outdoor_adventure.json` | Outdoor Adventure | 3 | 20 | 2 | 25 | 7–18 |
| `data/stories/pirates_ocean.json` | Pirates & Ocean | 8 | 11 | 6 | 25 | 6–20 |
| `data/stories/road_trips_vacations.json` | Road Trips & Vacations | 8 | 11 | 6 | 25 | 6–20 |
| `data/stories/school_workplace.json` | School & Workplace | 3 | 20 | 2 | 25 | 7–18 |
| `data/stories/sci_fi_space.json` | Sci-Fi & Space | 3 | 20 | 2 | 25 | 6–19 |
| `data/stories/sports_games.json` | Sports & Games | 8 | 11 | 6 | 25 | 6–20 |
| `data/stories/superheroes_villains.json` | Superheroes & Villains | 8 | 11 | 6 | 25 | 6–20 |
| `data/stories/talking_pets_animals.json` | Talking Pets & Animals | 8 | 11 | 6 | 25 | 6–20 |
| `data/stories/time_travel_history.json` | Time Travel & History | 8 | 11 | 6 | 25 | 7–20 |
| **TOTAL (14 files)** | **All Genres** | **72** | **226** | **52** | **350** | **6–20** |

---

## 🚀 Quickstart

### 1. Clone the repository
```bash
git clone https://github.com/srpatel03/BlankToTaleHQ.git
cd BlankToTaleHQ
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the app
```bash
streamlit run app.py
```

Open the local URL printed in your terminal (usually `http://localhost:8501`).

> **Note:** An active internet connection is only needed when clicking **Read Story Out Loud** (`edge-tts` streams neural narration without requiring any API keys or accounts).

---

## 🧪 Validation & Automated Testing

Validate the entire story library (Pydantic v2 schema, 6–20 blanks, 2–6 paragraphs, `{placeholder}` parity, global ID/title uniqueness, tier coverage, and trademark checks):

```bash
python scripts/validate_stories.py
```

Run the end-to-end Streamlit `AppTest` + live `edge-tts` suite:

```bash
python scripts/verify_app.py
```

---

## ➕ Adding More Stories or New Genres

`app.py` automatically discovers every `*.json` file in `data/stories/` and invalidates its cache when files change on disk (`filename`, `mtime_ns`, `size`). **No Python edits are required!**

1. Add a new JSON file in `data/stories/` (e.g., `data/stories/my_genre.json`) or append to an existing file.
2. Follow the story schema:

```json
[
  {
    "id": "mygenre_001",
    "title": "The Suspicious Pancake",
    "category": "My New Genre",
    "blanks": [
      { "key": "adj_1", "label": "Adjective", "hint": "e.g., slimy, majestic, wobbly" },
      { "key": "food_1", "label": "Food", "hint": "e.g., taco, waffle, turnip" }
    ],
    "template": "Paragraph 1 with {adj_1} details...\n\nParagraph 2 featuring {food_1}..."
  }
]
```

3. Run `python scripts/validate_stories.py` to confirm zero schema, placeholder, or duplicate-title errors.
4. Refresh your browser — the new stories, genre, counts, and word-count slider bounds appear automatically.

---

## 🔐 Optional: Password-Gated VIP Gemini AI Voices (No Database Needed)

BlankToTaleHQ stays **100% free and keyless** for everyone by default using `edge-tts`. If you want to unlock expressive **Gemini AI studio voices** (`google-genai`) for friends, family, or demos using your own Gemini API key — without ever exposing the key to users or setting up a SQL database — add two secrets to `.streamlit/secrets.toml` (template in `.streamlit/secrets.toml.example`) or **Streamlit Community Cloud → Settings → Secrets**:

```toml
GEMINI_API_KEY = "paste-your-gemini-api-key-here"
VIP_VOICE_PASSWORD = "choose-a-strong-passphrase"
# Or support multiple passphrases:
# VIP_VOICE_PASSWORDS = ["family-passphrase", "demo-passphrase"]
# Optional overrides:
# GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
# VIP_MAX_READS_PER_SESSION = 15
```

- **Server-side only:** Your API key never leaves Python/Streamlit and is redacted from any error messages.
- **Built-in guardrails:** Constant-time password check (`hmac.compare_digest`), 5-try session lockout, and a per-session read cap (default `15`). Set a hard monthly budget cap on your Google AI / Cloud billing dashboard for extra peace of mind.
- **8 Gemini Studio Voices + 6 Acting Styles** plus an optional **custom acting direction** prompt and `.wav` download when unlocked.
- **`⚙️ VIP Gemini Options` tab (when unlocked):** Auto-selects the newest live TTS model available on your Gemini API key (`client.models.list()`), automatically fails over across active models if one is retired or rejects `speechMetadata`, includes a **Standard (Family-Friendly)** / **Relaxed (Adult Party Night)** safety filter option, lets you set a custom model ID override, includes a one-click **Test Selected Model** audio check, and shows all discovered models — so you never have to redeploy when Google updates Gemini.

---

## 📁 Project Structure

```text
BlankToTaleHQ/
├── app.py                     # Main Streamlit application & edge-tts narrator
├── requirements.txt           # streamlit, edge-tts, pydantic
├── README.md                  # Project documentation
├── .gitignore                 # Ignore caches, venvs, and local clutter
├── data/
│   └── stories/               # 14 modular category JSON files (350 stories)
└── scripts/
    ├── validate_stories.py    # Pydantic v2 story library validator
    └── verify_app.py          # AppTest + live edge-tts integration test
```

---

## 👤 Author

**Sunny Patel**, Senior Data Analyst  
*Designed, directed, and tested by Sunny Patel with AI-assisted development and story generation.*
