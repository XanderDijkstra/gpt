import React from 'react';
import { useNavigate } from 'react-router-dom';
import type { TenderSummary } from '../types/tender';

interface Props {
  tenders: TenderSummary[];
  loading: boolean;
  sortBy: string;
  sortOrder: string;
  onSort: (col: string) => void;
}

function formatDate(d: string | null): string {
  if (!d) return '--';
  return new Date(d).toLocaleDateString('nb-NO', {
    year: 'numeric', month: 'short', day: 'numeric',
  });
}

function formatValue(v: number | null, currency: string): string {
  if (v === null) return 'N/A';
  return `${v.toLocaleString('nb-NO')} ${currency}`;
}

function verdictBadge(verdict: string | null): React.ReactElement {
  const cls = verdict === 'bid' ? 'badge badge--bid'
    : verdict === 'no-bid' ? 'badge badge--nobid'
    : 'badge badge--review';
  return <span className={cls}>{verdict?.toUpperCase() ?? '--'}</span>;
}

function probabilityBar(prob: number | null): React.ReactElement {
  const value = prob ?? 0;
  const cls = value >= 55 ? 'prob-fill prob-fill--high'
    : value >= 35 ? 'prob-fill prob-fill--mid'
    : 'prob-fill prob-fill--low';
  return (
    <div className="prob-bar">
      <div className={cls} style={{ width: `${value}%` }} />
      <span className="prob-label">{prob ?? '--'}</span>
    </div>
  );
}

function SortHeader({ label, col, sortBy, sortOrder, onSort }: {
  label: string; col: string; sortBy: string; sortOrder: string;
  onSort: (col: string) => void;
}) {
  const arrow = sortBy === col ? (sortOrder === 'asc' ? ' ↑' : ' ↓') : '';
  return (
    <th onClick={() => onSort(col)} className="sortable-th">
      {label}{arrow}
    </th>
  );
}

export function WatchlistTable({ tenders, loading, sortBy, sortOrder, onSort }: Props) {
  const navigate = useNavigate();

  if (loading) {
    return <div className="loading">Loading tenders...</div>;
  }

  if (tenders.length === 0) {
    return (
      <div className="empty-state">
        <p>No tenders found. Click "Poll Now" to fetch tenders from Doffin.</p>
      </div>
    );
  }

  return (
    <div className="table-wrapper">
      <table className="watchlist-table">
        <thead>
          <tr>
            <SortHeader label="Title" col="title" sortBy={sortBy} sortOrder={sortOrder} onSort={onSort} />
            <th>Buyer</th>
            <SortHeader label="Deadline" col="deadline" sortBy={sortBy} sortOrder={sortOrder} onSort={onSort} />
            <SortHeader label="Est. Value" col="estimated_value" sortBy={sortBy} sortOrder={sortOrder} onSort={onSort} />
            <SortHeader label="Win Prob." col="win_probability" sortBy={sortBy} sortOrder={sortOrder} onSort={onSort} />
            <th>Verdict</th>
          </tr>
        </thead>
        <tbody>
          {tenders.map(t => (
            <tr key={t.id} onClick={() => navigate(`/tender/${t.id}`)} className="clickable-row">
              <td className="title-cell">
                <div className="tender-title">{t.title}</div>
                <div className="tender-cpv">{t.cpv_codes.join(', ')}</div>
              </td>
              <td>{t.buyer_name}</td>
              <td>{formatDate(t.deadline)}</td>
              <td>{formatValue(t.estimated_value, t.currency)}</td>
              <td>{probabilityBar(t.win_probability)}</td>
              <td>{verdictBadge(t.verdict)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
