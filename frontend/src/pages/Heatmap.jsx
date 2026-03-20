import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { api } from '../api'
import LoadingState from '../components/LoadingState'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'

const MAP_NAMES = {
  de_dust2: 'Dust II', de_mirage: 'Mirage', de_inferno: 'Inferno',
  de_nuke: 'Nuke', de_overpass: 'Overpass', de_ancient: 'Ancient',
  de_anubis: 'Anubis', de_vertigo: 'Vertigo',
}
const MAP_EMOJI = {
  de_dust2: '🏜️', de_mirage: '🕌', de_inferno: '🔥', de_nuke: '☢️',
  de_overpass: '🌉', de_ancient: '🏛️', de_anubis: '⚱️', de_vertigo: '🏗️',
}

export default function Heatmap() {
  const { matchId } = useParams()
  const [heatmapData, setHeatmapData] = useState(null)
  const [distribution, setDistribution] = useState(null)
  const [matches, setMatches] = useState([])
  const [selectedMatch, setSelectedMatch] = useState(matchId || null)
  const [filter, setFilter] = useState({ team: 'all', event: 'death' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Load matches for selector if no matchId provided
  useEffect(() => {
    if (!matchId) {
      api('/matches?limit=20')
        .then(data => setMatches(data.matches || []))
        .catch(() => {})
    }
  }, [matchId])

  // Load heatmap when match or filters change
  useEffect(() => {
    if (!selectedMatch) return

    async function loadHeatmap() {
      setLoading(true)
      setError(null)
      try {
        const params = new URLSearchParams({
          team: filter.team,
          event_type: filter.event,
        })

        const [heatmap, dist] = await Promise.all([
          api(`/heatmaps/${selectedMatch}?${params}`),
          api(`/heatmaps/${selectedMatch}/distribution`).catch(() => null),
        ])

        setHeatmapData(heatmap)
        setDistribution(dist)
      } catch (e) {
        setError(e.message)
      } finally {
        setLoading(false)
      }
    }

    loadHeatmap()
  }, [selectedMatch, filter])

  return (
    <div className="fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h1>Player Heatmaps</h1>
            <p>Positional analysis and death distribution</p>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            {!matchId && matches.length > 0 && (
              <select
                value={selectedMatch || ''}
                onChange={e => setSelectedMatch(e.target.value || null)}
                style={{
                  background: 'var(--bg-input)', border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-sm)', color: 'var(--text-primary)',
                  padding: '8px 12px', fontSize: 13, fontFamily: 'var(--font-family)',
                  outline: 'none', maxWidth: 300,
                }}
              >
                <option value="">Select a match...</option>
                {matches.map(m => (
                  <option key={m.id} value={m.id}>
                    {MAP_EMOJI[m.map_name] || '🗺️'} {MAP_NAMES[m.map_name] || m.map_name} — {m.score_ct}-{m.score_t}
                    {m.result ? ` (${m.result})` : ''}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>
      </div>

      <div className="page-content">
        {/* No match selected */}
        {!selectedMatch && (
          <EmptyState 
            icon="🔥"
            title="Select a Match"
            message={matches.length > 0
                ? 'Choose a match from the dropdown above to generate a heatmap.'
                : 'Upload a demo file first, then come back to see heatmaps.'}
            actionText={matches.length === 0 ? "Upload Demo" : null}
            actionLink={matches.length === 0 ? "/matches" : null}
          />
        )}

        {selectedMatch && (
          <>
            {/* Filter Controls */}
            <div className="heatmap-controls">
              <div className="filter-tabs">
                {[
                  { key: 'death', label: '💀 Deaths' },
                  { key: 'kill', label: '🎯 Kills' },
                  { key: 'smoke', label: '💨 Smokes' },
                  { key: 'flash', label: '⚡ Flashes' },
                  { key: 'molotov', label: '🔥 Molotovs' },
                  { key: 'he', label: '💣 HE' },
                ].map(f => (
                  <button key={f.key}
                    className={`filter-tab ${filter.event === f.key ? 'active' : ''}`}
                    onClick={() => setFilter(prev => ({ ...prev, event: f.key }))}>
                    {f.label}
                  </button>
                ))}
              </div>
              <div className="filter-tabs">
                {[
                  { key: 'all', label: 'All' },
                  { key: 'ct', label: 'CT' },
                  { key: 't', label: 'T' },
                ].map(f => (
                  <button key={f.key}
                    className={`filter-tab ${filter.team === f.key ? 'active' : ''}`}
                    onClick={() => setFilter(prev => ({ ...prev, team: f.key }))}>
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Error */}
            {error && (
              <ErrorState title="Error loading heatmap" message={error} style={{ marginBottom: 16 }} />
            )}

            {/* Loading */}
            {loading && <LoadingState message="Generating heatmap..." />}

            {/* Heatmap + Sidebar */}
            {!loading && heatmapData && (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 24 }}>
                {/* Heatmap Image */}
                <div className="heatmap-container">
                  {heatmapData.heatmap ? (
                    <img
                      src={`data:image/png;base64,${heatmapData.heatmap}`}
                      alt={`${heatmapData.map_name} ${filter.event} heatmap`}
                      style={{ width: '100%', borderRadius: 'var(--radius-md)' }}
                    />
                  ) : (
                  <EmptyState 
                    icon="🗺️"
                    title={`No ${filter.event} events found`}
                    message={heatmapData.count === 0 ? 'Try changing the event type or team filter.' : ''}
                  />
                  )}
                  {heatmapData.count > 0 && (
                    <div style={{
                      position: 'absolute', bottom: 12, left: 12,
                      background: 'rgba(0,0,0,0.7)', padding: '4px 8px',
                      borderRadius: 4, fontSize: 11, color: 'var(--text-secondary)',
                    }}>
                      {heatmapData.count} {filter.event} events •
                      {heatmapData.map_name} •
                      Team: {heatmapData.filters?.team || 'all'}
                    </div>
                  )}
                </div>

                {/* Sidebar */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                  {/* Event Count */}
                  <div className="card">
                    <div className="card-title" style={{ marginBottom: 12 }}>📊 Overview</div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0' }}>
                      <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>Map</span>
                      <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                        {MAP_NAMES[heatmapData.map_name] || heatmapData.map_name}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0' }}>
                      <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>Event Type</span>
                      <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', textTransform: 'capitalize' }}>
                        {filter.event}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0' }}>
                      <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>Count</span>
                      <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                        {heatmapData.count}
                      </span>
                    </div>
                  </div>

                  {/* Death Distribution */}
                  {distribution && distribution.report && (
                    <div className="card">
                      <div className="card-title" style={{ marginBottom: 16 }}>📊 Positioning Report</div>

                      {distribution.report.grade && (
                        <div style={{ textAlign: 'center', padding: '12px 0', marginBottom: 12 }}>
                          <div style={{
                            width: 64, height: 64, borderRadius: '50%',
                            background: 'linear-gradient(135deg, rgba(59,130,246,0.2), rgba(99,102,241,0.2))',
                            border: '3px solid var(--accent-primary)',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            margin: '0 auto 8px', fontSize: 22, fontWeight: 800, color: 'var(--accent-primary)',
                          }}>
                            {distribution.report.grade}
                          </div>
                          <div style={{ fontSize: 20, fontWeight: 700 }}>
                            {distribution.report.overall_score || '—'}
                          </div>
                          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Positioning Score</div>
                        </div>
                      )}

                      {distribution.report.danger_zone_deaths?.length > 0 && (
                        <div>
                          <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-muted)', marginBottom: 8 }}>
                            DANGER ZONE DEATHS
                          </div>
                          {distribution.report.danger_zone_deaths.map((z, i) => (
                            <div key={i} style={{ marginBottom: 8 }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                                <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{z.zone}</span>
                                <span style={{ fontSize: 12, fontWeight: 600 }}>{z.count}</span>
                              </div>
                              <div className="progress-bar">
                                <div className="progress-fill" style={{ width: `${Math.min((z.count / (distribution.total_deaths || 1)) * 100, 100)}%` }} />
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {distribution.report.timing && (
                        <div style={{ marginTop: 12, fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.6 }}>
                          Early deaths: {distribution.report.timing.early_pct?.toFixed(0) || 0}% •
                          Mid-round: {distribution.report.timing.mid_pct?.toFixed(0) || 0}% •
                          Late: {distribution.report.timing.late_pct?.toFixed(0) || 0}%
                          {distribution.report.timing.over_aggression_flag && (
                            <div style={{ color: 'var(--danger)', marginTop: 4 }}>⚠️ Over-aggression detected</div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
