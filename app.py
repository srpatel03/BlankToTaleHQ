"""BlankToTaleHQ — Fill-in-the-Blank Story Studio (Streamlit + Keyless Neural TTS)."""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
from datetime import datetime
import hmac
import html
import io
import json
import os
import random
import re
import string
import wave
from pathlib import Path
from typing import Any

import edge_tts
import streamlit as st

try:
    from google import genai
    from google.genai import types as genai_types

    GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]
    GENAI_AVAILABLE = False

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

DEFAULT_GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
KNOWN_GEMINI_TTS_FALLBACKS: tuple[str, ...] = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
)
MAX_VIP_PASSWORD_ATTEMPTS = 5
DEFAULT_VIP_MAX_READS = 15
ENGINE_FREE = "🆓 Free Neural Voices (edge-tts)"
ENGINE_VIP = "✨ VIP Gemini AI Voices"
SAFETY_STANDARD = "🛡️ Standard (Family-Friendly)"
SAFETY_RELAXED = "🎉 Relaxed (Adult Party Night)"
GEMINI_SAFETY_OPTIONS = [SAFETY_STANDARD, SAFETY_RELAXED]

GEMINI_VOICE_MAP: dict[str, str] = {
    "🎭 Puck — Playful & Energetic": "Puck",
    "🎙️ Kore — Crisp & Expressive": "Kore",
    "🎬 Charon — Deep & Dramatic": "Charon",
    "☀️ Aoede — Warm Storyteller": "Aoede",
    "🐺 Fenrir — Bold & Booming": "Fenrir",
    "💨 Zephyr — Bright & Breezy": "Zephyr",
    "🌟 Leda — Youthful & Lively": "Leda",
    "🎩 Orus — Confident & Theatrical": "Orus",
}

GEMINI_STYLE_MAP: dict[str, str] = {
    "🎭 Theatrical Storyteller": "Read like an enthusiastic, theatrical storybook narrator with lively comedic timing and expressive pauses.",
    "🎬 Epic Movie Trailer": "Read in a deep, dramatic, overly serious blockbuster movie trailer voice with suspenseful pauses.",
    "😂 Giggling Comedy Host": "Read with bright, playful energy and infectious amusement, emphasizing the silly words with comedic punch.",
    "🕵️ Whispering Mystery Detective": "Read like a hushed, conspiratorial noir detective sharing a hilarious top-secret case.",
    "📣 Excited Sports Announcer": "Read like an over-the-top live sports commentator calling the play-by-play of the century.",
    "👑 Royal Narrator": "Read with regal, grand, slightly pompous theatrical dignity that makes silly words even funnier.",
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


def _read_secret_value(key: str, default: Any = None) -> Any:
    """Safely read a key from st.secrets (without crashing if secrets.toml is absent) or env."""
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key, default)


def get_vip_config() -> dict[str, Any]:
    """Return server-side VIP Gemini TTS configuration from Streamlit Secrets or env vars."""
    api_key = str(_read_secret_value("GEMINI_API_KEY", "") or "").strip()

    passwords: list[str] = []
    pw_list = _read_secret_value("VIP_VOICE_PASSWORDS", None)
    if isinstance(pw_list, (list, tuple)):
        passwords.extend(str(p).strip() for p in pw_list if str(p).strip())
    single_pw = _read_secret_value("VIP_VOICE_PASSWORD", "")
    if isinstance(single_pw, str) and single_pw.strip():
        passwords.append(single_pw.strip())

    explicit_model = str(_read_secret_value("GEMINI_TTS_MODEL", "") or "").strip()
    model = explicit_model if explicit_model else DEFAULT_GEMINI_TTS_MODEL

    raw_max_reads = _read_secret_value("VIP_MAX_READS_PER_SESSION", DEFAULT_VIP_MAX_READS)
    try:
        max_reads = max(1, int(raw_max_reads))
    except (TypeError, ValueError):
        max_reads = DEFAULT_VIP_MAX_READS

    return {
        "configured": bool(GENAI_AVAILABLE and api_key and passwords),
        "api_key": api_key,
        "passwords": passwords,
        "model": model,
        "explicit_model": explicit_model,
        "max_reads": max_reads,
    }


def verify_vip_password(entered: str, valid_passwords: list[str]) -> bool:
    """Constant-time password check against configured VIP passphrases."""
    if not entered or not valid_passwords:
        return False
    matched = False
    for pw in valid_passwords:
        if hmac.compare_digest(entered, pw):
            matched = True
    return matched


def ensure_wav_bytes(audio_bytes: bytes, sample_rate: int = 24000) -> bytes:
    """Ensure audio bytes are wrapped in a valid RIFF/WAVE container."""
    if audio_bytes.startswith(b"RIFF") and b"WAVE" in audio_bytes[:16]:
        return audio_bytes
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)
    return buffer.getvalue()


def _create_gemini_client(api_key: str, api_version: str = "v1beta") -> Any:
    """Create a Gemini client (defaults to v1beta, required for speechConfig/speechMetadata & TTS models)."""
    return genai.Client(
        api_key=api_key,
        http_options=genai_types.HttpOptions(api_version=api_version),
    )


def _is_fatal_gemini_error(err_lower: str) -> bool:
    """Return True for errors where trying another model won't help (bad key, quota, network)."""
    fatal_markers = (
        "api_key_invalid",
        "api key not valid",
        "unauthenticated",
        "401",
        "429",
        "resource_exhausted",
        "quota",
        "billing",
    )
    return any(marker in err_lower for marker in fatal_markers)


def _is_retryable_model_error(err_lower: str) -> bool:
    """Return True when a Gemini model is retired, unavailable, or unsupported for this key."""
    markers = (
        "404",
        "not_found",
        "not found",
        "deprecated",
        "retired",
        "no longer available",
        "not supported",
        "permission_denied",
        "403",
        "invalid argument",
        "invalid_argument",
    )
    return any(marker in err_lower for marker in markers)


def _extract_audio_bytes(response: Any) -> bytes | None:
    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            data = getattr(inline, "data", None) if inline is not None else None
            if data:
                return bytes(data)
    return None


def _build_gemini_safety_settings(safety_mode: str) -> list[Any] | None:
    """Return Gemini SafetySetting list for Relaxed mode, or None for Google's default Standard mode."""
    if safety_mode != SAFETY_RELAXED or not GENAI_AVAILABLE or genai_types is None:
        return None
    categories = (
        genai_types.HarmCategory.HARM_CATEGORY_HARASSMENT,
        genai_types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
        genai_types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
        genai_types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
    )
    return [
        genai_types.SafetySetting(
            category=cat,
            threshold=genai_types.HarmBlockThreshold.BLOCK_NONE,
        )
        for cat in categories
    ]


def _extract_finish_reason(response: Any) -> str:
    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        reason = getattr(candidate, "finish_reason", None)
        if reason is not None:
            return str(reason)
    return ""


def synthesize_gemini_tts(
    text: str,
    voice_name: str,
    style_prompt: str,
    api_key: str,
    model: str = DEFAULT_GEMINI_TTS_MODEL,
    fallback_models: list[str] | None = None,
    safety_mode: str = SAFETY_STANDARD,
) -> tuple[bytes, str]:
    """Generate expressive WAV narration via Gemini TTS with automatic model failover.

    Returns (wav_bytes, used_model_id). API key stays strictly server-side and is redacted from errors.
    """
    if not GENAI_AVAILABLE or genai is None or genai_types is None:
        raise RuntimeError("The `google-genai` package is not installed in this environment.")

    candidates: list[str] = []
    for candidate in [model, *(fallback_models or []), *KNOWN_GEMINI_TTS_FALLBACKS]:
        cid = str(candidate or "").strip()
        if cid and cid not in candidates:
            candidates.append(cid)

    client = _create_gemini_client(api_key, api_version="v1beta")
    config_kwargs: dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "speech_config": genai_types.SpeechConfig(
            voice_config=genai_types.VoiceConfig(
                prebuilt_voice_config=genai_types.PrebuiltVoiceConfig(
                    voice_name=voice_name
                )
            )
        ),
    }
    safety_settings = _build_gemini_safety_settings(safety_mode)
    if safety_settings is not None:
        config_kwargs["safety_settings"] = safety_settings
    config = genai_types.GenerateContentConfig(**config_kwargs)
    prompt_fallback = f"{style_prompt}\n\n{text}" if style_prompt else text
    structured_contents: Any = (
        [
            genai_types.Content(
                role="user",
                parts=[
                    genai_types.Part(
                        text=text,
                        speech_metadata=genai_types.SpeechMetadata(style=style_prompt),
                    )
                ],
            )
        ]
        if style_prompt and hasattr(genai_types, "SpeechMetadata")
        else prompt_fallback
    )

    last_error = "No compatible Gemini TTS model returned audio."
    for candidate_model in candidates:
        try:
            try:
                response = client.models.generate_content(
                    model=candidate_model,
                    contents=structured_contents,
                    config=config,
                )
            except Exception as inner_exc:
                inner_lower = str(inner_exc).lower()
                if style_prompt and any(
                    tok in inner_lower for tok in ("speechmetadata", "unknown name", "cannot find field")
                ):
                    # Automatic fallback for older Gemini TTS models that reject speechMetadata
                    response = client.models.generate_content(
                        model=candidate_model,
                        contents=prompt_fallback,
                        config=config,
                    )
                else:
                    raise

            audio_data = _extract_audio_bytes(response)
            if audio_data:
                return ensure_wav_bytes(audio_data), candidate_model
            finish_reason = _extract_finish_reason(response)
            if "SAFETY" in finish_reason.upper():
                raise RuntimeError(
                    "Google's Gemini safety filter blocked this text. Try switching "
                    "Gemini Safety Filter to **Relaxed (Adult Party Night)** in "
                    "VIP Gemini Options, or use **Free Neural Voices (edge-tts)**."
                )
            last_error = f"Model `{candidate_model}` returned no audio data."
        except Exception as exc:
            err_text = str(exc)
            if api_key:
                err_text = err_text.replace(api_key, "[REDACTED]")
            err_lower = err_text.lower()
            last_error = err_text[:240]
            if _is_fatal_gemini_error(err_lower):
                raise RuntimeError(f"Gemini TTS request failed: {last_error}") from None
            if _is_retryable_model_error(err_lower):
                continue
            raise RuntimeError(f"Gemini TTS request failed: {last_error}") from None

    raise RuntimeError(
        f"None of the available Gemini TTS models succeeded ({', '.join(candidates[:4])}). "
        f"Last error: {last_error}"
    )


def _gemini_model_sort_key(model_info: dict[str, Any]) -> tuple[int, tuple[int, ...], int, int, str]:
    """Sort Gemini models semantically: TTS first, highest numeric version first, GA before preview."""
    mid = model_info["id"].lower()
    version_nums = tuple(int(n) for n in re.findall(r"\d+", mid)[:3])
    is_non_lite = 0 if "lite" in mid else 1
    is_ga = 0 if ("preview" in mid or "exp" in mid) else 1
    return (
        1 if model_info["is_tts"] else 0,
        version_nums,
        is_ga,
        is_non_lite,
        mid,
    )


def parse_gemini_model_list(raw_models: list[Any]) -> list[dict[str, Any]]:
    """Normalize and sort Gemini models returned by client.models.list() (TTS first, newest first)."""
    seen: set[str] = set()
    parsed: list[dict[str, Any]] = []
    for m in raw_models:
        raw_name = str(getattr(m, "name", "") or "").strip()
        model_id = raw_name.removeprefix("models/").strip()
        if not model_id or model_id in seen:
            continue

        display_name = str(getattr(m, "display_name", "") or model_id).strip()
        description = str(getattr(m, "description", "") or "").strip()
        actions = list(getattr(m, "supported_actions", None) or [])

        if actions and "generateContent" not in actions:
            continue
        if not actions and "gemini" not in model_id.lower():
            continue

        combined = f"{model_id} {display_name} {description}".lower()
        is_tts = "tts" in model_id.lower() or "tts" in display_name.lower() or "text-to-speech" in combined

        seen.add(model_id)
        parsed.append(
            {
                "id": model_id,
                "display_name": display_name,
                "description": description,
                "is_tts": is_tts,
            }
        )

    return sorted(parsed, key=_gemini_model_sort_key, reverse=True)


def fetch_available_gemini_models(api_key: str) -> list[dict[str, Any]]:
    """Query the Gemini API (v1beta with v1 fallback) for models enabled on this API key."""
    if not GENAI_AVAILABLE or genai is None:
        raise RuntimeError("The `google-genai` package is not installed in this environment.")
    last_err = ""
    for version in ("v1beta", "v1"):
        try:
            client = _create_gemini_client(api_key, api_version=version)
            raw_models = list(client.models.list())
            parsed = parse_gemini_model_list(raw_models)
            if parsed:
                return parsed
        except Exception as exc:
            err_text = str(exc)
            if api_key:
                err_text = err_text.replace(api_key, "[REDACTED]")
            last_err = err_text[:240]
    raise RuntimeError(f"Could not fetch Gemini models: {last_err or 'No compatible models returned.'}")


def get_active_gemini_model(vip_cfg: dict[str, Any]) -> str:
    """Return the active Gemini model ID (custom override > dropdown selection > config default)."""
    custom = str(st.session_state.get("vip_custom_model", "") or "").strip()
    if custom:
        return custom
    selected = str(st.session_state.get("vip_selected_model", "") or "").strip()
    if selected:
        return selected
    return vip_cfg["model"]


def ensure_vip_models_loaded(vip_cfg: dict[str, Any], force: bool = False) -> None:
    """Load available Gemini models once per unlocked session and auto-pick the newest live TTS model."""
    if not force and st.session_state.get("vip_models_loaded"):
        return
    try:
        models = fetch_available_gemini_models(vip_cfg["api_key"])
        st.session_state["vip_models_list"] = models
        st.session_state["vip_models_error"] = None
        model_ids = [m["id"] for m in models]
        tts_ids = [m["id"] for m in models if m["is_tts"]]
        current_selected = st.session_state.get("vip_selected_model", "")
        explicit_model = vip_cfg.get("explicit_model", "")

        if not current_selected or (force and current_selected not in model_ids):
            if explicit_model and explicit_model in model_ids:
                st.session_state["vip_selected_model"] = explicit_model
            elif tts_ids:
                st.session_state["vip_selected_model"] = tts_ids[0]
            elif model_ids:
                st.session_state["vip_selected_model"] = model_ids[0]
            else:
                st.session_state["vip_selected_model"] = vip_cfg["model"]
        elif current_selected not in model_ids and tts_ids:
            st.session_state["vip_selected_model"] = tts_ids[0]
    except Exception as exc:
        st.session_state["vip_models_list"] = []
        st.session_state["vip_models_error"] = str(exc)
        if not st.session_state.get("vip_selected_model"):
            st.session_state["vip_selected_model"] = vip_cfg["model"]
    finally:
        st.session_state["vip_models_loaded"] = True


def reset_vip_session() -> None:
    """Lock VIP mode and clear all VIP session-only model lists and test audio."""
    st.session_state["vip_unlocked"] = False
    st.session_state["tts_engine"] = ENGINE_FREE
    st.session_state["vip_models_list"] = []
    st.session_state["vip_models_loaded"] = False
    st.session_state["vip_models_error"] = None
    st.session_state["vip_test_audio"] = None
    st.session_state["vip_test_model"] = None
    st.session_state["vip_safety_mode"] = SAFETY_STANDARD
    clear_audio_state()


def render_vip_options_tab(vip_cfg: dict[str, Any]) -> None:
    """Render the password-gated VIP Gemini Model & Audio Options page."""
    st.markdown("### ⚙️ VIP Gemini Model & Audio Options")
    st.caption(
        "Models are discovered dynamically from your configured Gemini API key so you can "
        "switch to newer releases anytime without editing code or redeploying."
    )

    active_model = get_active_gemini_model(vip_cfg)
    models_list: list[dict[str, Any]] = st.session_state.get("vip_models_list", [])
    remaining_reads = max(0, vip_cfg["max_reads"] - st.session_state["vip_reads_used"])

    m_col1, m_col2, m_col3 = st.columns(3)
    with m_col1:
        st.metric("Active Gemini Model", active_model)
    with m_col2:
        st.metric("Models Discovered", len(models_list))
    with m_col3:
        st.metric("Session Reads Left", f"{remaining_reads} / {vip_cfg['max_reads']}")

    btn_col1, btn_col2, btn_col3 = st.columns([2.1, 2.2, 1.3])
    with btn_col1:
        if st.button("🔄 Refresh Models from Gemini API", use_container_width=True):
            with st.spinner("Querying Gemini API for available models..."):
                ensure_vip_models_loaded(vip_cfg, force=True)
            st.rerun()
    with btn_col2:
        if st.button("✨ Auto-Select Newest TTS Model", use_container_width=True):
            st.session_state["vip_custom_model"] = ""
            st.session_state["vip_selected_model"] = ""
            with st.spinner("Finding newest active TTS model on your API key..."):
                ensure_vip_models_loaded(vip_cfg, force=True)
            st.rerun()
    with btn_col3:
        if st.button("🔒 Lock VIP", key="lock_vip_options_btn", use_container_width=True):
            reset_vip_session()
            st.rerun()

    models_error = st.session_state.get("vip_models_error")
    if models_error:
        st.warning(
            f"{models_error} — You can still use the default model or enter a custom model ID below."
        )

    tts_only = st.checkbox(
        "🎙️ Show TTS-optimized models only",
        value=True,
        key="vip_tts_only",
    )

    filtered_models = [m for m in models_list if m["is_tts"]] if tts_only else list(models_list)
    model_meta = {m["id"]: m for m in models_list}
    option_ids = [m["id"] for m in filtered_models]

    # Ensure configured default and currently selected model stay selectable even on API error
    for fallback_id in (st.session_state.get("vip_selected_model", ""), vip_cfg["model"]):
        if fallback_id and fallback_id not in option_ids:
            option_ids.append(fallback_id)

    current_selected = st.session_state.get("vip_selected_model", "")
    if current_selected not in option_ids:
        current_selected = option_ids[0]
        st.session_state["vip_selected_model"] = current_selected

    # Keep widget state synced safely without passing value= alongside key=
    st.session_state.setdefault("vip_model_select", current_selected)
    if st.session_state["vip_model_select"] not in option_ids:
        st.session_state["vip_model_select"] = current_selected

    def _format_model_option(mid: str) -> str:
        info = model_meta.get(mid)
        if not info:
            return f"{mid} (configured fallback)"
        tag = "🎙️ TTS" if info["is_tts"] else "💬 General"
        if info["display_name"] and info["display_name"] != mid:
            return f"{mid} — {info['display_name']} [{tag}]"
        return f"{mid} [{tag}]"

    chosen_model = st.selectbox(
        "Select Gemini TTS Model",
        options=option_ids,
        format_func=_format_model_option,
        key="vip_model_select",
    )
    st.session_state["vip_selected_model"] = chosen_model

    st.text_input(
        "Custom model ID override (optional)",
        placeholder="e.g., gemini-4.0-flash-tts",
        help="If entered, this exact model ID overrides the dropdown above immediately.",
        key="vip_custom_model",
    )

    updated_active_model = get_active_gemini_model(vip_cfg)
    if updated_active_model != active_model:
        st.info(f"Using custom override model: **`{updated_active_model}`**")

    st.selectbox(
        "Gemini Safety Filter",
        options=GEMINI_SAFETY_OPTIONS,
        key="vip_safety_mode",
        help=(
            "Standard uses Google's default family-friendly filters. "
            "Relaxed lowers configurable filters (BLOCK_NONE) for casual adult party humor; "
            "Google's core non-configurable policies still apply."
        ),
    )
    current_safety_mode = st.session_state.get("vip_safety_mode", SAFETY_STANDARD)
    if current_safety_mode == SAFETY_RELAXED:
        st.caption(
            "🎉 **Relaxed** lowers configurable Gemini filters for casual profanity/edgy comedy. "
            "Google's core safety policies remain enforced server-side — use **edge-tts** for fully unfiltered reads."
        )
    else:
        st.caption(
            "🛡️ **Standard** uses Google's default family-friendly filters (recommended for kids & mixed groups)."
        )

    st.markdown("#### 🧪 Quick Model Check")
    if st.button(
        "🔊 Test Selected Model",
        type="primary",
        disabled=(remaining_reads <= 0),
    ):
        tts_fallbacks = [m["id"] for m in models_list if m["is_tts"]]
        try:
            with st.spinner(f"Testing `{updated_active_model}` with sample narration..."):
                sample_wav, used_model = synthesize_gemini_tts(
                    text="Hello from BlankToTaleHQ! Your selected Gemini voice model is ready for story time.",
                    voice_name="Puck",
                    style_prompt="Read warmly and cheerfully with clear pacing.",
                    api_key=vip_cfg["api_key"],
                    model=updated_active_model,
                    fallback_models=tts_fallbacks,
                    safety_mode=current_safety_mode,
                )
            st.session_state["vip_test_audio"] = sample_wav
            st.session_state["vip_test_model"] = used_model
            st.session_state["vip_reads_used"] += 1
            if used_model != updated_active_model:
                st.session_state["vip_selected_model"] = used_model
                st.session_state["vip_custom_model"] = ""
                st.info(f"Switched automatically to active Gemini TTS model: **`{used_model}`**")
            st.success(f"Sample audio generated cleanly with `{used_model}`!")
        except Exception as exc:
            st.error(f"Model test failed for `{updated_active_model}`: {exc}")

    if st.session_state.get("vip_test_audio"):
        st.caption(f"Latest test clip from `{st.session_state.get('vip_test_model')}`:")
        st.audio(st.session_state["vip_test_audio"], format="audio/wav")

    with st.expander(f"📋 All Available Models on This API Key ({len(models_list)})", expanded=False):
        if not models_list:
            st.caption("No model list loaded yet. Click **Refresh Models from Gemini API** above.")
        else:
            table_rows = [
                {
                    "Model ID": m["id"],
                    "Display Name": m["display_name"],
                    "TTS": "Yes" if m["is_tts"] else "No",
                    "Description": (m["description"][:120] + "…") if len(m["description"]) > 120 else m["description"],
                }
                for m in models_list
            ]
            st.dataframe(table_rows, use_container_width=True, hide_index=True)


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
        "audio_mime": "audio/mp3",
        "audio_ext": "mp3",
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
        "vip_unlocked": False,
        "vip_failed_attempts": 0,
        "vip_reads_used": 0,
        "tts_engine": ENGINE_FREE,
        "vip_selected_model": "",
        "vip_custom_model": "",
        "vip_models_list": [],
        "vip_models_loaded": False,
        "vip_models_error": None,
        "vip_test_audio": None,
        "vip_test_model": None,
        "vip_safety_mode": SAFETY_STANDARD,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def clear_audio_state() -> None:
    st.session_state["audio_bytes"] = None
    st.session_state["audio_story_id"] = None
    st.session_state["audio_signature"] = None
    st.session_state["audio_autoplay"] = False
    st.session_state["audio_mime"] = "audio/mp3"
    st.session_state["audio_ext"] = "mp3"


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

        vip_cfg = get_vip_config()
        if vip_cfg["configured"] and st.session_state["vip_unlocked"]:
            ensure_vip_models_loaded(vip_cfg)
        active_gemini_model = get_active_gemini_model(vip_cfg)

        if vip_cfg["configured"]:
            if st.session_state["vip_unlocked"]:
                remaining_reads = max(0, vip_cfg["max_reads"] - st.session_state["vip_reads_used"])
                with st.expander("✨ VIP Gemini Voices (Unlocked)", expanded=False):
                    st.caption(
                        f"Active model: `{active_gemini_model}`  \n"
                        f"Gemini AI reads left this session: **{remaining_reads} / {vip_cfg['max_reads']}**"
                    )
                    if st.button("🔒 Lock VIP", key="lock_vip_btn", use_container_width=True):
                        reset_vip_session()
                        st.rerun()
            else:
                with st.expander("🔐 VIP Gemini Voices", expanded=False):
                    st.caption(
                        "Have a VIP passcode? Unlock expressive Gemini AI studio narration "
                        "(API key stays strictly on the server)."
                    )
                    if st.session_state["vip_failed_attempts"] >= MAX_VIP_PASSWORD_ATTEMPTS:
                        st.warning(
                            "Too many incorrect passcodes this session. Please refresh to try again."
                        )
                    else:
                        with st.form(key="vip_unlock_form"):
                            entered_pw = st.text_input(
                                "Enter VIP passcode",
                                type="password",
                                key="vip_passcode_input",
                            )
                            unlock_clicked = st.form_submit_button(
                                "🔓 Unlock VIP Voices",
                                use_container_width=True,
                            )
                        if unlock_clicked:
                            if verify_vip_password(entered_pw, vip_cfg["passwords"]):
                                st.session_state["vip_unlocked"] = True
                                st.session_state["vip_failed_attempts"] = 0
                                st.session_state["tts_engine"] = ENGINE_VIP
                                clear_audio_state()
                                st.rerun()
                            else:
                                st.session_state["vip_failed_attempts"] += 1
                                left = max(
                                    0, MAX_VIP_PASSWORD_ATTEMPTS - st.session_state["vip_failed_attempts"]
                                )
                                st.error(f"Incorrect passcode. ({left} tries remaining)")
        else:
            with st.expander("✨ VIP Gemini Voices (Optional)", expanded=False):
                st.caption(
                    "Free neural voices work for everyone! To enable password-gated Gemini AI voices, "
                    "add `GEMINI_API_KEY` and `VIP_VOICE_PASSWORD` to `.streamlit/secrets.toml` "
                    "or Streamlit Cloud Secrets."
                )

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

    vip_active = bool(st.session_state.get("vip_unlocked") and vip_cfg["configured"])
    with contextlib.ExitStack() as layout_stack:
        if vip_active:
            studio_tab, options_tab = st.tabs(["📖 Story Studio", "⚙️ VIP Gemini Options"])
            with options_tab:
                render_vip_options_tab(vip_cfg)
            layout_stack.enter_context(studio_tab)
        active_gemini_model = get_active_gemini_model(vip_cfg)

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
                '<div class="narrator-header">🎧 Read Out Loud</div>',
                unsafe_allow_html=True,
            )

            vip_active = bool(st.session_state.get("vip_unlocked") and vip_cfg["configured"])
            if vip_active:
                active_engine = st.radio(
                    "Voice Engine",
                    options=[ENGINE_FREE, ENGINE_VIP],
                    horizontal=True,
                    key="tts_engine",
                    label_visibility="collapsed",
                )
            else:
                active_engine = ENGINE_FREE

            if vip_active and active_engine == ENGINE_VIP:
                remaining_reads = max(0, vip_cfg["max_reads"] - st.session_state["vip_reads_used"])
                g_col1, g_col2, g_col3 = st.columns([2.1, 2.1, 1.8])
                with g_col1:
                    gem_voice_label = st.selectbox(
                        "Gemini Studio Voice",
                        options=list(GEMINI_VOICE_MAP.keys()),
                        index=0,
                        key="gemini_voice_label",
                    )
                with g_col2:
                    gem_style_label = st.selectbox(
                        "Acting Style",
                        options=list(GEMINI_STYLE_MAP.keys()),
                        index=0,
                        key="gemini_style_label",
                    )
                with g_col3:
                    st.write("")
                    st.write("")
                    gem_read_clicked = st.button(
                        "🔊 Read Out Loud (Gemini)",
                        type="primary",
                        disabled=(remaining_reads <= 0),
                        use_container_width=True,
                    )

                custom_style = st.text_input(
                    "Custom acting direction (optional)",
                    placeholder="e.g., dramatic pirate captain, sleepy wizard, fast auctioneer...",
                    key="gemini_custom_style",
                ).strip()
                effective_style = custom_style if custom_style else GEMINI_STYLE_MAP[gem_style_label]
                gem_voice_id = GEMINI_VOICE_MAP[gem_voice_label]
                active_safety_mode = st.session_state.get("vip_safety_mode", SAFETY_STANDARD)
                current_signature = (
                    "gemini",
                    active_gemini_model,
                    active_safety_mode,
                    story_id,
                    gem_voice_id,
                    effective_style,
                    plain_story,
                )

                if remaining_reads <= 0:
                    st.warning(
                        "Session limit reached for VIP Gemini AI reads. Switch to Free Neural Voices "
                        "or refresh to keep playing!"
                    )
                else:
                    safety_short = "Relaxed" if active_safety_mode == SAFETY_RELAXED else "Standard"
                    st.caption(
                        f"✨ VIP Gemini AI unlocked &bull; Model: `{active_gemini_model}` &bull; "
                        f"Safety: **{safety_short}** &bull; "
                        f"**{remaining_reads} / {vip_cfg['max_reads']}** reads left this session"
                    )

                if gem_read_clicked:
                    narration_text = f"{story['title']}.\n\n{plain_story}"
                    tts_fallbacks = [
                        m["id"]
                        for m in st.session_state.get("vip_models_list", [])
                        if m["is_tts"]
                    ]
                    try:
                        with st.spinner(
                            f"Generating Gemini AI narration ({active_gemini_model}, {gem_voice_label})..."
                        ):
                            wav_bytes, used_model = synthesize_gemini_tts(
                                text=narration_text,
                                voice_name=gem_voice_id,
                                style_prompt=effective_style,
                                api_key=vip_cfg["api_key"],
                                model=active_gemini_model,
                                fallback_models=tts_fallbacks,
                                safety_mode=active_safety_mode,
                            )
                        if used_model != active_gemini_model:
                            st.session_state["vip_selected_model"] = used_model
                            st.info(
                                f"Switched automatically to active Gemini TTS model: **`{used_model}`**"
                            )
                        st.session_state["audio_bytes"] = wav_bytes
                        st.session_state["audio_mime"] = "audio/wav"
                        st.session_state["audio_ext"] = "wav"
                        st.session_state["audio_story_id"] = story_id
                        st.session_state["audio_signature"] = (
                            "gemini",
                            used_model,
                            active_safety_mode,
                            story_id,
                            gem_voice_id,
                            effective_style,
                            plain_story,
                        )
                        st.session_state["audio_autoplay"] = True
                        st.session_state["vip_reads_used"] += 1
                    except Exception as exc:
                        st.error(
                            f"Could not generate Gemini narration right now: {exc}. "
                            "You can always switch to Free Neural Voices!"
                        )
            else:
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
                current_signature = (
                    "edge",
                    story_id,
                    current_voice_id,
                    current_pitch,
                    current_rate,
                    plain_story,
                )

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
                        st.session_state["audio_mime"] = "audio/mp3"
                        st.session_state["audio_ext"] = "mp3"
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
            audio_mime = st.session_state.get("audio_mime", "audio/mp3")
            audio_ext = st.session_state.get("audio_ext", "mp3")
            dl_mime = "audio/wav" if audio_ext == "wav" else "audio/mpeg"
            if has_story_audio:
                autoplay_flag = bool(st.session_state.get("audio_autoplay", False))
                st.audio(
                    st.session_state["audio_bytes"],
                    format=audio_mime,
                    autoplay=autoplay_flag,
                )
                st.session_state["audio_autoplay"] = False
                if st.session_state.get("audio_signature") != current_signature:
                    st.caption(
                        "ℹ️ Narration settings changed — click **Read Out Loud** to regenerate audio."
                    )

            # Downloads & Play Another Story
            st.write("")
            act_col1, act_col2, act_col3 = st.columns(3)
            with act_col1:
                st.download_button(
                    label=f"⬇️ Download Audio (.{audio_ext})",
                    data=st.session_state["audio_bytes"] if has_story_audio else b"",
                    file_name=f"blanktotalehq_{story_id}.{audio_ext}",
                    mime=dl_mime,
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
