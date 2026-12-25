# Your reference voice clip goes here

Put a short recording of the voice you want to clone in this folder,
for example `reference/my_voice.wav`, and pass it with `--ref-audio`.

What makes a good reference clip:

- 10-30 seconds of clean speech (the wrapper uses the first 20 s)
- Quiet room, phone ~20-30 cm from your mouth, no music/TV/fan noise
- Speak naturally in the language/style you want cloned
  (e.g. Marathi/Hinglish), normal pace, a few full sentences
- Any common format works: wav, mp3, m4a

**Privacy:** audio files in this folder are gitignored on purpose.
Your voice sample is biometric data — never commit it to a public repo.
Only clone voices you have explicit permission to clone.
