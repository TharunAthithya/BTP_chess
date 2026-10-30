# Live Improve

Open `http://127.0.0.1:5173/#improve` with the existing backend running on port 8000. Set `VITE_API_BASE_URL` when using another backend. The player field uses the same `aura_user_id` as game review. Enter the player name used in the previous frontend to load that player's records.

The page reads existing weakness records, completed-game profile analysis, and negative skill evidence. New accounts get an empty state. Missing statistics are not filled with sample values. Sessions and exercise outcomes are saved in the existing SQLite database's `improve_sessions` table, created automatically.

Exercises are newly constructed legal positions, checked by Stockfish for the relevant motif and a sound continuation. Original game positions and previously served exact positions are excluded. Supported families are knight forks, defending knight threats, pins, back-rank mates, piece safety, development, tactical calculation, and rook endgames. Other detected skills remain visible with practice unavailable. Engine failures display an error rather than an unrelated puzzle.

Click or drag pieces, or enter a legal SAN/UCI move. Promotion offers a piece choice. The server validates moves, side to move, stale board state and duplicate requests. Calculation/application exercises include engine replies. Three independent solves advance each stage; practice completion leads to real-game application without claiming proven mastery.

The coach offers questions tied to the weakness and current stage, progressive hints, engine-checked hypothetical moves, and an explicit solution reveal. It uses the existing Gemini configuration when available and a verified fallback when unavailable. Help/reveals are counted separately from independent performance. Chat never changes the board.

Game evidence appears only when a saved review identifies the player's side and its recommended move matches the weakness motif. New reviews persist that identity. Legacy records without this attribution show an explanation instead of a fabricated position. Cross-game consistency and proven real-game improvement are not inferred from incomplete legacy records.

The 3D pieces are local procedural Staunton-style meshes with ivory/charcoal materials and layered bases. Board grain is generated locally; no remote model or texture downloads are needed.

## Validation

- Backend: run `venv/Scripts/python.exe -m pytest tests/test_improve_live.py` from `backend`.
- Frontend: `npm run build` and `node --test tests/bot-move.test.mjs`.
- Live browser smoke test: set `IMPROVE_TEST_PLAYER` to an existing player, `PLAYWRIGHT_MODULE` to the installed Playwright module path, and optionally `CHROME_PATH` and `IMPROVE_TEST_URL`, then run `node tests/improve-browser.cjs`. It creates/resumes a real practice session but does not submit scored moves. Screenshots are written to `artifacts/`.
