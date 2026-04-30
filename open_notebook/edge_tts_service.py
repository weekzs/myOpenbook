from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional


@dataclass(frozen=True)
class EdgeVoice:
    id: str
    display_name_zh: str
    locale: str
    gender: str
    region: str
    keywords: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "display_name_zh": self.display_name_zh,
            "locale": self.locale,
            "gender": self.gender,
            "region": self.region,
            "keywords": list(self.keywords),
        }


FALLBACK_ZH_VOICES = [
    EdgeVoice("zh-CN-XiaoxiaoNeural", "晓晓", "zh-CN", "Female", "中国大陆", ("普通话", "女声", "温和")),
    EdgeVoice("zh-CN-XiaoyiNeural", "晓伊", "zh-CN", "Female", "中国大陆", ("普通话", "女声")),
    EdgeVoice("zh-CN-YunjianNeural", "云健", "zh-CN", "Male", "中国大陆", ("普通话", "男声")),
    EdgeVoice("zh-CN-YunxiNeural", "云希", "zh-CN", "Male", "中国大陆", ("普通话", "男声", "年轻")),
    EdgeVoice("zh-CN-YunxiaNeural", "云夏", "zh-CN", "Male", "中国大陆", ("普通话", "男声", "少年")),
    EdgeVoice("zh-CN-YunyangNeural", "云扬", "zh-CN", "Male", "中国大陆", ("普通话", "男声", "播音")),
    EdgeVoice("zh-CN-liaoning-XiaobeiNeural", "晓北", "zh-CN-liaoning", "Female", "辽宁", ("普通话", "东北", "女声")),
    EdgeVoice("zh-CN-shaanxi-XiaoniNeural", "晓妮", "zh-CN-shaanxi", "Female", "陕西", ("普通话", "陕西", "女声")),
    EdgeVoice("zh-HK-HiuGaaiNeural", "晓佳", "zh-HK", "Female", "香港", ("粤语", "女声")),
    EdgeVoice("zh-HK-HiuMaanNeural", "晓曼", "zh-HK", "Female", "香港", ("粤语", "女声")),
    EdgeVoice("zh-HK-WanLungNeural", "云龙", "zh-HK", "Male", "香港", ("粤语", "男声")),
    EdgeVoice("zh-TW-HsiaoChenNeural", "晓臻", "zh-TW", "Female", "台湾", ("台湾国语", "女声")),
    EdgeVoice("zh-TW-HsiaoYuNeural", "晓雨", "zh-TW", "Female", "台湾", ("台湾国语", "女声")),
    EdgeVoice("zh-TW-YunJheNeural", "云哲", "zh-TW", "Male", "台湾", ("台湾国语", "男声")),
]


def _friendly_region(locale: str) -> str:
    if locale == "zh-CN":
        return "中国大陆"
    if locale == "zh-HK":
        return "香港"
    if locale == "zh-TW":
        return "台湾"
    if "liaoning" in locale.lower():
        return "辽宁"
    if "shaanxi" in locale.lower():
        return "陕西"
    return locale


def _friendly_name(short_name: str, local_name: str) -> str:
    if local_name:
        return local_name.replace("Microsoft ", "").strip()
    name = short_name.split("-")[-1].replace("Neural", "")
    mapping = {
        "Xiaoxiao": "晓晓",
        "Xiaoyi": "晓伊",
        "Yunjian": "云健",
        "Yunxi": "云希",
        "Yunxia": "云夏",
        "Yunyang": "云扬",
        "HiuGaai": "晓佳",
        "HiuMaan": "晓曼",
        "WanLung": "云龙",
        "HsiaoChen": "晓臻",
        "HsiaoYu": "晓雨",
        "YunJhe": "云哲",
    }
    return mapping.get(name, name)


async def list_zh_edge_voices(locale: str = "zh") -> list[dict]:
    try:
        import edge_tts

        voices_manager = await edge_tts.VoicesManager.create()
        voices = voices_manager.voices
        normalized = []
        for voice in voices:
            short_name = voice.get("ShortName") or voice.get("Name")
            voice_locale = voice.get("Locale") or ""
            if not short_name or not voice_locale.lower().startswith(locale.lower()):
                continue
            local_name = voice.get("LocalName") or voice.get("DisplayName") or ""
            gender = voice.get("Gender") or ""
            region = _friendly_region(voice_locale)
            keywords = tuple(
                value
                for value in [
                    "普通话" if voice_locale == "zh-CN" else "",
                    "粤语" if voice_locale == "zh-HK" else "",
                    "台湾国语" if voice_locale == "zh-TW" else "",
                    "女声" if gender.lower() == "female" else "男声" if gender.lower() == "male" else "",
                    region,
                    short_name,
                ]
                if value
            )
            normalized.append(
                EdgeVoice(
                    id=short_name,
                    display_name_zh=_friendly_name(short_name, local_name),
                    locale=voice_locale,
                    gender=gender,
                    region=region,
                    keywords=keywords,
                )
            )
        if normalized:
            return [voice.to_dict() for voice in sorted(normalized, key=lambda v: (v.locale, v.gender, v.id))]
    except Exception:
        pass
    return [voice.to_dict() for voice in FALLBACK_ZH_VOICES if voice.locale.lower().startswith(locale.lower())]


async def generate_edge_tts_preview(
    voice_id: str,
    text: Optional[str] = None,
) -> bytes:
    import edge_tts

    content = (text or "你好，这是一段 LingYiNotebook 的中文音色试听。").strip()
    communicate = edge_tts.Communicate(content, voice_id)
    audio = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            audio.extend(chunk.get("data", b""))
    if not audio:
        raise RuntimeError("Edge TTS did not return audio data")
    return bytes(audio)


def find_voice(voices: Iterable[dict], voice_id: str) -> Optional[dict]:
    for voice in voices:
        if voice.get("id") == voice_id:
            return voice
    return None


async def ensure_edge_tts_model() -> Optional[str]:
    from open_notebook.ai.models import Model
    from open_notebook.database.repository import repo_query

    existing = await repo_query(
        """
        SELECT * FROM model
        WHERE provider = 'edge_tts'
        AND type = 'text_to_speech'
        AND name = 'edge-tts'
        LIMIT 1
        """
    )
    if existing:
        return str(existing[0].get("id"))
    model = Model(name="edge-tts", provider="edge_tts", type="text_to_speech")
    await model.save()
    return str(model.id) if model.id else None


def install_edge_tts_podcast_patch() -> None:
    import podcast_creator.nodes as nodes

    if getattr(nodes, "_lingyi_edge_tts_patch_installed", False):
        return

    original_generate_single_audio_clip = nodes.generate_single_audio_clip

    async def generate_single_audio_clip(dialogue_info: dict) -> Path:
        provider = str(dialogue_info.get("tts_provider") or "").replace("-", "_")
        if provider != "edge_tts":
            return await original_generate_single_audio_clip(dialogue_info)

        import edge_tts

        dialogue = dialogue_info["dialogue"]
        index = dialogue_info["index"]
        output_dir = Path(dialogue_info["output_dir"])
        voices = dialogue_info["voices"]

        clips_dir = output_dir / "clips"
        clips_dir.mkdir(exist_ok=True, parents=True)
        clip_path = clips_dir / f"{index:04d}.mp3"
        voice_id = voices[dialogue.speaker]

        communicate = edge_tts.Communicate(dialogue.dialogue, voice_id)
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk.get("data", b""))
        if not audio:
            raise RuntimeError("Edge TTS did not return audio data")
        clip_path.write_bytes(bytes(audio))
        return clip_path

    nodes.generate_single_audio_clip = generate_single_audio_clip
    nodes._lingyi_edge_tts_patch_installed = True
