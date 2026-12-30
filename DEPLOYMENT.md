# Friends beta on Railway

Prepared on 2026-12-07. This guide describes a future deployment. No Railway project, service, domain, subscription, or payment configuration was created.

## What will run

One Docker service builds `chess-frontend` and serves it alongside FastAPI. The container starts with `python start.py` in `/app/backend`, binds to `0.0.0.0:$PORT`, and uses one Uvicorn worker. The older `frontend` directory is excluded from the image.

The intended audience is 5–6 invited friends, usually with 1–2 people online together. One expensive analysis request runs at a time. Another request waits up to 40 seconds, with at most 20 waiting, and then receives a clear busy response. The browser's existing retry controls can resubmit it. Leave the concurrency and worker defaults at one for this beta.

Railway currently offers $5 of monthly resource usage on its Free plan, with a 1 vCPU / 0.5 GB RAM limit per service and one 0.5 GB volume. Free services sleep when idle. Exhausting credits stops services until the next cycle. New trial accounts have additional expiration and volume-retention rules, so check the workspace plan and retention notice before storing friends' data. [Current Free plan and trial rules](https://docs.railway.com/pricing/free-plan)

## Exact settings to use after deployment is approved

1. Connect `TharunAthithya/BTP_chess` and select the `coach_brain` source branch in Railway. This branch contains the root Dockerfile, backend deployment changes and active `chess-frontend`. Confirm that Railway's selected commit contains those paths before building. Review `git status` and push the intended changes on that branch.
2. Create one service using the repository root `/`. Use the root `Dockerfile`. Leave the custom build and start commands empty so Railway uses the Dockerfile. If explicit Dockerfile configuration is needed, set `RAILWAY_DOCKERFILE_PATH=Dockerfile`.
3. Attach one fresh volume at `/data`. Railway supplies `RAILWAY_VOLUME_MOUNT_PATH=/data`. Both `/data/accounts.db` and `/data/chess_coach.db` are initialized on first use. Keep this same volume attached through restarts and redeploys.
4. Set the healthcheck path to `/api/health` and timeout to 120 seconds. Railway supplies `PORT`; leave its value automatic. The start command verifies Stockfish's UCI handshake before opening the HTTP listener.
5. Use one replica, at most 1 vCPU, and 512 MB RAM. Keep the Free plan's sleep behavior. Linked Chess.com/Lichess accounts are checked for new games every 6 hours only while the service is awake; these outgoing requests can also delay sleep. Avoid uptime pings that keep the instance awake.
6. Set `AURA_INVITE_CODE` to a private value of at least 16 characters. Generate one locally with `python -c "import secrets; print(secrets.token_urlsafe(24))"`. Share it privately with friends. Signup asks for this code. Existing accounts log in with their own password. Signup shows a recovery code once, which is the only way to reset a forgotten password; there is no email.
7. Generate the service's Railway HTTPS domain when deployment is approved. Set `AURA_ALLOWED_ORIGINS` to that exact origin, for example `https://your-service.up.railway.app`, with no trailing slash. Redeploy after changing environment variables. Review the staged changes before clicking Deploy.

Keep the Dockerfile defaults below.

- `AURA_ENV=production`
- `AURA_DATA_DIR=/data`
- `STOCKFISH_PATH=/usr/local/bin/stockfish`
- `STOCKFISH_THREADS=1`
- `STOCKFISH_HASH_MB=32`
- `STOCKFISH_SEARCH_SECONDS=0.3`
- `STOCKFISH_LONG_SEARCH_SECONDS=1` (used only by the second look at doubtful moves in a review)
- `STOCKFISH_CONCURRENCY=1`

The other engine defaults are `STOCKFISH_MULTIPV=5`, `STOCKFISH_CONTEXT_SECONDS=90`, and `STOCKFISH_QUEUE_SECONDS=3`. A busy engine returns HTTP 503 with a retry hint. Aura's replies during a game use a separate lane with one more Stockfish process, so allow memory for two processes at `STOCKFISH_CONCURRENCY=1`. Request bodies are limited to 256 KiB, password hashing is serialized, and sign-in/signup attempts are limited to 30 per minute across this small instance. A long analysis that reaches its context budget also returns a retryable error. Adaptive Elo and skill selection still use the existing code; the capped search budget can change evaluations and move choices. The cache namespace includes the executable hash and resource settings.

Leave `GEMINI_API_KEY` blank to use the existing engine-grounded coaching fallback without external model requests. Add an existing key only if you choose to use its quota.

The optional owner dashboard at `#owner` requires both a signed-in `TharunAthithya` account and a separate private code. Set `AURA_OWNER_USERNAME=TharunAthithya` and `AURA_OWNER_CODE` to a newly generated value of at least 32 characters in Railway Variables. Save the code in a password manager; never put its value in code or share it with beta players. Leave `AURA_ADMIN_TOKEN` unset: that token enables the separate Developer and Mentor Labs. The owner dashboard has an All users option for combined account metrics and a username dropdown for each player's read-only Dev Lab records. Shared cache entries and server operations remain sitewide; account-specific activity and newly attributed cache lookups and Stockfish calls appear for a selected user. Chat history, passwords, maintenance actions and exports are excluded; game moves and engine positions are visible to the owner. Actual CPU, RAM, volume usage, network and cost remain in Railway Metrics and Workspace Usage. Redeploy after adding variables.

When a username is selected, the health tab shows that account's recorded activity, Caches shows attributed lookup measurements, and Engine shows attributed Stockfish calls. Previous cache and engine records cannot be assigned retrospectively; a newly analysed game creates new measurements. Audit still shows a sitewide-only notice. The live coaching pipeline bypasses `personalized_cache` to prevent cross-player content leaks, so its per-user lookup count is normally zero. Select All users for shared cache entries and operational measurements, which may also include legacy records.

See [backend environment examples](backend/.env.example) for all variable names. Never put an API key, invitation code, session token, or production database into Git.

## Frontend API and CORS

The packaged frontend uses its own origin for `/api` requests, so leave `VITE_API_BASE_URL` empty. Authentication uses revocable bearer tokens in browser localStorage and an Authorization header. Serve the app over Railway HTTPS. Cookie credentials are disabled in CORS.

For a separately hosted frontend, set `VITE_API_BASE_URL=https://your-backend.up.railway.app` before building it and list the frontend's exact origin in backend `AURA_ALLOWED_ORIGINS`. This is a Vite build-time value. The root Dockerfile also accepts it as a build argument. Rebuild after changing it. [Frontend environment example](chess-frontend/.env.example)

## Build-source troubleshooting

If the build says Railpack could not determine how to build the app and its file list contains only the older `frontend` alongside `backend`, inspect the selected branch and commit. The failed deployment inspected on 2026-12-07 used the older `main` tree. The prepared Docker build is on `coach_brain`.

In the service's Settings → Source section, select `coach_brain` under Branch connected to production and keep the root directory at `/`. Railway detects the root Dockerfile automatically.

If the branch control is disabled with “Could not load branches,” check the Railway GitHub App installation for the `TharunAthithya` account and grant access to `BTP_chess`. Refresh the branch list after that access is restored. This repository was absent from the available source-repository list during the inspection. GitHub access changes require the repository owner's approval.

Railway's legacy `railway.json` and `railway.toml` configuration is being retired. The existing Dockerfile supplies the build and start instructions. [Railway build detection and configuration reference](https://docs.railway.com/config-as-code/reference)

## Storage and backups

Both databases use SQLite WAL mode and a busy timeout. Production startup refuses to run without the configured Railway volume mount or with database paths outside that mount. Credentials, sessions and welcome preferences live in `accounts.db`. Games, progress, practice sessions and caches live in `chess_coach.db`.

Start the beta with an empty volume. Do not upload the personal development database. It has been removed from the Git index while its local file is retained. Earlier Git commits can still contain that database; this change does not rewrite repository history.

A restart or redeploy with the same volume retains data. Deleting the volume, allowing a trial retention deadline to expire, or changing to a new empty volume loses access to that data. Railway volume storage persists independently of the container filesystem. [Volume lifecycle and mount documentation](https://docs.railway.com/volumes)

Take consistent SQLite backups using the SQLite backup API, or stop the service before copying the database files. Copying just a live `.db` file can omit changes in its WAL. Back up both databases together and keep backups private. Track volume usage because cached analysis grows with play.

## Stockfish build and license

The Linux image downloads the official Stockfish 18 generic x86-64 archive and verifies its fixed SHA-256 checksum. The binary is tested on the same Debian Trixie base used at runtime. This variant requires no AVX2 or BMI2 CPU features. Docker builds must target `linux/amd64`.

The GPLv3 license, exact source revision, download URL and checksum are included in [the Stockfish notice](third_party/stockfish/README.md) and copied into the image. The ignored Windows executable is excluded from the image. Windows development continues to use it by default; override its absolute path with `STOCKFISH_PATH`.

## Local checks before approval

From the repository root, build without publishing.

```powershell
docker build --platform linux/amd64 -t chess-coach:friends-beta .
```

For Windows development, run the following from `backend`.

```powershell
.\venv\Scripts\python.exe test_stockfish.py
.\venv\Scripts\python.exe start.py
```

Use `AURA_ENV=development` locally. For a local production-container check, attach a fresh named Docker volume at `/data`, set `RAILWAY_VOLUME_MOUNT_PATH=/data` to simulate Railway's mount variable, provide a test invitation code, and bind the published port to `127.0.0.1`.

## Verification recorded

- The Linux image built with the pinned dependencies and verified Stockfish archive. UCI returned `uciok` and `readyok` and produced a legal move through Python.
- The Windows development binary produced a legal move through the shared bounded launcher.
- A local Linux container limited to 1 CPU and 512 MB passed invited signup, login, adaptive bot move, full-game review, cached review, move analysis, real Improve practice generation, and Beginner lesson generation.
- Two-account HTTP checks rejected foreign player IDs, foreign headers and session IDs, and unauthenticated data requests. Missing JSON player IDs were bound to the authenticated player.
- CORS allowed the configured origin, rejected an unlisted origin, and preserved CORS headers on authentication errors.
- Restarting the same container with the same volume retained login credentials, bearer sessions, welcome preferences, reviewed games, Improve sessions and Beginner lessons.
- Replacing the container with the final image while retaining that volume also preserved those records. The final image's live engine and 256 KiB request limit passed.
- Affected backend regression suites passed 56 tests. The production frontend build passed. Vite reported its existing large-bundle advisory.

Railway deployment, its real HTTPS origin, cold-start timing, hosted CPU/RAM behavior under several friends playing, and optional live Gemini responses remain unverified. Full browser gameplay was not repeated as part of this deployment change; the container check exercised the actual HTTP APIs and packaged frontend delivery.

## Approval gate

Review these changes and the desired Free-plan settings first. Creating a Railway service, publishing a domain, entering payment details, or enabling a paid plan requires your explicit approval.
