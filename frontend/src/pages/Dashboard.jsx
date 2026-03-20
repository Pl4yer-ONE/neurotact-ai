import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, AreaChart, Area
} from 'recharts'
import { useCoachingAlerts, useApi } from '../hooks/useWebSocket'
import { api } from '../api'
import LoadingState from '../components/LoadingState'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'

const MAP_NAMES = {
  de_dust2: 'Dust II', de_mirage: 'Mirage', de_inferno: 'Inferno',
  de_nuke: 'Nuke', de_overpass: 'Overpass', de_ancient: 'Ancient',
  de_anubis: 'Anubis', de_vertigo: 'Vertigo',
}

function getRatingClass(r) {
  if (r >= 1.1) return 'rating-good'
  if (r >= 0.9) return 'rating-average'
  return 'rating-bad'
}

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div style={{
        background: 'rgba(17, 24, 39, 0.95)', border: '1px solid rgba(148, 163, 184, 0.15)',
        borderRadius: '8px', padding: '12px 16px', backdropFilter: 'blur(8px)',
      }}>
        <p style={{ color: '#f1f5f9', fontWeight: 600, marginBottom: 4 }}>{label}</p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color, fontSize: 13 }}>
            {p.name}: <strong>{p.value}</strong>
          </p>
        ))}
      </div>
    )
  }
  return null
}

export default function Dashboard() {
  const { alerts, isConnected } = useCoachingAlerts()
  const [matches, setMatches] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [llmStatus, setLlmStatus] = useState(null)
  const [period, setPeriod] = useState('week')

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const [matchData, llm] = await Promise.all([
          api('/matches?limit=50').catch(() => ({ matches: [] })),
          api('/coaching/llm/status').catch(() => null),
        ])
        setMatches(matchData.matches || [])
        setLlmStatus(llm)
      } catch (e) {
        setError(e.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  // Compute real stats from match data
  const totalMatches = matches.length
  const wins = matches.filter(m => m.result === 'win').length
  const losses = matches.filter(m => m.result === 'loss').length
  const winRate = totalMatches > 0 ? Math.round((wins / totalMatches) * 100) : 0

  // Build rating trend from real matches (last 12)
  const ratingTrend = matches.slice(0, 12).reverse().map((m, i) => ({
    match: i + 1,
    rating: m.stats?.rating_2 || m.stats?.rating || 0,
  }))

  // Build matches per map
  const mapCounts = {}
  matches.forEach(m => {
    const name = MAP_NAMES[m.map_name] || m.map_name
    mapCounts[name] = (mapCounts[name] || 0) + 1
  })
  const mapChartData = Object.entries(mapCounts).map(([name, count]) => ({ map: name, matches: count }))

  return (
    <div className="fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h1>Dashboard</h1>
            <p>Your CS2 performance overview</p>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            {isConnected ? (
              <span className="status-connected"><span className="live-dot"></span> GSI Live</span>
            ) : (
              <span className="status-disconnected">● GSI Offline</span>
            )}
          </div>
        </div>
      </div>

      <div className="page-content">
        {loading && <LoadingState message="Loading your stats from the server..." />}

        {error && (
          <ErrorState 
            title="Connection Error" 
            message={error} 
            hint={error?.toLowerCase().includes('database') || error?.toLowerCase().includes('docker')
              ? 'Start PostgreSQL and Redis: docker compose up -d'
              : 'Make sure the backend is running: uvicorn backend.main:app --reload'
            }
          />
        )}

        {!loading && !error && totalMatches === 0 && (
          <EmptyState 
            icon="🎮" 
            title="No Matches Yet" 
            message="Upload a demo file or connect CS2 via GSI to start tracking your performance."
            actionText="Upload Demo"
            actionLink="/matches"
            extraAction={
              <a href="https://developer.valvesoftware.com/wiki/Counter-Strike:_Global_Offensive_Game_State_Integration"
                target="_blank" rel="noreferrer" className="btn btn-secondary">
                Setup GSI →
              </a>
            }
          />
        )}

        {!loading && totalMatches > 0 && (
          <>
            {/* Stat Cards */}
            <div className="stat-grid">
              <div className="stat-card">
                <div className="stat-label">Total Matches</div>
                <div className="stat-value accent">{totalMatches}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Win Rate</div>
                <div className="stat-value">{winRate}%</div>
                <div className={`stat-change ${winRate >= 50 ? 'positive' : 'negative'}`}>
                  {wins}W / {losses}L
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Wins</div>
                <div className="stat-value" style={{ color: 'var(--success)' }}>{wins}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Losses</div>
                <div className="stat-value" style={{ color: 'var(--danger)' }}>{losses}</div>
              </div>
            </div>

            <div className="grid-dashboard">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
                {/* Rating Trend */}
                {ratingTrend.length > 1 && (
                  <div className="card">
                    <div className="card-header">
                      <div>
                        <div className="card-title">📈 Rating Trend</div>
                        <div className="card-subtitle">Last {ratingTrend.length} matches HLTV 2.0 rating</div>
                      </div>
                    </div>
                    <div className="chart-container">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={ratingTrend}>
                          <defs>
                            <linearGradient id="ratingGrad" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3}/>
                              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" />
                          <XAxis dataKey="match" tick={{ fill: '#64748b', fontSize: 12 }} axisLine={false} tickLine={false} />
                          <YAxis domain={['auto', 'auto']} tick={{ fill: '#64748b', fontSize: 12 }} axisLine={false} tickLine={false} />
                          <Tooltip content={<CustomTooltip />} />
                          <Area type="monotone" dataKey="rating" stroke="#3b82f6" strokeWidth={2.5}
                            fill="url(#ratingGrad)" name="Rating" dot={{ fill: '#3b82f6', r: 4 }}
                            activeDot={{ r: 6, fill: '#3b82f6', stroke: '#fff', strokeWidth: 2 }} />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {/* Maps Played */}
                {mapChartData.length > 0 && (
                  <div className="card">
                    <div className="card-header">
                      <div className="card-title">🗺️ Maps Played</div>
                    </div>
                    <div className="chart-container">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={mapChartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" />
                          <XAxis dataKey="map" tick={{ fill: '#64748b', fontSize: 12 }} axisLine={false} tickLine={false} />
                          <YAxis tick={{ fill: '#64748b', fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
                          <Tooltip content={<CustomTooltip />} />
                          <Bar dataKey="matches" fill="#3b82f6" radius={[4, 4, 0, 0]} name="Matches" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {/* Recent Matches */}
                <div className="card">
                  <div className="card-header">
                    <div className="card-title">🕐 Recent Matches</div>
                    <Link to="/matches" className="btn btn-ghost btn-sm">View All →</Link>
                  </div>
                  {matches.slice(0, 5).map((m, i) => (
                    <Link key={m.id} to={`/match/${m.id}`} style={{
                      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                      padding: '12px 0', borderBottom: i < 4 ? '1px solid var(--border-color)' : 'none',
                      textDecoration: 'none',
                    }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                        <span className={`badge badge-${m.result}`}>{(m.result || '?').toUpperCase()}</span>
                        <div>
                          <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: 14 }}>
                            {MAP_NAMES[m.map_name] || m.map_name}
                          </div>
                          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                            {m.score_ct}–{m.score_t} • {m.source}
                          </div>
                        </div>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {m.played_at ? new Date(m.played_at).toLocaleDateString() : ''}
                      </div>
                    </Link>
                  ))}
                </div>
              </div>

              {/* Right sidebar */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
                {/* GSI Status */}
                <div className="card" style={{ background: isConnected ? 'rgba(34,197,94,0.05)' : 'var(--bg-card)' }}>
                  <div className="card-title" style={{ marginBottom: 12 }}>
                    {isConnected ? '🟢' : '🔴'} Game Connection
                  </div>
                  <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                    {isConnected
                      ? 'CS2 is connected via GSI. Live coaching alerts are active.'
                      : 'Start CS2 and load into a match to activate live coaching.'}
                  </p>
                  {!isConnected && (
                    <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 8 }}>
                      Copy <code>gamestate_integration_neurotact.cfg</code> to your CS2 cfg folder.
                    </p>
                  )}
                </div>

                {/* LLM Status */}
                <div className="card">
                  <div className="card-title" style={{ marginBottom: 12 }}>🧠 AI Engine</div>
                  {llmStatus ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className={`live-dot`} style={{ background: llmStatus.available ? 'var(--success)' : 'var(--danger)' }}></span>
                      <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                        {llmStatus.available
                          ? `${llmStatus.provider} — Ready`
                          : `${llmStatus.provider || 'Ollama'} — Not running`}
                      </span>
                    </div>
                  ) : (
                    <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                      Could not check LLM status. Is the backend running?
                    </p>
                  )}
                  {llmStatus && !llmStatus.available && (
                    <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 8 }}>
                      Run: <code>ollama serve</code> then <code>ollama pull mistral</code>
                    </p>
                  )}
                </div>

                {/* Live Alerts Feed */}
                <div className="card">
                  <div className="card-title" style={{ marginBottom: 12 }}>⚡ Live Coaching Alerts</div>
                  {alerts.length > 0 ? (
                    <div className="alert-feed">
                      {alerts.slice(0, 5).map((a, i) => (
                        <div key={i} className={`coaching-alert ${a.priority || ''}`}>
                          <span className="alert-icon">{a.icon || '⚡'}</span>
                          <span className="alert-message">{a.message}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                      {isConnected
                        ? 'No alerts yet. Alerts appear during live matches.'
                        : 'Connect CS2 to see live coaching alerts here.'}
                    </p>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
