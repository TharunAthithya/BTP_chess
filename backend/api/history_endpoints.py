from fastapi import APIRouter, HTTPException, status
from typing import List, Dict, Any

from history.service import HistoryService
from history.models import PlayerHistoryProfile

router = APIRouter(
    prefix="/api/history",
    tags=["Coach Intelligence Observatory"]
)

@router.get("/players/{player_id}/dashboard", response_model=PlayerHistoryProfile, status_code=status.HTTP_200_OK)
def get_dashboard_stats(player_id: str):
    """
    Retrieves aggregated dashboard statistics across all history models.
    """
    try:
        profile = HistoryService.get_dashboard_stats(player_id)
        return profile
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load dashboard stats for {player_id}: {str(exc)}"
        )

@router.get("/players/{player_id}/events", status_code=status.HTTP_200_OK)
def get_player_events(player_id: str, limit: int = 100):
    """
    Retrieves chronological trace events for a player.
    """
    try:
        events = HistoryService.get_events(player_id, limit=limit)
        return {"player_id": player_id, "events": events}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load events for {player_id}: {str(exc)}"
        )

@router.get("/trace/{entity_id}", status_code=status.HTTP_200_OK)
def get_event_trace(entity_id: str):
    """
    Retrieves all trace events related to a specific entity (e.g. an Opportunity ID).
    """
    try:
        events = HistoryService.get_trace(entity_id)
        return {"entity_id": entity_id, "events": events}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load trace for {entity_id}: {str(exc)}"
        )

@router.get("/players/{player_id}/sessions", status_code=status.HTTP_200_OK)
def get_player_sessions(player_id: str, limit: int = 20):
    """
    Retrieves persisted session records.
    """
    try:
        sessions = HistoryService.get_sessions(player_id, limit=limit)
        return {"player_id": player_id, "sessions": sessions}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load sessions for {player_id}: {str(exc)}"
        )
