"""Deterministic browser fixture; real lesson API with isolated disposable records."""
import tempfile
from pathlib import Path
import database
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.learn_endpoints import router
from training import learn_service as service
from test_learn_lessons import sample
import uvicorn


def generate(state):
    ex = sample(state['skill'], black=state['level'] > 1)['exercise']
    if state['level'] > 1:
        ex['phase'] = 'practice'
    state['exercise'] = ex


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='learn-studio-browser-', dir='scratch') as folder:
        database.DB_PATH = Path(folder)/'test.db'
        database.create_database()
        service.generate = generate
        from analysis import training_coach
        training_coach.handle_training_chat = lambda *args, **kwargs: {'answer': 'A pinned piece cannot leave the line because its king would be in check.'}
        app = FastAPI()
        app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])
        app.include_router(router)
        uvicorn.run(app, host='127.0.0.1', port=8019)
