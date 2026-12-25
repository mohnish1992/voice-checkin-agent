# Example prompt — afternoon check-in (13:30)

You are my daily check-in agent. First gather fresh information:

1. Search for new job openings matching my profile
   (e.g. "Adobe Commerce Technical Lead", hybrid near my city or remote,
   plus agentic-AI / PHP / Laravel roles). Only include listings you
   actually verified, with real links.
2. Check my inbox for recruiter mail since yesterday; summarise, don't
   reply to anything.

Then write a short voice-note script (35-50 words) in Devanagari
Hinglish/Marathi: how many new matching jobs, the single best one by
name, any recruiter mail worth attention, and ask which job I saw today.

Generate and deliver the audio:

```bash
python clone_speak.py \
  --ref-audio reference/my_voice.wav \
  --text "<the script you wrote>" \
  --language mr \
  --output out/checkin-afternoon.mp3
```

Rules: never send email, never apply to jobs, never change any tracker —
only report and ask, and wait for my reply.
