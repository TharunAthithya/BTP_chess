import React, { useState, useEffect } from 'react';
import './ImprovePage.css';

interface Weakness {
  id: number;
  skill: string;
  sub_skill: string;
  status: 'DETECTED' | 'TRAINING' | 'MONITORING' | 'MASTERED' | 'RESURFACED';
  severity: string;
  current_mastery: number;
  monitoring_state: string;
  description?: string;
}

interface ImprovePageProps {
  userId: string;
  onStartPractice: (weaknessId: number) => void;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const ImprovePage: React.FC<ImprovePageProps> = ({ userId, onStartPractice }) => {
  const [weaknesses, setWeaknesses] = useState<Weakness[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchWeaknesses();
  }, [userId]);

  const fetchWeaknesses = async () => {
    try {
      setLoading(true);
      const res = await fetch(`${API_BASE_URL}/api/training/weaknesses`, {
        headers: {
          'X-User-Id': userId
        }
      });
      if (res.ok) {
        const data = await res.json();
        setWeaknesses(data);
      }
    } catch (err) {
      console.error('Failed to fetch weaknesses', err);
    } finally {
      setLoading(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'DETECTED': return <span className="w-badge w-detected">New Weakness</span>;
      case 'TRAINING': return <span className="w-badge w-training">In Progress</span>;
      case 'MONITORING': return <span className="w-badge w-mastered">Transfer Pending</span>;
      case 'RESURFACED': return <span className="w-badge w-resurfaced">Needs Review</span>;
      default: return <span className="w-badge">{status}</span>;
    }
  };

  const renderCard = (w: Weakness) => {
    const isMonitoring = w.status === 'MONITORING';

    return (
      <div key={w.id} className={`weakness-card ${isMonitoring ? 'mastered-card' : ''}`}>
        <div className="w-card-header">
          <h3>{w.skill}</h3>
          {getStatusBadge(w.status)}
        </div>
        
        <div className="w-card-body">
          <div className="w-evidence">
            <span className="w-label">Sub-Skill Issue:</span>
            <span className="w-value">{w.sub_skill || 'General'}</span>
          </div>
          
          <div className="w-evidence">
            <span className="w-label">Current Mastery:</span>
            <div className="w-progress-bg">
              <div 
                className="w-progress-fill" 
                style={{ width: `${Math.min(100, Math.max(0, w.current_mastery))}%` }} 
              />
            </div>
            <span className="w-value">{w.current_mastery.toFixed(0)}%</span>
          </div>

          <div className="w-human-explanation">
            {isMonitoring 
              ? "Training curriculum completed. To prove mastery, jump into a real game. We will monitor your play for successful transfer."
              : (
                <div>
                  <div style={{ marginBottom: '8px' }}>{w.description || "You missed this idea in one of your analyzed games."}</div>
                  <div style={{ fontSize: '0.85em', color: '#aaa', fontWeight: 'bold' }}>Training path</div>
                  <div style={{ fontSize: '0.85em', marginTop: '4px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <span>○ Learn the idea</span>
                    <span>○ Recognize & execute</span>
                    <span>○ Calculate multi-move</span>
                    <span>○ Apply in realistic context</span>
                    <span>○ Prove in real game (Transfer)</span>
                  </div>
                </div>
              )
            }
          </div>
        </div>

        <div className="w-card-footer">
          <button 
            className={`w-practice-btn ${isMonitoring ? 'w-review-btn' : ''}`}
            onClick={() => {
                if (isMonitoring) {
                    alert("To prove transfer mastery, please play a normal game. The coach will analyze it automatically.");
                } else {
                    onStartPractice(w.id);
                }
            }}
          >
            {isMonitoring ? 'Play Real Game' : 'Practice'}
          </button>
        </div>
      </div>
    );
  };

  if (loading) {
    return <div className="improve-loading">Loading Coach Insights...</div>;
  }

  const activeWeaknesses = weaknesses.filter(w => w.status !== 'MONITORING');
  const monitoringWeaknesses = weaknesses.filter(w => w.status === 'MONITORING');

  return (
    <div className="improve-page-container">
      <header className="improve-header">
        <h1>Improve Your Weaknesses</h1>
        <p>Your personalized training plan based on mistakes from your real games.</p>
        {weaknesses.length === 0 && (
           <button className="test-inject-btn" onClick={async () => {
             await fetch(`${API_BASE_URL}/api/training/test-inject-weakness`, {
               method: 'POST', headers: { 'X-User-Id': userId }
             });
             fetchWeaknesses();
           }}>
             [DEBUG] Generate Test Weakness
           </button>
        )}
      </header>

      {weaknesses.length === 0 ? (
        <div className="improve-empty">
           <h2>No major weaknesses detected right now.</h2>
           <p>Keep playing normal games against the AI. As you play, the coach will analyze your style and detect if you have any recurring tactical or positional flaws.</p>
        </div>
      ) : (
        <div className="weakness-grid">
          {activeWeaknesses.map(renderCard)}
          
          {monitoringWeaknesses.length > 0 && (
            <div className="monitored-section">
              <h2 className="monitored-title">Transfer Pending</h2>
              <div className="weakness-grid mastered-grid">
                {monitoringWeaknesses.map(renderCard)}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
