import { Chess } from 'chess.js';
import type { Journey, JourneyStatus } from '../../services/improve-api';

export const STATUS_LABEL: Record<JourneyStatus, string> = {
  detected: 'Not started', training: 'Training', watching: 'Watching your games', fixed: 'Fixed', relapsed: 'Came back',
};

export const PHASES = [
  { key: 'understand', title: 'Understand', short: 'UNDERSTAND' },
  { key: 'practise', title: 'Practise', short: 'PRACTISE' },
  { key: 'prove', title: 'Prove in your games', short: 'PROVE' },
] as const;

export const PRIORITY_TONE = (priority: string) => priority.startsWith('High') ? 'high' : priority.startsWith('Medium') ? 'medium' : 'low';

/** Fill (0–100) for each of the three phases. */
export function phaseFill(j: Journey): number[] {
  const understand = j.understand.done ? 100 : 0;
  const practise = j.status === 'watching' || j.status === 'fixed' ? 100 : Math.round(100 * j.practise.solved / j.practise.required);
  const prove = j.status === 'fixed' ? 100 : j.status === 'watching' ? Math.round(100 * j.prove.taken / j.prove.required) : 0;
  return [understand, practise, prove];
}

export function phaseIndex(j: Journey) {
  return j.phase === 'understand' ? 0 : j.phase === 'practise' ? 1 : 2;
}

export function nextStepText(j: Journey): string {
  if (j.status === 'fixed') return 'Fixed! Aura will tell you if it comes back.';
  if (j.status === 'watching') {
    const left = j.prove.required - j.prove.taken;
    return j.prove.opportunities_seen
      ? `Do it in ${left} more game${left === 1 ? '' : 's'} to fix this.${j.prove.missed ? ' One more miss brings the lesson back.' : ''}`
      : 'Practice done. Now use it in a real game.';
  }
  if (j.status === 'relapsed') return 'It came back in a game. Practise a few boards.';
  if (!j.understand.done) return 'Start with the short lesson.';
  const left = j.practise.required - j.practise.solved;
  return `Solve ${left} more board${left === 1 ? '' : 's'} on your own.`;
}

const PLAIN_NAMES: Record<string, string> = {
  'Frequent Tactical Oversights & Blunders': 'Missed threats',
  'Middlegame Tactical Blunders': 'Middlegame mistakes',
  'Endgame Conversion Issues': 'Endgame mistakes',
  'Inconsistent Opening Moves': 'Opening mistakes',
};
/** Easier wording for stored weakness names, also inside a longer title. The stored names are keys, so they stay. */
export const plainName = (text: string) => Object.entries(PLAIN_NAMES).reduce((t, [name, plain]) => t.replace(name, plain), text);

export function actionLabel(j: Journey | null | undefined): string {
  if (!j) return 'Start practice';
  if (j.status === 'watching' || j.status === 'fixed') return 'Practise anyway';
  if (j.status === 'relapsed') return 'Sharpen it again';
  if (!j.understand.done) return j.status === 'detected' ? 'Start the lesson' : 'Continue the lesson';
  return j.practise.solved || j.practise.assisted ? 'Continue practice' : 'Start practice';
}

/** From/to squares of a SAN move in a FEN, for highlighting real game evidence. */
export function moveSquares(fen: string, san?: string | null): { from: string; to: string } | undefined {
  if (!san) return undefined;
  try {
    const move = new Chess(fen).move(san);
    return { from: move.from, to: move.to };
  } catch { return undefined; }
}

export function shortDate(value?: string | null): string {
  if (!value) return '';
  const date = new Date(value.replace(' ', 'T') + (value.includes('Z') || value.includes('+') ? '' : 'Z'));
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}
