import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

import database
from training.position_generator import generate_candidates_for_objective
from training.position_validator import validate_and_save_candidate

logger = logging.getLogger("queue_manager")

# A small thread pool for blocking Stockfish validation
_generator_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="TrainGen")

def ensure_positions_for_objective(objective_id: str, target_queue_size: int = 3):
    """
    Non-blocking entry point to ensure we have enough READY positions for the objective.
    Fires off a background task to the ThreadPool.
    """
    # Look up objective
    objective = database.query_one("SELECT * FROM training_objectives WHERE id = ?", (objective_id,))
    if not objective:
        return
        
    objective_dict = dict(objective)
    
    # We submit it to a thread pool so we don't block the FastAPI event loop
    loop = asyncio.get_event_loop()
    loop.run_in_executor(
        _generator_pool,
        _sync_replenish_queue,
        objective_dict,
        target_queue_size
    )


def _sync_replenish_queue(objective: dict, target_queue_size: int):
    """
    Synchronous blocking helper that runs on a background thread.
    """
    try:
        # Check current READY queue depth
        ready_positions = database.query_all(
            "SELECT id FROM training_positions WHERE objective_id = ? AND status = 'READY'",
            (objective["id"],)
        )
        
        if len(ready_positions) >= target_queue_size:
            logger.info(f"Queue for objective {objective['id']} is full ({len(ready_positions)}).")
            return
            
        needed = target_queue_size - len(ready_positions)
        logger.info(f"Generating {needed} positions for objective {objective['id']}.")
        
        candidates = generate_candidates_for_objective(objective, count=needed * 2) # ask for more, some might fail validation
        
        successes = 0
        for candidate in candidates:
            if successes >= needed:
                break
                
            if validate_and_save_candidate(candidate):
                successes += 1
                
        logger.info(f"Successfully generated {successes} READY positions for {objective['id']}.")
    except Exception as e:
        logger.error(f"Error in background generation queue: {e}")

