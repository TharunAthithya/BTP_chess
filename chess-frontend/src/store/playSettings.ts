import { create } from 'zustand';

/** Play-page preferences, saved on this device. Every option here changes real behaviour. */
export interface PlaySettings {
  sound: boolean;            // all game sounds
  moveSounds: boolean;       // move, capture and check sounds
  view: '3d' | 'top';        // camera angle while playing
  coordinates: boolean;      // a–h / 1–8 on the board frame
  legalMoves: boolean;       // dots on squares the selected piece can reach
  lastMove: boolean;         // tint the from/to squares of the last move
  autoQueen: boolean;        // promote to a queen without the picker
  premove: boolean;          // choose the next moves while Aura is thinking
  evalBar: boolean;          // show who is ahead during a game
  confirmActions: boolean;   // confirm Resign, Leave and New game during a game
}

const DEFAULTS: PlaySettings = {
  sound: true, moveSounds: true, view: '3d', coordinates: true, legalMoves: true, lastMove: true, autoQueen: false, premove: true, evalBar: false, confirmActions: true,
};
const KEY = 'aura:play-settings';

function load(): PlaySettings {
  try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; } catch { return DEFAULTS; }
}

interface Store extends PlaySettings {
  set: <K extends keyof PlaySettings>(key: K, value: PlaySettings[K]) => void;
}

export const usePlaySettings = create<Store>((set, get) => ({
  ...load(),
  set: (key, value) => {
    set({ [key]: value } as Partial<Store>);
    const { set: _ignored, ...values } = get();
    void _ignored;
    localStorage.setItem(KEY, JSON.stringify(values));
  },
}));
