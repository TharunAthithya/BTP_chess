import React, { useEffect, useState } from 'react';
import { useGameStore } from '../../store/gameStore';
import type { PlayerColor } from '../../types/chess.types';
import { CoachAPI } from '../../services/coach-api';
import { usePlayerJourney } from '../auth/PlayerJourney';

export const MatchSetupModal: React.FC = () => {
    const { startMatch, matchActive, status } = useGameStore();
    const { firstGame } = usePlayerJourney();

    const [timeControl, setTimeControl] = useState('10+0');
    const [playAs, setPlayAs] = useState<PlayerColor | 'random'>('w');
    const [adaptiveNote, setAdaptiveNote] = useState('Matched automatically to your playing strength.');

    useEffect(() => {
        const userId = localStorage.getItem('aura_user_id') || 'default_user';
        CoachAPI.getAdaptiveStrength(userId)
            .then(profile => setAdaptiveNote(
                profile.games_analyzed > 0
                    ? profile.last_explanation
                    : profile.last_explanation
            ))
            .catch(() => setAdaptiveNote('Matched automatically using your saved player profile.'));
    }, []);

    if (matchActive || status !== 'idle') return null;

    const handleStart = () => {
        startMatch({
            timeControl,
            playAs,
            botRating: null
        });
    };

    return (
        <div className="match-setup-overlay">
            <div className="match-setup-modal">
                <h2 className="match-setup-title">{firstGame ? 'Your first game' : 'New Game'}</h2>
                {firstGame && <p className="ph-note">Start with 10 minutes and play normally. Afterwards, review your moves with Aura to choose your first practice skill.</p>}
                
                <div className="setup-section">
                    <div className="setup-section-title">Time Control</div>
                    <div className="button-grid time-controls">
                        {['1+0', '3+0', '3+2', '5+0', '5+3', '10+0'].map(tc => (
                            <button 
                                key={tc} 
                                className={`setup-btn ${timeControl === tc ? 'active' : ''}`}
                                onClick={() => setTimeControl(tc)}
                            >
                                {tc}
                            </button>
                        ))}
                    </div>
                </div>

                <div className="setup-section">
                    <div className="setup-section-title">Play As</div>
                    <div className="button-grid">
                        <button className={`setup-btn ${playAs === 'w' ? 'active' : ''}`} onClick={() => setPlayAs('w')}>White</button>
                        <button className={`setup-btn ${playAs === 'random' ? 'active' : ''}`} onClick={() => setPlayAs('random')}>Random</button>
                        <button className={`setup-btn ${playAs === 'b' ? 'active' : ''}`} onClick={() => setPlayAs('b')}>Black</button>
                    </div>
                </div>

                <div className="setup-section adaptive-opponent" aria-label="Adaptive opponent">
                    <div className="adaptive-opponent-heading">
                        <span className="adaptive-indicator" aria-hidden="true" />
                        <span>Adaptive Opponent</span>
                    </div>
                    <p>{adaptiveNote}</p>
                </div>

                <button className="start-match-btn" onClick={handleStart}>START MATCH</button>
            </div>
        </div>
    );
};
