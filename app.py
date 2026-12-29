"""BlankToTaleHQ — Fill-in-the-Blank Story Studio (Streamlit + Keyless Neural TTS)."""

from __future__ import annotations

import asyncio
import concurrent.futures
from datetime import datetime
import html
import json
import random
import string
from pathlib import Path
from typing import Any

import edge_tts
import streamlit as st

st.set_page_config(
    page_title="BlankToTaleHQ",
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="expanded",
)

STORIES_DIR = Path(__file__).resolve().parent / "data" / "stories"

CANONICAL_CATEGORIES = [
    "Sci-Fi & Space",
    "Fantasy & Magic",
    "Everyday Chaos",
    "Mystery & Heist",
    "School & Workplace",
    "Outdoor Adventure",
    "Food & Cooking Disasters",
    "Holidays & Celebrations",
    "Pirates & Ocean",
    "Superheroes & Villains",
    "Time Travel & History",
    "Sports & Games",
    "Talking Pets & Animals",
    "Road Trips & Vacations",
]

LENGTH_TIERS: dict[str, tuple[int, int] | None] = {
    "All Lengths": None,
    "⚡ Quick Round (6–9 words)": (6, 9),
    "📖 Standard Tale (10–14 words)": (10, 14),
    "🏆 Epic Tale (15–20 words)": (15, 20),
}


def get_length_badge(blank_count: int) -> str:
    if blank_count <= 9:
        return "⚡ Quick Round"
    if blank_count <= 14:
        return "📖 Standard Tale"
    return "🏆 Epic Tale"

VOICE_MAP: dict[str, str] = {
    "🎭 Dramatic Storyteller (US)": "en-US-GuyNeural",
    "☀️ Cheerful Narrator (US)": "en-US-AriaNeural",
    "🎩 British Gentleman (UK)": "en-GB-OliverNeural",
    "👑 British Storyteller (UK)": "en-GB-HollieNeural",
    "⚡ Energetic Kid (US)": "en-US-AnaNeural",
    "🦘 Australian Explorer (AU)": "en-AU-WilliamMultilingualNeural",
    "🌊 Aussie Adventure Host (AU)": "en-AU-NatashaNeural",
    "🍀 Irish Folktale Voice (IE)": "en-IE-ConnorNeural",
    "🎙️ Expressive Indian Narrator (IN)": "en-IN-NeerjaExpressiveNeural",
    "📰 Smooth News Anchor (US)": "en-US-ChristopherNeural",
}

SPEED_MAP: dict[str, str] = {
    "0.5x": "-50%",
    "0.75x": "-25%",
    "1.0x": "+0%",
    "1.25x": "+25%",
    "1.5x": "+50%",
    "1.75x": "+75%",
    "2.0x": "+100%",
}

PITCH_MAP: dict[str, str] = {
    "🎬 Deep Movie Trailer (-15Hz)": "-15Hz",
    "🧛 Spooky Villain (-10Hz)": "-10Hz",
    "🎙️ Normal (0Hz)": "+0Hz",
    "🎈 Playful High (+12Hz)": "+12Hz",
    "🐿️ Silly Chipmunk (+25Hz)": "+25Hz",
}

# Ordered from most specific (multi-word/distinct) to most general.
SILLY_WORD_POOLS: list[tuple[tuple[str, ...], list[str]]] = [
    (
        ("plural noun",),
        [
            "waffles", "rubber ducks", "disco balls", "pickles", "spatulas",
            "tacos", "glitter bombs", "marshmallows", "sock puppets", "bananas",
            "traffic cones", "flamingos", "cupcakes", "lawn gnomes", "pineapples",
            "accordion cases", "jellybeans", "bubble machines",
        ],
    ),
    (
        ("past tense", "verb (past"),
        [
            "yeeted", "somersaulted", "moonwalked", "catapulted", "waddled",
            "boogie-boarded", "sneezed", "galloped", "juggled", "high-fived",
            "slithered", "tiptoed", "cartwheeled", "honked", "zapped",
        ],
    ),
    (
        ("-ing", "ing verb", "gerund"),
        [
            "yodeling", "tap-dancing", "breakdancing", "juggling", "speed-walking",
            "snorkeling", "kazoo-playing", "pogo-sticking", "hula-hooping",
            "napping", "squeaking", "moonwalking", "roller-skating", "karate-chopping",
        ],
    ),
    (
        ("body part",),
        [
            "left elbow", "kneecap", "eyebrow", "pinky toe", "belly button",
            "nose", "shin", "funny bone", "earlobe", "chin", "thumb", "ankle",
        ],
    ),
    (
        ("celebrity", "fictional", "character", "famous", "person"),
        [
            "Shrek", "Albert Einstein", "Darth Vader", "SpongeBob", "Gandalf",
            "Captain America", "Marie Curie", "Scooby-Doo", "Sherlock Holmes",
            "Elmo", "Willy Wonka", "Yoda", "Bob Ross", "Dolly Parton",
        ],
    ),
    (
        ("sound", "noise", "onomatopoeia"),
        [
            "kaboom", "squeak-honk", "boing", "sploosh", "kazoo-buzz",
            "whoosh", "plop", "clank-rattle", "bzzzzzt", "honk-honk",
            "kerplunk", "pffft", "ding-dong", "zoinks",
        ],
    ),
    (
        ("clothing", "garment", "outfit", "wear"),
        [
            "sequined cape", "neon tutu", "striped bathrobe", "crocs with socks",
            "polka-dot bowtie", "tin-foil hat", "oversized sombrero", "fuzzy slippers",
            "disco jumpsuit", "pirate vest", "flannel onesie", "sparkly poncho",
        ],
    ),
    (
        ("liquid", "drink", "beverage"),
        [
            "maple syrup", "pickle juice", "fizzy root beer", "melted ice cream",
            "neon lemonade", "hot gravy", "sparkling ketchup", "pancake batter",
            "chocolate milk", "blueberry smoothie", "bubble tea", "lime gelatin",
        ],
    ),
    (
        ("food", "snack", "dish", "meal", "dessert", "fruit", "vegetable"),
        [
            "cinnamon roll", "glittery taco", "soggy waffle", "spicy meatball",
            "giant pretzel", "cheesy nacho", "pickled donut", "pancake stack",
            "blueberry muffin", "avocado toast", "peanut-butter burrito", "jelly sandwich",
        ],
    ),
    (
        ("animal", "creature", "pet", "beast"),
        [
            "llama", "platypus", "chubby raccoon", "tuxedo penguin", "capybara",
            "dramatic goat", "disco flamingo", "sassy alpaca", "sleepy sloth",
            "turbo hamster", "tiny octopus", "grumpy pug", "dancing kangaroo",
        ],
    ),
    (
        ("job", "occupation", "profession", "title", "role"),
        [
            "balloon architect", "professional napper", "kazoo maestro",
            "pickle inspector", "rollercoaster tester", "cloud wrangler",
            "marshmallow engineer", "squirrel translator", "donut diplomat",
            "glitter strategist", "napkin sommelier", "bubble physicist",
        ],
    ),
    (
        ("place", "location", "setting", "room", "city", "country"),
        [
            "moon crater", "bouncy castle", "cheese museum", "haunted bowling alley",
            "donut factory", "upside-down treehouse", "secret pillow fort",
            "karaoke submarine", "giant ball pit", "volcano gift shop",
            "glow-in-the-dark arcade", "roller rink",
        ],
    ),
    (
        ("emotion", "feeling", "mood"),
        [
            "baffled", "ecstatic", "dramatic", "giddy", "mildly panicked",
            "triumphant", "suspicious", "overjoyed", "flabbergasted",
            "determined", "mischievous", "astonished",
        ],
    ),
    (
        ("exclamation", "interjection", "shout"),
        [
            "ZOINKS!", "Great galloping pickles!", "Hold my waffle!",
            "Bazinga!", "Sweet mother of pancakes!", "Whoa nelly!",
            "Jumping jellybeans!", "By the beard of Neptune!", "Yikes on bikes!",
            "Shiver me spatulas!", "Hot diggity dog!", "Kaboodle!",
        ],
    ),
    (
        ("number", "quantity", "amount"),
        [
            "42", "7", "99", "3.5", "1000", "13", "88", "27", "500", "17", "404", "64",
        ],
    ),
    (
        ("adverb",),
        [
            "frantically", "majestically", "awkwardly", "heroically", "suspiciously",
            "gracefully", "loudly", "dramatically", "wobbily", "cheerfully",
            "sneakily", "enthusiastically", "clumsily", "fiercely",
        ],
    ),
    (
        ("adjective", "color", "texture", "size"),
        [
            "slimy", "sparkly", "wobbly", "suspicious", "turbo-charged",
            "soggy", "flamboyant", "gigantic", "mysterious", "cheesy",
            "squishy", "majestic", "neon-pink", "cranky", "bouncy",
            "glittery", "fuzzy", "ludicrous",
        ],
    ),
    (
        ("verb", "action"),
        [
            "juggle", "yeet", "moonwalk", "honk", "serenade", "bonk",
            "teleport", "wiggle", "cartwheel", "catapult", "boogie",
            "yodel", "tickle", "bamboozle",
        ],
    ),
    (
        ("object", "item", "tool", "thing", "device", "vehicle"),
        [
            "golden plunger", "rubber chicken", "disco leaf blower", "lava lamp",
            "inflatable unicorn", "giant whisk", "squeaky kazoo", "velcro cape",
            "glitter cannon", "unicycle", "accordion", "bubble wand",
        ],
    ),
    (
        ("noun",),
        [
            "turnip", "trampoline", "kazoo", "hamster wheel", "trombone",
            "pancake", "pickle jar", "lawn chair", "pineapple", "scooter",
            "flamingo", "spatula", "toaster", "bubblewrap", "cactus",
        ],
    ),
]

DEFAULT_SILLY_POOL = [
    "bamboozle", "waffle-copter", "glitter-squid", "pickle", "kazoo",
    "sparkly", "flabbergasted", "pancake", "unicorn", "snickerdoodle",
]


def inject_css() -> None:
    st.markdown(
        """
        <style>
        .hero-container {
            padding: 1.25rem 1.6rem;
            border-radius: 16px;
            background: linear-gradient(135deg, rgba(251, 191, 36, 0.16), rgba(99, 102, 241, 0.14));
            border: 1px solid rgba(148, 163, 184, 0.35);
            margin-bottom: 1.2rem;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
        }
        .hero-title {
            font-size: 2.2rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0;
            line-height: 1.15;
        }
        .hero-subtitle {
            font-size: 1.05rem;
            opacity: 0.85;
            margin: 0.25rem 0 0 0;
        }
        .hero-credit {
            font-size: 0.88rem;
            opacity: 0.78;
            margin: 0.35rem 0 0 0;
            font-weight: 500;
        }
        .story-badge {
            display: inline-block;
            padding: 0.45rem 0.95rem;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.92rem;
            background: rgba(245, 158, 11, 0.22);
            border: 1px solid rgba(245, 158, 11, 0.55);
        }
        .meta-pill {
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
            margin-right: 0.4rem;
            background: rgba(99, 102, 241, 0.15);
            border: 1px solid rgba(99, 102, 241, 0.4);
        }
        .story-card {
            padding: 1.6rem 1.85rem;
            border-radius: 16px;
            border: 1px solid rgba(245, 158, 11, 0.45);
            background: linear-gradient(180deg, rgba(254, 243, 199, 0.22), rgba(255, 251, 235, 0.08));
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
            margin-top: 0.6rem;
            margin-bottom: 1.1rem;
        }
        .story-card-title {
            font-size: 1.55rem;
            font-weight: 800;
            margin: 0 0 0.9rem 0;
            padding-bottom: 0.6rem;
            border-bottom: 2px dashed rgba(245, 158, 11, 0.45);
        }
        .story-card p {
            font-size: 1.12rem;
            line-height: 1.78;
            margin: 0 0 1rem 0;
        }
        .story-card p:last-child {
            margin-bottom: 0;
        }
        .filled-word {
            font-weight: 800;
            padding: 0.08rem 0.36rem;
            border-radius: 6px;
            background-color: #fde68a;
            color: #1f2937;
            border-bottom: 2px solid #d97706;
            box-decoration-break: clone;
            -webkit-box-decoration-break: clone;
        }
        .narrator-header {
            font-size: 1.15rem;
            font-weight: 700;
            margin: 0.4rem 0 0.5rem 0;
        }
        .party-card {
            padding: 2rem 1.8rem;
            border-radius: 18px;
            text-align: center;
            border: 2px solid rgba(99, 102, 241, 0.45);
            background: linear-gradient(135deg, rgba(99, 102, 241, 0.14), rgba(251, 191, 36, 0.14));
            margin: 0.8rem 0 1rem 0;
        }
        .party-turn {
            display: inline-block;
            padding: 0.3rem 0.9rem;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.95rem;
            margin-bottom: 0.7rem;
            background: rgba(245, 158, 11, 0.24);
            border: 1px solid rgba(245, 158, 11, 0.6);
        }
        .party-label {
            font-size: 2rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0.2rem 0 0.45rem 0;
            line-height: 1.2;
        }
        .party-hint {
            font-size: 1.02rem;
            opacity: 0.82;
            margin: 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_stories_fingerprint() -> tuple[tuple[str, int, int], ...]:
    """Return sorted (filename, mtime_ns, size) for all JSON files in data/stories/."""
    if not STORIES_DIR.exists():
        return ()
    return tuple(
        (p.name, p.stat().st_mtime_ns, p.stat().st_size)
        for p in sorted(STORIES_DIR.glob("*.json"))
    )


@st.cache_data(show_spinner=False)
def load_stories(
    fingerprint: tuple[tuple[str, int, int], ...],
) -> list[dict[str, Any]]:
    """Discover and load all story JSON files in data/stories/ (auto-invalidates on disk changes)."""
    _ = fingerprint
    stories: list[dict[str, Any]] = []
    if not STORIES_DIR.exists():
        return stories
    for json_path in sorted(STORIES_DIR.glob("*.json")):
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception as exc:
            st.warning(f"Could not read story file `{json_path.name}`: {exc}")
            continue
        if isinstance(data, list):
            for entry in data:
                if isinstance(entry, dict) and {"id", "title", "category", "blanks", "template"}.issubset(entry):
                    stories.append(entry)
    return stories


def get_ordered_categories(stories: list[dict[str, Any]]) -> list[str]:
    found = {s["category"] for s in stories}
    ordered = [c for c in CANONICAL_CATEGORIES if c in found]
    extras = sorted(found - set(CANONICAL_CATEGORIES))
    return ordered + extras


def get_silly_word(label: str, used_words: set[str]) -> str:
    """Return a goofy family-friendly fallback word matching the blank's part of speech."""
    lower = label.lower()
    pool = DEFAULT_SILLY_POOL
    for keywords, candidates in SILLY_WORD_POOLS:
        if any(kw in lower for kw in keywords):
            pool = candidates
            break
    available = [w for w in pool if w.lower() not in used_words]
    choice = random.choice(available if available else pool)
    used_words.add(choice.lower())
    return choice


def render_story_plain(template: str, answers: dict[str, str]) -> str:
    """Safely substitute answers into template for plain-text export and TTS."""
    formatter = string.Formatter()
    parts: list[str] = []
    for literal, field_name, _format_spec, _conversion in formatter.parse(template):
        parts.append(literal)
        if field_name is not None:
            parts.append(answers.get(field_name, "").strip())
    return "".join(parts)


def render_story_html(title: str, template: str, answers: dict[str, str]) -> str:
    """Safely render completed story as HTML with escaped prose and bolded highlighted words."""
    formatter = string.Formatter()
    raw_paragraphs = template.split("\n\n")
    html_paragraphs: list[str] = []
    for para in raw_paragraphs:
        chunks: list[str] = []
        for literal, field_name, _format_spec, _conversion in formatter.parse(para):
            chunks.append(html.escape(literal))
            if field_name is not None:
                val = html.escape(answers.get(field_name, "").strip())
                chunks.append(f'<span class="filled-word">{val}</span>')
        html_paragraphs.append(f"<p>{''.join(chunks)}</p>")
    escaped_title = html.escape(title)
    return (
        '<div class="story-card">'
        f'<div class="story-card-title">{escaped_title}</div>'
        f"{''.join(html_paragraphs)}"
        "</div>"
    )


async def _synthesize_edge_tts(
    text: str, voice: str, rate: str, pitch: str = "+0Hz"
) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    audio_chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            audio_chunks.append(chunk["data"])
    return b"".join(audio_chunks)


def synthesize_speech(text: str, voice: str, rate: str, pitch: str = "+0Hz") -> bytes:
    """Thread-safe synchronous wrapper for edge-tts MP3 synthesis."""
    try:
        asyncio.get_running_loop()
        loop_running = True
    except RuntimeError:
        loop_running = False

    if loop_running:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            audio_bytes = executor.submit(
                lambda: asyncio.run(_synthesize_edge_tts(text, voice, rate, pitch))
            ).result()
    else:
        audio_bytes = asyncio.run(_synthesize_edge_tts(text, voice, rate, pitch))

    if not audio_bytes:
        raise RuntimeError("No audio data was returned by edge-tts. Please try again.")
    return audio_bytes


def init_state() -> None:
    defaults: dict[str, Any] = {
        "selected_story_id": None,
        "selector_version": 0,
        "submitted_story_id": None,
        "submitted_answers": {},
        "missing_keys": [],
        "audio_bytes": None,
        "audio_story_id": None,
        "audio_signature": None,
        "audio_autoplay": False,
        "known_blank_bounds": None,
        "favorite_ids": [],
        "played_ids": [],
        "played_history": [],
        "party_step": 0,
        "party_nonce": 0,
        "party_players": "",
        "play_mode": "📝 Classic Form",
        "draft_answers": {},
        "just_completed_story_id": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def clear_audio_state() -> None:
    st.session_state["audio_bytes"] = None
    st.session_state["audio_story_id"] = None
    st.session_state["audio_signature"] = None
    st.session_state["audio_autoplay"] = False


def get_story_draft(story_id: str) -> dict[str, str]:
    drafts: dict[str, dict[str, str]] = st.session_state.setdefault("draft_answers", {})
    return drafts.setdefault(story_id, {})


def clear_story_inputs(story: dict[str, Any]) -> None:
    story_id = story["id"]
    st.session_state.setdefault("draft_answers", {})[story_id] = {}
    for blank in story["blanks"]:
        widget_key = f"input_{story_id}_{blank['key']}"
        st.session_state[widget_key] = ""
    st.session_state["missing_keys"] = []
    st.session_state["party_step"] = 0
    st.session_state["party_nonce"] += 1


def record_played_story(story: dict[str, Any], answers: dict[str, str]) -> None:
    story_id = story["id"]
    played_ids: list[str] = st.session_state["played_ids"]
    if story_id not in played_ids:
        played_ids.append(story_id)

    entry = {
        "story_id": story_id,
        "title": story["title"],
        "category": story["category"],
        "answers": dict(answers),
        "played_at": datetime.now().strftime("%I:%M %p"),
    }
    history = [h for h in st.session_state["played_history"] if h["story_id"] != story_id]
    history.insert(0, entry)
    st.session_state["played_history"] = history[:25]


def switch_to_story(story: dict[str, Any], reset_inputs: bool = True) -> None:
    st.session_state["selected_story_id"] = story["id"]
    st.session_state["submitted_story_id"] = None
    st.session_state["submitted_answers"] = {}
    st.session_state["just_completed_story_id"] = None
    st.session_state["missing_keys"] = []
    st.session_state["party_step"] = 0
    st.session_state["party_nonce"] += 1
    clear_audio_state()
    if reset_inputs:
        clear_story_inputs(story)
    st.session_state["selector_version"] += 1


def pick_random_story(filtered: list[dict[str, Any]]) -> None:
    if not filtered:
        return
    current_id = st.session_state.get("selected_story_id")
    played_set = set(st.session_state.get("played_ids", []))
    if len(filtered) > 1:
        unplayed_pool = [s for s in filtered if s["id"] != current_id and s["id"] not in played_set]
        pool = unplayed_pool if unplayed_pool else [s for s in filtered if s["id"] != current_id]
    else:
        pool = filtered
    chosen = random.choice(pool)
    switch_to_story(chosen, reset_inputs=True)


def main() -> None:
    inject_css()
    init_state()

    stories = load_stories(get_stories_fingerprint())
    total_stories = len(stories)
    unique_story_count = len({s["id"] for s in stories})
    categories = get_ordered_categories(stories)

    # Hero Header
    st.markdown(
        f"""
        <div class="hero-container">
            <div>
                <div class="hero-title">📖 BlankToTaleHQ</div>
                <div class="hero-subtitle">Fill-in-the-Blank Story Studio &mdash; Keyless Neural Read Out Loud</div>
                <div class="hero-credit">Built by Sunny Patel, Senior Data Analyst</div>
            </div>
            <div class="story-badge">{total_stories} Stories Loaded</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not stories:
        st.error(
            "No story files found in `data/stories/`. Add valid category JSON files and refresh."
        )
        return

    # Sidebar Story Browser
    with st.sidebar:
        st.markdown("### 📚 Story Browser")
        search_query = st.text_input(
            "Search titles",
            value="",
            placeholder="e.g., dragon, heist, waffle...",
            key="filter_search",
        ).strip()

        category_options = ["All Categories"] + categories
        if st.session_state.get("filter_category") not in category_options:
            st.session_state["filter_category"] = "All Categories"
        selected_category = st.selectbox(
            "Category",
            options=category_options,
            key="filter_category",
        )

        selected_length = st.selectbox(
            "Story length",
            options=list(LENGTH_TIERS.keys()),
            index=0,
            key="filter_length",
        )
        tier_bounds = LENGTH_TIERS[selected_length]

        min_blanks = min(len(s["blanks"]) for s in stories)
        max_blanks = max(len(s["blanks"]) for s in stories)
        current_bounds = (min_blanks, max_blanks)
        prev_bounds = st.session_state.get("known_blank_bounds")
        if "filter_blanks" not in st.session_state:
            st.session_state["filter_blanks"] = current_bounds
        elif prev_bounds != current_bounds:
            existing_range = st.session_state["filter_blanks"]
            if prev_bounds is not None and tuple(existing_range) == tuple(prev_bounds):
                st.session_state["filter_blanks"] = current_bounds
            else:
                low = max(min_blanks, min(max_blanks, existing_range[0]))
                high = max(low, min(max_blanks, existing_range[1]))
                st.session_state["filter_blanks"] = (low, high)
        st.session_state["known_blank_bounds"] = current_bounds

        if min_blanks < max_blanks:
            blank_range = st.slider(
                "Words to fill in",
                min_value=min_blanks,
                max_value=max_blanks,
                step=1,
                key="filter_blanks",
            )
        else:
            blank_range = current_bounds

        favorites_only = st.checkbox(
            "⭐ Favorites only",
            value=False,
            key="filter_favorites_only",
        )
        hide_played = st.checkbox(
            "🙈 Hide played stories",
            value=False,
            key="filter_hide_played",
            on_change=lambda: st.session_state.__setitem__("just_completed_story_id", None),
        )

        fav_set = set(st.session_state.get("favorite_ids", []))
        played_set = set(st.session_state.get("played_ids", []))
        just_completed_id = st.session_state.get("just_completed_story_id")

        filtered_stories = [
            s
            for s in stories
            if (selected_category == "All Categories" or s["category"] == selected_category)
            and (not search_query or search_query.lower() in s["title"].lower())
            and (tier_bounds is None or tier_bounds[0] <= len(s["blanks"]) <= tier_bounds[1])
            and (blank_range[0] <= len(s["blanks"]) <= blank_range[1])
            and (not favorites_only or s["id"] in fav_set)
            and (not hide_played or s["id"] not in played_set or s["id"] == just_completed_id)
        ]

        st.caption(f"Showing **{len(filtered_stories)}** of **{total_stories}** stories")

        if filtered_stories:
            filtered_ids = [s["id"] for s in filtered_stories]
            if st.session_state["selected_story_id"] not in filtered_ids:
                switch_to_story(filtered_stories[0], reset_inputs=False)

            current_index = filtered_ids.index(st.session_state["selected_story_id"])
            story_by_id = {s["id"]: s for s in filtered_stories}

            def _format_story_option(sid: str) -> str:
                item = story_by_id[sid]
                prefix = ""
                if sid in fav_set:
                    prefix += "⭐ "
                if sid in played_set:
                    prefix += "✓ "
                base = f"{item['title']} ({len(item['blanks'])} words)"
                if selected_category == "All Categories":
                    base = f"[{item['category']}] {base}"
                return f"{prefix}{base}"

            selector_key = f"story_selector_{st.session_state['selector_version']}"
            chosen_id = st.selectbox(
                "Choose a story",
                options=filtered_ids,
                index=current_index,
                format_func=_format_story_option,
                key=selector_key,
            )

            if chosen_id != st.session_state["selected_story_id"]:
                st.session_state["selected_story_id"] = chosen_id
                st.session_state["submitted_story_id"] = None
                st.session_state["submitted_answers"] = {}
                st.session_state["missing_keys"] = []
                st.session_state["party_step"] = 0
                st.session_state["party_nonce"] += 1
                clear_audio_state()
                st.rerun()

        played_history: list[dict[str, Any]] = st.session_state.get("played_history", [])
        with st.expander(f"🕒 Played History ({len(played_history)})", expanded=False):
            if not played_history:
                st.caption("Complete a story to see your session history here.")
            else:
                all_story_by_id = {s["id"]: s for s in stories}
                for entry in played_history:
                    h_sid = entry["story_id"]
                    h_col1, h_col2 = st.columns([3.2, 1.3])
                    with h_col1:
                        st.caption(f"**{entry['title']}**  \n{entry['category']} • {entry['played_at']}")
                    with h_col2:
                        if st.button("Revisit", key=f"revisit_{h_sid}", use_container_width=True):
                            target = all_story_by_id.get(h_sid)
                            if target:
                                st.session_state["selected_story_id"] = h_sid
                                restored = dict(entry["answers"])
                                st.session_state.setdefault("draft_answers", {})[h_sid] = dict(restored)
                                for blank in target["blanks"]:
                                    bkey = blank["key"]
                                    st.session_state[f"input_{h_sid}_{bkey}"] = restored.get(bkey, "")
                                st.session_state["submitted_story_id"] = h_sid
                                st.session_state["submitted_answers"] = restored
                                st.session_state["missing_keys"] = []
                                st.session_state["party_step"] = 0
                                st.session_state["party_nonce"] += 1
                                st.session_state["selector_version"] += 1
                                clear_audio_state()
                                st.rerun()
                if st.button("🗑️ Clear History", key="clear_played_history", use_container_width=True):
                    st.session_state["played_ids"] = []
                    st.session_state["played_history"] = []
                    st.rerun()

        st.markdown("---")
        st.caption(
            f"**{len(categories)}** genres &bull; **{unique_story_count}** unique stories  \n"
            f"**{len(st.session_state['played_ids'])}** played &bull; "
            f"**{len(st.session_state['favorite_ids'])}** favorites  \n"
            "Zero API keys required for Read Out Loud narration.  \n"
            "Built by **Sunny Patel**, Senior Data Analyst"
        )

        if st.button(
            "🎲 Random Story",
            type="primary",
            use_container_width=True,
            disabled=not filtered_stories,
        ):
            pick_random_story(filtered_stories)
            st.rerun()

    if not filtered_stories:
        st.info(
            "No stories match your current filters. "
            "Try clearing the search box, unchecking **Favorites only** / **Hide played stories**, "
            "switching **Story length** to **All Lengths**, widening the **Words to fill in** slider, "
            "or choosing **All Categories**."
        )
        return

    story = next(s for s in filtered_stories if s["id"] == st.session_state["selected_story_id"])
    story_id = story["id"]
    blanks = story["blanks"]
    is_favorite = story_id in st.session_state["favorite_ids"]

    # Story Heading + Favorite toggle
    title_col, fav_col = st.columns([4.6, 1.4])
    with title_col:
        st.markdown(f"## {story['title']}")
    with fav_col:
        st.write("")
        fav_label = "🌟 Favorited" if is_favorite else "⭐ Favorite"
        if st.button(fav_label, key=f"toggle_fav_{story_id}", use_container_width=True):
            favs: list[str] = st.session_state["favorite_ids"]
            if is_favorite:
                st.session_state["favorite_ids"] = [fid for fid in favs if fid != story_id]
            else:
                favs.append(story_id)
            st.rerun()

    played_pill = (
        '<span class="meta-pill">✓ Played</span>'
        if story_id in st.session_state["played_ids"]
        else ""
    )
    st.markdown(
        f'<span class="meta-pill">🏷️ {html.escape(story["category"])}</span>'
        f'<span class="meta-pill">{html.escape(get_length_badge(len(blanks)))}</span>'
        f'<span class="meta-pill">✍️ {len(blanks)} Words</span>'
        f'<span class="meta-pill">🆔 {html.escape(story_id)}</span>'
        f"{played_pill}",
        unsafe_allow_html=True,
    )
    st.write("")

    # Initialize non-widget draft answers dict for this story
    draft = get_story_draft(story_id)

    # Play mode selector
    play_mode = st.radio(
        "Play Mode",
        options=["📝 Classic Form", "🎉 Pass-and-Play Party Mode"],
        horizontal=True,
        key="play_mode",
        label_visibility="collapsed",
    )

    if play_mode == "📝 Classic Form":
        # Seed Classic Form widget keys from persistent draft state
        for blank in blanks:
            bkey = blank["key"]
            st.session_state.setdefault(f"input_{story_id}_{bkey}", draft.get(bkey, ""))

        # Action bar above form
        top_col1, top_col2, top_col3 = st.columns([2, 1.3, 3.7])
        with top_col1:
            if st.button("🤪 Auto-Fill Silly Words", use_container_width=True):
                used: set[str] = set()
                for blank in blanks:
                    word = get_silly_word(blank["label"], used)
                    draft[blank["key"]] = word
                    st.session_state[f"input_{story_id}_{blank['key']}"] = word
                st.session_state["missing_keys"] = []
                st.rerun()
        with top_col2:
            if st.button("🧹 Clear Fields", use_container_width=True):
                clear_story_inputs(story)
                st.session_state["submitted_story_id"] = None
                st.session_state["submitted_answers"] = {}
                clear_audio_state()
                st.rerun()
        with top_col3:
            st.caption(
                "Fill in every blank below (without peeking at the story!) and click "
                "**Reveal My Story!** — or hit **Auto-Fill Silly Words** for an instant laugh."
            )

        # Dynamic 2-column form
        missing_set = set(st.session_state.get("missing_keys", []))
        with st.form(key=f"form_{story_id}"):
            col_left, col_right = st.columns(2)
            for idx, blank in enumerate(blanks, start=1):
                widget_key = f"input_{story_id}_{blank['key']}"
                target_col = col_left if (idx - 1) % 2 == 0 else col_right
                is_missing = blank["key"] in missing_set
                label_text = (
                    f"⚠️ {idx}. {blank['label']} (required)"
                    if is_missing
                    else f"{idx}. {blank['label']}"
                )
                with target_col:
                    st.text_input(
                        label=label_text,
                        placeholder=blank["hint"],
                        key=widget_key,
                    )

            submitted = st.form_submit_button(
                "✨ Reveal My Story!",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            answers: dict[str, str] = {}
            missing_keys: list[str] = []
            missing_labels: list[str] = []
            for idx, blank in enumerate(blanks, start=1):
                val = st.session_state.get(f"input_{story_id}_{blank['key']}", "").strip()
                draft[blank["key"]] = val
                if not val:
                    missing_keys.append(blank["key"])
                    missing_labels.append(f"{idx}. {blank['label']}")
                else:
                    answers[blank["key"]] = val

            if missing_keys:
                st.session_state["missing_keys"] = missing_keys
                st.error(
                    "Please fill in all blanks before revealing your story! Missing: "
                    + ", ".join(missing_labels)
                )
            else:
                previous_answers = st.session_state.get("submitted_answers", {})
                previous_sid = st.session_state.get("submitted_story_id")
                st.session_state["missing_keys"] = []
                st.session_state["submitted_story_id"] = story_id
                st.session_state["submitted_answers"] = answers
                st.session_state["just_completed_story_id"] = story_id
                record_played_story(story, answers)
                if previous_sid != story_id or previous_answers != answers:
                    clear_audio_state()
                st.rerun()
    else:
        # Pass-and-Play Party Mode
        party_players_raw = st.text_input(
            "Players (optional, comma-separated)",
            placeholder="e.g., Sunny, Alex, Maya",
            key="party_players",
        )
        players = [p.strip() for p in party_players_raw.split(",") if p.strip()]

        if st.session_state.get("submitted_story_id") == story_id:
            done_col1, done_col2 = st.columns([4, 1.8])
            with done_col1:
                st.success("🎉 All words are in! Read your hilarious creation below.")
            with done_col2:
                if st.button("✏️ Edit Words / Play Again", use_container_width=True):
                    st.session_state["submitted_story_id"] = None
                    st.session_state["submitted_answers"] = {}
                    st.session_state["party_step"] = 0
                    st.session_state["party_nonce"] += 1
                    clear_audio_state()
                    st.rerun()
        else:
            party_step = max(0, min(len(blanks) - 1, int(st.session_state.get("party_step", 0))))
            st.session_state["party_step"] = party_step
            current_blank = blanks[party_step]
            current_nonce = st.session_state.get("party_nonce", 0)
            is_final_step = party_step == len(blanks) - 1

            st.progress(
                (party_step + 1) / len(blanks),
                text=f"Word {party_step + 1} of {len(blanks)}",
            )

            turn_html = ""
            if players:
                current_player = players[party_step % len(players)]
                turn_html = f'<div class="party-turn">🎤 {html.escape(current_player)}\'s Turn!</div>'

            st.markdown(
                '<div class="party-card">'
                f"{turn_html}"
                f'<div class="party-label">{html.escape(current_blank["label"])}</div>'
                f'<div class="party-hint">{html.escape(current_blank["hint"])}</div>'
                "</div>",
                unsafe_allow_html=True,
            )

            party_input_key = f"party_input_{story_id}_{party_step}_{current_nonce}"
            saved_val = draft.get(current_blank["key"], "")
            st.session_state.setdefault(party_input_key, saved_val)

            with st.form(key=f"party_form_{story_id}_{party_step}_{current_nonce}"):
                st.text_input(
                    "Enter your word (no peeking!)",
                    placeholder=current_blank["hint"],
                    key=party_input_key,
                )
                submit_label = "✨ Reveal My Story!" if is_final_step else "Next Word ➡️"
                party_submitted = st.form_submit_button(
                    submit_label,
                    type="primary",
                    use_container_width=True,
                )

            if party_submitted:
                entered = st.session_state.get(party_input_key, "").strip()
                if not entered:
                    st.error("Please enter a word before passing the device!")
                else:
                    draft[current_blank["key"]] = entered
                    if not is_final_step:
                        st.session_state["party_step"] = party_step + 1
                        st.session_state["party_nonce"] += 1
                        st.rerun()
                    else:
                        answers = {}
                        first_missing_idx: int | None = None
                        for idx, blank in enumerate(blanks):
                            val = draft.get(blank["key"], "").strip()
                            if not val and first_missing_idx is None:
                                first_missing_idx = idx
                            answers[blank["key"]] = val
                        if first_missing_idx is not None:
                            st.session_state["party_step"] = first_missing_idx
                            st.session_state["party_nonce"] += 1
                            st.error(
                                f"Oops! Word {first_missing_idx + 1} ({blanks[first_missing_idx]['label']}) is still blank."
                            )
                            st.rerun()
                        else:
                            previous_answers = st.session_state.get("submitted_answers", {})
                            previous_sid = st.session_state.get("submitted_story_id")
                            st.session_state["missing_keys"] = []
                            st.session_state["submitted_story_id"] = story_id
                            st.session_state["submitted_answers"] = answers
                            st.session_state["just_completed_story_id"] = story_id
                            record_played_story(story, answers)
                            if previous_sid != story_id or previous_answers != answers:
                                clear_audio_state()
                            st.rerun()

            p_col1, p_col2, p_col3 = st.columns(3)
            with p_col1:
                if st.button(
                    "⬅️ Previous Word",
                    disabled=(party_step == 0),
                    use_container_width=True,
                ):
                    st.session_state["party_step"] = party_step - 1
                    st.session_state["party_nonce"] += 1
                    st.rerun()
            with p_col2:
                if st.button("🤪 Silly Word", use_container_width=True):
                    used_words = {
                        draft.get(b["key"], "").strip().lower()
                        for b in blanks
                        if draft.get(b["key"], "").strip()
                    }
                    draft[current_blank["key"]] = get_silly_word(
                        current_blank["label"], used_words
                    )
                    st.session_state["party_nonce"] += 1
                    st.rerun()
            with p_col3:
                if st.button("🔄 Restart Round", use_container_width=True):
                    clear_story_inputs(story)
                    st.session_state["submitted_story_id"] = None
                    st.session_state["submitted_answers"] = {}
                    clear_audio_state()
                    st.rerun()

    # Completed Story Reveal & Read Out Loud
    if st.session_state.get("submitted_story_id") == story_id:
        answers = st.session_state["submitted_answers"]
        plain_story = render_story_plain(story["template"], answers)
        html_story = render_story_html(story["title"], story["template"], answers)
        txt_export = (
            f"{story['title']}\n"
            f"Category: {story['category']} | BlankToTaleHQ\n"
            + "=" * 50
            + "\n\n"
            + plain_story
            + "\n"
        )

        st.markdown("---")
        st.markdown("### 🎉 Your Completed Story")
        st.markdown(html_story, unsafe_allow_html=True)

        # Narrator Controls
        st.markdown(
            '<div class="narrator-header">🎧 Read Out Loud (Keyless Neural Voices)</div>',
            unsafe_allow_html=True,
        )
        narr_col1, narr_col2, narr_col3, narr_col4 = st.columns([2.1, 1.7, 1.6, 1.6])
        with narr_col1:
            voice_label = st.selectbox(
                "Narrator Voice",
                options=list(VOICE_MAP.keys()),
                index=0,
                key="tts_voice_label",
            )
        with narr_col2:
            pitch_label = st.selectbox(
                "Voice Pitch / Style",
                options=list(PITCH_MAP.keys()),
                index=2,
                key="tts_pitch_label",
            )
        with narr_col3:
            speed_label = st.select_slider(
                "Playback Speed",
                options=list(SPEED_MAP.keys()),
                value="1.0x",
                key="tts_speed_label",
            )
        with narr_col4:
            st.write("")
            st.write("")
            read_clicked = st.button(
                "🔊 Read Story Out Loud",
                type="primary",
                use_container_width=True,
            )

        current_voice_id = VOICE_MAP[voice_label]
        current_pitch = PITCH_MAP[pitch_label]
        current_rate = SPEED_MAP[speed_label]
        current_signature = (story_id, current_voice_id, current_pitch, current_rate, plain_story)

        if read_clicked:
            narration_text = f"{story['title']}.\n\n{plain_story}"
            try:
                with st.spinner(
                    f"Generating neural narration ({voice_label}, {pitch_label}, {speed_label})..."
                ):
                    mp3_bytes = synthesize_speech(
                        text=narration_text,
                        voice=current_voice_id,
                        rate=current_rate,
                        pitch=current_pitch,
                    )
                st.session_state["audio_bytes"] = mp3_bytes
                st.session_state["audio_story_id"] = story_id
                st.session_state["audio_signature"] = current_signature
                st.session_state["audio_autoplay"] = True
            except Exception as exc:
                st.error(
                    f"Could not generate audio narration right now: {exc}. "
                    "Please check your internet connection and try again."
                )

        has_story_audio = (
            st.session_state.get("audio_story_id") == story_id
            and bool(st.session_state.get("audio_bytes"))
        )
        if has_story_audio:
            autoplay_flag = bool(st.session_state.get("audio_autoplay", False))
            st.audio(
                st.session_state["audio_bytes"],
                format="audio/mp3",
                autoplay=autoplay_flag,
            )
            st.session_state["audio_autoplay"] = False
            if st.session_state.get("audio_signature") != current_signature:
                st.caption(
                    "ℹ️ Voice, pitch, or speed changed — click **🔊 Read Story Out Loud** to regenerate audio."
                )

        # Downloads & Play Another Story
        st.write("")
        act_col1, act_col2, act_col3 = st.columns(3)
        with act_col1:
            st.download_button(
                label="⬇️ Download Audio (.mp3)",
                data=st.session_state["audio_bytes"] if has_story_audio else b"",
                file_name=f"blanktotalehq_{story_id}.mp3",
                mime="audio/mpeg",
                disabled=not has_story_audio,
                use_container_width=True,
            )
        with act_col2:
            st.download_button(
                label="📄 Download Story (.txt)",
                data=txt_export.encode("utf-8"),
                file_name=f"blanktotalehq_{story_id}.txt",
                mime="text/plain",
                use_container_width=True,
            )
        with act_col3:
            if st.button("🎲 Play Another Story", use_container_width=True):
                pick_random_story(filtered_stories)
                st.rerun()


if __name__ == "__main__":
    main()
