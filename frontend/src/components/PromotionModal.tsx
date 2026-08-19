import React, { useEffect, useRef } from 'react';
import './PromotionModal.css';

export interface PendingPromotion {
  sourceSquare: string;
  targetSquare: string;
  color: 'w' | 'b';
}

interface PromotionModalProps {
  promotion: PendingPromotion;
  onSelect: (piece: 'q' | 'r' | 'b' | 'n') => void;
  onCancel: () => void;
}

const PIECE_OPTIONS: { type: 'q' | 'r' | 'b' | 'n'; label: string; iconWhite: string; iconBlack: string }[] = [
  { type: 'q', label: 'Queen', iconWhite: '♕', iconBlack: '♛' },
  { type: 'r', label: 'Rook', iconWhite: '♖', iconBlack: '♜' },
  { type: 'b', label: 'Bishop', iconWhite: '♗', iconBlack: '♝' },
  { type: 'n', label: 'Knight', iconWhite: '♘', iconBlack: '➞' },
];

export const PromotionModal: React.FC<PromotionModalProps> = ({ promotion, onSelect, onCancel }) => {
  const modalRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Focus first option on mount for accessibility
    const firstButton = modalRef.current?.querySelector('button');
    firstButton?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onCancel();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onCancel]);

  return (
    <div className="promotion-modal-backdrop" role="dialog" aria-modal="true" aria-label="Select Pawn Promotion Piece">
      <div className="promotion-modal-card" ref={modalRef}>
        <h3>Pawn Promotion</h3>
        <p className="promotion-subtitle">Select a piece to promote your pawn:</p>
        <div className="promotion-options-grid">
          {PIECE_OPTIONS.map((opt) => (
            <button
              key={opt.type}
              className="promotion-option-btn"
              onClick={() => onSelect(opt.type)}
              aria-label={`Promote to ${opt.label}`}
            >
              <span className="promotion-piece-icon">
                {promotion.color === 'w' ? opt.iconWhite : opt.iconBlack}
              </span>
              <span className="promotion-piece-label">{opt.label}</span>
            </button>
          ))}
        </div>
        <button className="btn-ghost-action promotion-cancel-btn" onClick={onCancel}>
          Cancel Move (Esc)
        </button>
      </div>
    </div>
  );
};
