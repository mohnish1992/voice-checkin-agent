#!/usr/bin/env python3
"""Live web interface for the Voice Check-In Agent.

A small Gradio UI over the same local Chatterbox pipeline used by
``clone_speak.py``: type a line, pick a language, hear it in the cloned
voice. Everything runs on your own machine — no API keys, no cloud.

Run:
    pip install -r requirements.txt -r requirements-ui.txt
    python app.py            # then open http://127.0.0.1:7860

Honest latency note: generation is CPU-only and slow by design
(~5-8 minutes for a 15-second note on a 4-CPU VM). The model is loaded
once and kept in memory, so repeat generations skip the load time.
This UI is for demos and trying lines out; the real agent pre-generates
its three daily check-ins on a schedule (see README).
"""

import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

# Keep localhost traffic away from any corporate/system HTTP proxy,
# otherwise Gradio's own startup checks can fail. Some environments set
# NO_PROXY to a bracketed IPv6 entry ("[::1]") that httpx cannot parse,
# which crashes `import gradio` — drop such entries, keep the rest.
for _var in ("NO_PROXY", "no_proxy"):
    _entries = [
        e.strip()
        for e in os.environ.get(_var, "").split(",")
        if e.strip() and "[" not in e
    ]
    for _host in ("127.0.0.1", "localhost"):
        if _host not in _entries:
            _entries.append(_host)
    os.environ[_var] = ",".join(_entries)

import gradio as gr

from clone_speak import chunk_text, prepare_ref

BASE = Path(__file__).resolve().parent
DEFAULT_REF = BASE / "reference" / "my_voice.wav"
OUT_DIR = BASE / "out"

# One model, loaded lazily on first generation and reused after that.
_model = None
_model_lock = threading.Lock()
_generate_lock = threading.Lock()

LANGUAGES = {
    "Marathi (Devanagari, via Hindi phonetics)": "mr",
    "Hindi": "hi",
    "English": "en",
}

PRESETS = {
    "🌅 Morning — gym check-in": (
        "अरे भाऊ, काय करतोयस? उठलास का? आज gym ला जायचं आहे, "
        "आणि आजचं सगळ्यात महत्त्वाचं काम कोणतं, ते पण ठरव.",
        "Marathi (Devanagari, via Hindi phonetics)",
    ),
    "💼 Afternoon — job briefing": (
        "भाऊ, दुपार झाली. आज काही नवीन Nagpur hybrid किंवा remote "
        "roles पाहिलेस का? Recruiter चा काही mail आला असेल तर सांग.",
        "Marathi (Devanagari, via Hindi phonetics)",
    ),
    "🌙 Evening — day review": (
        "काय भाऊ, दिवस कसा गेला? Gym झालं का आज? उद्याचं एक "
        "सगळ्यात महत्त्वाचं काम ठरवून झोप, ठीक आहे ना?",
        "Marathi (Devanagari, via Hindi phonetics)",
    ),
}


def _load_model():
    """Load Chatterbox once; later calls return the cached model."""
    global _model
    with _model_lock:
        if _model is None:
            import torch

            torch.set_num_threads(min(4, os.cpu_count() or 1))
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS

            _model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
        return _model


def generate(text, language_label, ref_audio, progress=gr.Progress()):
    """Yield (status, audio_path) updates while synthesising on CPU."""
    text = (text or "").strip()
    if not text:
        yield "⚠️ Pehle kuch text likho — ya upar se ek demo line chuno.", None
        return

    ref = Path(ref_audio) if ref_audio else DEFAULT_REF
    if not ref.exists():
        yield (
            "⚠️ Reference voice sample nahi mila. Apni 10-30 second ki "
            "saaf recording upload karo, ya use reference/my_voice.wav "
            "par rakho. Sample sirf tumhari machine par rehta hai.",
            None,
        )
        return

    lang = LANGUAGES.get(language_label, "hi")
    if lang == "mr":
        lang = "hi"  # Chatterbox has no native Marathi; see README.

    if not _generate_lock.acquire(blocking=False):
        yield "⏳ Ek generation pehle se chal rahi hai — CPU par ek hi chalti hai.", None
        return

    try:
        t0 = time.time()
        progress(0.05, desc="Model load ho raha hai (pehli baar slow hoga)…")
        yield "🧠 Model load ho raha hai… (pehli baar ~2-3 minute)", None
        model = _load_model()

        chunks = chunk_text(text)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / f"checkin-{int(t0)}.mp3"

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            ref_wav = td / "ref.wav"
            prepare_ref(ref, ref_wav)

            import torch
            import torchaudio

            wavs = []
            for i, chunk in enumerate(chunks):
                frac = 0.1 + 0.8 * (i / max(len(chunks), 1))
                progress(frac, desc=f"Generating chunk {i + 1}/{len(chunks)} on CPU…")
                yield (
                    f"🎙️ Generating on CPU — chunk {i + 1}/{len(chunks)}. "
                    "15 second ki awaaz ko ~5-8 minute lagte hain, "
                    "chai piyo, ho jayega…",
                    None,
                )
                wav = model.generate(
                    chunk,
                    language_id=lang,
                    audio_prompt_path=str(ref_wav),
                    exaggeration=0.5,
                    cfg_weight=0.5,
                    temperature=0.8,
                )
                wavs.append(wav)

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

        secs = time.time() - t0
        progress(1.0, desc="Done")
        yield f"✅ Ho gaya! {secs / 60:.1f} minute me bana. Suno 👇", str(out)
    except Exception as exc:  # surface errors in the UI, not just console
        yield f"❌ Generation fail ho gayi: {exc}", None
    finally:
        _generate_lock.release()


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="Voice Check-In Agent") as demo:
        gr.Markdown(
            "# 🎙️ Voice Check-In Agent\n"
            "**My agent briefs me 3x a day — in my own voice.** "
            "Morning gym check-in, afternoon job briefing, evening day "
            "review — cloned locally for ₹0, no cloud, no API keys.\n\n"
            "Try it: pick a demo line (or type your own Hinglish/Marathi), "
            "record (or upload) a 20-30s sample of the voice to clone, and generate. "
            "⚠️ CPU generation is slow (~5-8 min per 15s note) — that's "
            "exactly why the real agent pre-generates on a schedule."
        )

        preset_buttons = []
        with gr.Row():
            for label, (line, lang_label) in PRESETS.items():
                btn = gr.Button(label, size="sm")
                preset_buttons.append((btn, line, lang_label))

        with gr.Row():
            with gr.Column(scale=3):
                text = gr.Textbox(
                    label="Check-in line (Devanagari / Hinglish / English)",
                    placeholder="अरे भाऊ, काय करतोयस? आज gym ला गेला होतास का?",
                    lines=3,
                )
                language = gr.Dropdown(
                    choices=list(LANGUAGES.keys()),
                    value="Marathi (Devanagari, via Hindi phonetics)",
                    label="Language",
                )
                generate_btn = gr.Button("🎙️ Generate in cloned voice", variant="primary")
            with gr.Column(scale=2):
                ref_audio = gr.Audio(
                    label="🎤 Record your voice sample (or upload one)",
                    sources=["microphone", "upload"],
                    type="filepath",
                    value=str(DEFAULT_REF) if DEFAULT_REF.exists() else None,
                )
                gr.Markdown(
                    "**Recording tips:** 20-30 seconds, quiet room, phone/"
                    "mic close, speak naturally the way you talk — "
                    "Marathi/Hindi/English mix is perfect, e.g. "
                    "*\"अरे भाऊ, काय करतोयस? आज gym ला गेलो होतो, "
                    "आता job search वर focus आहे.\"* One clean take "
                    "beats a long noisy one.\n\n"
                    "🔒 **Privacy:** your sample is biometric data. It "
                    "stays on this machine, is never uploaded, shared or "
                    "committed (`reference/` is gitignored). Only clone "
                    "voices you have explicit permission to clone."
                )

        status = gr.Textbox(label="Status", interactive=False)
        output = gr.Audio(label="Generated check-in", type="filepath")

        generate_btn.click(
            fn=generate,
            inputs=[text, language, ref_audio],
            outputs=[status, output],
        )

        # One-click demo lines fill the text box + language.
        for btn, line, lang_label in preset_buttons:
            btn.click(
                fn=lambda line=line, lang_label=lang_label: (line, lang_label),
                outputs=[text, language],
            )

        gr.Markdown(
            "---\n"
            "### How it works\n"
            "A **scheduled LLM agent** fires 3x daily, gathers context "
            "(tasks, job listings, recruiter mail), writes a 35-50 word "
            "Hinglish/Marathi script, and this pipeline — "
            "**Chatterbox Multilingual** (MIT, zero-shot cloning from "
            "~20s, native Hindi; Marathi spoken via Hindi phonetics) — "
            "synthesises it locally on CPU. The MP3 arrives as a voice "
            "note; the agent only asks, it never emails or applies "
            "without a reply.\n\n"
            "**Trade-offs, honestly:** ~29x slower than realtime on CPU "
            "(282s for 9.6s of speech, measured), ~80% voice match, "
            "inaudible Perth watermark in output. Right design for "
            "scheduled briefings, wrong for live conversation. "
            "Roadmap: Kokoro + OpenVoice fast pipeline, IndicF5 for "
            "native Marathi. Full story in the README."
        )
    return demo


if __name__ == "__main__":
    build_ui().launch(server_name="127.0.0.1", server_port=7860)
