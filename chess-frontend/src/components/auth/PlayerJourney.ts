import { createContext, useContext } from 'react';

export type WelcomePreferences = {
  experience: 'new' | 'casual' | 'regular';
  goal: 'fundamentals' | 'mistakes' | 'strategy';
};

export const PlayerJourneyContext = createContext<{
  preferences: WelcomePreferences | null;
  firstGame: boolean;
}>({ preferences: null, firstGame: false });

export const usePlayerJourney = () => useContext(PlayerJourneyContext);
