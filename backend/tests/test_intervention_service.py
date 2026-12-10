import pytest
from unittest.mock import patch, MagicMock
from coaching.intervention_service import decide_intervention
from coaching.models import CoachAction
from analysis.chess_interpreter import ChessEvent, EventType, Severity

def test_observe_does_not_call_gemini():
    analysis_result = {
        "best_move": "Nf3",
        "evaluation_before_cp": 50,
        "evaluation_after_cp": -40,
        "centipawn_loss": 10
    }
    with patch("skills.get_primary_skill") as mock_get:
        mock_get.return_value = {"primary_skill": None, "supporting_habit": None}

        result = decide_intervention(
            user_id="test_user",
            fen_before="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            move_san="e4",
            analysis_result=analysis_result,
            game_mode="GUIDED_TRAINING"
        )
        assert result["decision"].action == CoachAction.OBSERVE

def test_match_mode_does_not_call_gemini():
    analysis_result = {
        "best_move": "Nf3",
        "evaluation_before_cp": 50,
        "evaluation_after_cp": 1000,
        "centipawn_loss": 1050
    }
    with patch("skills.get_primary_skill") as mock_get:
        mock_get.return_value = {"primary_skill": None, "supporting_habit": None}

        result = decide_intervention(
            user_id="test_user",
            fen_before="2bq1rk1/1pp2ppp/3p1n2/4p3/1n2P3/3P1N2/2P1BPPP/BN1Q1RK1 b - - 0 1",
            move_san="c6",
            analysis_result=analysis_result,
            game_mode="MATCH"
        )
        assert result["decision"].action == CoachAction.OBSERVE
        assert result["decision"].reason == "MATCH_MODE_SILENT"

def test_meaningful_event_triggers_intervention():
    analysis_result = {
        "best_move": "Bxe4",
        "evaluation_before_cp": 50,
        "evaluation_after_cp": -400,
        "centipawn_loss": 450
    }
    with patch("skills.get_primary_skill") as mock_get:
        from skills.models import PlayerSkillState, SkillStatus
        skill = PlayerSkillState(player_id="test", skill_id="basic_calculation", status=SkillStatus.LEARNING)
        mock_get.return_value = {"primary_skill": skill, "supporting_habit": None}

        with patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked") as mock_interp:
            mock_event = ChessEvent(
                event_type=EventType.CALCULATION_FAILURE,
                severity=Severity.CRITICAL,
                theme="CALCULATION",
                move="c6",
                evaluation_before=0.5,
                evaluation_after=-4.0,
                evaluation_loss=4.5,
                side="black",
                confidence=0.9
            )
            mock_interp.return_value = {"primary_event": mock_event, "secondary_events": []}

            result = decide_intervention(
                user_id="test_user",
                fen_before="2bq1rk1/1pp2ppp/3p1n2/4p3/1n2P3/3P1N2/2P1BPPP/BN1Q1RK1 b - - 0 1",
                move_san="c6",
                analysis_result=analysis_result,
                game_mode="GUIDED_TRAINING"
            )

            action = result["decision"].action
            assert action in [CoachAction.DEMONSTRATE, CoachAction.EXPLAIN]

@patch("coaching.gemini_coach.get_personalized_coaching_explanation")
@patch("coaching.intervention_service.decide_intervention")
@patch("api.main.analyze_move")
@patch("services.player_profile.update_player_profile_from_move")
def test_api_main_observe_zero_gemini_calls(mock_update, mock_analyze, mock_decide, mock_gemini):
    from fastapi.testclient import TestClient
    from api.main import app
    from coaching.models import CoachDecision, CoachAction

    client = TestClient(app)

    mock_analyze.return_value = {
        "fen_before": "start",
        "fen_after": "end",
        "classification": "good",
        "centipawn_loss": 5,
        "best_move": "e4",
        "evaluation_before_cp": 20,
        "evaluation_after_cp": -15,
        "player_color": "white",
        "player_move": "e4",
        "best_line": ["e4"],
        "played_move_line": ["e4"]
    }

    mock_decide.return_value = {
        "decision": CoachDecision(
            action=CoachAction.OBSERVE,
            should_intervene=False,
            player_id="test_user",
            reason="NO_EVENT",
            priority=99
        ),
        "primary_skill": None,
        "supporting_habit": None,
        "events": []
    }

    response = client.post("/api/analyze-move", json={
        "fen": "start",
        "move": "e4",
        "difficulty": "intermediate"
    })

    assert response.status_code == 200
    mock_gemini.assert_not_called()

    json_resp = response.json()
    assert json_resp["coaching"]["move_assessment"] == "good"
    assert "observes" in json_resp["coaching"]["confidence_note"]


@patch("coaching.gemini_coach.get_personalized_coaching_explanation")
@patch("coaching.intervention_service.decide_intervention")
@patch("api.main.analyze_move")
@patch("services.player_profile.update_player_profile_from_move")
def test_api_main_intervene_one_gemini_call(mock_update, mock_analyze, mock_decide, mock_gemini):
    from fastapi.testclient import TestClient
    from api.main import app
    from coaching.models import CoachDecision, CoachAction

    client = TestClient(app)

    mock_analyze.return_value = {
        "fen_before": "start",
        "fen_after": "end",
        "classification": "blunder",
        "centipawn_loss": 350,
        "best_move": "Nf3",
        "evaluation_before_cp": 50,
        "evaluation_after_cp": -300,
        "player_color": "black",
        "player_move": "e4",
        "best_line": ["Nf3"],
        "played_move_line": ["e4"]
    }

    mock_decide.return_value = {
        "decision": CoachDecision(
            action=CoachAction.QUESTION,
            should_intervene=True,
            player_id="test_user",
            reason="HIGH_SEVERITY_PRIMARY_SKILL_EVENT",
            priority=1
        ),
        "primary_skill": None,
        "supporting_habit": None,
        "events": []
    }

    mock_gemini.return_value = {
        "move_assessment": "blunder",
        "summary": "You missed a threat.",
        "why_played_move_is_weaker": "Loses material.",
        "why_best_move_is_better": "Saves material.",
        "key_concept": "Piece Safety",
        "practical_advice": "Look out!",
        "confidence_note": "",
        "validation_passed": True,
        "validation_attempts": 1,
        "validation_issues": []
    }

    response = client.post("/api/analyze-move", json={
        "fen": "start",
        "move": "e4",
        "difficulty": "intermediate"
    })

    assert response.status_code == 200
    mock_gemini.assert_called_once()

    json_resp = response.json()
    assert json_resp["coaching"]["move_assessment"] == "blunder"
