# Aura Chess — Adaptive Learn and Improve

This is the dedicated reference for the mentor presentation. It preserves the approved product idea and separates implementation from experimental assumptions.

## Core idea

The player advances because they demonstrate reliable understanding, not because they complete a predefined number of games. Learn introduces concepts selected from a curriculum; Improve starts from weaknesses observed in the player's games. Both use the same adaptive practice logic for supported skills.

Practice length is open-ended. Ten struggling attempts can lead to more practice, a simpler representation, or focused help. Adding five more matches is one possible consequence of the evidence, never a fixed curriculum quota.

## Four levels

1. **See the idea:** a 3D visual demonstration with brief captions, highlights, replay and a recognition check. The user should understand the value through what happens on the board. Long explanations are optional.
2. **Spot the pattern:** a reduced position containing the essential pieces and a fresh opportunity. Recognition and legal execution are the main evidence.
3. **Build the plan:** a richer position requiring preparation before the motif. Around three or four player moves is the intended teaching scale, not an exact required sequence.
4. **Use it in play:** a complete game from the standard starting position inside Learn. The opponent remains matched to the player's saved playing strength, but among sound candidate moves it favours continuations where the selected skill is more likely to arise. The game is not scripted, the player is not told when an opportunity appears, and the game continues to its normal result. Verified opportunities, successful uses, misses and assistance become transfer evidence; a game with no verified opportunity does not lower the skill estimate. Normal Play remains strength-matched only and does not use this skill preference.

Difficulty changes within levels. Independent success can add resistance and board complexity; struggle can hold difficulty, simplify a task, or return to a prior level. Level 4 never automatically means 100% mastery.

## Presentation formula

Each observed component lies between 0 and 1:

```
Performance = 0.25 × Recognition
            + 0.30 × Execution
            + 0.20 × Planning
            + 0.15 × Conversion
            + 0.10 × Independence
```

These are proposed weights for experimentation, not empirically validated coefficients. A dimension that cannot be observed is excluded and the remaining weights are renormalized. The performance score is not itself a probability of mastery. In the current implementation some components are behavioral proxies: recognition is inferred from executing the motif independently, and planning from accepted moves versus errors. Explain these limitations in the presentation.

## Readiness, confidence and advancement

Maintain separate evidence for each player, skill and level. One episode contributes at most one evidence record. Identical event IDs are deduplicated. Repeated examples of the same structural family on the same day are collapsed to reduce inflated confidence. A game with no verified opportunity produces no motif-success/failure record.

The current estimate uses a Beta(2,2) prior over independent success. The Wilson lower bound is a conservative display/gate over the observed independent successes; it is not the Beta posterior interval. Keep this distinction when presenting the mathematics.

Advance when:

- Independent success meets the skill's target.
- The conservative lower bound supports readiness.
- Recent attempts demonstrate independence.
- Evidence spans distinct position families.
- Recent struggles do not outweigh the evidence.
- Available fluency measurements do not show a large slowdown.

Current experimental targets: fork 85%, pin 82%, mating patterns 88%, piece safety 85%, development 80%. The lower-bound gate is target minus ten percentage points. These are configurable research assumptions, not validated thresholds. There is no fixed number of matches.

Delayed independent practice is recorded separately; a review becomes due after three days without practice. Real-game transfer remains a separate confirmation. Do not call a lesson completed at Level 4 proof of universal or permanent mastery.

## Speed and understanding

Speed only matters in context. The frontend measures visible, active decision time, excluding engine waits and hidden-tab time. The backend records it at a verified motif opportunity. After sufficient independently successful observations at the same skill/level, compare the recent median with the player's earlier median. Very fast guesses never become independent successes unless they are correct. Current timing is a rough within-level comparison; fine-grained position-complexity calibration remains future research.

## How the bot selects a move

Consider five factors:

1. **Engine quality:** is the move sound enough?
2. **Skill relevance:** does it preserve, create, disguise, defend against or test the active concept?
3. **Difficulty match:** is the resistance suitable for this player now?
4. **Realism:** does it remain within the allowed engine-loss budget?
5. **Diversity:** are we avoiding recently used positions and repeated structural evidence?

The implementation filters engine candidates by score loss, then favors a verified continuation containing the skill. Increasing challenge tightens the allowable opponent score loss. After the player achieves the motif, the opponent uses its strongest checked reply to test conversion. Position validity and the motif are checked programmatically; the language model is never the sole arbiter of chess correctness.

An engine principal variation proves that a motif exists along a checked continuation, not that it is inevitable against every possible opponent response. Re-evaluate after every user move. Necessary check evasions are accepted when sound, and alternative sound plans with a verified motif remain valid.

## Reflection and assistance

Pause the opponent when the player makes a weak or apparently unrelated move. Show the proposed move on the same 3D board and ask the intention. Explain verifiable attacks and defenders, preserve the underlying position, and let the player retry. Hints and retries remain supported evidence rather than independent success. Broad strategic explanations that the current bounded search cannot verify are not treated as proven correct.

## Implementation status

Implemented: Learn route, catalog of five supported concepts, visual 3D demonstrations, recognition checks, independent fresh positions, skill-focused Level 4 full games, dynamic challenge, engine-selected replies, reflection, progressive visual clues, legal move input/promotion, user-scoped persistence, readiness records, review-due indicators and shared adaptive sessions for the five corresponding Improve families. Improve's Prove stage also starts a standard-position, strength-matched, skill-focused full game for its other validated skill families. Legacy Improve sessions remain resumable, with their fixed three-solve promotion replaced by evidence-based promotion.

The same board and pieces used by the existing 3D product render demonstrations and practice. Theme: near-black, walnut brown, ivory, warm gold and orange. No 2D replacement board is introduced.

Runtime generation includes bounded search and a small engine-discovered seed bank for deep forks. Seeds contain starting positions only, never a scripted player/bot move sequence. Each use and variation is revalidated. Search can fail gracefully; the app preserves progress and asks to search again rather than substitute an unrelated task.

Still requiring further work or calibration: larger diverse long-plan seed coverage across all skills, reliable latency under concurrent users, expert assessment of randomly reached middlegame realism, calibrated mastery thresholds, independent recognition measurement at every practice opportunity, flexible long-plan explanation verification, and connection of practice readiness to new real-game transfer evidence. The current coach provides verified hints and what-if analysis, and reuses the existing grounded conversational coach for free-text questions. Those answers count as assistance because they can expose a continuation. Arbitrary long-plan explanations are not independently proven merely because the chatbot accepts the wording. Additional Strategy and Endgame curriculum content is not presented as available.

## Suggested mentor presentation order

Problem with fixed practice → visual four-level journey → opportunity evidence → weighted performance formula → readiness and uncertainty → adaptive opponent policy → shared Learn/Improve demonstration → validation results and remaining research questions.

Use actual test results from the latest PROJECT_DOCS entry. Screenshots and mockup percentages are not experimental learning-outcome measurements.
