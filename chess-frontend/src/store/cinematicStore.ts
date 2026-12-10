import { create } from 'zustand';
import { CinematicState } from '../types/cinematic.types';

interface CinematicStore {
  state: CinematicState;
  isLocked: boolean;
  setState: (s: CinematicState) => void;
  lock: () => void;
  unlock: () => void;
  canPlay: () => boolean;
}

export const useCinematicStore = create<CinematicStore>((set, get) => ({
  state: CinematicState.LANDING,
  isLocked: false,

  setState: (s) => set({ state: s }),
  lock: () => set({ isLocked: true }),
  unlock: () => set({ isLocked: false }),
  canPlay: () => get().state === CinematicState.LANDING && !get().isLocked,
}));
