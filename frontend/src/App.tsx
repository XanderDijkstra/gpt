import React, { useEffect, useState, useCallback } from 'react';
import { StatsBar } from './components/StatsBar';
import { WatchlistTable } from './components/WatchlistTable';
import { PollControls } from './components/PollControls';
import { fetchTenders, fetchStats, triggerPoll } from './services/api';
import type { TenderSummary, DashboardStats } from './types/tender';
import './styles.css';

export function App() {
  const [tenders, setTenders] = useState<TenderSummary[]>([]);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [verdictFilter, setVerdictFilter] = useState('');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortOrder, setSortOrder] = useState('desc');
  const [loading, setLoading] = useState(false);
  const [polling, setPolling] = useState(false);

  const perPage = 20;

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tenderResult, statsResult] = await Promise.all([
        fetchTenders({
          page,
          per_page: perPage,
          verdict: verdictFilter || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          search: search || undefined,
        }),
        fetchStats(),
      ]);
      setTenders(tenderResult.tenders);
      setTotal(tenderResult.total);
      setStats(statsResult);
    } catch (err) {
      console.error('Failed to load data:', err);
    } finally {
      setLoading(false);
    }
  }, [page, verdictFilter, sortBy, sortOrder, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handlePoll = async () => {
    setPolling(true);
    try {
      await triggerPoll();
      await loadData();
    } catch (err) {
      console.error('Poll failed:', err);
    } finally {
      setPolling(false);
    }
  };

  const handleSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder(prev => prev === 'asc' ? 'desc' : 'asc');
    } else {
      setSortBy(col);
      setSortOrder('desc');
    }
    setPage(1);
  };

  const totalPages = Math.ceil(total / perPage);

  return (
    <div className="app">
      <header className="header">
        <div className="header-content">
          <h1 className="logo">Doffin Scout</h1>
          <p className="subtitle">Norwegian Public Tender Intelligence</p>
        </div>
        <PollControls onPoll={handlePoll} polling={polling} />
      </header>

      {stats && <StatsBar stats={stats} />}

      <div className="controls">
        <input
          type="text"
          placeholder="Search tenders..."
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
          className="search-input"
        />
        <select
          value={verdictFilter}
          onChange={e => { setVerdictFilter(e.target.value); setPage(1); }}
          className="filter-select"
        >
          <option value="">All Verdicts</option>
          <option value="bid">Bid</option>
          <option value="no-bid">No-Bid</option>
          <option value="review">Review</option>
        </select>
      </div>

      <WatchlistTable
        tenders={tenders}
        loading={loading}
        sortBy={sortBy}
        sortOrder={sortOrder}
        onSort={handleSort}
      />

      {totalPages > 1 && (
        <div className="pagination">
          <button disabled={page <= 1} onClick={() => setPage(p => p - 1)}>Previous</button>
          <span>Page {page} of {totalPages} ({total} tenders)</span>
          <button disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>Next</button>
        </div>
      )}
    </div>
  );
}
