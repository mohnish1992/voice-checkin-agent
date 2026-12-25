# Voice-Cloned Daily Check-In Agent

**My agent calls me three times a day — in my own voice.** Morning: gym and
the day's plan. Afternoon: new job matches and recruiter mail. Evening: day
review and follow-ups. Each check-in is a short Hinglish/Marathi voice note,
cloned from a 20-second sample of my voice, generated **fully locally for
₹0** — no ElevenLabs subscription, no API keys, no cloud.

Built by [Mohnish Giripunje](https://github.com/mohnish1992) — Adobe
Commerce Technical Lead building agentic AI for commerce.

## The problem

Generic TTS voices get ignored. A reminder in *your own voice*, talking the
way you talk ("काय करतोयस, ठीक आहे ना?"), actually gets listened to. But
commercial voice cloning costs money every month, and sending your voice
sample to a cloud API is a privacy trade-off. This project proves the whole
loop — scheduled agent + cloned voice — can run free on a small CPU-only
machine.

## How it works

```mermaid
flowchart LR
    A[Scheduler<br/>3x daily cron] --> B[LLM agent<br/>writes 35-50 word<br/>Hinglish/Marathi script]
    B --> C[clone_speak.py<br/>Chatterbox Multilingual<br/>local CPU]
    D[reference/my_voice.wav<br/>20s sample, never committed] --> C
    C --> E[checkin.mp3<br/>voice note]
    E --> F[Push notification /<br/>chat delivery]
    F --> G[Me: reply by<br/>voice or text]
    G -.->|context for<br/>next check-in| B
```

1. **Scheduler** fires three times a day (08:30 / 13:30 / 21:20 IST).
2. **LLM agent** gathers context (today's tasks, fresh job listings,
   recruiter mail, pending follow-ups) and writes a short script in
   Devanagari Hinglish/Marathi. Example prompts: [`prompts/`](prompts/).
3. **`clone_speak.py`** synthesises the script in the cloned voice with
   Chatterbox Multilingual, entirely on CPU.
4. The MP3 is delivered as a voice note. The agent only *asks* — it never
   sends email, applies to jobs, or edits trackers without a reply.

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Voice cloning | [Chatterbox Multilingual](https://github.com/resemble-ai/chatterbox) `chatterbox-tts==0.1.7` | MIT licence, native Hindi, zero-shot clone from ~20 s |
| Runtime | Python 3.12, PyTorch 2.6 CPU | No GPU needed |
| Audio prep | ffmpeg (mono 24 kHz, loudnorm) | Clean reference = better clone |
| Scheduling | Cron-scheduled LLM agent | Generate ahead, deliver on time |
| Cost | ₹0 | Model downloads once (~3 GB), then fully offline |

Engines I evaluated and rejected: XTTS-v2 (non-commercial licence),
IndicF5 (native Marathi and MIT, but gated on Hugging Face — on the
roadmap), ElevenLabs (great quality, but a monthly bill and your voice
sample leaves your machine).

## Measured performance (real numbers, CPU-only)

Measured on a 4-CPU / ~8 GB RAM Linux VM, no GPU:

| Metric | Measured |
|---|---|
| Generation time | **282 s for 9.6 s of speech** (~29× slower than realtime) |
| Rule of thumb | ~7-8 minutes per 15 s voice note, plus model load each run |
| First run | ~20 min one-time model download (~3 GB) |
| Memory | Tight on 8 GB — run one generation at a time |
| Voice similarity | ~80% (my own rating of the first clone test) |

That slowness is exactly why the architecture is *scheduled*: notes are
generated ahead of delivery time. This design is right for check-ins and
briefings, wrong for live conversation.

## Honest limitations

- **Slow on CPU.** ~29× slower than realtime. A GPU would fix this; the
  free-CPU constraint is a deliberate trade-off.
- **Marathi via Hindi phonetics.** Chatterbox has no native Marathi, so
  Devanagari Marathi text is spoken with the Hindi language tag. Close and
  understandable, not exact.
- **~80% voice match, not 100%.** A cleaner, longer reference sample helps;
  zero-shot cloning has a ceiling.
- **Watermarked output.** Chatterbox embeds an inaudible Perth watermark in
  generated audio. That's a feature: cloned audio stays identifiable.
- **Occasional stutter.** Sampling can repeat a word; regenerate with a
  different `--seed`.

## Setup

Requirements: Python 3.12, ffmpeg, ~4 GB free disk, patience on first run.

```bash
git clone https://github.com/mohnish1992/voice-checkin-agent.git
cd voice-checkin-agent

python3.12 -m venv .venv
.venv/bin/pip install torch==2.6.0 torchaudio==2.6.0 \
    --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
```

Record 10-30 s of your voice (quiet room, natural speech) and save it as
`reference/my_voice.wav` — see [`reference/README.md`](reference/README.md).
It is gitignored: your voice sample never leaves your machine.

## Usage

```bash
.venv/bin/python clone_speak.py \
  --ref-audio reference/my_voice.wav \
  --text "अरे भाऊ, काय करतोयस? आज gym ला गेला होतास का? आणि आजचं सगळ्यात महत्त्वाचं काम कोणतं?" \
  --language mr \
  --output out/checkin-morning.mp3
```

Options: `--exaggeration`, `--cfg-weight`, `--temperature`, `--seed`.
Long text is split into sentence chunks automatically. Supported
languages include `hi`, `en` and 20+ others; `mr` maps to `hi` (see
limitations).

To run the full agent, schedule the prompts in [`prompts/`](prompts/)
with your favourite cron + LLM setup, three times a day.

## Web UI (live demo interface)

Prefer buttons over flags? [`app.py`](app.py) is a small
[Gradio](https://www.gradio.app/) interface over the same pipeline:
pick a preset check-in line (morning / afternoon / evening) or type
your own, record your voice sample right in the browser (or upload one), and generate.

```bash
.venv/bin/pip install -r requirements-ui.txt
.venv/bin/python app.py   # then open http://127.0.0.1:7860
```

<!-- Screenshot: add docs/ui-screenshot.png and link it here. -->

The model loads once and stays in memory, so repeat generations skip
the load time — but synthesis itself is still CPU-slow (~5-8 minutes
per 15 s note, see measured numbers above). The UI shows progress and
says so honestly; it is a demo surface, not a live conversation. Your
reference sample is processed only on your machine and never uploaded.

## Roadmap

- **Fast pipeline experiment:** Kokoro-82M Hindi TTS (Apache-2.0, ONNX,
  faster than realtime on CPU) + OpenVoice V2 tone-colour conversion
  (MIT) — target: seconds instead of minutes, at some cost to voice match.
- **IndicF5** for native Marathi once the gated Hugging Face licence is
  accepted.
- Cleaner 30 s reference sample (Marathi + English) to push past 80%.
- Keep the model loaded in a small local service to skip per-run load time.

## Ethics & privacy

Only clone voices with the speaker's explicit permission — mine is my own.
Reference audio is gitignored and never committed. Generated audio carries
an inaudible watermark. If you fork this, keep it that way.

## License

MIT © 2026 Mohnish Giripunje. Chatterbox is MIT-licensed by Resemble AI.
