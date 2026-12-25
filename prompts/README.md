# Example check-in prompt templates

These are **sanitized examples** of the scheduled prompts that drive the
agent three times a day. Adapt them to your own scheduler (cron + an LLM
agent, a home server, GitHub Actions, etc.). Each run produces one short
voice note (35-50 words of text) and delivers it as a push notification /
chat message. The agent never sends email or changes anything on its own —
it only asks questions and waits for your reply.

| Slot      | Example time | Purpose                                        |
|-----------|--------------|------------------------------------------------|
| Morning   | 08:30        | Gym, day plan, today's top task                |
| Afternoon | 13:30        | New job matches + recruiter mail summary       |
| Evening   | 21:20        | Day review, follow-ups, tomorrow's top action  |

See `morning.md`, `afternoon.md`, `evening.md` in this folder.
