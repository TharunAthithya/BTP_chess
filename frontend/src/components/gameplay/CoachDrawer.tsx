import React, { useRef, useEffect } from 'react';
import { Tooltip } from '../ui/Tooltip';
import './CoachDrawer.css';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  whatIfMove?: string | null;
  whatIfAnalysis?: any;
  confidence_note?: string;
  pending?: boolean;
  moveNumber?: number;
}

interface CoachDrawerProps {
  isOpen: boolean;
  onToggleOpen: () => void;
  chatHistory: ChatMessage[];
  chatInput: string;
  onChatInputChange: (val: string) => void;
  onSendMessage: (msg: string) => void;
  chatLoading: boolean;
  difficulty: string;
  latestResponse?: any;
}

export const CoachDrawer: React.FC<CoachDrawerProps> = ({
  isOpen,
  onToggleOpen,
  chatHistory,
  chatInput,
  onChatInputChange,
  onSendMessage,
  chatLoading,
  difficulty,
  latestResponse,
}) => {
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isOpen) {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatHistory, chatLoading, isOpen]);

  function renderFormattedBubble(content: string) {
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      const parts = line.split(/(\*\*.*?\*\*)/g);
      return (
        <div key={idx} className="bubble-line">
          {parts.map((part, pIdx) => {
            if (part.startsWith('**') && part.endsWith('**')) {
              return (
                <strong key={pIdx} className="bubble-strong">
                  {part.slice(2, -2)}
                </strong>
              );
            }
            return part;
          })}
        </div>
      );
    });
  }

  return (
    <>
      {/* Toggle Button when drawer is closed or docked */}
      <div className={`coach-drawer-toggle-wrap ${isOpen ? 'active' : ''}`}>
        <Tooltip content={isOpen ? 'Close AI Coach Drawer' : 'Open AI Coach Assistant'} position="left">
          <button className="btn-coach-drawer-toggle" onClick={onToggleOpen}>
            <span className="coach-toggle-icon">🧠</span>
            <span className="coach-toggle-label">AI Coach</span>
            {chatHistory.length > 0 && <span className="coach-pulse-dot" />}
          </button>
        </Tooltip>
      </div>

      {/* Drawer Panel */}
      <aside className={`coach-drawer-panel ${isOpen ? 'open' : ''}`}>
        <div className="coach-drawer-header">
          <div className="coach-bot-info">
            <div className="coach-avatar">🧠</div>
            <div>
              <h3>Aura AI Coach</h3>
              <span className="coach-diff-tag">Profile: {difficulty.toUpperCase()}</span>
            </div>
          </div>
          <button className="btn-close-drawer" onClick={onToggleOpen} title="Collapse Coach Panel">
            ✕
          </button>
        </div>

        {/* Latest move analysis highlight if available */}
        {latestResponse && latestResponse.coaching && (
          <div className="coach-latest-analysis-card">
            <div className="analysis-card-top">
              <span className="analysis-summary">"{latestResponse.coaching.summary}"</span>
            </div>
            {latestResponse.coaching.why_best_move_is_better && (
              <p className="analysis-detail">{latestResponse.coaching.why_best_move_is_better}</p>
            )}
            {latestResponse.coaching.key_concept && (
              <div className="analysis-concept">💡 <strong>Concept:</strong> {latestResponse.coaching.key_concept}</div>
            )}
          </div>
        )}

        {/* Chat Messages */}
        <div className="coach-chat-messages">
          {chatHistory.length === 0 && (
            <div className="coach-empty-state">
              <p>👋 I'm your Aura AI Coach. Play a move or ask any tactical question!</p>
            </div>
          )}

          {chatHistory.map((msg, index) => (
            <div key={index} className={`chat-bubble-wrapper ${msg.role}`}>
              <div className={`chat-bubble ${msg.pending ? 'thinking' : ''}`}>
                <div className="bubble-content">
                  {msg.pending ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', opacity: 0.85 }}>
                      <span>Analyzing your move...</span>
                      <div className="typing-dots" style={{ margin: 0 }}>
                        <span></span>
                        <span></span>
                        <span></span>
                      </div>
                    </div>
                  ) : (
                    renderFormattedBubble(msg.content)
                  )}
                </div>
                {msg.confidence_note && (
                  <span className="bubble-confidence">💡 {msg.confidence_note}</span>
                )}
              </div>
            </div>
          ))}

          {chatLoading && (
            <div className="chat-bubble-wrapper assistant">
              <div className="chat-bubble thinking">
                <div className="typing-dots">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* Chat Form */}
        <form
          className="coach-chat-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (chatInput.trim() && !chatLoading) {
              onSendMessage(chatInput);
            }
          }}
        >
          <input
            type="text"
            placeholder="Ask your coach anything..."
            value={chatInput}
            onChange={(e) => onChatInputChange(e.target.value)}
            disabled={chatLoading}
          />
          <button
            type="submit"
            className="btn-send-chat"
            disabled={chatLoading || !chatInput.trim()}
          >
            Send
          </button>
        </form>
      </aside>
    </>
  );
};
