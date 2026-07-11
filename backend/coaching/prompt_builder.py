import json


def build_coaching_prompt(analysis: dict, feedback: str = "") -> str:
    """
    Builds the prompt text to send to Gemini.
    
    Includes the structured Stockfish analysis and explicit coaching rules/guidelines.
    """
    analysis_json = json.dumps(analysis, indent=2)

    prompt = f"""You are an intermediate-level chess coach. Your goal is to explain a chess position and a player's move to a student.

You must follow these strict guidelines:
1. Stockfish engine calculations are the absolute source of truth.
2. Explain the move using ONLY the supplied engine evidence and clearly supported chess principles.
3. DO NOT invent concrete tactical motifs (e.g. forks, pins, skewers, hanging pieces, mating threats, material losses, checks, captures) that are not clearly demonstrated by the supplied engine lines.
4. If a piece is not explicitly shown to be lost/captured in the principal variations, do not say that it is hanging or lost.
5. If the exact tactical reason cannot be established from the supplied lines, say so cautiously (acknowledge limitations in the 'confidence_note') and explain the observable strategic difference instead (e.g. space control, piece development, king safety, structure).
6. Distinguish engine evidence from pedagogical interpretation.
7. Keep explanations understandable for an intermediate chess player. Avoid overwhelming them with engine jargon.
8. Do not contradict:
   - The player's move
   - The Stockfish best move
   - The move classification
   - The centipawn loss
   - The best line PV
   - The played move line PV
9. Do not recalculate or replace Stockfish's best move.
10. Follow the requested structured output JSON schema exactly.
11. Grounding and PV rules:
    - Never describe a principal variation (PV) as "forced" unless the supplied evidence explicitly establishes a forced sequence.
    - Do not use phrases such as "forces", "forced into", "must play", or "has no choice" unless supported by explicit forcing evidence.
    - Refer to PVs using language such as "the engine continuation shows", "the principal variation illustrates", "in the analyzed continuation", or "one engine line continues".
    - Remember that a principal variation is merely an engine-selected continuation, not proof that every move is mandatory.
    - Do not infer a forced tactic merely from centipawn loss.
    - Prefer calibrated, interpretive wording like "suggests", "illustrates", "is consistent with", or "appears to" where evidence is interpretive rather than conclusive. Keep explanations useful and natural, avoiding excessive defensiveness.

Here is the structured Stockfish analysis evidence for the current move:
```json
{analysis_json}
```

Please explain the move assessment, the difference between the moves, and the key concepts based on the rules above.
"""
    if feedback:
        prompt += f"\n\nCRITICAL: The previous explanation failed grounding validation check with the following issues:\n{feedback}\nPlease generate a new explanation correcting these issues completely."
    return prompt

