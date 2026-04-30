from open_notebook.edge_tts_service import FALLBACK_ZH_VOICES, find_voice


def test_fallback_voice_metadata_is_chinese_dropdown_ready():
    voice = find_voice([item.to_dict() for item in FALLBACK_ZH_VOICES], "zh-CN-XiaoxiaoNeural")

    assert voice is not None
    assert voice["display_name_zh"] == "晓晓"
    assert voice["region"] == "中国大陆"
    assert "女声" in voice["keywords"]
