"""Developer Lab (testing phase). Every route except /status requires the administrator token."""
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from services import dev_lab

router = APIRouter(prefix='/api/lab', tags=['Developer Lab'])


def require_admin(x_admin_token: str = Header(default='', alias='X-Admin-Token')):
    if not dev_lab.enabled():
        raise HTTPException(503, 'The Developer Lab is disabled. Set AURA_ADMIN_TOKEN (32+ characters) in backend/.env and restart the server.')
    if not dev_lab.authorised(x_admin_token):
        raise HTTPException(403, 'Administrator token required.')
    return True


@router.get('/status')
def status():
    return {'enabled': dev_lab.enabled()}


@router.get('/session', dependencies=[Depends(require_admin)])
def session():
    return {'ok': True}


@router.get('/players', dependencies=[Depends(require_admin)])
def players():
    return dev_lab.players()


@router.get('/decisions', dependencies=[Depends(require_admin)])
def decisions(player: str = Query(max_length=128)):
    return dev_lab.roots(player)


@router.get('/trace/{kind}/{item}', dependencies=[Depends(require_admin)])
def trace(kind: Literal['game', 'exercise', 'tutor'], item: str, player: str = Query(max_length=128)):
    result = (dev_lab.trace_game(player, int(item)) if kind == 'game' and item.isdigit()
              else dev_lab.trace_exercise(player, item) if kind == 'exercise'
              else dev_lab.trace_tutor(player, int(item)) if kind == 'tutor' and item.isdigit() else None)
    if result is None:
        raise HTTPException(404, 'Nothing recorded with that id for this player.')
    return result


@router.get('/engine', dependencies=[Depends(require_admin)])
def engine(limit: int = Query(100, ge=1, le=500), caller: str | None = None, outcome: Literal['success', 'error'] | None = None):
    return dev_lab.engine_requests(limit, caller, outcome)


@router.get('/engine/{request_id}', dependencies=[Depends(require_admin)])
def engine_request(request_id: int):
    result = dev_lab.engine_request(request_id)
    if result is None:
        raise HTTPException(404, 'Engine request not found.')
    return result


@router.get('/cache', dependencies=[Depends(require_admin)])
def cache():
    return dev_lab.caches()


@router.get('/model', dependencies=[Depends(require_admin)])
def model(player: str = Query(max_length=128)):
    return dev_lab.model(player)


@router.get('/health', dependencies=[Depends(require_admin)])
def health():
    return dev_lab.health()


@router.get('/export', dependencies=[Depends(require_admin)])
def export(player: str = Query(max_length=128)):
    return dev_lab.export(player)


class Maintenance(BaseModel):
    action: Literal['clear', 'cleanup']
    confirmation: str


@router.post('/cache/maintenance', dependencies=[Depends(require_admin)])
def maintenance(body: Maintenance):
    try:
        return dev_lab.cache_maintenance(body.action, body.confirmation)
    except ValueError as error:
        raise HTTPException(422, str(error))


@router.get('/audit', dependencies=[Depends(require_admin)])
def audit():
    return dev_lab.audit()
