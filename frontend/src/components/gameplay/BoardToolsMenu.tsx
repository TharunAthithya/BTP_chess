import React, { useState } from 'react';
import { Tooltip } from '../ui/Tooltip';
import './BoardToolsMenu.css';

interface BoardToolsMenuProps {
  colorPalette: string[];
  currentColor: string;
  onSelectColor: (color: string) => void;
  onUndo: () => void;
  onClear: () => void;
  onFlipBoard: () => void;
  boardOrientation: 'white' | 'black';
  showNotation: boolean;
  onToggleNotation: () => void;
}

export const BoardToolsMenu: React.FC<BoardToolsMenuProps> = ({
  colorPalette,
  currentColor,
  onSelectColor,
  onUndo,
  onClear,
  onFlipBoard,
  boardOrientation,
  showNotation,
  onToggleNotation,
}) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="board-tools-wrapper">
      <Tooltip content="Board Tools & Annotations" position="top">
        <button
          className={`btn-board-tools-toggle ${isOpen ? 'active' : ''}`}
          onClick={() => setIsOpen(!isOpen)}
        >
          <span>🎨 Board Tools</span>
          <span className="tools-arrow">{isOpen ? '▲' : '▼'}</span>
        </button>
      </Tooltip>

      {isOpen && (
        <div className="board-tools-popover">
          <div className="tools-section">
            <span className="tools-label">Square / Arrow Color</span>
            <div className="color-palette-grid">
              {colorPalette.map((color) => (
                <button
                  key={color}
                  className={`color-dot-btn ${currentColor === color ? 'active' : ''}`}
                  style={{ backgroundColor: color }}
                  onClick={() => onSelectColor(color)}
                  title={`Select ${color}`}
                />
              ))}
            </div>
          </div>

          <div className="tools-section">
            <span className="tools-label">Annotation Actions</span>
            <div className="tools-action-row">
              <button className="btn-tool-action" onClick={onUndo}>
                ↩ Undo Last
              </button>
              <button className="btn-tool-action" onClick={onClear}>
                🗑️ Clear All
              </button>
            </div>
          </div>

          <div className="tools-section">
            <span className="tools-label">Board Display</span>
            <div className="tools-action-row">
              <button className="btn-tool-action" onClick={onFlipBoard}>
                ⇄ Flip ({boardOrientation})
              </button>
              <button className="btn-tool-action" onClick={onToggleNotation}>
                🏷️ Labels ({showNotation ? 'On' : 'Off'})
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
