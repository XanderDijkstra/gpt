import type { TenderListResponse, TenderDetail, DashboardStats, PollStatus } from '../types/tender';

const BASE = '/api';

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(url, options);
  if (!resp.ok) {
    throw new Error(`API error: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function fetchTenders(params: {
  page?: number;
  per_page?: number;
  verdict?: string;
  min_probability?: number;
  sort_by?: string;
  sort_order?: string;
  search?: string;
} = {}): Promise<TenderListResponse> {
  const qs = new URLSearchParams();
  if (params.page) qs.set('page', String(params.page));
  if (params.per_page) qs.set('per_page', String(params.per_page));
  if (params.verdict) qs.set('verdict', params.verdict);
  if (params.min_probability !== undefined) qs.set('min_probability', String(params.min_probability));
  if (params.sort_by) qs.set('sort_by', params.sort_by);
  if (params.sort_order) qs.set('sort_order', params.sort_order);
  if (params.search) qs.set('search', params.search);
  return fetchJson<TenderListResponse>(`${BASE}/tenders?${qs}`);
}

export async function fetchTender(id: string): Promise<TenderDetail> {
  return fetchJson<TenderDetail>(`${BASE}/tenders/${encodeURIComponent(id)}`);
}

export async function reanalyzeTender(id: string): Promise<{ status: string }> {
  return fetchJson(`${BASE}/tenders/${encodeURIComponent(id)}/reanalyze`, { method: 'POST' });
}

export async function triggerPoll(): Promise<{ status: string; stats: Record<string, number> }> {
  return fetchJson(`${BASE}/poll`, { method: 'POST' });
}

export async function fetchStats(): Promise<DashboardStats> {
  return fetchJson<DashboardStats>(`${BASE}/stats`);
}

export async function fetchPollStatus(): Promise<PollStatus> {
  return fetchJson<PollStatus>(`${BASE}/status`);
}
