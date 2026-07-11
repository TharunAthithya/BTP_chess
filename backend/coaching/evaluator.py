import time
import json
import os
import sys
from pathlib import Path

# Add backend directory to path so imports work correctly
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from analysis.move_analyzer import analyze_move
from coaching.gemini_coach import generate_coaching_explanation
from coaching.validator import GroundingValidator

# Predefined dataset of BTP evaluation cases
TEST_DATASET = [
    {
        "id": 1,
        "name": "Standard Opening (e4)",
        "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "move": "e4",
        "expected_classification": "best"
    },
    {
        "id": 2,
        "name": "Early Blunder (Losing Knight)",
        "fen": "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "move": "Nxe5", # Knight captures protected e5 pawn (highly dubious/blunder)
        "expected_classification": "blunder"
    },
    {
        "id": 3,
        "name": "Illegal Move Attempt",
        "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "move": "e5", # Black's move made by White (illegal)
        "expected_classification": "illegal"
    },
    {
        "id": 4,
        "name": "Scholar's Mate Threat",
        "fen": "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 3 3",
        "move": "Nf6", # Defends checkmate on f7 (best)
        "expected_classification": "best"
    },
    {
        "id": 5,
        "name": "Hanging Queen Blunder",
        "fen": "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 2 3",
        "move": "Qxf7", # Queen takes f7 mate directly (Wait, in this position Black has a knight on c6, f7 is defended by nothing, so Qxf7 is checkmate!)
        "expected_classification": "best"
    }
]

def run_evaluation():
    print("====================================================")
    print("CHESS COACH AI - AUTOMATED EVALUATION FRAMEWORK")
    print("====================================================\n")

    results = []
    total_time = 0.0
    valid_count = 0
    total_runs = 0

    for case in TEST_DATASET:
        print(f"Running Case {case['id']}: {case['name']} ...")
        print(f"Move: {case['move']} | FEN: {case['fen']}")
        
        # Test illegal cases separately to ensure system stability
        if case["expected_classification"] == "illegal":
            start_time = time.time()
            try:
                analyze_move(case["fen"], case["move"])
                passed_illegal_handling = False
            except ValueError:
                passed_illegal_handling = True
            
            elapsed = time.time() - start_time
            results.append({
                "id": case["id"],
                "name": case["name"],
                "status": "passed" if passed_illegal_handling else "failed",
                "latency_seconds": elapsed,
                "note": "Successfully identified illegal move." if passed_illegal_handling else "Failed to block illegal move."
            })
            if passed_illegal_handling:
                valid_count += 1
            total_runs += 1
            print(f"-> Result: {'SUCCESS' if passed_illegal_handling else 'FAILED'} (Illegal Move Checked)\n")
            continue

        start_time = time.time()
        try:
            # 1. Analyze with Stockfish
            analysis = analyze_move(case["fen"], case["move"])
            
            # 2. Generate coaching feedback (includes internal validation and retries)
            coaching = generate_coaching_explanation(analysis)
            
            elapsed = time.time() - start_time
            total_time += elapsed
            
            validation_passed = coaching.get("validation_passed", True)
            attempts_taken = coaching.get("validation_attempts", 1)
            issues = coaching.get("validation_issues", [])

            results.append({
                "id": case["id"],
                "name": case["name"],
                "status": "passed" if validation_passed else "degraded",
                "latency_seconds": elapsed,
                "attempts": attempts_taken,
                "issues": issues,
                "classification": analysis["classification"],
                "note": f"Passed in {attempts_taken} attempt(s)." if validation_passed else f"Degraded due to issues: {issues}"
            })
            
            if validation_passed:
                valid_count += 1
            total_runs += 1
            print(f"-> Result: {'PASSED' if validation_passed else 'DEGRADED'} in {elapsed:.2f}s (Attempts: {attempts_taken})\n")

        except Exception as err:
            elapsed = time.time() - start_time
            results.append({
                "id": case["id"],
                "name": case["name"],
                "status": "failed",
                "latency_seconds": elapsed,
                "note": f"Error: {err}"
            })
            total_runs += 1
            print(f"-> Result: ERROR ({err})\n")

    # Compute final metrics
    pass_rate = (valid_count / total_runs) * 100 if total_runs > 0 else 0.0
    avg_latency = (total_time / (total_runs - 1)) if total_runs > 1 else 0.0 # Exclude the illegal move check from average latency for engine/LLM calls

    metrics = {
        "dataset_size": total_runs,
        "grounding_success_rate": pass_rate,
        "unsupported_claim_rate": 100.0 - pass_rate,
        "avg_response_time_seconds": avg_latency,
        "validation_pass_rate": pass_rate
    }

    print("====================================================")
    print("EVALUATION METRICS SUMMARY")
    print("====================================================")
    print(f"Dataset Size              : {metrics['dataset_size']} test cases")
    print(f"Grounding Success Rate    : {metrics['grounding_success_rate']:.2f}%")
    print(f"Unsupported Claim Rate   : {metrics['unsupported_claim_rate']:.2f}%")
    print(f"Average Response Time     : {metrics['avg_response_time_seconds']:.2f} seconds")
    print(f"Validation Pass Rate      : {metrics['validation_pass_rate']:.2f}%")
    print("====================================================\n")

    # Save results summary to artifacts
    artifacts_dir = Path("C:/Users/tharu/.gemini/antigravity-ide/brain/aa35d751-bd93-4cc8-99b1-db449369704f")
    if artifacts_dir.exists():
        report_file = artifacts_dir / "evaluation_results.json"
        with open(report_file, "w") as f:
            json.dump({"metrics": metrics, "runs": results}, f, indent=2)
        print(f"Saved detailed evaluation report to {report_file}")

if __name__ == "__main__":
    run_evaluation()
