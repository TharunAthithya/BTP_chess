"""Run the real Mentor API on an isolated DB for headless browser verification."""
import tempfile
from pathlib import Path
import database
from services import mentor_telemetry
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.mentor_endpoints import router
import uvicorn

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='aura-mentor-browser-') as folder:
        database.DB_PATH = Path(folder) / 'mentor.db'
        database.create_database()
        mentor_telemetry.initialize()
        # Deterministic fixtures, never mixed with the player's data.
        mentor_telemetry.record('engine_cache', 'hit', 12)
        mentor_telemetry.record('engine_cache', 'miss', 28)
        for event in ['OPPORTUNITY_CREATED', 'EXECUTION_COMPLETED']:
            database.insert('coaching_history_events', dict(player_id='browser',session_id='trace',related_entity_id='fork',mode='test',event_type=event,payload='{"private":"not exported"}'))
        app = FastAPI()
        app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])
        app.include_router(router)
        uvicorn.run(app, host='127.0.0.1', port=8012)
