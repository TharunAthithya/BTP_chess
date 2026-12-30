import React, { useEffect, useState } from 'react';
import { useGameStore, type GameReview } from '../../store/gameStore';
import { usePlaySettings, type PlaySettings } from '../../store/playSettings';
import { FINISHED } from '../../types/chess.types';
import { MatchSetupModal } from './MatchSetupModal';
import './PlayHud.css';
import { EvaluationBar } from './EvaluationBar';
import { costWords, numberedLine, whiteScore } from '../../chess/evaluation';
import { FirstGameLesson } from './FirstGameLesson';
import { usePlayerJourney } from '../auth/PlayerJourney';

type Pending = 'leave' | 'resign' | 'new' | null;

const DIALOGS = {
  leave: { kicker: 'LEAVE GAME', title: 'Leave this game?', body: 'Leaving now counts as a loss. You can still review the game.', confirm: 'Leave and resign', tone: 'warn' },
  resign: { kicker: 'RESIGN', title: 'Resign this game?', body: 'Aura wins this game. You can still review it.', confirm: 'Resign', tone: 'warn' },
  new: { kicker: 'NEW GAME', title: 'Start a new game?', body: 'This game will count as a loss.', confirm: 'Resign and start new', tone: 'calm' },
} as const;

const REASON: Record<string, string> = { checkmate: 'by checkmate', time: 'on time', resignation: 'by resignation', stalemate: 'by stalemate', draw: 'by draw' };

function clock(seconds: number) {
  const s = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

function goHome() {
  window.location.assign(window.location.pathname);
}

const Icon = {
  back: <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5M11 6l-6 6 6 6" /></svg>,
  undo: <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M9 14L4 9l5-5" /><path d="M4 9h11a5 5 0 0 1 0 10h-3" /></svg>,
  redo: <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M15 14l5-5-5-5" /><path d="M20 9H9a5 5 0 0 0 0 10h3" /></svg>,
  flag: <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 21V4M5 4h11l-2 4 2 4H5" /></svg>,
  plus: <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 5v14M5 12h14" /></svg>,
  gear: <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>,
};

function Settings({ onClose }: { onClose: () => void }) {
  const s = usePlaySettings();
  const toggle = (key: keyof PlaySettings, label: string, hint: string) => {
    const on = Boolean(s[key]);
    return <div className="ph-setting" key={key}>
      <span><strong>{label}</strong><small>{hint}</small></span>
      <button role="switch" aria-checked={on} aria-label={label} className={`ph-switch${on ? ' is-on' : ''}`} onClick={() => s.set(key, !on as never)}><span /></button>
    </div>;
  };
  return <aside className="ph-settings" role="dialog" aria-label="Game settings" onKeyDown={e => { if (e.key === 'Escape') onClose(); }}>
    <div className="ph-settings-head"><strong>Settings</strong><button className="ph-icon" aria-label="Close settings" onClick={onClose}>×</button></div>
    <section><h3>SOUND</h3>
      {toggle('sound', 'Sound', 'All game sounds')}
      {toggle('moveSounds', 'Move and capture sounds', 'Sounds for moves, captures and checks')}
    </section>
    <section><h3>BOARD VIEW</h3>
      <div className="ph-setting"><span><strong>Camera</strong><small>Angled table or straight from above</small></span>
        <span className="ph-choice" role="group" aria-label="Camera">{(['3d', 'top'] as const).map(v =>
          <button key={v} aria-pressed={s.view === v} className={s.view === v ? 'is-on' : ''} onClick={() => s.set('view', v)}>{v === '3d' ? '3D' : 'Top-down'}</button>)}</span></div>
      {toggle('coordinates', 'Coordinates', 'a–h and 1–8 on the board frame')}
      {toggle('legalMoves', 'Show legal moves', 'Dots on squares the selected piece can reach')}
      {toggle('lastMove', 'Highlight last move', 'Tint the two squares of the last move')}
    </section>
    <section><h3>GAME OPTIONS</h3>
      {toggle('premove', 'Pre-moves', 'Choose your next moves while Aura thinks')}
      {toggle('evalBar', 'Evaluation bar', 'Shows who is ahead while you play')}
      {toggle('autoQueen', 'Always promote to queen', 'Skip the promotion picker')}
      {toggle('confirmActions', 'Confirm before resigning', 'Ask before Resign, Leave game or New game')}
    </section>
    <small className="ph-note">Saved on this device.</small>
  </aside>;
}

/** A player's running time as text, for upright phones where the table clock does not fit. */
function PhoneClock({ side }: { side: 'w' | 'b' }) {
  const [, tick] = useState(0);
  useEffect(() => { const id = setInterval(() => tick(n => n + 1), 250); return () => clearInterval(id); }, []);
  const g = useGameStore();
  const running = g.matchActive && g.turnStartedAt !== null && g.currentTurn === side;
  const left = (side === 'w' ? g.whiteTime : g.blackTime) - (running ? (Date.now() - g.turnStartedAt!) / 1000 : 0);
  return <time className={`ph-phone-clock${running ? ' ph-amber' : ''}`}>{clock(Math.max(0, left))}</time>;
}

/** The moves behind a verdict, closed until asked for. */
function MoveLines({ move }: { move: GameReview['moves_analysis'][number] }) {
  if (!move.best_line?.length || !move.played_move_line?.length) return null;
  const line = (moves: string[]) => numberedLine(moves, move.move_number, move.player_color);
  return <details className="ph-lines"><summary>Show the moves</summary>
    <p><strong>Better:</strong> {line(move.best_line)}</p>
    <p><strong>Played:</strong> {line(move.played_move_line)}</p>
    {move.depth ? <small className="ph-note">Checked twice, {move.depth} half-moves deep.</small> : null}
  </details>;
}

/** Aura's engine-checked review of the finished game, shown under the clock. Turning points move the 3D board. */
function ReviewPanel({ onBack }: { onBack: () => void }) {
  const { review, requestReview, setViewIndex, viewIndex, matchConfig } = useGameStore();
  const mine = matchConfig?.actualPlayerColor === 'b' ? 'black' : 'white';
  const data = review.data;
  const plyOf = (moveNumber: number, san: string) => data ? data.moves_analysis.findIndex(m => m.move_number === moveNumber && m.player_move === san) : -1;
  const own = data ? data.moves_analysis.filter(m => m.player_color === mine) : [];
  const count = (c: string) => own.filter(m => m.classification === c).length;
  return <aside className="ph-panel ph-review" aria-label="Review with Aura" aria-busy={review.status === 'pending'}>
    <div className="ph-panel-head">
      <button className="ph-back" onClick={onBack}>← Result</button>
      <span className="ph-kicker">REVIEW WITH AURA</span>
      {review.status === 'pending' && <span className="ph-spin" role="status" aria-label="Aura is reviewing the game" />}
    </div>
    {review.status === 'pending' && <p className="ph-note">Aura is checking your moves. A long game can take half a minute.</p>}
    {review.status === 'error' && <div className="ph-error" role="alert"><span>{review.error}</span><button className="ph-mini" onClick={requestReview}>Try again</button></div>}
    {review.status === 'idle' && <button className="ph-btn" onClick={requestReview}>Start the review</button>}
    {data && <>
      <dl className="ph-counts">
        <div><dt>GOOD MOVES</dt><dd>{count('best') + count('excellent') + count('good')}</dd></div>
        <div><dt>MISTAKES</dt><dd>{count('mistake')}</dd></div>
        <div><dt>BLUNDERS</dt><dd>{count('blunder')}</dd></div>
      </dl>
      {data.overall_advice && <p className="ph-advice">{data.overall_advice}</p>}
      <span className="ph-kicker">KEY MOMENTS</span>
      {data.turning_points.length ? <ol className="ph-turns">{data.turning_points.map(t => {
        const ply = plyOf(t.move_number, t.played_move);
        const active = ply >= 0 && viewIndex === ply;
        const cost = ply >= 0 ? costWords(data.moves_analysis[ply]) : '';
        return <li key={t.move_number + t.played_move}>
          <button className={active ? 'is-on' : ''} disabled={ply < 0} onClick={() => setViewIndex(ply)}>
            <strong>{ply >= 0 && data.moves_analysis[ply].player_color !== mine ? 'Aura’s move' : 'Your move'} {t.move_number}: {t.played_move}</strong><span>Better: {t.best_move}{cost && ` · ${cost}`}</span>
          </button>
          {active && <div className="ph-turn-body"><p>{t.why_it_changed_the_game}</p>{t.better_continuation && <p>{t.better_continuation}</p>}{t.practical_lesson && <p><strong>Tip:</strong> {t.practical_lesson}</p>}<MoveLines move={data.moves_analysis[ply]} /></div>}
        </li>;
      })}</ol> : <p className="ph-note">No big mistakes in this game.</p>}
      <details className="ph-phases"><summary>Opening, middlegame and endgame</summary>
        {data.opening_summary && <p><strong>Opening.</strong> {data.opening_summary}</p>}
        {data.middlegame_summary && <p><strong>Middlegame.</strong> {data.middlegame_summary}</p>}
        {data.endgame_summary && <p><strong>Endgame.</strong> {data.endgame_summary}</p>}
      </details>
      <FirstGameLesson gameId={data.game_id} />
      <a className="ph-link" href="#improve">See your Improve plan →</a>
    </>}
  </aside>;
}

export const GameControls: React.FC = () => {
  const { firstGame } = usePlayerJourney();
  const g = useGameStore();
  const confirmActions = usePlaySettings(s => s.confirmActions);
  const evalBar = usePlaySettings(s => s.evalBar);
  const [pending, setPending] = useState<Pending>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);
  const finished = FINISHED.includes(g.status) && !g.matchActive;
  const config = g.matchConfig;
  const mine = config?.actualPlayerColor;
  const plies = g.moveHistory.length;
  const ownMoves = mine === 'w' ? Math.ceil(plies / 2) : Math.floor(plies / 2);
  const inProgress = g.matchActive && plies > 0;
  const canUndo = g.matchActive && g.viewIndex === null && ownMoves > 0;
  const canRedo = g.matchActive && !g.aiThinking && g.viewIndex === null && g.redoStack.length > 0 && g.currentTurn === mine;

  useEffect(() => { setPending(null); setReviewOpen(false); }, [g.status]);
  useEffect(() => {
    if (firstGame && finished && g.review.status === 'ready') setReviewOpen(true);
  }, [firstGame, finished, g.review.status]);

  function run(action: Exclude<Pending, null>) {
    setPending(null);
    if (action === 'resign') g.resign();
    if (action === 'new') { if (g.matchActive) g.resign(); g.resetGame(); }
    if (action === 'leave') { if (g.matchActive && plies > 0) g.resign(); goHome(); }
  }
  function ask(action: Exclude<Pending, null>) {
    setSettingsOpen(false);
    const needsConfirm = action === 'resign' ? g.matchActive : inProgress;
    if (needsConfirm && confirmActions) setPending(action);
    else run(action);
  }

  const turnText = g.engineError ? 'Aura’s move failed' : g.premoves.length ? `${g.premoves.length} pre-move${g.premoves.length === 1 ? '' : 's'} set` : g.aiThinking ? 'Aura is thinking…' : g.status === 'check'
    ? (g.currentTurn === mine ? 'You are in check' : 'Aura is in check') : g.currentTurn === mine ? 'Your move' : 'Aura to move';
  const won = g.result && g.result.winner === mine;
  const resultTitle = !g.result ? '' : g.result.winner === null ? 'Draw' : won ? 'You won' : 'You lost';
  const lastSan = g.moveHistory.at(-1);
  const viewing = g.viewIndex ?? plies;
  const score = finished ? (g.review.data ? whiteScore(g.review.data.moves_analysis, viewing) : null)
    : evalBar && g.matchActive ? g.liveScore ?? (plies <= 1 ? 0 : null) : null;
  const rows: { n: number; w?: string; b?: string; wi: number; bi: number }[] = [];
  for (let i = 0; i < plies; i += 2) rows.push({ n: i / 2 + 1, w: g.moveHistory[i], b: g.moveHistory[i + 1], wi: i + 1, bi: i + 2 });

  return (
    <>
      <MatchSetupModal />

      {g.promotionMove && (
        <div className="promotion-modal-overlay">
          <div className="promotion-modal">
            <h3>Promote pawn to:</h3>
            <div className="promotion-options">
              <button onClick={() => g.confirmPromotion('q')}>♛ Queen</button>
              <button onClick={() => g.confirmPromotion('r')}>♜ Rook</button>
              <button onClick={() => g.confirmPromotion('b')}>♝ Bishop</button>
              <button onClick={() => g.confirmPromotion('n')}>♞ Knight</button>
            </div>
          </div>
        </div>
      )}

      {(g.matchActive || finished) && config && <>
        {/* Top edge: leave, match / result, settings */}
        <button className="ph-pill ph-leave" onClick={() => finished ? goHome() : ask('leave')}>{Icon.back}{finished ? 'Home' : 'Leave game'}</button>

        {finished && g.result ? <div className={`ph-banner is-${g.result.winner === null ? 'draw' : won ? 'won' : 'lost'}`} role="status">
          <span aria-hidden="true">{won ? '✓' : g.result.winner === null ? '=' : '×'}</span>
          <strong>{resultTitle} {REASON[g.result.reason] ?? ''}</strong>
          {plies > 0 && <small>· move {Math.ceil(plies / 2)}</small>}
        </div> : <div className="ph-match" role="status" aria-live="polite">
          <span className="ph-side"><i className={mine === 'w' ? 'is-white' : 'is-black'} />You{mine && <PhoneClock side={mine} />}</span>
          <span className="ph-dim">vs</span>
          <span className="ph-side"><i className={mine === 'w' ? 'is-black' : 'is-white'} />Aura{config.botRating ? <span className="ph-dim">· {config.botRating}</span> : null}{mine && <PhoneClock side={mine === 'w' ? 'b' : 'w'} />}</span>
          <span className="ph-sep" aria-hidden="true" />
          <span className="ph-dim">{config.timeControl.replace('+', ' + ')}</span>
          <span className="ph-sep" aria-hidden="true" />
          <span className={g.engineError ? 'ph-warn' : g.status === 'check' ? 'ph-amber' : ''}>{turnText}</span>
          {g.premoves.length > 0 && <button className="ph-mini" onClick={g.clearPremoves}>Cancel</button>}
          {g.engineError && <button className="ph-mini" onClick={() => void g.requestBotMove()}>Retry</button>}
        </div>}

        <button className={`ph-icon ph-gear${settingsOpen ? ' is-on' : ''}`} aria-label="Game settings" aria-expanded={settingsOpen} onClick={() => { setSettingsOpen(v => !v); setPending(null); }}>{Icon.gear}</button>

        {/* Beside the board: always in the replay, and during play only if switched on in Settings */}
        {score !== null && mine && <EvaluationBar score={score} mine={mine} />}

        {/* Bottom edge: game actions, or replay after the game */}
        {finished ? <div className="ph-dock" role="toolbar" aria-label="Replay the game">
          <button className="ph-tool ph-square" aria-label="First move" disabled={viewing === 0} onClick={() => g.setViewIndex(0)}>⏮</button>
          <button className="ph-tool ph-square" aria-label="Previous move" disabled={viewing === 0} onClick={() => g.setViewIndex(viewing - 1)}>◀</button>
          <span className="ph-dock-label">{viewing === plies ? 'Final position' : viewing === 0 ? 'Start position' : `Move ${Math.ceil(viewing / 2)}${viewing % 2 ? '' : '…'} ${g.moveHistory[viewing - 1]}`}</span>
          <button className="ph-tool ph-square" aria-label="Next move" disabled={viewing >= plies} onClick={() => g.setViewIndex(viewing + 1)}>▶</button>
          <button className="ph-tool ph-square" aria-label="Final position" disabled={viewing >= plies} onClick={() => g.setViewIndex(null)}>⏭</button>
        </div> : <div className="ph-dock" role="toolbar" aria-label="Game actions">
          <button className="ph-tool" disabled={!canUndo} title={canUndo ? 'Take back your last move (and Aura’s reply)' : 'No move of yours to take back'} onClick={() => g.undo()}>{Icon.undo}Undo</button>
          <button className="ph-tool" disabled={!canRedo} title={canRedo ? 'Replay the move you took back' : 'Nothing to redo'} onClick={() => g.redo()}>{Icon.redo}Redo</button>
          <span className="ph-divider" aria-hidden="true" />
          <button className="ph-tool is-warn" onClick={() => ask('resign')}>{Icon.flag}Resign</button>
          <button className="ph-tool is-outline" onClick={() => ask('new')}>{Icon.plus}New game</button>
        </div>}

        {/* Bottom right, under the table clock: moves during play, the result after */}
        {finished && g.result && reviewOpen ? <ReviewPanel onBack={() => setReviewOpen(false)} /> : finished && g.result ? <aside className={`ph-panel ph-result is-${g.result.winner === null ? 'draw' : won ? 'won' : 'lost'}`} aria-label="Result">
          <span className="ph-kicker">GAME OVER</span>
          <h2>{resultTitle}</h2>
          <p>{g.result.reason === 'checkmate' ? `Checkmate${lastSan ? ` with ${lastSan}` : ''}.`
            : g.result.reason === 'time' ? `${g.result.winner === mine ? 'Aura' : 'You'} ran out of time.`
            : g.result.reason === 'resignation' ? 'You resigned.' : g.result.reason === 'stalemate' ? 'Stalemate. No legal moves, but no check.' : 'The game was drawn.'}</p>
          <dl>
            <div><dt>MOVES</dt><dd>{Math.ceil(plies / 2)}</dd></div>
            <div><dt>YOUR CLOCK</dt><dd>{clock(mine === 'w' ? g.whiteTime : g.blackTime)}</dd></div>
            <div><dt>AURA</dt><dd>{config.botRating ?? '—'}</dd></div>
          </dl>
          {plies > 0 && <button className="ph-btn is-primary ph-wide" onClick={() => setReviewOpen(true)}>
            {g.review.status === 'pending' && <span className="ph-spin" aria-hidden="true" />}Review with Aura →</button>}
          <div className="ph-actions">
            <button className="ph-btn" onClick={() => g.rematch()}>Rematch</button>
            <button className="ph-btn" onClick={() => g.resetGame()}>New game</button>
          </div>
          {plies > 0 && <ol className="ph-result-moves" aria-label="Moves, click to view">{rows.map(r => <li key={r.n}>
            <span className="ph-dim">{r.n}.</span>
            <button className={viewing === r.wi ? 'is-last' : ''} onClick={() => g.setViewIndex(r.wi >= plies ? null : r.wi)}>{r.w}</button>
            {r.b ? <button className={viewing === r.bi ? 'is-last' : ''} onClick={() => g.setViewIndex(r.bi >= plies ? null : r.bi)}>{r.b}</button> : <span />}
          </li>)}</ol>}
          {plies === 0 && <small className="ph-note">No moves played, so nothing was saved.</small>}
        </aside> : <aside className="ph-panel ph-moves" aria-label="Moves">
          <div className="ph-panel-head"><span className="ph-kicker">MOVES</span><span className="ph-dim">{plies ? `${Math.ceil(plies / 2)} played` : 'No moves yet'}</span></div>
          <ol>{rows.map(r => <li key={r.n}>
            <span className="ph-dim">{r.n}.</span>
            <span className={r.wi === plies ? 'is-last' : ''}>{r.w}</span>
            <span className={r.bi === plies ? 'is-last' : ''}>{r.b ?? ''}</span>
          </li>)}</ol>
        </aside>}

        {settingsOpen && <Settings onClose={() => setSettingsOpen(false)} />}

        {pending && <div className="ph-scrim" onClick={() => setPending(null)}>
          <section className={`ph-dialog is-${DIALOGS[pending].tone}`} role="alertdialog" aria-modal="true" aria-labelledby="ph-dlg-t" aria-describedby="ph-dlg-d"
            onClick={e => e.stopPropagation()} onKeyDown={e => { if (e.key === 'Escape') setPending(null); }}>
            <span className="ph-kicker">{DIALOGS[pending].kicker}</span>
            <h2 id="ph-dlg-t">{DIALOGS[pending].title}</h2>
            <p id="ph-dlg-d">{DIALOGS[pending].body}</p>
            <div className="ph-actions">
              <button className="ph-btn" autoFocus onClick={() => setPending(null)}>Keep playing</button>
              <button className="ph-btn is-danger" onClick={() => run(pending)}>{DIALOGS[pending].confirm}</button>
            </div>
          </section>
        </div>}
      </>}
    </>
  );
};
