import logging
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from api.schemas import AnalyzeMoveRequest, AnalyzeMoveResponse
from analysis.move_analyzer import analyze_move
from coaching.gemini_coach import generate_coaching_explanation

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chess_coach_api")

app = FastAPI(
    title="AI Chess Coaching Prototype API",
    description="Backend API for interactive Stockfish analysis and Gemini coaching feedback.",
    version="1.0.0",
)

# CORS Configuration
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", status_code=status.HTTP_200_OK)
def health_check():
    """
    Minimal health check endpoint.
    Does not run chess engine or LLM calls.
    """
    return {"status": "ok"}


@app.post(
    "/api/analyze-move",
    response_model=AnalyzeMoveResponse,
    status_code=status.HTTP_200_OK,
)
def analyze_and_coach(request: AnalyzeMoveRequest):
    """
    Processes FEN and a played move in SAN, performs engine analysis using Stockfish,
    and returns an AI coach explanation powered by Gemini.
    """
    # 1. Run Stockfish Analysis
    try:
        analysis_result = analyze_move(request.fen, request.move)
    except ValueError as val_err:
        # Matches FEN, SAN, and illegal moves
        err_msg = str(val_err)
        logger.warning(f"Validation failure for FEN/move: {err_msg}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg
        )
    except FileNotFoundError as fnf_err:
        logger.error(f"Missing Stockfish executable: {fnf_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chess engine service is temporarily misconfigured (missing executable)."
        )
    except RuntimeError as run_err:
        logger.error(f"Stockfish execution failure: {run_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chess engine analysis failed to start or execute."
        )
    except Exception as exc:
        logger.exception("Unexpected error in chess engine analysis phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during move analysis."
        )

    # 2. Run Gemini Coaching Explanation
    try:
        coaching_result = generate_coaching_explanation(analysis_result)
    except ValueError as val_err:
        # Schema validation or empty response failures
        err_msg = str(val_err)
        logger.error(f"Gemini response validation failure: {err_msg}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI coach returned an invalid response structure."
        )
    except RuntimeError as run_err:
        err_msg = str(run_err)
        logger.error(f"Gemini API failure: {err_msg}")
        if "authentication failed" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI coaching service configuration error (authentication failed)."
            )
        elif "quota/rate-limit" in err_msg.lower() or "resource_exhausted" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="AI coaching service is currently busy. Please try again in a few seconds."
            )
        elif "not found" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI coaching service model could not be located."
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate AI coaching feedback."
            )
    except Exception as exc:
        logger.exception("Unexpected error in coaching generation phase")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during explanation generation."
        )

    # 3. Assemble and Return Joint Response
    return {
        "analysis": analysis_result,
        "coaching": coaching_result
    }
