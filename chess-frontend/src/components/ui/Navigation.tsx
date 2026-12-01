import React, { useState } from 'react';

const navLinks = ['PLAY', 'LEARN', 'IMPROVE', 'LAB'];

export const Navigation: React.FC = () => {
  const [hovered, setHovered] = useState(false);

  return (
    <nav className="landing-nav" role="navigation" aria-label="Main navigation">
      <div className="landing-nav-logo" aria-label="Aura Chess Home">
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          style={{ marginRight: '8px' }}
        >
          <path d="M12 2v20M17 5v17M7 9v13" /> 
        </svg>
        AURA CHESS
      </div>
      <div 
        className="landing-nav-center-pill"
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        style={{
          transform: hovered ? 'scale(1.02)' : 'scale(1)',
          transition: 'transform 320ms cubic-bezier(0.25, 0, 0, 1)'
        }}
      >
        <div 
          className="landing-nav-links" 
          role="list"
          style={{
            gap: hovered ? '36px' : '20px',
            transition: 'gap 320ms cubic-bezier(0.25, 0, 0, 1)'
          }}
        >
          {navLinks.map((link) => (
            <a href={`#${link.toLowerCase()}`} key={link}>
              {link === 'LAB' ? 'DEV LAB' : link}
            </a>
          ))}
        </div>
      </div>
      <a className="landing-nav-profile" href="#profile" aria-label="Your profile">
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
          <circle cx="12" cy="7" r="4"></circle>
        </svg>
      </a>
    </nav>
  );
};
