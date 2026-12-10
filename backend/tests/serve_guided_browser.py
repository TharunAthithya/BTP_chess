"""Disposable real-engine API for the guided-practice browser regression test."""
import tempfile
from pathlib import Path
import chess
import database
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.improve_endpoints import router
from training import improve_service as service
import uvicorn

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='aura-coach-browser-') as folder:
        database.DB_PATH = Path(folder) / 'test.db'
        database.create_database(); service.setup()
        for color in ['white', 'black']:
            user = 'coach-' + color
            board = chess.Board('3r3k/8/8/4N3/8/8/8/6K1 w - - 0 1')
            if color == 'black': board = board.mirror()
            database.insert('player_profiles', {'user_id':user, 'games_played':1, 'weaknesses':'["Missed Knight Fork"]'})
            service.save({'id':user,'user_id':user,'weakness':{'key':'profile:Missed Knight Fork','name':'Missed Knight Fork'},'stage':'RECOGNIZE','difficulty':1,'results':[], 'seen':[],
                'exercise':{'id':user+'-ex','fen':board.fen(),'initial_fen':board.fen(),'player_color':'w' if board.turn else 'b','plies':0,'attempts':0,'hints':0,'revealed':False,'complete':False,'messages':[],'responses':{},'requires_target_skill':True}})
        app = FastAPI()
        app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])
        app.include_router(router)
        uvicorn.run(app, host='127.0.0.1', port=8011)
