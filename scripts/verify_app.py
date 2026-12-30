"""Automated end-to-end verification for BlankToTaleHQ using Streamlit AppTest + live edge-tts."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_PATH = str(ROOT_DIR / "app.py")

EXPECTED_CATEGORIES = [
    "All Categories",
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

EXPECTED_LENGTHS = [
    "All Lengths",
    "⚡ Quick Round (6–9 words)",
    "📖 Standard Tale (10–14 words)",
    "🏆 Epic Tale (15–20 words)",
]

EXPECTED_VOICES = [
    "🎭 Dramatic Storyteller (US)",
    "☀️ Cheerful Narrator (US)",
    "🎩 British Gentleman (UK)",
    "👑 British Storyteller (UK)",
    "⚡ Energetic Kid (US)",
    "🦘 Australian Explorer (AU)",
    "🌊 Aussie Adventure Host (AU)",
    "🍀 Irish Folktale Voice (IE)",
    "🎙️ Expressive Indian Narrator (IN)",
    "📰 Smooth News Anchor (US)",
]


def assert_no_errors(at: AppTest, step: str) -> None:
    if at.exception:
        msgs = [e.message for e in at.exception]
        raise AssertionError(f"[{step}] Unexpected exception(s): {msgs}")
    if at.error:
        msgs = [e.value for e in at.error]
        raise AssertionError(f"[{step}] Unexpected error banner(s): {msgs}")


def find_button(elements, label: str):
    for btn in elements:
        if btn.label == label:
            return btn
    available = [b.label for b in elements]
    raise AssertionError(f"Button {label!r} not found. Available buttons: {available}")


def parse_showing_count(at: AppTest) -> tuple[int, int]:
    captions = "\n".join(c.value for c in at.sidebar.caption)
    match = re.search(r"Showing \*\*(\d+)\*\* of \*\*(\d+)\*\* stories", captions)
    assert match, f"Could not parse filtered story count from captions: {captions!r}"
    return int(match.group(1)), int(match.group(2))


def main() -> int:
    print("Starting BlankToTaleHQ full-feature AppTest verification...")
    at = AppTest.from_file(APP_PATH, default_timeout=45)
    at.run()
    assert_no_errors(at, "initial load")

    # 1. Verify header branding, 350 Stories Loaded badge, and attribution
    all_md = "\n".join(m.value for m in at.markdown)
    assert "BlankToTaleHQ" in all_md, "Missing BlankToTaleHQ branding in header."
    assert "Fill-in-the-Blank Story Studio" in all_md, "Missing subtitle in header."
    assert "350 Stories Loaded" in all_md, "Missing '350 Stories Loaded' badge."
    assert "Built by Sunny Patel, Senior Data Analyst" in all_md, "Missing builder attribution."
    print("[PASS] 1. Branding, subtitle, '350 Stories Loaded' badge, and attribution rendered.")

    # 2. Verify all 14 genres & live footer stats + 14-file cache fingerprint
    cat_box = at.sidebar.selectbox(key="filter_category")
    assert list(cat_box.options) == EXPECTED_CATEGORIES, (
        f"Category options mismatch: {list(cat_box.options)}"
    )
    sidebar_footer = "\n".join(c.value for c in at.sidebar.caption)
    assert "**14** genres" in sidebar_footer and "**350** unique stories" in sidebar_footer, (
        f"Sidebar footer did not show live 14 genres / 350 unique stories: {sidebar_footer!r}"
    )
    sys.path.insert(0, str(ROOT_DIR))
    import app as btt_app
    fp = btt_app.get_stories_fingerprint()
    assert len(fp) == 14, f"Expected 14 files in stories fingerprint, got {len(fp)}"
    print("[PASS] 2. Sidebar lists all 14 genres, live stats footer, and 14-file cache fingerprint.")

    # 3. Verify Favorites toggle & filter
    fav_sid = at.session_state["selected_story_id"]
    find_button(at.button, "⭐ Favorite").click().run()
    assert_no_errors(at, "favorite story")
    assert fav_sid in at.session_state["favorite_ids"], "Story was not added to favorite_ids."
    assert any(b.label == "🌟 Favorited" for b in at.button), "Favorite button did not update label."

    at.sidebar.checkbox(key="filter_favorites_only").set_value(True).run()
    assert_no_errors(at, "filter favorites only")
    assert parse_showing_count(at) == (1, 350), f"Expected 1/350 favorites, got {parse_showing_count(at)}"
    at.sidebar.checkbox(key="filter_favorites_only").set_value(False).run()
    assert_no_errors(at, "disable favorites only")
    assert parse_showing_count(at) == (350, 350)
    print(f"[PASS] 3. Favorites toggle & filter work cleanly ({fav_sid} favorited -> 1/350 -> 350/350).")

    # 4. Verify Story Length filter tiers (Quick: 72, Standard: 226, Epic: 52)
    length_box = at.sidebar.selectbox(key="filter_length")
    assert list(length_box.options) == EXPECTED_LENGTHS
    length_box.set_value("⚡ Quick Round (6–9 words)").run()
    assert_no_errors(at, "filter Quick Round")
    assert parse_showing_count(at) == (72, 350)
    assert "⚡ Quick Round" in "\n".join(m.value for m in at.markdown)

    at.sidebar.selectbox(key="filter_length").set_value("🏆 Epic Tale (15–20 words)").run()
    assert_no_errors(at, "filter Epic Tale")
    assert parse_showing_count(at) == (52, 350)
    assert "🏆 Epic Tale" in "\n".join(m.value for m in at.markdown)

    at.sidebar.selectbox(key="filter_length").set_value("📖 Standard Tale (10–14 words)").run()
    assert_no_errors(at, "filter Standard Tale")
    assert parse_showing_count(at) == (226, 350)

    at.sidebar.selectbox(key="filter_length").set_value("All Lengths").run()
    assert_no_errors(at, "reset length filter")
    assert parse_showing_count(at) == (350, 350)
    print("[PASS] 4. Story length filter works cleanly (Quick: 72, Standard: 226, Epic: 52, All: 350).")

    # 5. Verify word-count slider spans 6..20 and filters accurately
    blanks_slider = at.sidebar.slider(key="filter_blanks")
    assert blanks_slider.min == 6 and blanks_slider.max == 20
    assert tuple(blanks_slider.value) == (6, 20)
    blanks_slider.set_value((6, 9)).run()
    assert parse_showing_count(at) == (72, 350)
    at.sidebar.slider(key="filter_blanks").set_value((15, 20)).run()
    assert parse_showing_count(at) == (52, 350)
    at.sidebar.slider(key="filter_blanks").set_value((6, 20)).run()
    assert parse_showing_count(at) == (350, 350)
    print("[PASS] 5. Word-count slider spans 6-20 and filters accurately.")

    # 6. Classic Form flow: new genre, random story, validation, auto-fill, reveal, played history
    at.sidebar.selectbox(key="filter_category").set_value("Pirates & Ocean").run()
    assert_no_errors(at, "filter Pirates & Ocean")
    assert parse_showing_count(at) == (25, 350)
    initial_story_id = at.session_state["selected_story_id"]

    find_button(at.sidebar.button, "🎲 Random Story").click().run()
    assert_no_errors(at, "random story click")
    random_story_id = at.session_state["selected_story_id"]
    assert random_story_id != initial_story_id

    find_button(at.button, "✨ Reveal My Story!").click().run()
    assert at.error and "Please fill in all blanks" in at.error[0].value

    find_button(at.button, "🤪 Auto-Fill Silly Words").click().run()
    assert_no_errors(at, "auto-fill silly words")
    filled_inputs = [
        ti for ti in at.text_input if ti.key and ti.key.startswith(f"input_{random_story_id}_")
    ]
    assert all(ti.value and ti.value.strip() for ti in filled_inputs)

    find_button(at.button, "✨ Reveal My Story!").click().run()
    assert_no_errors(at, "reveal completed story")
    assert at.session_state["submitted_story_id"] == random_story_id
    reveal_md = "\n".join(m.value for m in at.markdown)
    assert '<div class="story-card">' in reveal_md and '<span class="filled-word">' in reveal_md
    assert random_story_id in at.session_state["played_ids"]
    assert len(at.session_state["played_history"]) == 1
    print(f"[PASS] 6. Classic Form completed {random_story_id} and recorded in Played History.")

    # 7. Verify Hide played stories filter
    at.sidebar.selectbox(key="filter_category").set_value("All Categories").run()
    at.sidebar.checkbox(key="filter_hide_played").set_value(True).run()
    assert_no_errors(at, "hide played stories")
    assert parse_showing_count(at) == (349, 350), f"Expected 349/350 unplayed, got {parse_showing_count(at)}"
    at.sidebar.checkbox(key="filter_hide_played").set_value(False).run()
    assert parse_showing_count(at) == (350, 350)
    print("[PASS] 7. 'Hide played stories' filters out played story (349/350 -> 350/350).")

    # 8. Verify 10 expanded edge-tts voices & live MP3 synthesis on new accent voice
    # First revisit the completed story from sidebar Played History
    find_button(at.sidebar.button, "Revisit").click().run()
    assert_no_errors(at, "revisit played story")
    assert at.session_state["submitted_story_id"] == random_story_id

    voice_box = at.selectbox(key="tts_voice_label")
    assert list(voice_box.options) == EXPECTED_VOICES, (
        f"Voice options mismatch: {list(voice_box.options)}"
    )
    voice_box.set_value("🍀 Irish Folktale Voice (IE)").run()
    assert_no_errors(at, "select Irish Folktale Voice")

    pitch_box = at.selectbox(key="tts_pitch_label")
    assert list(pitch_box.options) == [
        "🎬 Deep Movie Trailer (-15Hz)",
        "🧛 Spooky Villain (-10Hz)",
        "🎙️ Normal (0Hz)",
        "🎈 Playful High (+12Hz)",
        "🐿️ Silly Chipmunk (+25Hz)",
    ], f"Unexpected pitch options: {list(pitch_box.options)}"
    pitch_box.set_value("🐿️ Silly Chipmunk (+25Hz)").run()
    assert_no_errors(at, "select Silly Chipmunk pitch")

    speed_slider = at.select_slider(key="tts_speed_label")
    assert list(speed_slider.options) == [
        "0.5x", "0.75x", "1.0x", "1.25x", "1.5x", "1.75x", "2.0x"
    ], f"Unexpected speed options: {list(speed_slider.options)}"
    speed_slider.set_value("2.0x").run()
    assert_no_errors(at, "select 2.0x speed")

    find_button(at.button, "🔊 Read Story Out Loud").click().run()
    assert_no_errors(at, "edge-tts Read Story Out Loud (IE, +25Hz, 2.0x)")
    audio_bytes = at.session_state["audio_bytes"]
    assert isinstance(audio_bytes, (bytes, bytearray)) and len(audio_bytes) > 1000
    is_mp3 = audio_bytes.startswith(b"ID3") or (
        audio_bytes[0] == 0xFF and (audio_bytes[1] & 0xE0) == 0xE0
    )
    assert is_mp3, f"Audio bytes do not have a valid MP3 header: {audio_bytes[:8]!r}"
    print(f"[PASS] 8. All 10 voices, 5 pitch styles, & 0.5x-2.0x speeds present; live IE +25Hz 2.0x synthesized valid MP3 ({len(audio_bytes):,} bytes).")

    # 9. Verify Pass-and-Play Party Mode on a Quick Round story
    at.sidebar.selectbox(key="filter_length").set_value("⚡ Quick Round (6–9 words)").run()
    at.sidebar.checkbox(key="filter_hide_played").set_value(True).run()
    assert_no_errors(at, "filter quick unplayed")
    find_button(at.sidebar.button, "🎲 Random Story").click().run()
    party_sid = at.session_state["selected_story_id"]

    at.radio(key="play_mode").set_value("🎉 Pass-and-Play Party Mode").run()
    assert_no_errors(at, "switch to party mode")
    at.text_input(key="party_players").set_value("Sunny, Alex").run()
    assert_no_errors(at, "set party players")

    # Step through each blank prompt until reveal
    steps_taken = 0
    while at.session_state["submitted_story_id"] != party_sid and steps_taken < 12:
        steps_taken += 1
        md_now = "\n".join(m.value for m in at.markdown)
        assert "party-card" in md_now, "Missing .party-card prompt in Party Mode."
        assert ("Sunny's Turn!" in md_now) or ("Alex's Turn!" in md_now), "Missing rotating player turn badge."

        # Fill the active party input
        party_inputs = [ti for ti in at.text_input if ti.key and ti.key.startswith(f"party_input_{party_sid}_")]
        assert len(party_inputs) == 1, (
            f"Expected 1 active party input for {party_sid} at step {steps_taken}, got {len(party_inputs)}; "
            f"selected={at.session_state['selected_story_id']} submitted={at.session_state['submitted_story_id']} "
            f"all_inputs={[t.key for t in at.text_input]} all_md_len={len(md_now)}"
        )
        party_inputs[0].set_value(f"silly{steps_taken}")

        # Submit Next Word or Reveal My Story!
        next_btns = [b for b in at.button if b.label in ("Next Word ➡️", "✨ Reveal My Story!")]
        assert len(next_btns) == 1, f"Expected 1 party submit button, got {[b.label for b in next_btns]}"
        next_btns[0].click().run()
        assert_no_errors(at, f"party step {steps_taken}")

    assert at.session_state["submitted_story_id"] == party_sid, "Party Mode did not reveal completed story."
    assert 6 <= steps_taken <= 9, f"Expected 6-9 party steps for Quick Round, took {steps_taken}."
    assert party_sid in at.session_state["played_ids"], "Party Mode story was not recorded in played_ids."
    assert len(at.session_state["played_history"]) == 2, "Party Mode story was not added to played_history."
    party_md = "\n".join(m.value for m in at.markdown)
    assert '<div class="story-card">' in party_md and '<span class="filled-word">' in party_md
    print(f"[PASS] 9. Pass-and-Play Party Mode completed {party_sid} in {steps_taken} turns and recorded history.")

    # 10. Clear History button & unmatched search empty-state
    find_button(at.sidebar.button, "🗑️ Clear History").click().run()
    assert_no_errors(at, "clear played history")
    assert at.session_state["played_ids"] == [] and at.session_state["played_history"] == []

    at.sidebar.text_input(key="filter_search").set_value("zzzz_nonexistent_title_xyz").run()
    assert_no_errors(at, "empty search state")
    assert at.info and "No stories match" in at.info[0].value
    print("[PASS] 10. Clear History resets session history; unmatched search shows empty-state notice.")

    # 11. Verify password-gated VIP Gemini AI Voices, dynamic model discovery, options tab, & lock UX
    import os
    from types import SimpleNamespace

    pcm_sample = b"\x00\x01" * 100
    wav_out = btt_app.ensure_wav_bytes(pcm_sample)
    assert wav_out.startswith(b"RIFF") and b"WAVE" in wav_out[:16], "ensure_wav_bytes did not emit valid RIFF/WAVE header."
    assert btt_app.ensure_wav_bytes(wav_out) == wav_out, "ensure_wav_bytes modified existing WAV container."
    assert btt_app.verify_vip_password("secret-vip-pass", ["secret-vip-pass"]) is True
    assert btt_app.verify_vip_password("wrong-pass", ["secret-vip-pass"]) is False
    assert btt_app.verify_vip_password("", ["secret-vip-pass"]) is False
    dummy_client = btt_app._create_gemini_client("test-dummy-key")
    assert dummy_client._api_client._http_options.api_version == "v1beta", (
        f"Expected Gemini client api_version='v1beta', got {dummy_client._api_client._http_options.api_version!r}"
    )

    assert btt_app._build_gemini_safety_settings(btt_app.SAFETY_STANDARD) is None
    relaxed_settings = btt_app._build_gemini_safety_settings(btt_app.SAFETY_RELAXED)
    assert relaxed_settings is not None and len(relaxed_settings) == 4
    assert all(s.threshold.name == "BLOCK_NONE" for s in relaxed_settings)

    # Unit-test parse_gemini_model_list semantic version sorting, prefix stripping, and action filtering
    mock_models = [
        SimpleNamespace(name="models/text-embedding-004", display_name="Embedding 004", description="embed", supported_actions=["embedContent"]),
        SimpleNamespace(name="models/gemini-2.5-pro", display_name="Gemini 2.5 Pro", description="general", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-flash-preview-tts", display_name="Gemini 2.5 Flash Preview TTS", description="text-to-speech", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.1-flash-tts-preview", display_name="Gemini 3.1 Flash TTS Preview", description="text-to-speech", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.8-flash-lite-tts", display_name="Gemini 3.8 Flash Lite TTS", description="text-to-speech", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.8-flash-tts", display_name="Gemini 3.8 Flash TTS", description="text-to-speech", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-10.0-flash-tts", display_name="Gemini 10.0 Flash TTS", description="text-to-speech", supported_actions=["generateContent"]),
    ]
    parsed_models = btt_app.parse_gemini_model_list(mock_models)
    parsed_ids = [m["id"] for m in parsed_models]
    assert parsed_ids == [
        "gemini-10.0-flash-tts",
        "gemini-3.8-flash-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
        "gemini-2.5-pro",
    ], f"Unexpected parsed model order: {parsed_ids}"
    assert parsed_models[0]["is_tts"] is True and parsed_models[-1]["is_tts"] is False

    # Unit-test automatic model failover + speechMetadata fallback in synthesize_gemini_tts
    orig_creator = btt_app._create_gemini_client
    call_log: list[tuple[str, bool]] = []

    class _FakeModels:
        def generate_content(self, *, model, contents, config):
            uses_meta = isinstance(contents, list)
            call_log.append((model, uses_meta))
            if model == "gemini-retired-tts":
                raise RuntimeError("404 NOT_FOUND: Model deprecated")
            if model == "gemini-older-tts" and uses_meta:
                raise RuntimeError('400 INVALID_ARGUMENT: Unknown name "speechMetadata"')
            fake_part = SimpleNamespace(inline_data=SimpleNamespace(data=b"\x00\x01" * 100))
            return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[fake_part]))])

    try:
        btt_app._create_gemini_client = lambda api_key, api_version="v1beta": SimpleNamespace(models=_FakeModels())
        fb_wav, used_model = btt_app.synthesize_gemini_tts(
            text="Testing failover.",
            voice_name="Puck",
            style_prompt="Cheerful",
            api_key="dummy-key",
            model="gemini-retired-tts",
            fallback_models=["gemini-older-tts"],
        )
        assert used_model == "gemini-older-tts", f"Expected failover to gemini-older-tts, got {used_model!r}"
        assert fb_wav.startswith(b"RIFF") and b"WAVE" in fb_wav[:16]
        assert call_log == [
            ("gemini-retired-tts", True),
            ("gemini-older-tts", True),
            ("gemini-older-tts", False),
        ], f"Unexpected failover call log: {call_log}"
    finally:
        btt_app._create_gemini_client = orig_creator

    old_key = os.environ.get("GEMINI_API_KEY")
    old_pw = os.environ.get("VIP_VOICE_PASSWORD")
    try:
        os.environ["GEMINI_API_KEY"] = "test-dummy-key-never-called"
        os.environ["VIP_VOICE_PASSWORD"] = "secret-vip-pass"

        vip_at = AppTest.from_file(APP_PATH, default_timeout=30).run()
        assert_no_errors(vip_at, "vip initial load")
        assert vip_at.session_state["vip_unlocked"] is False
        assert not any(sb.key == "vip_model_select" for sb in vip_at.selectbox), "VIP model selector should be hidden while locked."
        assert not any(ti.key == "vip_custom_model" for ti in vip_at.text_input), "VIP custom model input should be hidden while locked."

        # Wrong passcode should fail and increment attempts
        vip_at.sidebar.text_input(key="vip_passcode_input").set_value("wrong-pass")
        find_button(vip_at.sidebar.button, "🔓 Unlock VIP Voices").click().run()
        assert vip_at.session_state["vip_unlocked"] is False
        assert vip_at.session_state["vip_failed_attempts"] == 1
        assert vip_at.error and "Incorrect passcode" in vip_at.error[0].value

        # Correct passcode should unlock VIP controls & VIP Gemini Options tab
        vip_at.sidebar.text_input(key="vip_passcode_input").set_value("secret-vip-pass")
        find_button(vip_at.sidebar.button, "🔓 Unlock VIP Voices").click().run()
        assert_no_errors(vip_at, "vip correct unlock")
        assert vip_at.session_state["vip_unlocked"] is True

        # Confirm VIP Gemini Options tab controls render including Standard/Relaxed safety filter
        assert vip_at.checkbox(key="vip_tts_only") is not None
        assert vip_at.selectbox(key="vip_model_select") is not None
        assert vip_at.text_input(key="vip_custom_model") is not None
        safety_box = vip_at.selectbox(key="vip_safety_mode")
        assert list(safety_box.options) == [btt_app.SAFETY_STANDARD, btt_app.SAFETY_RELAXED]
        safety_box.set_value(btt_app.SAFETY_RELAXED).run()
        assert_no_errors(vip_at, "vip switch safety to relaxed")
        assert vip_at.session_state["vip_safety_mode"] == btt_app.SAFETY_RELAXED
        assert any(b.label == "🔄 Refresh Models from Gemini API" for b in vip_at.button)
        assert any(b.label == "🔊 Test Selected Model" for b in vip_at.button)

        # Custom model ID override updates active model immediately
        vip_at.text_input(key="vip_custom_model").set_value("gemini-4.0-flash-tts").run()
        assert_no_errors(vip_at, "vip custom model override")
        sidebar_caps = "\n".join(c.value for c in vip_at.sidebar.caption)
        assert "gemini-4.0-flash-tts" in sidebar_caps, f"Sidebar did not reflect override model: {sidebar_caps!r}"

        # Complete a story to verify Gemini narrator controls appear with active model
        find_button(vip_at.button, "🤪 Auto-Fill Silly Words").click().run()
        find_button(vip_at.button, "✨ Reveal My Story!").click().run()
        assert_no_errors(vip_at, "vip reveal story")

        engine_radio = vip_at.radio(key="tts_engine")
        assert list(engine_radio.options) == [
            "🆓 Free Neural Voices (edge-tts)",
            "✨ VIP Gemini AI Voices",
        ]
        assert len(vip_at.selectbox(key="gemini_voice_label").options) == 8
        assert len(vip_at.selectbox(key="gemini_style_label").options) == 6
        assert vip_at.text_input(key="gemini_custom_style") is not None
        assert "gemini-4.0-flash-tts" in "\n".join(c.value for c in vip_at.caption)

        # Lock VIP cleanly and confirm VIP options disappear & safety resets to Standard
        find_button(vip_at.sidebar.button, "🔒 Lock VIP").click().run()
        assert_no_errors(vip_at, "vip lock")
        assert vip_at.session_state["vip_unlocked"] is False
        assert vip_at.session_state["vip_safety_mode"] == btt_app.SAFETY_STANDARD
        assert vip_at.session_state["tts_engine"] == "🆓 Free Neural Voices (edge-tts)"
        assert not any(sb.key == "vip_model_select" for sb in vip_at.selectbox)
    finally:
        if old_key is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = old_key
        if old_pw is None:
            os.environ.pop("VIP_VOICE_PASSWORD", None)
        else:
            os.environ["VIP_VOICE_PASSWORD"] = old_pw

    print("[PASS] 11. VIP Gemini AI passcode gate, dynamic model parser, Options tab, custom override, WAV wrapper, & Lock VIP work cleanly.")

    print("\nALL 11/11 FULL-FEATURE APPTEST + LIVE EDGE-TTS CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
