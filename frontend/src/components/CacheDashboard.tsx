import React, { useEffect, useState } from 'react';
import type { CacheStatsResponse } from '../types';

interface CacheDashboardProps {
  apiBaseUrl: string;
}

export const CacheDashboard: React.FC<CacheDashboardProps> = ({ apiBaseUrl }) => {
  const [stats, setStats] = useState<CacheStatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const fetchCacheStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${apiBaseUrl}/api/cache/stats`);
      if (!res.ok) throw new Error('Failed to fetch cache statistics');
      const data: CacheStatsResponse = await res.json();
      setStats(data);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Error loading cache stats');
    } finally {
      setLoading(false);
    }
  };

  const handleClearCache = async () => {
    if (!window.confirm('Are you sure you want to clear all cache entries? This cannot be undone.')) {
      return;
    }
    setActionLoading(true);
    setMessage(null);
    setError(null);
    try {
      const res = await fetch(`${apiBaseUrl}/api/cache/clear`, { method: 'POST' });
      if (!res.ok) throw new Error('Failed to clear cache');
      const data = await res.json();
      setMessage(`Successfully cleared ${data.total_cleared} cache entries across all levels.`);
      fetchCacheStats();
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Error clearing cache');
    } finally {
      setActionLoading(false);
    }
  };

  const handleCleanupExpired = async () => {
    setActionLoading(true);
    setMessage(null);
    setError(null);
    try {
      const res = await fetch(`${apiBaseUrl}/api/cache/cleanup`, { method: 'POST' });
      if (!res.ok) throw new Error('Failed to run cache cleanup');
      const data = await res.json();
      setMessage(`Cleanup completed: Removed ${data.total_removed} expired entries.`);
      fetchCacheStats();
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Error performing cleanup');
    } finally {
      setActionLoading(false);
    }
  };

  useEffect(() => {
    fetchCacheStats();
  }, [apiBaseUrl]);

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner"></div>
        <p>Calculating Cache Metrics & Performance Ratios...</p>
      </div>
    );
  }

  if (error || !stats) {
    return (
      <div className="error-card">
        <h4>⚠️ Failed to load Cache Statistics</h4>
        <p>{error || 'No stats data available'}</p>
        <button className="btn-secondary" style={{ marginTop: '12px' }} onClick={fetchCacheStats}>Retry</button>
      </div>
    );
  }

  const { engine_cache, general_cache, personalized_cache, overall_metrics } = stats;

  return (
    <div className="dashboard-container">
      <div className="dashboard-header-row">
        <div>
          <h2>⚡ Cache Dashboard</h2>
          <span className="dashboard-subtitle">Multi-Level Caching System (Level 1 Stockfish, Level 2 General, Level 3 Personalized)</span>
        </div>
        <div className="header-actions">
          <button className="btn-secondary" disabled={actionLoading} onClick={fetchCacheStats}>
            ↺ Refresh Statistics
          </button>
          <button className="btn-secondary" disabled={actionLoading} onClick={handleCleanupExpired}>
            🧹 Cleanup Expired
          </button>
          <button className="btn-danger" disabled={actionLoading} onClick={handleClearCache}>
            🗑️ Clear Cache
          </button>
        </div>
      </div>

      {message && (
        <div className="success-banner">
          ✅ {message}
        </div>
      )}

      {/* Cache Hit Ratios Grid */}
      <div className="exp-card">
        <h3>📊 Cache Hit Ratios</h3>
        <div className="hit-ratios-grid">
          <div className="hit-ratio-card">
            <span className="layer-title">Engine Cache Hit Ratio</span>
            <span className="hit-ratio-value">{engine_cache.hit_ratio == null ? 'Not measured' : `${engine_cache.hit_ratio}%`}</span>
            <div className="layer-details">
              <span>Records: {engine_cache.count}</span>
              <span>Hits: {engine_cache.hits}</span>
              <span>TTL: 180 Days</span>
            </div>
          </div>

          <div className="hit-ratio-card">
            <span className="layer-title">General Cache Hit Ratio</span>
            <span className="hit-ratio-value">{general_cache.hit_ratio == null ? 'Not measured' : `${general_cache.hit_ratio}%`}</span>
            <div className="layer-details">
              <span>Records: {general_cache.count}</span>
              <span>Hits: {general_cache.hits}</span>
              <span>TTL: 365 Days</span>
            </div>
          </div>

          <div className="hit-ratio-card">
            <span className="layer-title">Personal Cache Hit Ratio</span>
            <span className="hit-ratio-value">{personalized_cache.hit_ratio == null ? 'Not measured' : `${personalized_cache.hit_ratio}%`}</span>
            <div className="layer-details">
              <span>Records: {personalized_cache.count}</span>
              <span>Hits: {personalized_cache.hits}</span>
              <span>TTL: 30 Days</span>
            </div>
          </div>
        </div>
      </div>

      {/* Resource & Savings Metrics */}
      <div className="stats-grid dashboard-summary-grid">
        <div className="stat-card">
          <span className="stat-label">Saved Gemini Calls</span>
          <span className="stat-value" style={{ color: '#38bdf8' }}>{overall_metrics.saved_gemini_calls ?? 'Not measured'}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Estimated Tokens Saved</span>
          <span className="stat-value" style={{ color: '#a5b4fc' }}>{overall_metrics.estimated_tokens_saved?.toLocaleString() ?? 'Not measured'}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Estimated API Cost Saved</span>
          <span className="stat-value" style={{ color: '#34d399' }}>${overall_metrics.estimated_cost_saved_usd?.toFixed(4) ?? 'Not measured'} USD</span>
        </div>
      </div>

      {/* Infrastructure & Telemetry Details */}
      <div className="exp-card">
        <h3>⚙️ Infrastructure Telemetry & Maintenance</h3>
        <div className="telemetry-grid">
          <div className="telemetry-item">
            <span className="telemetry-label">Cache Size</span>
            <strong className="telemetry-val">{overall_metrics.total_cache_records} records</strong>
          </div>
          <div className="telemetry-item">
            <span className="telemetry-label">Average Lookup Time</span>
            <strong className="telemetry-val">{overall_metrics.average_lookup_time}</strong>
          </div>
          <div className="telemetry-item">
            <span className="telemetry-label">Expired Entries Removed</span>
            <strong className="telemetry-val">{overall_metrics.expired_entries_removed}</strong>
          </div>
          <div className="telemetry-item">
            <span className="telemetry-label">Last Cleanup Time</span>
            <strong className="telemetry-val">{overall_metrics.last_cleanup_time}</strong>
          </div>
        </div>
      </div>
    </div>
  );
};
