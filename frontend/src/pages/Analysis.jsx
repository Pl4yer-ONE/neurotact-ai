import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { api } from '../api';

const GRADE_COLORS = { S: '#ffd700', A: '#64ff64', B: '#64c8ff', C: '#ffff64', D: '#ff9664', F: '#ff5050' };
const SEVERITY_LABELS = { 5: 'CRITICAL', 4: 'SEVERE', 3: 'MODERATE', 2: 'MINOR', 1: 'NEUTRAL' };
const SEVERITY_COLORS = { 5: '#ff3232', 4: '#ff8c28', 3: '#ffe650', 2: '#64a0ff', 1: '#969696' };

export default function Analysis() {
  const { matchId } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [selectedPlayer, setSelectedPlayer] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [resolvedId, setResolvedId] = useState(matchId);

  useEffect(() => {
    resolveAndLoad();
  }, [matchId]);

  async function resolveAndLoad() {
    setLoading(true);
    let id = matchId;
    // Resolve "latest" to the most recent match
    if (matchId === 'latest') {
      try {
        const matches = await api('/matches?limit=1');
        const list = matches.matches || matches;
        if (Array.isArray(list) && list.length > 0) {
          id = list[0].id;
          setResolvedId(id);
        } else {
          setLoading(false);
          setData(null);
          return;
        }
      } catch {
        setLoading(false);
        setData(null);
        return;
      }
    } else {
      setResolvedId(id);
    }
    await loadAnalysis(id);
  }

  async function loadAnalysis(id) {
    try {
      const result = await api(`/analysis/${id}/results`);
      setData(result);
      if (result?.death_analysis?.player_rankings?.length > 0) {
        setSelectedPlayer(result.death_analysis.player_rankings[0].name);
      }
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  async function runAnalysis() {
    setAnalyzing(true);
    setError(null);
    try {
      const result = await api(`/analysis/${resolvedId}/deep`, { method: 'POST' });
      setData(result);
      if (result?.death_analysis?.player_rankings?.length > 0) {
        setSelectedPlayer(result.death_analysis.player_rankings[0].name);
      }
    } catch (e) {
      setError(e.message || 'Analysis failed');
    } finally {
      setAnalyzing(false);
    }
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading analysis...</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="analysis-page">
        <div className="page-header">
          <h1>🎯 Deep Analysis</h1>
          <p>Sacrilege-inspired tactical analysis with blame attribution</p>
        </div>
        <div className="analysis-empty">
          <div className="empty-icon">🔬</div>
          <h2>No Analysis Available</h2>
          <p>Run the deep analysis pipeline to get death blame, peek IQ, trade discipline, and tilt detection.</p>
          <button className="btn-primary btn-lg" onClick={runAnalysis} disabled={analyzing}>
            {analyzing ? '⏳ Analyzing...' : '🚀 Run Deep Analysis'}
          </button>
          {error && <p className="error-text">{error}</p>}
        </div>
      </div>
    );
  }

  const da = data.death_analysis || {};
  const rankings = da.player_rankings || [];
  const mistakeDist = da.mistake_distribution || {};
  const deaths = da.death_details || [];
  const mistakeLabels = data.mistake_labels || {};
  const mistakeColors = data.mistake_colors || {};

  const playerDeaths = selectedPlayer ? deaths.filter(d => d.victim === selectedPlayer) : [];
  const playerRank = rankings.find(r => r.name === selectedPlayer);
  const peekData = selectedPlayer && data.peek_iq ? data.peek_iq[selectedPlayer] : null;
  const tradeData = selectedPlayer && data.trade_discipline ? data.trade_discipline[selectedPlayer] : null;
  const tiltData = selectedPlayer && data.tilt_detection ? data.tilt_detection[selectedPlayer] : null;
  const rotationData = selectedPlayer && data.rotation_iq ? data.rotation_iq[selectedPlayer] : null;
  const crosshairData = selectedPlayer && data.crosshair_discipline ? data.crosshair_discipline[selectedPlayer] : null;
  const economyData = selectedPlayer && data.round_simulator ? data.round_simulator[selectedPlayer] : null;
  const utilityData = selectedPlayer && data.utility_iq ? data.utility_iq[selectedPlayer] : null;

  const tabs = [
    { id: 'overview', label: '📊 Overview' },
    { id: 'blame', label: '💀 Death Blame' },
    { id: 'peek', label: '👁 Peek IQ' },
    { id: 'trade', label: '🤝 Trades' },
    { id: 'crosshair', label: '🎯 Crosshair' },
    { id: 'rotation', label: '🔄 Rotation' },
    { id: 'economy', label: '💰 Impact' },
    { id: 'utility', label: '🧨 Utility' },
    { id: 'tilt', label: '🧠 Tilt' },
  ];

  return (
    <div className="analysis-page">
      <div className="page-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <h1>🎯 Deep Analysis</h1>
          <Link to={`/radar/${resolvedId}`} className="btn-ghost" style={{ marginLeft: 'auto' }}>
            📡 Radar Replayer →
          </Link>
        </div>
        <p>{da.total_deaths_analyzed || 0} deaths analyzed across {rankings.length} players</p>
      </div>

      {/* Player Selector */}
      <div className="player-grades-row">
        {rankings.map(p => (
          <button
            key={p.name}
            className={`grade-card ${selectedPlayer === p.name ? 'active' : ''}`}
            onClick={() => setSelectedPlayer(p.name)}
          >
            <div className="grade-badge" style={{ background: GRADE_COLORS[p.grade] || '#666' }}>
              {p.grade}
            </div>
            <div className="grade-info">
              <span className="grade-name">{p.name}</span>
              <span className="grade-stats">{p.kills}K / {p.deaths}D — {p.avg_blame}% blame</span>
            </div>
            <div className="grade-score">{p.performance_score}</div>
          </button>
        ))}
      </div>

      {/* Tabs */}
      <div className="analysis-tabs">
        {tabs.map(t => (
          <button
            key={t.id}
            className={`tab-btn ${activeTab === t.id ? 'active' : ''}`}
            onClick={() => setActiveTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="analysis-content">
        {activeTab === 'overview' && <OverviewTab dist={mistakeDist} labels={mistakeLabels} colors={mistakeColors} rankings={rankings} />}
        {activeTab === 'blame' && <BlameTab deaths={playerDeaths} player={playerRank} labels={mistakeLabels} colors={mistakeColors} />}
        {activeTab === 'peek' && <PeekTab data={peekData} />}
        {activeTab === 'trade' && <TradeTab data={tradeData} />}
        {activeTab === 'crosshair' && <CrosshairTab data={crosshairData} />}
        {activeTab === 'rotation' && <RotationTab data={rotationData} />}
        {activeTab === 'economy' && <EconomyTab data={economyData} />}
        {activeTab === 'utility' && <UtilityTab data={utilityData} />}
        {activeTab === 'tilt' && <TiltTab data={tiltData} />}
      </div>

      <button className="btn-secondary re-analyze-btn" onClick={runAnalysis} disabled={analyzing}>
        {analyzing ? '⏳ Re-Analyzing...' : '🔄 Re-Run Analysis'}
      </button>
    </div>
  );
}

function OverviewTab({ dist, labels, colors, rankings }) {
  const totalDeaths = Object.values(dist).reduce((a, b) => a + b, 0);
  const sorted = Object.entries(dist).sort((a, b) => b[1] - a[1]);

  return (
    <div className="overview-grid">
      <div className="card mistake-dist-card">
        <h3>Mistake Distribution</h3>
        <div className="mistake-bars">
          {sorted.map(([key, count]) => (
            <div key={key} className="mistake-bar-row">
              <span className="mistake-label" style={{ color: colors[key] || '#ccc' }}>
                {labels[key] || key}
              </span>
              <div className="mistake-bar-track">
                <div
                  className="mistake-bar-fill"
                  style={{
                    width: `${(count / totalDeaths) * 100}%`,
                    background: colors[key] || '#666',
                  }}
                />
              </div>
              <span className="mistake-count">{count} ({Math.round(count / totalDeaths * 100)}%)</span>
            </div>
          ))}
        </div>
      </div>

      <div className="card rankings-card">
        <h3>Performance Rankings</h3>
        <table className="rankings-table">
          <thead>
            <tr><th>#</th><th>Player</th><th>Grade</th><th>K/D</th><th>Blame</th><th>Score</th></tr>
          </thead>
          <tbody>
            {rankings.map((p, i) => (
              <tr key={p.name}>
                <td>{i + 1}</td>
                <td>{p.name}</td>
                <td><span className="inline-grade" style={{ color: GRADE_COLORS[p.grade] }}>{p.grade}</span></td>
                <td>{p.kd_ratio}</td>
                <td>{p.avg_blame}%</td>
                <td>{p.performance_score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function BlameTab({ deaths, player, labels, colors }) {
  if (!deaths.length) return <div className="empty-tab">No deaths to analyze</div>;

  return (
    <div className="blame-section">
      {player && (
        <div className="player-blame-summary card">
          <div className="blame-header">
            <span className="grade-badge-lg" style={{ background: GRADE_COLORS[player.grade] }}>{player.grade}</span>
            <div>
              <h3>{player.name}</h3>
              <p>{player.kills}K / {player.deaths}D — Avg blame: {player.avg_blame}%</p>
            </div>
          </div>
          {player.mistake_counts && (
            <div className="blame-tags">
              {Object.entries(player.mistake_counts).sort((a, b) => b[1] - a[1]).map(([k, v]) => (
                <span key={k} className="blame-tag" style={{ borderColor: colors[k] || '#666', color: colors[k] || '#ccc' }}>
                  {labels[k] || k} ×{v}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="death-timeline">
        {deaths.map((d, i) => (
          <div key={i} className="death-card card" style={{ borderLeft: `3px solid ${d.mistake_color || '#666'}` }}>
            <div className="death-header">
              <span className="death-round">R{d.round}</span>
              <span className="death-label" style={{ color: d.mistake_color }}>{d.mistake_label}</span>
              <span className="death-severity" style={{ color: SEVERITY_COLORS[d.severity] }}>
                {SEVERITY_LABELS[d.severity]}
              </span>
              <span className="death-blame">Blame: {d.blame_score}%</span>
            </div>
            <div className="death-details">
              <span>Killed by <strong>{d.attacker}</strong></span>
              {d.was_traded && <span className="tag-green">✓ Traded</span>}
              {d.was_flashed && <span className="tag-yellow">⚡ Flashed</span>}
              {d.in_utility && <span className="tag-orange">🔥 In Utility</span>}
            </div>
            <div className="death-reasons">
              {d.reasons.map((r, j) => <span key={j} className="reason-chip">{r}</span>)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function PeekTab({ data }) {
  if (!data) return <div className="empty-tab">No peek data available</div>;
  const score = data.score || {};
  const comps = score.components || {};
  const peekTypes = [
    { key: 'smart', label: 'SMART', color: '#64ff64', desc: 'Pre-aimed, info-based' },
    { key: 'info', label: 'INFO', color: '#64c8ff', desc: 'Based on sound/visual' },
    { key: 'forced', label: 'FORCED', color: '#ffe650', desc: 'Necessary risk' },
    { key: 'ego', label: 'EGO', color: '#ff8c28', desc: 'Unnecessary peek' },
    { key: 'panic', label: 'PANIC', color: '#ff3232', desc: 'Reactive, poor aim' },
  ];
  const total = Object.values(comps).reduce((a, b) => a + b, 0) || 1;

  return (
    <div className="peek-section">
      <div className="card">
        <h3>Peek IQ Score: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="peek-grid">
          {peekTypes.map(p => (
            <div key={p.key} className="peek-type-card" style={{ borderColor: p.color }}>
              <div className="peek-count" style={{ color: p.color }}>{comps[p.key] || 0}</div>
              <div className="peek-label">{p.label}</div>
              <div className="peek-desc">{p.desc}</div>
              <div className="peek-bar">
                <div style={{ width: `${((comps[p.key] || 0) / total) * 100}%`, background: p.color }} />
              </div>
            </div>
          ))}
        </div>
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function TradeTab({ data }) {
  if (!data) return <div className="empty-tab">No trade data available</div>;
  const score = data.score || {};
  const comps = score.components || {};

  return (
    <div className="trade-section">
      <div className="card">
        <h3>Trade Discipline: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="trade-grid">
          <div className="trade-stat perfect"><div className="trade-num">{comps.perfect || 0}</div><div>Perfect</div><div className="trade-sub">≤1.5s</div></div>
          <div className="trade-stat late"><div className="trade-num">{comps.late || 0}</div><div>Late</div><div className="trade-sub">≤3s</div></div>
          <div className="trade-stat missed"><div className="trade-num">{comps.missed || 0}</div><div>Missed</div><div className="trade-sub">No trade</div></div>
        </div>
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function TiltTab({ data }) {
  if (!data) return <div className="empty-tab">No tilt data available</div>;
  const raw = data.raw_data || {};
  const roundScores = raw.round_scores || [];
  const maxScore = Math.max(...roundScores.map(r => r.score), 60);

  return (
    <div className="tilt-section">
      <div className="card">
        <h3>
          Mental Stability: <span style={{ color: data.score?.score >= 70 ? '#64ff64' : data.score?.score >= 40 ? '#ffe650' : '#ff3232' }}>
            {data.score?.score}
          </span>
          {raw.tilt_detected ? (
            <span className="tilt-alert"> ⚠️ Tilt at R{raw.tilt_start_round} ({raw.severity_pct}%)</span>
          ) : (
            <span className="tilt-ok"> ✅ No tilt detected</span>
          )}
        </h3>
        <div className="tilt-chart">
          {roundScores.map(r => (
            <div key={r.round} className="tilt-bar-col">
              <div
                className="tilt-bar"
                style={{
                  height: `${(r.score / maxScore) * 100}%`,
                  background: r.score >= 60 ? '#ff3232' : r.score >= 30 ? '#ffe650' : '#64ff64',
                }}
                title={`R${r.round}: ${r.score}`}
              />
              <span className="tilt-round-label">R{r.round}</span>
            </div>
          ))}
        </div>
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function CrosshairTab({ data }) {
  if (!data) return <div className="empty-tab">No crosshair data available</div>;
  const score = data.score || {};
  const comps = score.components || {};
  const raw = data.raw_data || {};

  const metrics = [
    { label: 'Overall HS%', value: `${comps.overall_hs_pct || raw.overall_hs_pct || 0}%`, color: (comps.overall_hs_pct || 0) >= 50 ? '#64ff64' : (comps.overall_hs_pct || 0) >= 30 ? '#ffe650' : '#ff3232' },
    { label: 'Rifle HS%', value: `${comps.rifle_hs_pct || raw.rifle_hs_pct || 0}%`, color: (comps.rifle_hs_pct || 0) >= 50 ? '#64ff64' : '#ffe650' },
    { label: 'Pistol HS%', value: `${comps.pistol_hs_pct || raw.pistol_hs_pct || 0}%`, color: '#64c8ff' },
    { label: 'Entry HS%', value: `${comps.entry_hs_pct || raw.entry_hs_pct || 0}%`, color: '#ffd700' },
    { label: 'Flick Dep.', value: `${comps.flick_dependency || raw.flick_dependency || 0}%`, color: (comps.flick_dependency || 0) > 60 ? '#ff8c28' : '#64ff64' },
  ];

  return (
    <div className="crosshair-section">
      <div className="card">
        <h3>Crosshair Discipline: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="peek-grid">
          {metrics.map(m => (
            <div key={m.label} className="peek-type-card" style={{ borderColor: m.color }}>
              <div className="peek-count" style={{ color: m.color }}>{m.value}</div>
              <div className="peek-label">{m.label}</div>
            </div>
          ))}
        </div>
        {raw.total_kills !== undefined && (
          <p style={{ color: '#888', marginTop: '0.5rem', fontSize: '0.85rem' }}>
            Based on {raw.total_kills} kills ({raw.rifle_kills || 0} rifle, {raw.pistol_kills || 0} pistol, {raw.sniper_kills || 0} sniper)
          </p>
        )}
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function RotationTab({ data }) {
  if (!data) return <div className="empty-tab">No rotation data available</div>;
  const score = data.score || {};
  const comps = score.components || {};
  const raw = data.raw_data || {};

  return (
    <div className="rotation-section">
      <div className="card">
        <h3>Rotation IQ: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="trade-grid">
          <div className="trade-stat perfect"><div className="trade-num">{comps.correct || 0}</div><div>Correct</div><div className="trade-sub">Good rotations</div></div>
          <div className="trade-stat late"><div className="trade-num">{comps.over_rotations || 0}</div><div>Over-rotated</div><div className="trade-sub">Left site exposed</div></div>
          <div className="trade-stat missed"><div className="trade-num">{comps.ignored_info || 0}</div><div>Ignored</div><div className="trade-sub">Didn't rotate</div></div>
        </div>
        <div style={{ display: 'flex', gap: '2rem', marginTop: '1rem', color: '#aaa', fontSize: '0.85rem' }}>
          <span>⚡ Fast: {comps.fast || 0}</span>
          <span>🐌 Slow: {comps.slow || 0}</span>
          <span>⏱ Avg: {raw.avg_reaction_seconds || 0}s</span>
        </div>
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function EconomyTab({ data }) {
  if (!data) return <div className="empty-tab">No economy/impact data available</div>;
  const score = data.score || {};
  const comps = score.components || {};
  const raw = data.raw_data || {};
  const roundSummaries = raw.round_summaries || [];

  return (
    <div className="economy-section">
      <div className="card">
        <h3>Round Impact Score: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="trade-grid">
          <div className="trade-stat missed"><div className="trade-num">{comps.high_impact_deaths || 0}</div><div>High Impact</div><div className="trade-sub">Deaths &gt;15% swing</div></div>
          <div className="trade-stat late"><div className="trade-num">{comps.avg_death_impact_pct || raw.avg_death_impact_pct || 0}%</div><div>Avg Impact</div><div className="trade-sub">Per death</div></div>
          <div className="trade-stat perfect"><div className="trade-num">{comps.kill_impact_pct || raw.total_impact_given_pct || 0}%</div><div>Kill Impact</div><div className="trade-sub">Win prob given</div></div>
        </div>
      </div>
      {roundSummaries.length > 0 && (
        <div className="card" style={{ marginTop: '1rem' }}>
          <h3>Round-by-Round Swings</h3>
          <div className="tilt-chart">
            {roundSummaries.map(r => (
              <div key={r.round} className="tilt-bar-col">
                <div
                  className="tilt-bar"
                  style={{
                    height: `${Math.min(r.biggest_swing * 2, 100)}%`,
                    background: r.biggest_swing >= 20 ? '#ff3232' : r.biggest_swing >= 10 ? '#ffe650' : '#64ff64',
                  }}
                  title={`R${r.round}: ${r.biggest_swing}% swing — ${r.most_impactful}`}
                />
                <span className="tilt-round-label">R{r.round}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function UtilityTab({ data }) {
  if (!data) return <div className="empty-tab">No utility data available</div>;
  const score = data.score || {};
  const comps = score.components || {};
  const raw = data.raw_data || {};

  return (
    <div className="utility-section">
      <div className="card">
        <h3>Utility IQ: <span style={{ color: score.score >= 70 ? '#64ff64' : score.score >= 40 ? '#ffe650' : '#ff3232' }}>{score.score}</span></h3>
        <div className="peek-grid">
          <div className="peek-type-card" style={{ borderColor: '#64ff64' }}>
            <div className="peek-count" style={{ color: '#64ff64' }}>{comps.effective_flashes || raw.effective_flashes || 0}</div>
            <div className="peek-label">Effective</div>
            <div className="peek-desc">Blinded enemies</div>
          </div>
          <div className="peek-type-card" style={{ borderColor: '#ff3232' }}>
            <div className="peek-count" style={{ color: '#ff3232' }}>{comps.self_flashes || raw.self_flashes || 0}</div>
            <div className="peek-label">Self Flash</div>
            <div className="peek-desc">Blinded yourself</div>
          </div>
          <div className="peek-type-card" style={{ borderColor: '#ff8c28' }}>
            <div className="peek-count" style={{ color: '#ff8c28' }}>{comps.team_flashes || raw.team_flashes || 0}</div>
            <div className="peek-label">Team Flash</div>
            <div className="peek-desc">Blinded teammates</div>
          </div>
          <div className="peek-type-card" style={{ borderColor: '#64c8ff' }}>
            <div className="peek-count" style={{ color: '#64c8ff' }}>{comps.total_flashes || raw.total_flashes || 0}</div>
            <div className="peek-label">Total</div>
            <div className="peek-desc">Flashes thrown</div>
          </div>
        </div>
        {comps.flash_roi !== undefined && (
          <p style={{ color: '#888', marginTop: '0.5rem', fontSize: '0.85rem' }}>
            Flash ROI: <span style={{ color: (comps.flash_roi || 0) >= 0 ? '#64ff64' : '#ff3232' }}>{comps.flash_roi || 0}</span>
          </p>
        )}
      </div>
      {data.feedbacks?.length > 0 && <FeedbackList feedbacks={data.feedbacks} />}
    </div>
  );
}

function FeedbackList({ feedbacks }) {
  const sevColors = { critical: '#ff3232', major: '#ff8c28', minor: '#64a0ff' };
  return (
    <div className="feedback-list card">
      <h3>💡 Coaching Feedback</h3>
      {feedbacks.map((f, i) => (
        <div key={i} className="feedback-item" style={{ borderLeft: `3px solid ${sevColors[f.severity] || '#666'}` }}>
          <div className="feedback-header">
            <span className="feedback-severity" style={{ color: sevColors[f.severity] }}>{f.severity?.toUpperCase()}</span>
            <span className="feedback-title">{f.title}</span>
          </div>
          <p className="feedback-desc">{f.description}</p>
          <p className="feedback-fix">💡 {f.fix}</p>
          {f.rounds?.length > 0 && <p className="feedback-rounds">Rounds: {f.rounds.join(', ')}</p>}
        </div>
      ))}
    </div>
  );
}
