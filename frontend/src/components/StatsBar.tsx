import React from 'react';
import type { DashboardStats } from '../types/tender';

interface Props {
  stats: DashboardStats;
}

export function StatsBar({ stats }: Props) {
  return (
    <div className="stats-bar">
      <div className="stat-card">
        <div className="stat-value">{stats.total_tenders}</div>
        <div className="stat-label">Total Tenders</div>
      </div>
      <div className="stat-card">
        <div className="stat-value">{stats.analyzed}</div>
        <div className="stat-label">Analyzed</div>
      </div>
      <div className="stat-card stat-card--bid">
        <div className="stat-value">{stats.bid_recommended}</div>
        <div className="stat-label">Bid Recommended</div>
      </div>
      <div className="stat-card stat-card--highlight">
        <div className="stat-value">{stats.high_confidence}</div>
        <div className="stat-label">High Confidence</div>
      </div>
      <div className="stat-card">
        <div className="stat-value">
          {stats.average_win_probability !== null
            ? `${stats.average_win_probability}%`
            : '--'}
        </div>
        <div className="stat-label">Avg Win Prob</div>
      </div>
    </div>
  );
}
