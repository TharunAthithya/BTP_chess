import React, { useState } from 'react';
import './GameControls.css';

export interface GameControlsProps {
  isGameOver: boolean;
  playerColor: 'white' | 'black' | 'both';
  mode?: string;
  canTakeback: boolean;
  onOfferDraw?: () => void;
  onAcceptDraw?: () => void;
  onDeclineDraw?: () => void;
  onResign?: () => void;
  onRequestTakeback?: () => void;
  onApproveTakeback?: () => void;
  onConfirmResign: () => void;
  onConfirmDrawAccept: () => void;
  onExecuteTakeback: () => void;
}

export const GameControls: React.FC<GameControlsProps> = ({
  isGameOver,
  canTakeback,
  onOfferDraw,
  onAcceptDraw,
  onDeclineDraw,
  onResign,
  onRequestTakeback,
  onApproveTakeback,
  onConfirmResign,
  onConfirmDrawAccept,
  onExecuteTakeback,
}) => {
  const [showResignModal, setShowResignModal] = useState(false);
  const [drawState, setDrawState] = useState<'idle' | 'offered'>('idle');

  const handleDrawClick = () => {
    onOfferDraw?.();
    setDrawState('offered');
  };

  const handleAcceptDraw = () => {
    onAcceptDraw?.();
    onConfirmDrawAccept();
    setDrawState('idle');
  };

  const handleDeclineDraw = () => {
    onDeclineDraw?.();
    setDrawState('idle');
  };

  const handleResignClick = () => {
    onResign?.();
    setShowResignModal(true);
  };

  const handleConfirmResign = () => {
    setShowResignModal(false);
    onConfirmResign();
  };

  const handleTakebackClick = () => {
    onRequestTakeback?.();
    onApproveTakeback?.();
    onExecuteTakeback();
  };

  if (isGameOver) return null;

  return (
    <div className="game-controls-container">
      <div className="game-controls-btn-group">
        {drawState === 'idle' ? (
          <button className="btn-control-action" onClick={handleDrawClick} aria-label="Offer Draw">
            🤝 Offer Draw
          </button>
        ) : (
          <div className="draw-offer-controls">
            <span className="draw-pending-text">Draw Offered!</span>
            <button className="btn-control-action accept" onClick={handleAcceptDraw} aria-label="Accept Draw">
              Accept
            </button>
            <button className="btn-control-action decline" onClick={handleDeclineDraw} aria-label="Decline Draw">
              Decline
            </button>
          </div>
        )}

        <button className="btn-control-action resign" onClick={handleResignClick} aria-label="Resign Game">
          🏳️ Resign
        </button>

        {canTakeback && (
          <button className="btn-control-action takeback" onClick={handleTakebackClick} aria-label="Takeback Move">
            ↩ Takeback
          </button>
        )}
      </div>

      {showResignModal && (
        <div className="resign-modal-backdrop" role="dialog" aria-modal="true" aria-label="Resign Confirmation">
          <div className="resign-modal-card">
            <h3>Confirm Resignation</h3>
            <p>Are you sure you want to resign this game?</p>
            <div className="resign-actions">
              <button className="btn-aura-action resign-confirm" onClick={handleConfirmResign}>
                Yes, Resign
              </button>
              <button className="btn-ghost-action" onClick={() => setShowResignModal(false)}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
