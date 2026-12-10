from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from services import mentor_lab

from api.lab_endpoints import require_admin

# The Mentor Lab endpoints are internal testing views: they now need the same administrator token as the Developer Lab.
router = APIRouter(prefix='/api/mentor', tags=['Mentor Lab'], dependencies=[Depends(require_admin)])


@router.get('/snapshot')
def snapshot(window: Literal['session','24h','7d','30d','all']='7d', since: str | None=None,
             x_user_id: str=Header(default='default_user', max_length=128)):
    try:
        return mentor_lab.snapshot(x_user_id, window, since)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get('/trace/{event_id}')
def trace(event_id: int, x_user_id: str=Header(default='default_user', max_length=128)):
    result = mentor_lab.trace(x_user_id, event_id)
    if result is None:
        raise HTTPException(404, 'Event not found for this player')
    return result


@router.get('/export')
def export(format: Literal['json','csv']='json', window: Literal['session','24h','7d','30d','all']='7d',
           since: str | None=None, x_user_id: str=Header(default='default_user', max_length=128)):
    data = snapshot(window, since, x_user_id)
    if format == 'json':
        return data
    return Response(mentor_lab.csv_export(data), media_type='text/csv', headers={'Content-Disposition':'attachment; filename="mentor-metrics.csv"'})


class Maintenance(BaseModel):
    action: Literal['clear','cleanup']
    confirmation: str


@router.post('/maintenance')
def maintenance(body: Maintenance, x_mentor_token: str=Header(default='')):
    try:
        return mentor_lab.maintenance(body.action, body.confirmation, x_mentor_token)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
