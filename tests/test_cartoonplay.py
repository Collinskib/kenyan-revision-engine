from revision_engine.cartoonplay import SOIL_EROSION_BEATS, CHARACTER_META, build_timeline, draw_kuku, draw_mama_soil, srt_time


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


def test_episode_json_loader_rejects_unknown_speaker(tmp_path):
    import json
    import pytest
    from revision_engine.cartoonplay import load_episode
    path=tmp_path/"bad.json"
    path.write_text(json.dumps({"beats":[{"id":"x","speaker":"unknown","text":"one two three four","visual":"farm"}]}))
    with pytest.raises(ValueError,match="unknown speaker"):
        load_episode(path)


def test_episode_json_loader_accepts_valid_episode(tmp_path):
    import json
    from revision_engine.cartoonplay import load_episode
    rows=[]
    speakers=["beka","mama_soil","professor_worm","kuku"]
    for i in range(12):
        rows.append({"id":f"b{i}","speaker":speakers[i%4],"text":"This is a short valid dialogue beat for testing.","visual":"farm"})
    path=tmp_path/"episode.json"
    path.write_text(json.dumps({"beats":rows}))
    beats=load_episode(path)
    assert len(beats)==12
    assert beats[0].speaker=="beka"


def test_soil_curriculum_gate_rejects_incomplete_episode():
    from revision_engine.cartoonplay import Beat, validate_soil_curriculum
    beats=[Beat(f"b{i}","beka","This funny dialogue avoids the required science vocabulary.","farm") for i in range(12)]
    errors=validate_soil_curriculum(beats)
    assert any("missing soil curriculum term" in e for e in errors)
    assert any("speaks fewer than twice" in e for e in errors)


def test_soil_curriculum_gate_accepts_common_curriculum_inflections():
    from revision_engine.cartoonplay import Beat, validate_soil_curriculum
    text=("Soil erosion is removal and transportation of topsoil. Run-off and winds move it. "
          "Sheets, rills and gullies form. Mulching, contouring and terracing control it.")
    rows=[]
    speakers=["beka","mama_soil","professor_worm","kuku"]
    visuals=["definition","runoff","wind","types","effects","control"]
    for i in range(12):
        rows.append(Beat(f"b{i}",speakers[i%4],text,visuals[min(i//2,5)]))
    assert validate_soil_curriculum(rows)==[]


def test_remotion_expression_variants_change_character_art():
    assert draw_kuku(emotion="neutral").tobytes() != draw_kuku(emotion="shocked").tobytes()
    assert draw_mama_soil(emotion="neutral").tobytes() != draw_mama_soil(emotion="worried").tobytes()
