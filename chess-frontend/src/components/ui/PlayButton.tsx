import React from 'react';
import { useCinematicStore } from '../../store/cinematicStore';
import { CinematicState } from '../../types/cinematic.types';

interface PlayButtonProps {
  onClick: () => void;
}

export const PlayButton: React.FC<PlayButtonProps> = ({ onClick }) => {
  const state = useCinematicStore((s) => s.state);
  const isDisabled = state !== CinematicState.LANDING;

  return (
    <button
      id="btn-play"
      className="play-button"
      type="button"
      onClick={isDisabled ? undefined : onClick}
      disabled={isDisabled}
      aria-label="Start chess game"
    >
      Play Now 
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        style={{ marginLeft: '8px' }}
      >
        <line x1="5" y1="12" x2="19" y2="12"></line>
        <polyline points="12 5 19 12 12 19"></polyline>
      </svg>
    </button>
  );
};
