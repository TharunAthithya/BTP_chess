from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from api.training_endpoints import get_current_user
from training import improve_service as service
import chess.engine
from services.engine_runtime import EngineUnavailable

router=APIRouter(prefix='/api/improve',tags=['Improve'])

class Start(BaseModel):
    weakness_key: str
class Move(BaseModel):
    move: str
    fen: str
    request_id: str = Field(min_length=1,max_length=100)
class Chat(BaseModel):
    message: str = Field(min_length=1,max_length=2000)
    reveal: bool = False
    exercise_id: str

class Guide(BaseModel):
    action: str
    answer: str = Field(default='', max_length=100)
    exercise_id: str

class Reflection(BaseModel):
    intent: str
    explanation: str = Field(default='', max_length=2000)
    exercise_id: str

@router.post('/sessions/{sid}/guide')
def guide(sid:str, body:Guide, user=Depends(get_current_user)):
    from training.improve_coaching import guide as coach
    with service.LOCK:
        state=run(service.load,sid,user)
        if state['exercise']['id'] != body.exercise_id: raise HTTPException(409,'The exercise changed.')
        if state.get('source') == 'improve_adaptive': raise HTTPException(400,'Use the adaptive learning controls for this session.')
        return run(coach,state,body.action,body.answer)

@router.post('/sessions/{sid}/reflect')
def reflect(sid:str, body:Reflection, user=Depends(get_current_user)):
    from training.improve_coaching import reflect as coach
    with service.LOCK:
        state=run(service.load,sid,user)
        if state.get('source') == 'improve_adaptive': raise HTTPException(400,'Use the adaptive learning controls for this session.')
        return run(coach,state,body.intent,body.explanation,body.exercise_id)

def run(fn,*args):
    try: return fn(*args)
    except EngineUnavailable as e: raise HTTPException(503, str(e), headers={"Retry-After": "2"}) from e
    except ValueError as e: raise HTTPException(400,str(e))
    except (FileNotFoundError,TimeoutError) as e: raise HTTPException(503,'The chess engine is unavailable. Please retry.') from e
    except chess.engine.EngineError as e: raise HTTPException(503,'The chess engine stopped unexpectedly. Your position is preserved; please retry.') from e

@router.get('/weaknesses')
def weaknesses(user=Depends(get_current_user)):
    return run(service.profile,user)

@router.get('/summary')
def summary(user=Depends(get_current_user)):
    return run(service.summary,user)


@router.get('/games/{game_id}/recommendation')
def game_recommendation(game_id: int, user=Depends(get_current_user)):
    return run(service.game_recommendation, user, game_id)

@router.get('/journey')
def journey(key:str,user=Depends(get_current_user)):
    item=next((w for w in run(service.profile,user) if w['key']==key),None)
    if not item: raise HTTPException(404,'This weakness was not found for this player.')
    return {'key':item['key'],'name':item['name'],'journey':item.get('journey'),'evidence':item.get('evidence'),'habit':item.get('habit')}

@router.post('/sessions')
def start(body:Start,user=Depends(get_current_user)):
    with service.LOCK: return run(service.start,user,body.weakness_key)

@router.get('/sessions/{sid}')
def current(sid:str,user=Depends(get_current_user)):
    from training import learn_service
    try:
        shared = learn_service.load(sid, user)
    except ValueError:
        shared = None
    if shared and shared.get('version') == 2:
        return {**learn_service.public(shared), 'source':'improve_adaptive'}
    return service.public(run(service.load,sid,user))

@router.post('/sessions/{sid}/move')
def move(sid:str,body:Move,user=Depends(get_current_user)):
    with service.LOCK: return run(service.attempt,run(service.load,sid,user),body.move,body.fen,body.request_id)

@router.post('/sessions/{sid}/next')
def next_position(sid:str,user=Depends(get_current_user)):
    with service.LOCK:
        state=run(service.load,sid,user)
        if state.get('source') == 'improve_adaptive':
            from training.learn_service import action
            return run(action,state,'next',state['exercise']['id'])
        if not state['exercise']['complete']: raise HTTPException(400,'Finish the current exercise first.')
        if state['stage']=='PROVE': run(service.new_prove_game,state)
        else: run(service.new_exercise,state)
        service.save(state)
        return service.public(state)

@router.post('/sessions/{sid}/end')
def end_game(sid:str,user=Depends(get_current_user)):
    with service.LOCK:
        state=run(service.load,sid,user)
        if state.get('source') == 'improve_adaptive':
            from training.learn_service import action
            return run(action,state,'end',state['exercise']['id'])
        exercise=state['exercise']
        if exercise.get('mode')!='full_game' or exercise['complete']:
            raise HTTPException(400,'No full game is active.')
        board=chess.Board(exercise['fen'])
        service.finish_prove_game(state,board,exercise['player_color']=='w')
        service.save(state)
        return service.public(state)

@router.post('/sessions/{sid}/chat')
def chat(sid:str,body:Chat,user=Depends(get_current_user)):
    with service.LOCK:
        state=run(service.load,sid,user)
        if state['exercise']['id']!=body.exercise_id: raise HTTPException(409,'The exercise changed. Please ask again.')
        return run(service.chat,state,body.message,body.reveal)
