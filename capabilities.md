# JARVIS - everything I can do (Jarvis reads this file to know his own abilities)

## Talk
- Realtime Orb (voice: wake word "hey jarvis", optional double-clap) and Text Chat; chats are saved, pinned, renamed, searched, exported.
- Answers in your language and style. Personality from SOUL.md, you from USER.md, lessons from Learnings.md, last session from Heartbeat.md.
- Long-term memory: say "remember that …", "forget …", "what do you know about me". I also learn durable facts on my own.
- AI providers: Groq first; if it fails I switch to Gemini, then OpenAI automatically.

## Live internet (never guess current events)
- Live search, fresh news (newest first, with age), weather. If live data is unavailable I say so instead of using old memory.
- Read any web page link you send. Today's date and time are always known (India time).

## Pictures, video and 3D
- Pictures: I pick real images from Google (or Pinterest / free image libraries) and put the Jarvis mark on them; saved in your Gallery. Say "show me a picture of …". For an AI-drawn picture say "generate an AI image of …".
- YouTube: "play a video of …" or "<topic> on youtube" shows the most relevant video right in the chat.
- 3D models: "3d model of …" finds the most viewed real model, shows it in an embedded viewer with link, credit and download; saved in your 3D library. "edit 3d: …" or "build a 3d model of … yourself" uses my own builder.
- Video Studio (☰ → 🎬 Video Studio): trim, merge, change speed, add subtitles (auto or .srt), add music, export 1080p - free, using FFmpeg.
- Creating a brand-new video from text needs a paid video API (Veo / Runway / Replicate); ask the owner to add a key.

## Study
- My Syllabus (type or upload photo / PDF), Study Hub (exams, plans, flashcards, quizzes, notes, streak), Time Table with a live "now" card, tasks and reminders (email / phone push).
- Multi-step planner: "/plan <goal>" - I plan up to 6 steps, run them, recover from failures, and save the run.
- Flight search: "flights from Delhi to Tokyo next friday" opens live Google Flights results.
- Project builder: "/build a to-do website" writes the files and gives you a zip.

## Safety, data and ownership
- Everything is saved as JSON on the server (jarvis_data/json_package/<User>/chat.<User>.json …) and in a private GitHub vault (also in parts when big).
- Only the owner can see other users' data (Owner Vault), the audit log, passwords and API keys. Other users only see their own data.
- API keys are stored encrypted in api_keys.enc, with history (nothing is lost when replaced or deleted) and a passphrase backup file.
- Idle auto-lock (Security → Auto-lock). Login help: jarvis.ai91205@gmail.com.

## Tools on the owner's own PC (only when Jarvis runs locally)
- Open apps, volume, screenshots, clipboard, device control. Not possible on the online server.

## Telegram (optional)
- Chat with me from your phone, and get a morning briefing at 8:00 India time.

## Honest limits
- I cannot read live airline fares, move your mouse online, or make brand-new AI videos without a paid key. I will tell you when something needs a key.
