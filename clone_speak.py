#!/usr/bin/env python3
"""Speak any text in a cloned voice, fully locally and for free.

Engine: Chatterbox Multilingual (Resemble AI), MIT-licensed.
No API keys, no cloud calls at generation time — the model (~3 GB)
downloads once from Hugging Face and then runs entirely on your CPU.

Usage:
    python clone_speak.py \
        --ref-audio reference/my_voice.wav \
        --text "अरे भाऊ, काय करतोयस? आज gym ला गेला होतास का?" \
        --language mr \
        --output out/checkin.mp3

Notes:
- --ref-audio is a 10-30 s clean clip of the voice to clone. It is
  converted to mono 24 kHz, trimmed to 20 s and loudness-normalised
  automatically. Keep your reference clip out of git (see .gitignore).
- Chatterbox does not need a transcript of the reference clip;
  --ref-text is accepted for compatibility with IndicF5-style pipelines.
- Marathi (mr) is not a native Chatterbox language. Devanagari Marathi
  text is synthesised with the Hindi (hi) language tag — close, not exact.
- Generated audio carries Chatterbox's inaudible Perth watermark.
- Only clone voices you have explicit permission to clone.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
# Keep the one-time model download inside the project folder.
os.environ.setdefault("HF_HOME", str(BASE / "models"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# Language tags natively supported by Chatterbox Multilingual.
SUPPORTED = {
    "ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "it",
    "ja", "ko", "ms", "nl", "no", "pl", "pt", "ru", "sv", "sw", "tr", "zh",
}


def chunk_text(text: str, max_chars: int = 180) -> list[str]:
    """Split long text into sentence-sized chunks for stable synthesis."""
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    chunks, cur = [], ""
    for part in parts:
        if not part:
            continue
        if len(cur) + len(part) + 1 <= max_chars:
            cur = f"{cur} {part}".strip()
        else:
            if cur:
                chunks.append(cur)
            cur = part
    if cur:
        chunks.append(cur)
    return chunks or [text.strip()]


def prepare_ref(src: Path, dst: Path, seconds: float = 20.0) -> None:
    """Normalise the reference clip: mono, 24 kHz, trimmed, loudness-fixed."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-t", str(seconds), "-ac", "1", "-ar", "24000",
            "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11",
            str(dst),
        ],
        check=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Clone a voice locally with Chatterbox Multilingual (free, CPU)."
    )
    ap.add_argument("--ref-audio", required=True,
                    help="Reference voice clip (wav/mp3/m4a, 10-30s clean speech)")
    ap.add_argument("--ref-text", default="",
                    help="Transcript of the reference clip (not required by Chatterbox)")
    ap.add_argument("--text", required=True,
                    help="Text to speak in the cloned voice")
    ap.add_argument("--language", default="hi",
                    help="Language code, e.g. hi, en, mr (mr maps to hi)")
    ap.add_argument("--output", required=True,
                    help="Output mp3 path")
    ap.add_argument("--exaggeration", type=float, default=0.5,
                    help="Expressiveness, 0-1 (default 0.5)")
    ap.add_argument("--cfg-weight", type=float, default=0.5,
                    help="How strongly to follow the reference voice (default 0.5)")
    ap.add_argument("--temperature", type=float, default=0.8,
                    help="Sampling temperature (default 0.8)")
    ap.add_argument("--seed", type=int, default=None,
                    help="Random seed; change it if a word stutters/repeats")
    args = ap.parse_args()

    lang = args.language.lower()
    if lang == "mr":
        print("note: Marathi is not native to Chatterbox; "
              "using the Hindi (hi) tag for Devanagari text", file=sys.stderr)
        lang = "hi"
    if lang not in SUPPORTED:
        sys.exit(f"unsupported language: {args.language} "
                 f"(supported: {sorted(SUPPORTED)} plus mr->hi)")

    ref = Path(args.ref_audio).expanduser()
    if not ref.exists():
        sys.exit(f"reference audio not found: {ref}")
    out = Path(args.output).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)

    import torch
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    if args.seed is not None:
        torch.manual_seed(args.seed)

    t0 = time.time()
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    print(f"model loaded in {time.time() - t0:.1f}s", file=sys.stderr)

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        ref_wav = td / "ref.wav"
        prepare_ref(ref, ref_wav)

        wavs = []
        for i, chunk in enumerate(chunk_text(args.text)):
            tc = time.time()
            wav = model.generate(
                chunk,
                language_id=lang,
                audio_prompt_path=str(ref_wav),
                exaggeration=args.exaggeration,
                cfg_weight=args.cfg_weight,
                temperature=args.temperature,
            )
            dur = wav.shape[-1] / model.sr
            print(f"chunk {i + 1}: {dur:.1f}s speech "
                  f"generated in {time.time() - tc:.1f}s", file=sys.stderr)
            wavs.append(wav)

        import torchaudio
        full = torch.cat(wavs, dim=-1)
        raw = td / "raw.wav"
        torchaudio.save(str(raw), full, model.sr)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(raw),
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-codec:a", "libmp3lame", "-b:a", "128k", str(out),
            ],
            check=True,
        )

    print(f"wrote {out} (total {time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
