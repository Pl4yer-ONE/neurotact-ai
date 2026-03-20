import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { api, uploadDemo } from '../api'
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

function getRatingClass(r) {
  if (r >= 1.1) return 'rating-good'
  if (r >= 0.9) return 'rating-average'
  return 'rating-bad'
}

function formatDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export default function MatchHistory() {
  const [matches, setMatches] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [filter, setFilter] = useState('all')
  const [mapFilter, setMapFilter] = useState('all')
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [steamIdInput, setSteamIdInput] = useState('')
  const [uploadError, setUploadError] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef(null)

  useEffect(() => {
    loadMatches()
  }, [])

  async function loadMatches() {
    try {
      setLoading(true)
      const data = await api('/matches?limit=100')
      setMatches(data.matches || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleUpload(file) {
    if (!file) return
    if (!steamIdInput.trim()) {
      setUploadError('Please enter your Steam ID before uploading.')
      return
    }
    if (!file.name.endsWith('.dem')) {
      setUploadError('Only .dem files are accepted.')
      return
    }

    try {
      setUploading(true)
      setUploadResult(null)
      setUploadError(null)
      const result = await uploadDemo(file, steamIdInput.trim())
      setUploadResult(result)
      await loadMatches() // Refresh the list
    } catch (err) {
      setUploadError(err.message)
    } finally {
      setUploading(false)
    }
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0]
    handleUpload(file)
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files?.[0]
    handleUpload(file)
  }

  // Filter matches
  const filtered = matches.filter(m => {
    if (filter !== 'all' && m.result !== filter) return false
    if (mapFilter !== 'all' && m.map_name !== mapFilter) return false
    if (searchQuery) {
      const q = searchQuery.toLowerCase()
      const mapName = (MAP_NAMES[m.map_name] || m.map_name).toLowerCase()
      if (!mapName.includes(q) && !m.map_name?.toLowerCase().includes(q)) return false
    }
    return true
  })

  const wins = matches.filter(m => m.result === 'win').length
  const losses = matches.filter(m => m.result === 'loss').length
  const uniqueMaps = [...new Set(matches.map(m => m.map_name))]

  return (
    <div className="fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h1>Match History</h1>
            <p>Review your recent matches and performance trends</p>
          </div>
          <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
            <div className="search-bar">
              <span className="search-bar-icon">🔍</span>
              <input type="text" placeholder="Search by map..." value={searchQuery}
                onChange={e => setSearchQuery(e.target.value)} />
            </div>
          </div>
        </div>
      </div>

      <div className="page-content">
        {/* Error state */}
        {error && (
          <ErrorState 
            title="Error Loading Matches" 
            message={error} 
            hint={error?.toLowerCase().includes('database') || error?.toLowerCase().includes('docker')
              ? 'Start PostgreSQL and Redis: docker compose up -d'
              : 'Make sure backend is running: uvicorn backend.main:app --reload'
            }
            style={{ marginBottom: 24 }}
          />
        )}

        {/* Loading state */}
        {loading && <LoadingState message="Loading matches..." />}

        {!loading && (
          <>
            {/* Quick Stats */}
            <div className="stat-grid" style={{ marginBottom: 24 }}>
              <div className="stat-card">
                <div className="stat-label">Matches</div>
                <div className="stat-value">{matches.length}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Win Rate</div>
                <div className="stat-value accent">{matches.length > 0 ? Math.round(wins / matches.length * 100) : 0}%</div>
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

            {/* Filters */}
            <div style={{ display: 'flex', gap: 16, marginBottom: 20, flexWrap: 'wrap', alignItems: 'center' }}>
              <div className="filter-tabs">
                {[
                  { key: 'all', label: 'All Matches' },
                  { key: 'win', label: `Wins (${wins})` },
                  { key: 'loss', label: `Losses (${losses})` },
                ].map(f => (
                  <button key={f.key} className={`filter-tab ${filter === f.key ? 'active' : ''}`}
                    onClick={() => setFilter(f.key)}>
                    {f.label}
                  </button>
                ))}
              </div>

              {uniqueMaps.length > 1 && (
                <div className="filter-tabs">
                  <button className={`filter-tab ${mapFilter === 'all' ? 'active' : ''}`}
                    onClick={() => setMapFilter('all')}>All Maps</button>
                  {uniqueMaps.slice(0, 5).map(key => (
                    <button key={key} className={`filter-tab ${mapFilter === key ? 'active' : ''}`}
                      onClick={() => setMapFilter(key)}>
                      {MAP_EMOJI[key] || '🗺️'} {MAP_NAMES[key] || key}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Matches Table */}
            {filtered.length > 0 ? (
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Map</th>
                      <th>Result</th>
                      <th>Score</th>
                      <th>Rounds</th>
                      <th>Source</th>
                      <th>Date</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map(match => {
                      const mapName = MAP_NAMES[match.map_name] || match.map_name
                      const emoji = MAP_EMOJI[match.map_name] || '🗺️'
                      return (
                        <tr key={match.id}>
                          <td>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                              <div className="map-thumb">{emoji}</div>
                              <div>
                                <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{mapName}</div>
                                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{match.map_name}</div>
                              </div>
                            </div>
                          </td>
                          <td>
                            <span className={`badge badge-${match.result || 'draw'}`}>
                              {(match.result || '?').toUpperCase()}
                            </span>
                          </td>
                          <td style={{ fontVariantNumeric: 'tabular-nums', fontWeight: 600 }}>
                            {match.score_ct ?? '?'} – {match.score_t ?? '?'}
                          </td>
                          <td style={{ color: 'var(--text-muted)' }}>{match.total_rounds || '—'}</td>
                          <td>
                            <span className={`badge ${match.source === 'faceit' ? 'badge-ct' : 'badge-t'}`}>
                              {match.source === 'faceit' ? 'FACEIT' : match.source === 'valve' ? 'MM' : match.source || 'Demo'}
                            </span>
                          </td>
                          <td style={{ color: 'var(--text-muted)', fontSize: 13 }}>{formatDate(match.played_at)}</td>
                          <td>
                            <Link to={`/match/${match.id}`} className="btn btn-ghost btn-sm">View →</Link>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState 
                icon="📭"
                title="No Matches Found"
                message={matches.length === 0 
                  ? 'No matches recorded yet. Upload a demo or play with GSI enabled.' 
                  : 'No matches found with current filters.'}
              />
            )}

            {/* Upload Section */}
            <div
              className="card"
              style={{
                marginTop: 24,
                border: dragOver ? '2px dashed var(--accent-primary)' : '2px dashed var(--border-color)',
                background: dragOver ? 'rgba(59,130,246,0.05)' : 'var(--bg-card)',
                transition: 'border-color 0.2s, background 0.2s',
              }}
              onDragOver={e => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
            >
              <div style={{ textAlign: 'center', padding: '32px 24px 20px' }}>
                <div style={{ fontSize: 40, marginBottom: 12 }}>📂</div>
                <h3 style={{ marginBottom: 8 }}>Upload a Demo File</h3>
                <p style={{ color: 'var(--text-muted)', marginBottom: 24, maxWidth: 420, margin: '0 auto 24px' }}>
                  Drag &amp; drop a <code>.dem</code> file here, or click to browse.
                  We'll extract kills, positions, and economy data.
                </p>

                {/* Steam ID input */}
                <div style={{ maxWidth: 380, margin: '0 auto 16px', textAlign: 'left' }}>
                  <label style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 600, display: 'block', marginBottom: 6 }}>
                    Your Steam ID (required)
                  </label>
                  <input
                    type="text"
                    placeholder="76561198000000000"
                    value={steamIdInput}
                    onChange={e => setSteamIdInput(e.target.value)}
                    style={{
                      width: '100%', background: 'var(--bg-input)',
                      border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)',
                      color: 'var(--text-primary)', padding: '8px 12px',
                      fontSize: 13, fontFamily: 'var(--font-mono)', outline: 'none',
                    }}
                  />
                  <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
                    Find yours at{' '}
                    <a href="https://steamid.io" target="_blank" rel="noreferrer" style={{ color: 'var(--accent-primary)' }}>
                      steamid.io
                    </a>
                  </p>
                </div>

                <input
                  type="file" ref={fileRef} accept=".dem" style={{ display: 'none' }}
                  onChange={handleFileChange}
                />
                <button
                  className="btn btn-primary"
                  onClick={() => fileRef.current?.click()}
                  disabled={uploading}
                >
                  {uploading ? '⏳ Parsing demo...' : '📤 Choose .dem File'}
                </button>

                {/* Upload errors */}
                {uploadError && (
                  <div style={{
                    marginTop: 16, padding: '10px 16px', borderRadius: 'var(--radius-sm)',
                    background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
                    color: 'var(--danger)', fontSize: 13, textAlign: 'left',
                  }}>
                    ❌ {uploadError}
                  </div>
                )}

                {/* Upload success */}
                {uploadResult && !uploadResult.error && (
                  <div style={{
                    marginTop: 16, padding: '10px 16px', borderRadius: 'var(--radius-sm)',
                    background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)',
                    fontSize: 13, textAlign: 'left',
                  }}>
                    <div style={{ fontWeight: 600, color: 'var(--success)' }}>✅ Demo Parsed Successfully</div>
                    <div style={{ color: 'var(--text-secondary)', marginTop: 4 }}>
                      Map: {uploadResult.map} · Events: {uploadResult.events_count} ·{' '}
                      <Link to={`/match/${uploadResult.match_id}`} style={{ color: 'var(--accent-primary)' }}>
                        View Match →
                      </Link>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
