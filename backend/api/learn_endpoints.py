from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from api.training_endpoints import get_current_user
from api.improve_endpoints import run, Move
from training import learn_service as service
from training.improve_service import LOCK

router=APIRouter(prefix='/api/learn',tags=['Learn'])

class Start(BaseModel):
    skill: str = Field(max_length=80)
    beginner: bool = False

class Action(BaseModel):
    action: str = Field(max_length=30)
    exercise_id: str
    answer: str = Field(default='',max_length=2000)

class LearnMove(Move):
    active_seconds: float | None = Field(default=None,ge=0,le=600,allow_inf_nan=False)

@router.get('/skills')
def skills(user=Depends(get_current_user)):
    return run(service.catalog,user)

@router.post('/sessions')
def start(body:Start,user=Depends(get_current_user)):
    with LOCK:
        return run(service.start_beginner if body.beginner else service.start,user,body.skill)

@router.get('/sessions/{sid}')
def current(sid:str,user=Depends(get_current_user)):
    with LOCK: return service.public(run(service.load,sid,user))

@router.post('/sessions/{sid}/move')
def move(sid:str,body:LearnMove,user=Depends(get_current_user)):
    with LOCK: return run(service.move,run(service.load,sid,user),body.move,body.fen,body.request_id,body.active_seconds)

@router.post('/sessions/{sid}/action')
def action(sid:str,body:Action,user=Depends(get_current_user)):
    with LOCK: return run(service.action,run(service.load,sid,user),body.action,body.exercise_id,body.answer)
