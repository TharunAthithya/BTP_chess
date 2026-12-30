from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from api.training_endpoints import get_current_user
from services import game_import, profile_view

router = APIRouter(prefix='/api/profile', tags=['Player profile'])


@router.get('')
def profile(user: str = Depends(get_current_user)):
    """Where the player stands and what to do next, built only from stored evidence."""
    return profile_view.build(user)


class ChessAccount(BaseModel):
    site: str
    username: str


@router.get('/other-games')
def other_games(user: str = Depends(get_current_user)):
    """The linked Chess.com or Lichess account and how far its games have been checked."""
    return game_import.status(user)


class TriedMove(BaseModel):
    fen: str
    move: str


@router.post('/check-move')
def check_move(body: TriedMove, user: str = Depends(get_current_user)):
    """How good the player's own answer is in one of their opening mistakes."""
    try:
        return game_import.check_move(user, body.fen, body.move)
    except game_import.ImportProblem as problem:
        raise HTTPException(problem.status, str(problem)) from problem


@router.post('/other-games')
def link_other_games(body: ChessAccount, user: str = Depends(get_current_user)):
    try:
        return game_import.link(user, body.site, body.username)
    except game_import.ImportProblem as problem:
        raise HTTPException(problem.status, str(problem)) from problem
