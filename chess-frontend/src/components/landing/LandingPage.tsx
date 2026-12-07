import React from 'react';
import { Navigation } from '../ui/Navigation';
import { PlayButton } from '../ui/PlayButton';
import { useCinematicStore } from '../../store/cinematicStore';
import { CinematicState } from '../../types/cinematic.types';
import { usePlayerJourney } from '../auth/PlayerJourney';

interface LandingPageProps {
  onPlay: () => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onPlay }) => {
  const state = useCinematicStore((s) => s.state);
  const isVisible = state === CinematicState.LANDING;
  const { firstGame, preferences } = usePlayerJourney();

  return (
    <div
      className="landing-page"
      style={{
        opacity: isVisible ? 1 : 0,
        transform: isVisible ? 'translateX(0)' : 'translateX(-100vw)',
        transition: 'transform 1.8s cubic-bezier(0.45, 0, 0.55, 1), opacity 1.8s cubic-bezier(0.45, 0, 0.55, 1)',
        pointerEvents: isVisible ? 'auto' : 'none',
        /* NO background image — dark 3D canvas shows through the transparent gradient overlay */
      }}
    >
      <Navigation />

      <div className="landing-content-wrapper">
        <div className="landing-hero-overlay">
          <h1 className="hero-text">
            <span>PLAY.</span>
            <span>UNDERSTAND.</span>
            <span>IMPROVE.</span>
          </h1>

          <p className="hero-subtext">
            {firstGame && preferences ? <>Your first step: play a game.<br />Then review a moment from your game<br />and practise the skill behind it.</> : <>Play your game. Let Chess Brain<br />
            understand it. Turn your<br />
            weaknesses into focused practice.</>}
          </p>

          <div className="hero-tags">
            <div className="hero-tag">
              <span className="tag-number">01/</span> COACH BRAIN
            </div>
            <div className="hero-tag">
              <span className="tag-number">02/</span> ADAPTIVE IMPROVEMENT
            </div>
          </div>
        </div>

        <div className="landing-bottom-right">
          <PlayButton onClick={onPlay} />
        </div>
      </div>
    </div>
  );
};
