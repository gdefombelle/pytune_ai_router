from pathlib import Path

from pytune_llm.speech import write_speech


def generate_tts(
    *,
    text: str,
    output_path: Path,
    voice: str = "alloy",
    lang: str = "en",
    model: str | None = None,
) -> None:
    # Old voice names remain cache aliases. The server selects a preset per language.
    write_speech(text, lang, output_path, model)
