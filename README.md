# Music Cafe V4.0 — lightweight edition

Python Discord voice worker + FFmpeg + YouTube Music discovery + optional Vercel operator dashboard. No Java, Lavalink, Spotify credentials or Jamendo. Discovery does not grant audio rights. The catalog is empty by design: add recordings you are authorized to share in Discord. No extraction of YouTube audio is included. Multiple local catalog providers can be labeled; no remote audio provider is bundled.

## Quick start (Docker)
1. Reuse your existing Discord application at https://discord.com/developers/applications. Invite with bot and applications.commands scopes; grant View Channel, Send Messages, Embed Links, Connect and Speak. Enable voice-channel text chat permissions. Do not share your token.
2. Install Docker Desktop or Docker Engine with Compose. Extract this ZIP, open its folder, copy `.env.example` to `.env` (Windows PowerShell: `Copy-Item .env.example .env`; Linux: `cp .env.example .env`). Set DISCORD_TOKEN. Keep the other defaults.
3. Place an authorized MP3/WAV/FLAC/OGG/M4A/Opus file in `media/`. Edit `catalog.json`, for example:
```json
[{"title":"My recording","artist":"My artist","file":"recording.mp3","duration":120,"approved":true,"provider":"my-library","video_id":""}]
```
Only set approved when you have permission to rebroadcast. Optional video_id identifies the exact YouTube Music recording for matching; optional image is an HTTPS artwork URL you may use. Duration is seconds. The catalog is reread on search.
4. Run `docker compose up -d --build` and `docker compose logs -f bot`. Join a voice channel and use `/play song:My recording`. Choose a result. `/discover_music` searches YouTube Music even when no audio is available. `/import_music` takes a YouTube Music playlist ID, not a URL, and queues only approved matches (up to 50).
5. To stop: `docker compose down`. The `data/` directory persists. Copy your existing music.db into data/music.db before starting to preserve the original playlist table. Back it up first.

## Commands
`/play`, `/discover_music`, `/import_music`, `/pause`, `/skip`, `/stop`, `/previous`, `/queue`, `/shuffle`, `/loop`, `/favorite`, `/auto`, `/disconnect`, `/volume`, `/playlist operation:save|view|load|delete name:...`, `/lyrics` (external lyrics lookup, not live synchronized display). Autoplay selects another approved recording by the same artist. Controls are restricted to users in the bot's voice channel. Queue limit 100; discovery cache 128 entries, two-minute TTL. Empty voice channels disconnect after about two minutes. Discord.py handles gateway reconnection; interrupted audio sessions are not restored.

## Free hybrid hosting
Vercel cannot run a permanent voice worker. Use an eligible Oracle Always Free VM or another always-on machine. Free capacity and uptime are not guaranteed; Oracle may require payment card verification. On Ubuntu install Docker Engine and Compose using https://docs.docker.com/engine/install/ubuntu/. Upload the project with SCP or clone a private GitHub repository; upload authorized media separately. Configure .env on the VM, run the Docker commands above. No inbound application port is needed; allow outbound Discord voice UDP and HTTPS. Keep SSH restricted. Never commit .env, media or data. Monitor memory and disk with `docker stats` and `df -h`.

## Optional Vercel dashboard
Create a Supabase project, run `database/schema.sql` in SQL Editor. Put SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in worker .env. Import repository into Vercel, root directory `web`, framework Other, no build command, output directory `.`. Set the same two Supabase variables plus a strong random DASHBOARD_PASSWORD in Vercel environment settings. Deploy. Enter password on dashboard to see playback and issue pause/skip/stop/volume commands. This is a private operator dashboard, not public Discord OAuth; operators can control all connected guilds. Use HTTPS. Supabase stores status and commands; playlists remain local SQLite in this edition. Run one worker only. Dashboard polls every 20 seconds; commands older than 60 seconds are ignored. Free tier quotas apply. No deployment has been performed.

## Troubleshooting and tests
If discovery fails, local catalog search still works. If a mainstream track is discovered but absent from the catalog, it cannot play. Check file names and rights. If voice fails, check permissions, outbound UDP, dependencies and Docker logs. Update discord.py when Discord changes voice protocol. Run `python -m unittest discover -s tests` from the root for offline matching tests. Python and JavaScript syntax checks do not verify live integrations. Lyrics are a link only; remote provider streaming, cloud playlist synchronization, Spotify import, and full playback restoration are not included.
