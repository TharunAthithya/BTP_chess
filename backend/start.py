"""Single-worker entry point for the volume-backed friends beta."""
import os
import uvicorn

from settings import PRODUCTION, validate_storage
from services.engine_runtime import start_engine


def main():
    validate_storage()
    if PRODUCTION and len(os.environ.get("AURA_INVITE_CODE", "")) < 16:
        raise RuntimeError("Set AURA_INVITE_CODE to a private invitation code of at least 16 characters.")
    # Fail before accepting traffic when the packaged engine cannot speak UCI.
    engine = start_engine()
    try:
        print(f"Stockfish UCI ready: {engine.id.get('name', 'unknown')}", flush=True)
    finally:
        engine.quit()
        engine.close()
    uvicorn.run("api.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), workers=1)


if __name__ == "__main__":
    main()
