import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { fetchTender, reanalyzeTender } from '../services/api';
import type { TenderDetail } from '../types/tender';
import '../styles.css';

export function TenderView() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [tender, setTender] = useState<TenderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [reanalyzing, setReanalyzing] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    fetchTender(id)
      .then(setTender)
      .catch(err => console.error('Failed to load tender:', err))
      .finally(() => setLoading(false));
  }, [id]);

  const handleReanalyze = async () => {
    if (!id) return;
    setReanalyzing(true);
    try {
      await reanalyzeTender(id);
      const updated = await fetchTender(id);
      setTender(updated);
    } catch (err) {
      console.error('Reanalysis failed:', err);
    } finally {
      setReanalyzing(false);
    }
  };

  if (loading) return <div className="loading">Loading tender...</div>;
  if (!tender) return <div className="empty-state">Tender not found.</div>;

  const deadlineStr = tender.deadline
    ? new Date(tender.deadline).toLocaleDateString('nb-NO', { year: 'numeric', month: 'long', day: 'numeric' })
    : 'N/A';
  const valueStr = tender.estimated_value
    ? `${tender.estimated_value.toLocaleString('nb-NO')} ${tender.currency}`
    : 'Not disclosed';

  return (
    <div className="app">
      <header className="header">
        <div className="header-content">
          <button onClick={() => navigate('/')} className="back-btn">← Back to Watchlist</button>
          <h1 className="logo">Doffin Scout</h1>
        </div>
        <button onClick={handleReanalyze} disabled={reanalyzing} className="poll-btn">
          {reanalyzing ? 'Reanalyzing...' : 'Re-analyze'}
        </button>
      </header>

      {/* Tender header */}
      <div className="tender-header">
        <h2>{tender.title}</h2>
        <div className="tender-meta">
          <span>Buyer: <strong>{tender.buyer_name}</strong></span>
          <span>Deadline: <strong>{deadlineStr}</strong></span>
          <span>Value: <strong>{valueStr}</strong></span>
          <span>CPV: {tender.cpv_codes.join(', ')}</span>
        </div>
      </div>

      {/* Verdict banner */}
      <div className={`verdict-banner verdict-banner--${tender.verdict ?? 'review'}`}>
        <div className="verdict-main">
          <span className="verdict-label">Verdict</span>
          <span className="verdict-value">{tender.verdict?.toUpperCase() ?? 'PENDING'}</span>
        </div>
        <div className="verdict-prob">
          <span className="verdict-label">Win Probability</span>
          <span className="verdict-value">{tender.win_probability ?? '--'}/100</span>
        </div>
      </div>

      {/* Strategy angle */}
      {tender.strategy_angle && (
        <section className="analysis-section">
          <h3>The Angle</h3>
          <p className="strategy-text">{tender.strategy_angle}</p>
        </section>
      )}

      {/* Q&A Prep */}
      {tender.qa_questions.length > 0 && (
        <section className="analysis-section">
          <h3>Q&A Prep — Questions for Mercell/Doffin Forum</h3>
          <ol className="qa-list">
            {tender.qa_questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ol>
        </section>
      )}

      <div className="analysis-grid">
        {/* Phase A: Kill-Check */}
        <section className="analysis-card">
          <h3>Phase A: Kill-Check (Kvalifikasjonskrav)</h3>
          <div className={`killcheck-status ${tender.kill_check_passed ? 'killcheck--pass' : tender.kill_check_passed === false ? 'killcheck--fail' : ''}`}>
            {tender.kill_check_passed === true ? 'PASSED' : tender.kill_check_passed === false ? 'FAILED' : 'Not evaluated'}
          </div>
          {tender.min_revenue_requirement && (
            <p>Min. revenue: {tender.min_revenue_requirement.toLocaleString('nb-NO')} NOK</p>
          )}
          {tender.required_certifications.length > 0 && (
            <p>Certifications: {tender.required_certifications.join(', ')}</p>
          )}
          {tender.in_house_requirement && <p className="warning-text">In-house requirement detected</p>}
          {tender.kill_check_reasons.length > 0 && (
            <ul className="reason-list">
              {tender.kill_check_reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          )}
        </section>

        {/* Phase B: Scoring Matrix */}
        <section className="analysis-card">
          <h3>Phase B: Scoring Matrix (Tildelingskriterier)</h3>
          <div className="criteria-weights">
            {tender.price_weight !== null && (
              <div className="weight-bar">
                <span>Price</span>
                <div className="weight-fill weight-fill--price" style={{ width: `${tender.price_weight}%` }} />
                <span>{tender.price_weight}%</span>
              </div>
            )}
            {tender.quality_weight !== null && (
              <div className="weight-bar">
                <span>Quality</span>
                <div className="weight-fill weight-fill--quality" style={{ width: `${tender.quality_weight}%` }} />
                <span>{tender.quality_weight}%</span>
              </div>
            )}
            {tender.environment_weight !== null && (
              <div className="weight-bar">
                <span>Environment</span>
                <div className="weight-fill weight-fill--env" style={{ width: `${tender.environment_weight}%` }} />
                <span>{tender.environment_weight}%</span>
              </div>
            )}
          </div>
          {tender.green_rule_compliant !== null && (
            <p className={tender.green_rule_compliant ? 'green-ok' : 'green-fail'}>
              FOA 7-9 Green Rule (30%): {tender.green_rule_compliant ? 'Compliant' : 'Non-compliant'}
            </p>
          )}
          {tender.award_criteria.length > 0 && (
            <table className="criteria-table">
              <thead><tr><th>Criterion</th><th>Weight</th></tr></thead>
              <tbody>
                {tender.award_criteria.map((c, i) => (
                  <tr key={i}><td>{c.name}</td><td>{c.weight}%</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        {/* Phase C: Risk Detection */}
        <section className="analysis-card">
          <h3>Phase C: Risk Detection</h3>
          {tender.poison_pills.length > 0 && (
            <div className="risk-group">
              <h4>Poison Pills</h4>
              {tender.poison_pills.map((p, i) => (
                <div key={i} className={`risk-item risk-item--${p.severity}`}>
                  <span className="risk-severity">{p.severity.toUpperCase()}</span>
                  <span>{p.description}</span>
                </div>
              ))}
            </div>
          )}
          {tender.golden_nuggets.length > 0 && (
            <div className="risk-group">
              <h4>Golden Nuggets</h4>
              {tender.golden_nuggets.map((g, i) => (
                <div key={i} className="risk-item risk-item--nugget">
                  <span className="risk-severity">{g.advantage_type.toUpperCase()}</span>
                  <span>{g.description}</span>
                </div>
              ))}
            </div>
          )}
          {tender.poison_pills.length === 0 && tender.golden_nuggets.length === 0 && (
            <p className="muted">No significant risks or opportunities detected.</p>
          )}
        </section>
      </div>

      {/* Full Analysis */}
      {tender.full_analysis && (
        <section className="analysis-section">
          <h3>Full Senior Consultant Analysis</h3>
          <div className="full-analysis">{tender.full_analysis}</div>
        </section>
      )}

      {/* Description */}
      {tender.description && (
        <section className="analysis-section">
          <h3>Tender Description</h3>
          <p className="description-text">{tender.description}</p>
        </section>
      )}
    </div>
  );
}
