import { Suspense, lazy, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import { API_BASE } from '../../auth';

const PracticeBoard = lazy(() => import('../improve/PracticeBoard').then(m => ({ default: m.PracticeBoard })));

export interface WorkOn {
  name: string; color: 'white' | 'black'; games: number; score: number; checked: number; waiting: number;
  positions: { fen: string; move_number: number; played: string; best: string; cost: string; played_at: string }[];
}

type Verdict = 'best' | 'good' | 'better' | 'wrong';

/** Ask the engine how good a move is. A busy engine gets one more chance. */
async function grade(fen: string, move: string, retry = true): Promise<Verdict> {
  const res = await fetch(`${API_BASE}/api/profile/check-move`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fen, move }), signal: AbortSignal.timeout(20000) });
  if (res.status === 503 && retry) {
    await new Promise(resolve => setTimeout(resolve, 1500));
    return grade(fen, move, false);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(res.status !== 503 && typeof data.detail === 'string' ? data.detail : 'Aura is busy. Please try that move again.');
  return data.verdict;
}

/** The player's weakest opening, with their own first big mistakes in it to replay and fix. */
export function OpeningFix({ work }: { work: WorkOn }) {
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [answer, setAnswer] = useState<Verdict | 'checking' | 'shown' | 'failed' | null>(null);
  const [tried, setTried] = useState<string | null>(null);
  const [problem, setProblem] = useState('');
  const attempt = useRef(0);   // an answer for a position the player has left is ignored
  const position = work.positions[index];
  const solved = answer === 'best' || answer === 'good' || answer === 'shown';

  function go(to: number) { attempt.current++; setTried(null); setIndex(to); setSelected(null); setAnswer(null); }

  async function tryMove(from: string, to: string) {
    const made = new Chess(position.fen).move({ from, to, promotion: 'q' });
    setSelected(null); setTried(made.san);
    if (made.san === position.best) { setAnswer('best'); return; }
    const mine = ++attempt.current;
    setAnswer('checking');
    try {
      const verdict = await grade(position.fen, made.from + made.to + (made.promotion ?? ''));
      if (attempt.current === mine) setAnswer(verdict);
    } catch (cause) {
      if (attempt.current !== mine) return;
      setProblem(cause instanceof Error && cause.name === 'Error' ? cause.message : 'We could not check that move. Please try again.');
      setAnswer('failed');
    }
  }

  function onSquare(square: string) {
    const board = new Chess(position.fen);
    const targets = selected ? board.moves({ square: selected as never, verbose: true }).map(m => m.to as string) : [];
    if (selected && targets.includes(square)) {
      void tryMove(selected, square);
      return;
    }
    const piece = board.get(square as never);
    setSelected(piece && piece.color === board.turn() && square !== selected ? square : null);
  }

  let board = null;
  if (open && position) {
    const game = new Chess(position.fen);
    const side = game.turn();
    const targets = selected ? game.moves({ square: selected as never, verbose: true }).map(m => m.to as string) : [];
    // The player's own move stays on the board while it is checked and when it was good.
    const shown = answer === 'checking' || answer === 'good' ? tried : solved ? position.best : null;
    const made = shown ? game.move(shown) : null;
    board = <div className="og-fix">
      <Suspense fallback={<p role="status">Loading the board…</p>}>
        <PracticeBoard key={position.fen} fen={game.fen()} color={side} selected={selected} targets={targets} disabled={solved || answer === 'checking'} teachingView
          previewMove={made ?? undefined} lastMove={made ?? undefined} onSquare={onSquare} />
      </Suspense>
      <div className="og-fix-text">
        <small>MISTAKE {index + 1} OF {work.positions.length} · MOVE {position.move_number}</small>
        <p aria-live="polite">{answer === 'best' ? <><strong>Yes!</strong> {position.best} is the best move.</>
          : answer === 'good' ? <><strong>Good move!</strong> Aura’s first choice is {position.best}.</>
          : answer === 'checking' ? `Checking ${tried}…`
          : answer === 'better' ? `${tried} is better than ${position.played}, but there is a stronger move. Try again.`
          : answer === 'failed' ? problem
          : answer === 'shown' ? <>{position.best} is stronger.</>
          : answer === 'wrong' ? tried === position.played ? `You played ${tried} in the game. Try another move.` : `Not ${tried}. Try again.`
          : <>{position.cost} <strong>Find a better move.</strong></>}</p>
        <div className="og-actions">
          {!solved && <button type="button" onClick={() => { attempt.current++; setSelected(null); setAnswer('shown'); }}>Show the move</button>}
          {solved && index + 1 < work.positions.length && <button type="button" onClick={() => go(index + 1)}>Next mistake</button>}
          {solved && <button type="button" onClick={() => go(index)}>Try again</button>}
          <button type="button" onClick={() => { setOpen(false); go(0); }}>Close</button>
        </div>
      </div>
    </div>;
  }

  return <section className="og-work" aria-labelledby="og-work-h">
    <small>WORK ON</small>
    <h3 id="og-work-h">{work.name} as {work.color === 'white' ? 'White' : 'Black'}</h3>
    <p>You scored {work.score}% in {work.games} games.</p>
    {board ?? (position ? <div className="og-actions"><button type="button" onClick={() => setOpen(true)}>See where it goes wrong</button></div>
      : <p>{work.waiting ? 'Aura is still checking these games.' : work.checked ? 'No big early mistakes found in the games Aura checked.'
        : 'Update your account below so Aura can check these games.'}</p>)}
  </section>;
}
