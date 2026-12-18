from revision_engine.cartoonplay import SOIL_EROSION_BEATS, CHARACTER_META, build_timeline, srt_time


def test_soil_play_has_multiple_characters_and_dialogue():
    speakers={b.speaker for b in SOIL_EROSION_BEATS}
    assert {"beka","mama_soil","professor_worm","kuku"}.issubset(speakers)
    assert len(SOIL_EROSION_BEATS) >= 15
    assert all(len(b.text.split()) >= 4 for b in SOIL_EROSION_BEATS)


def test_soil_play_covers_core_revision_facts():
    text=" ".join(b.text.lower() for b in SOIL_EROSION_BEATS)
    for required in ["removal", "transportation", "topsoil", "sheet erosion", "rill erosion", "gully erosion", "mulch", "contour", "terrace"]:
        assert required in text


def test_every_speaker_has_character_design_metadata():
    assert all(b.speaker in CHARACTER_META for b in SOIL_EROSION_BEATS)


def test_srt_timestamp_format():
    assert srt_time(65.25) == "00:01:05,250"


def test_dialogue_pause_is_snappy_for_comic_timing():
    assert all(b.pause_after <= 0.35 for b in SOIL_EROSION_BEATS)
