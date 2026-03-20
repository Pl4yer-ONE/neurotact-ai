import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, LineChart, Line
} from 'recharts'
import { api } from '../api'
import LoadingState from '../components/LoadingState'
import ErrorState from '../components/ErrorState'

const MAP_NAMES = {
  de_dust2: 'Dust II', de_mirage: 'Mirage', de_inferno: 'Inferno',
  de_nuke: 'Nuke', de_overpass: 'Overpass', de_ancient: 'Ancient',
  de_anubis: 'Anubis', de_vertigo: 'Vertigo',
}

function getRatingClass(r) {
  return r >= 1.1 ? 'rating-good' : r >= 0.9 ? 'rating-average' : 'rating-bad'
}

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div style={{
        background: 'rgba(17, 24, 39, 0.95)', border: '1px solid rgba(148, 163, 184, 0.15)',
        borderRadius: '8px', padding: '12px 16px', backdropFilter: 'blur(8px)',
      }}>
        <p style={{ color: '#f1f5f9', fontWeight: 600, marginBottom: 4 }}>Round {label}</p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color, fontSize: 13 }}>
            {p.name}: <strong>{typeof p.value === 'number' ? p.value.toLocaleString() : p.value}</strong>
          </p>
        ))}
      </div>
    )
  }
  return null
}

export default function MatchDetail() {
  const { matchId } = useParams()
  const [match, setMatch] = useState(null)
  const [events, setEvents] = useState([])
  const [stats, setStats] = useState([])
  const [timeline, setTimeline] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedRound, setSelectedRound] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const [matchData, timelineData] = await Promise.all([
          api(`/matches/${matchId}`),
          api(`/matches/${matchId}/timeline`).catch(() => null),
        ])
        setMatch(matchData.match)
        setEvents(matchData.events || [])
        setStats(matchData.stats || [])
        setTimeline(timelineData)
      } catch (e) {
        setError(e.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [matchId])

  if (loading) {
    return (
      <div className="fade-in">
        <div className="page-content" style={{ minHeight: '60vh' }}>
           <LoadingState message="Loading match data..." />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="fade-in">
        <div className="page-header">
          <Link to="/matches" style={{ color: 'var(--text-muted)', fontSize: 14 }}>← Back to Matches</Link>
          <h1 style={{ marginTop: 8 }}>Match Not Found</h1>
        </div>
        <div className="page-content">
          <ErrorState 
            title="Match Not Found" 
            message={error} 
          />
        </div>
      </div>
    )
  }

  if (!match) return null

  const mapName = MAP_NAMES[match.map_name] || match.map_name
  const totalRounds = match.total_rounds || ((match.score_ct || 0) + (match.score_t || 0))

  // Build round timeline from real data
  const rounds = timeline?.rounds || []

  return (
    <div className="fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <Link to="/matches" style={{ color: 'var(--text-muted)', fontSize: 14 }}>← Matches</Link>
            <h1 style={{ marginTop: 8 }}>Match Detail</h1>
            <p>{mapName} — {match.played_at ? new Date(match.played_at).toLocaleDateString('en-US', {
              month: 'long', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit'
            }) : 'Unknown date'}</p>
          </div>
          <div style={{ display: 'flex', gap: 12 }}>
            <Link to={`/heatmaps/${matchId}`} className="btn btn-secondary">🔥 Heatmap</Link>
            <Link to={`/coaching/${matchId}`} className="btn btn-primary">🧠 AI Analysis</Link>
          </div>
        </div>
      </div>

      <div className="page-content">
        {/* Score Header */}
        <div className="card" style={{ marginBottom: 24, textAlign: 'center', padding: 32 }}>
          <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 40 }}>
            <div>
              <div style={{ fontSize: 12, color: 'var(--ct-color)', fontWeight: 600, marginBottom: 4 }}>COUNTER-TERRORISTS</div>
              <div style={{ fontSize: 48, fontWeight: 800, color: 'var(--ct-color)' }}>{match.score_ct ?? '?'}</div>
            </div>
            <div style={{ fontSize: 20, color: 'var(--text-muted)', fontWeight: 300 }}>vs</div>
            <div>
              <div style={{ fontSize: 12, color: 'var(--t-color)', fontWeight: 600, marginBottom: 4 }}>TERRORISTS</div>
              <div style={{ fontSize: 48, fontWeight: 800, color: 'var(--t-color)' }}>{match.score_t ?? '?'}</div>
            </div>
          </div>
          {match.result && (
            <div style={{ marginTop: 12 }}>
              <span className={`badge badge-${match.result}`} style={{ fontSize: 14, padding: '6px 16px' }}>
                {match.result.toUpperCase()}
              </span>
            </div>
          )}
          <div style={{ marginTop: 8, fontSize: 13, color: 'var(--text-muted)' }}>
            {totalRounds} rounds • Source: {match.source || 'unknown'}
            {match.duration_secs ? ` • ${Math.floor(match.duration_secs / 60)} min` : ''}
          </div>
        </div>

        {/* Round Timeline */}
        {rounds.length > 0 && (
          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <div className="card-title">⏱ Round Timeline</div>
              <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                {rounds.length} rounds • Click for details
              </div>
            </div>
            <div className="round-timeline">
              {rounds.map(r => (
                <div
                  key={r.round}
                  className={`round-marker ${selectedRound === r.round ? 'active' : ''}`}
                  style={{ background: 'var(--bg-elevated)', color: 'var(--text-secondary)' }}
                  onClick={() => setSelectedRound(r.round === selectedRound ? null : r.round)}
                >
                  {r.round}
                </div>
              ))}
            </div>
            {selectedRound && (
              <div style={{ marginTop: 16, padding: 16, background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)' }}>
                <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>Round {selectedRound}</div>
                {(() => {
                  const roundData = rounds.find(r => r.round === selectedRound)
                  if (!roundData) return <p style={{ color: 'var(--text-muted)' }}>No data</p>
                  return (
                    <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                      {roundData.events.length} events
                      {roundData.events.slice(0, 5).map((e, i) => (
                        <div key={i} style={{ marginTop: 4 }}>
                          {e.type === 'kill' ? '💀' : e.type === 'death' ? '☠️' : '📌'}{' '}
                          {e.player} {e.type === 'kill' ? `killed ${e.victim}` : e.type}
                          {e.weapon ? ` with ${e.weapon}` : ''}
                          {e.headshot ? ' 🎯 HS' : ''}
                        </div>
                      ))}
                    </div>
                  )
                })()}
              </div>
            )}
          </div>
        )}

        {/* Events summary and Player stats */}
        <div className="grid-2">
          {/* Player Stats */}
          {stats.length > 0 && (
            <div className="card">
              <div className="card-header">
                <div className="card-title">📊 Player Stats</div>
              </div>
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Player</th>
                      <th>K</th>
                      <th>D</th>
                      <th>A</th>
                      <th>ADR</th>
                      <th>Rating</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.sort((a, b) => (b.rating_2 || 0) - (a.rating_2 || 0)).map((s, i) => (
                      <tr key={i}>
                        <td style={{ fontWeight: 500, color: 'var(--text-primary)' }}>
                          {s.player_id || 'Player'}
                        </td>
                        <td style={{ color: 'var(--success)', fontWeight: 600 }}>{s.kills ?? '—'}</td>
                        <td style={{ color: 'var(--danger)' }}>{s.deaths ?? '—'}</td>
                        <td style={{ color: 'var(--text-muted)' }}>{s.assists ?? '—'}</td>
                        <td>{s.adr ? s.adr.toFixed(1) : '—'}</td>
                        <td>
                          <span className={`rating-value ${getRatingClass(s.rating_2 || 0)}`}>
                            {s.rating_2 ? s.rating_2.toFixed(2) : '—'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Event Breakdown */}
          <div className="card">
            <div className="card-header">
              <div className="card-title">📋 Event Summary</div>
            </div>
            {events.length > 0 ? (
              <div>
                {(() => {
                  const typeCounts = {}
                  events.forEach(e => {
                    typeCounts[e.event_type] = (typeCounts[e.event_type] || 0) + 1
                  })
                  return Object.entries(typeCounts)
                    .sort((a, b) => b[1] - a[1])
                    .map(([type, count]) => (
                      <div key={type} style={{
                        display: 'flex', justifyContent: 'space-between',
                        padding: '10px 0', borderBottom: '1px solid var(--border-color)',
                      }}>
                        <span style={{ fontSize: 13, color: 'var(--text-secondary)', textTransform: 'capitalize' }}>{type}</span>
                        <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>{count}</span>
                      </div>
                    ))
                })()}
                <div style={{ marginTop: 12, fontSize: 12, color: 'var(--text-muted)' }}>
                  Total: {events.length} events across {totalRounds} rounds
                </div>
              </div>
            ) : (
              <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                No detailed events available. Upload a demo file to see round-by-round breakdown.
              </p>
            )}
          </div>
        </div>

        {/* Stat Cards (from first stats entry if available) */}
        {stats.length > 0 && (
          <div className="stat-grid" style={{ marginTop: 24 }}>
            {[
              { label: 'Kills', value: stats[0].kills, color: 'var(--success)' },
              { label: 'ADR', value: stats[0].adr?.toFixed(1) },
              { label: 'HS%', value: stats[0].headshot_pct ? `${stats[0].headshot_pct.toFixed(0)}%` : '—' },
              { label: 'Rating 2.0', value: stats[0].rating_2?.toFixed(2), color: stats[0].rating_2 >= 1.1 ? 'var(--success)' : stats[0].rating_2 >= 0.9 ? 'var(--warning)' : 'var(--danger)' },
            ].map((s, i) => (
              <div className="stat-card" key={i}>
                <div className="stat-label">{s.label}</div>
                <div className="stat-value" style={s.color ? { color: s.color } : {}}>{s.value ?? '—'}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
