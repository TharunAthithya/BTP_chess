"""One bounded UCI process at a time, shared by every engine caller."""
import copy
import hashlib
import os
import shutil
import threading
import time
from pathlib import Path

import chess.engine

from settings import BACKEND_DIR


def positive_number(name, default, converter=float):
    value = converter(os.environ.get(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero.")
    return value


STOCKFISH_PATH = Path(os.environ.get("STOCKFISH_PATH") or
                      (str(BACKEND_DIR / "engines" / "stockfish.exe") if os.name == "nt"
                       else shutil.which("stockfish") or "/usr/games/stockfish"))
THREADS = positive_number("STOCKFISH_THREADS", 1, int)
HASH_MB = positive_number("STOCKFISH_HASH_MB", 32, int)
SEARCH_SECONDS = positive_number("STOCKFISH_SEARCH_SECONDS", .3)
LONG_SEARCH_SECONDS = positive_number("STOCKFISH_LONG_SEARCH_SECONDS", 1)   # the most a second look may use
CONTEXT_SECONDS = positive_number("STOCKFISH_CONTEXT_SECONDS", 90)
MAX_MULTIPV = positive_number("STOCKFISH_MULTIPV", 5, int)
SLOTS = positive_number("STOCKFISH_CONCURRENCY", 1, int)
QUEUE_SECONDS = positive_number("STOCKFISH_QUEUE_SECONDS", 3)
ENGINE_SLOTS = threading.BoundedSemaphore(SLOTS)
# Aura's replies have their own lane, so a game never stops because another game is being reviewed.
PLAY_SLOTS = threading.BoundedSemaphore(1)
PLAY_QUEUE_SECONDS = 8   # the app waits 15 seconds for a reply
if STOCKFISH_PATH.is_file():
    with STOCKFISH_PATH.open("rb") as binary:
        engine_digest = hashlib.file_digest(binary, "sha256").hexdigest()
else:
    engine_digest = "unavailable"
CACHE_VERSION = f"bounded-v1:{SEARCH_SECONDS}:{THREADS}:{HASH_MB}:{MAX_MULTIPV}:{engine_digest}"


_live_lock = threading.Lock()
_live_count = 0
_live_last = float("-inf")


def live_use(started):
    """Requests from people using the site; background work waits for them."""
    global _live_count, _live_last
    with _live_lock:
        _live_count += 1 if started else -1
        _live_last = time.monotonic()


def seconds_since_live_use():
    with _live_lock:
        return 0 if _live_count else time.monotonic() - _live_last


class EngineUnavailable(RuntimeError):
    pass


class EngineBusy(EngineUnavailable):
    pass


class LongLimit(chess.engine.Limit):
    """A search that may use LONG_SEARCH_SECONDS; every other search is held to SEARCH_SECONDS."""


class BoundedEngine:
    def __init__(self, engine):
        self.engine = engine
        self.deadline = time.monotonic() + CONTEXT_SECONDS

    def limit(self, limit):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise EngineBusy("Engine work reached its time budget. Please retry.")
        bounded = copy.copy(limit) if limit else chess.engine.Limit()
        most = LONG_SEARCH_SECONDS if isinstance(limit, LongLimit) else SEARCH_SECONDS
        bounded.time = min(bounded.time or most, most, remaining)
        # Clock-based searches must also obey the wall-clock allowance above.
        bounded.white_clock = bounded.black_clock = None
        bounded.white_inc = bounded.black_inc = None
        return bounded

    def analyse(self, board, limit, *args, **kwargs):
        if kwargs.get("multipv"):
            kwargs["multipv"] = min(kwargs["multipv"], MAX_MULTIPV)
        try:
            if isinstance(limit, LongLimit):
                return self.finished(board, self.limit(limit), **kwargs)
            return self.engine.analyse(board, self.limit(limit), *args, **kwargs)
        except (chess.engine.EngineError, TimeoutError) as error:
            raise EngineUnavailable("Stockfish stopped or timed out. Please retry.") from error

    def finished(self, board, limit, **kwargs):
        """The deepest finished result. A search stopped by the clock can end on a bound ("at least +0.5") with its line cut off."""
        last = exact = None
        with self.engine.analysis(board, limit, **kwargs) as search:
            for info in search:
                if info.get("pv") and "score" in info:
                    last = info
                    if not info.get("lowerbound") and not info.get("upperbound"):
                        exact = info
        if last is None:
            raise EngineUnavailable("Stockfish gave no answer. Please retry.")
        return exact or last

    def play(self, board, limit, *args, **kwargs):
        try:
            return self.engine.play(board, self.limit(limit), *args, **kwargs)
        except (chess.engine.EngineError, TimeoutError) as error:
            raise EngineUnavailable("Stockfish stopped or timed out. Please retry.") from error

    def __getattr__(self, name):
        return getattr(self.engine, name)


def start_engine():
    if not STOCKFISH_PATH.is_file():
        raise EngineUnavailable(f"Stockfish is unavailable at {STOCKFISH_PATH}. Set STOCKFISH_PATH to an executable.")
    try:
        engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH), timeout=5)
    except (OSError, chess.engine.EngineError, TimeoutError) as error:
        raise EngineUnavailable("Stockfish could not complete its UCI handshake. Check its path and platform.") from error
    try:
        engine.configure({"Threads": THREADS, "Hash": HASH_MB})
        engine.ping()
    except Exception:
        engine.close()
        raise
    return engine
