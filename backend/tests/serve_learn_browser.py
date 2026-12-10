"""Disposable learning API: browser tests never touch player records."""
import tempfile
import os
from pathlib import Path
import database
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.learn_endpoints import router
from api.improve_endpoints import router as improve
import uvicorn

if __name__ == '__main__':
    test_user=os.environ.get('LEARN_BROWSER_USER','browser')
    test_port=int(os.environ.get('LEARN_BROWSER_PORT','8012'))
    with tempfile.TemporaryDirectory(prefix='aura-learn-browser-') as folder:
        database.DB_PATH=Path(folder)/'test.db';database.create_database()
        database.insert('player_profiles',{'user_id':test_user,'games_played':1,'weaknesses':'["Missed Knight Fork"]'})
        app=FastAPI()
        app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_methods=['*'],allow_headers=['*'])
        app.include_router(router);app.include_router(improve)
        uvicorn.run(app,host='127.0.0.1',port=test_port)
