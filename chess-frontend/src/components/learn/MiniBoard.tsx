import { useMemo } from 'react';

const GLYPH: Record<string, string> = { k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };

type Props = {
  fen: string; label: string; flipped?: boolean;
  /** Squares the coach is pointing at (outlined). */
  focus?: string[];
  /** The move that produced this position (warm fill on its squares). */
  lastMove?: { from: string; to: string };
  caption?: { title: string; text: string };
};

/** Framed 2D preview of a real position (FEN) on the Aura wood board. */
export function MiniBoard({ fen, label, flipped = false, focus = [], lastMove, caption }: Props) {
  const squares = useMemo(() => {
    const out: { name: string; piece: string; light: boolean }[] = [];
    fen.split(' ')[0].split('/').forEach((row, r) => {
      let f = 0;
      for (const ch of row) {
        if (/\d/.test(ch)) for (let i = 0; i < Number(ch); i++, f++) out.push({ name: 'abcdefgh'[f] + (8 - r), piece: '', light: (r + f) % 2 === 0 });
        else { out.push({ name: 'abcdefgh'[f] + (8 - r), piece: ch, light: (r + f) % 2 === 0 }); f++; }
      }
    });
    return flipped ? out.reverse() : out;
  }, [fen, flipped]);
  const moved = lastMove ? [lastMove.from, lastMove.to] : [];
  return <figure className="lx-board-frame">
    <div className="lx-mini" role="img" aria-label={label}>
      {squares.map(sq => {
        const white = sq.piece && sq.piece === sq.piece.toUpperCase();
        return <span key={sq.name} className={[sq.light ? 'is-light' : 'is-dark', moved.includes(sq.name) ? 'is-moved' : '', focus.includes(sq.name) ? 'is-focus' : ''].join(' ')}>
          {sq.piece && <i className={white ? 'is-white' : 'is-black'}>{GLYPH[sq.piece.toLowerCase()]}{'︎'}</i>}
        </span>;
      })}
    </div>
    {caption && <figcaption><span>{caption.title}</span>{caption.text}</figcaption>}
  </figure>;
}
