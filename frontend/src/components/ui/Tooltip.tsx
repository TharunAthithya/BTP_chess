import React, { useState } from 'react';
import './Tooltip.css';

interface TooltipProps {
  content: string;
  children: React.ReactNode;
  position?: 'top' | 'bottom' | 'left' | 'right';
}

export const Tooltip: React.FC<TooltipProps> = ({ content, children, position = 'top' }) => {
  const [visible, setVisible] = useState(false);

  return (
    <div
      className="tooltip-wrapper"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}
      {visible && content && (
        <div className={`tooltip-box tooltip-${position}`} role="tooltip">
          {content}
        </div>
      )}
    </div>
  );
};

interface InfoPopoverProps {
  title: string;
  description: string;
  icon?: string;
}

export const InfoPopover: React.FC<InfoPopoverProps> = ({ title, description, icon = 'ⓘ' }) => {
  return (
    <Tooltip content={`${title}: ${description}`} position="top">
      <span className="info-icon-badge">{icon}</span>
    </Tooltip>
  );
};
