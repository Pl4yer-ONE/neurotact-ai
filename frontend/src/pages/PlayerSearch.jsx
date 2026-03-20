import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import LoadingState from '../components/LoadingState'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'

const MAP_NAMES = {
  de_dust2: 'Dust II', de_mirage: 'Mirage', de_inferno: 'Inferno',
  de_nuke: 'Nuke', de_overpass: 'Overpass', de_ancient: 'Ancient',
  de_anubis: 'Anubis', de_vertigo: 'Vertigo',
}

function FaceitLevelBadge({ level }) {
  const colors = {
    1: '#808080', 2: '#808080', 3: '#808080', 4: '#ffcc00',
    5: '#ffcc00', 6: '#ffcc00', 7: '#ff6500', 8: '#ff6500',
    9: '#ff6500', 10: '#c3002f',
  }
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 4,
      background: colors[level] || '#808080',
      color: '#fff', fontSize: 11, fontWeight: 700,
      padding: '2px 8px', borderRadius: 4,
    }}>
      LVL {level}
    </span>
  )
}

export default function PlayerSearch() {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [results, setResults] = useState(null)
  const [playerMatches, setPlayerMatches] = useState([])
  const [matchesLoading, setMatchesLoading] = useState(false)
  const [searched, setSearched] = useState(false)

  async function handleSearch(e) {
    e.preventDefault()
    if (!query.trim()) return

    setLoading(true)
    setError(null)
    setResults(null)
    setPlayerMatches([])
    setSearched(true)

    try {
      const data = await api(`/players/search?q=${encodeURIComponent(query.trim())}`)
      setResults(data)

      // If we got a steam ID, try to fetch their matches
      const steamId = data?.steam?.steam_id || data?.faceit?.steam_id
      if (steamId) {
        setMatchesLoading(true)
        try {
          const matchData = await api(`/players/${steamId}/matches?limit=10`)
          setPlayerMatches(matchData.matches || [])
        } catch {
          // No matches yet — that's fine
        } finally {
          setMatchesLoading(false)
        }
      }
    } catch (err) {
      if (err.status === 404) {
        setResults({}) // Not found — show empty state
      } else {
        setError(err.message)
      }
    } finally {
      setLoading(false)
    }
  }

  const hasResults = results && (results.steam || results.faceit)
  const steam = results?.steam
  const faceit = results?.faceit

  return (
    <div className="fade-in">
      <div className="page-header">
        <div>
          <h1>Player Search</h1>
          <p>Look up any player by Steam ID, vanity URL, or FACEIT nickname</p>
        </div>
      </div>

      <div className="page-content">
        {/* Search Form */}
        <div className="card" style={{ marginBottom: 24 }}>
          <form onSubmit={handleSearch} style={{ display: 'flex', gap: 12 }}>
            <div className="search-bar" style={{ flex: 1, maxWidth: 600 }}>
              <span className="search-bar-icon">🔍</span>
              <input
                type="text"
                placeholder="Steam ID, vanity URL, or FACEIT nickname..."
                value={query}
                onChange={e => setQuery(e.target.value)}
                autoFocus
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading || !query.trim()}
            >
              {loading ? '⏳ Searching...' : '🔍 Search'}
            </button>
          </form>

          <div style={{ marginTop: 12, fontSize: 12, color: 'var(--text-muted)' }}>
            Examples:&nbsp;
            <code>76561198000000000</code> &nbsp;·&nbsp;
            <code>s1mple</code> &nbsp;·&nbsp;
            <code>gaben</code>
          </div>
        </div>

        {/* Loading */}
        {loading && <LoadingState message="Searching across Steam and FACEIT..." />}

        {/* Error */}
        {error && (
          <ErrorState
            title="Search Failed"
            message={error}
            hint={error?.toLowerCase().includes('database') || error?.toLowerCase().includes('docker')
              ? 'Start PostgreSQL and Redis: docker compose up -d'
              : 'Make sure the backend is running and STEAM_API_KEY / FACEIT_API_KEY are set in .env'
            }
          />
        )}

        {/* No results */}
        {searched && !loading && !error && !hasResults && (
          <EmptyState
            icon="🔎"
            title="No Player Found"
            message={`No Steam or FACEIT profile found for "${query}". Try a Steam ID or FACEIT nickname.`}
          />
        )}

        {/* Results */}
        {hasResults && !loading && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 24 }}>
            {/* Main profile */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              {/* Steam Profile */}
              {steam && (
                <div className="card">
                  <div className="card-title" style={{ marginBottom: 16 }}>🔵 Steam Profile</div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16 }}>
                    {steam.avatar_url && (
                      <img
                        src={steam.avatar_url}
                        alt="avatar"
                        style={{ width: 64, height: 64, borderRadius: 8, border: '2px solid var(--border-color)' }}
                      />
                    )}
                    <div>
                      <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--text-primary)' }}>
                        {steam.display_name || steam.personaname || 'Unknown'}
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
                        Steam ID: {steam.steam_id || query}
                      </div>
                      {steam.profile_url && (
                        <a
                          href={steam.profile_url}
                          target="_blank"
                          rel="noreferrer"
                          style={{ fontSize: 12, color: 'var(--accent-primary)', textDecoration: 'none', marginTop: 4, display: 'block' }}
                        >
                          View on Steam →
                        </a>
                      )}
                    </div>
                  </div>

                  {/* Extra Steam fields */}
                  {(steam.country || steam.last_online) && (
                    <div style={{ display: 'flex', gap: 24, fontSize: 13, color: 'var(--text-secondary)' }}>
                      {steam.country && <div>🌍 {steam.country}</div>}
                      {steam.last_online && (
                        <div>Last online: {new Date(steam.last_online * 1000).toLocaleDateString()}</div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* FACEIT Profile */}
              {faceit && (
                <div className="card">
                  <div className="card-title" style={{ marginBottom: 16 }}>🟠 FACEIT Profile</div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16 }}>
                    {faceit.avatar && (
                      <img
                        src={faceit.avatar}
                        alt="faceit avatar"
                        style={{ width: 64, height: 64, borderRadius: 8, border: '2px solid var(--border-color)' }}
                      />
                    )}
                    <div>
                      <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--text-primary)' }}>
                        {faceit.nickname || 'Unknown'}
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 6 }}>
                        {faceit.faceit_level && <FaceitLevelBadge level={faceit.faceit_level} />}
                        {faceit.faceit_elo && (
                          <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                            {faceit.faceit_elo} ELO
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                    {[
                      { label: 'Country', value: faceit.country },
                      { label: 'FACEIT ID', value: faceit.faceit_id?.slice(0, 8) + '...' },
                    ].filter(i => i.value).map((item, i) => (
                      <div key={i} style={{ fontSize: 13 }}>
                        <div style={{ color: 'var(--text-muted)', fontSize: 11 }}>{item.label}</div>
                        <div style={{ fontWeight: 600, color: 'var(--text-primary)', marginTop: 2 }}>{item.value}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Match History */}
              <div className="card">
                <div className="card-title" style={{ marginBottom: 16 }}>🎮 Tracked Matches</div>
                {matchesLoading && <LoadingState message="Loading match history..." />}
                {!matchesLoading && playerMatches.length === 0 && (
                  <EmptyState
                    icon="📭"
                    title="No matches tracked"
                    message="This player has no matches in the database yet. Upload a demo or sync FACEIT matches."
                  />
                )}
                {!matchesLoading && playerMatches.length > 0 && (
                  <div>
                    {playerMatches.map((m, i) => (
                      <Link
                        key={m.id}
                        to={`/match/${m.id}`}
                        style={{
                          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                          padding: '10px 0', borderBottom: i < playerMatches.length - 1 ? '1px solid var(--border-color)' : 'none',
                          textDecoration: 'none',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                          <span className={`badge badge-${m.result || 'draw'}`}>
                            {(m.result || '?').toUpperCase()}
                          </span>
                          <div>
                            <div style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: 14 }}>
                              {MAP_NAMES[m.map_name] || m.map_name}
                            </div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                              {m.score_ct}–{m.score_t} · {m.source}
                            </div>
                          </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                            {m.played_at ? new Date(m.played_at).toLocaleDateString() : ''}
                          </div>
                          <span className="btn btn-ghost btn-sm">View →</span>
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Sidebar quick info */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              {faceit && (
                <div className="card" style={{
                  background: 'linear-gradient(135deg, rgba(255, 101, 0, 0.08) 0%, var(--bg-card) 100%)',
                  borderColor: 'rgba(255, 101, 0, 0.2)',
                }}>
                  <div className="card-title" style={{ marginBottom: 16 }}>📊 FACEIT Stats</div>
                  {[
                    { label: 'ELO', value: faceit.faceit_elo, accent: true },
                    { label: 'Level', value: faceit.faceit_level ? `Level ${faceit.faceit_level}` : '—' },
                    { label: 'Games', value: faceit.cs2_stats?.matches ?? '—' },
                    { label: 'Win Rate', value: faceit.cs2_stats?.win_rate ? `${faceit.cs2_stats.win_rate}%` : '—' },
                    { label: 'K/D', value: faceit.cs2_stats?.kd_ratio ?? '—' },
                    { label: 'HS %', value: faceit.cs2_stats?.headshots_per_match ? `${faceit.cs2_stats.headshots_per_match}%` : '—' },
                  ].map((item, i) => (
                    <div key={i} style={{
                      display: 'flex', justifyContent: 'space-between',
                      padding: '6px 0', borderBottom: i < 5 ? '1px solid var(--border-color)' : 'none', fontSize: 13,
                    }}>
                      <span style={{ color: 'var(--text-muted)' }}>{item.label}</span>
                      <span style={{
                        fontWeight: 700,
                        color: item.accent ? 'var(--accent-primary)' : 'var(--text-primary)',
                      }}>{item.value || '—'}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Quick links */}
              {(steam || faceit) && (
                <div className="card">
                  <div className="card-title" style={{ marginBottom: 12 }}>🔗 Quick Actions</div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    <Link to="/matches" className="btn btn-secondary btn-sm" style={{ justifyContent: 'flex-start' }}>
                      📂 Upload Demo
                    </Link>
                    <Link to="/coaching" className="btn btn-secondary btn-sm" style={{ justifyContent: 'flex-start' }}>
                      🧠 AI Coaching
                    </Link>
                    <Link to="/heatmaps" className="btn btn-secondary btn-sm" style={{ justifyContent: 'flex-start' }}>
                      🔥 Heatmaps
                    </Link>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Initial empty (not yet searched) */}
        {!searched && !loading && (
          <EmptyState
            icon="🔍"
            title="Search for a Player"
            message="Enter a Steam ID (17 digits), Steam vanity URL, or FACEIT nickname to look up their profile and match history."
          />
        )}
      </div>
    </div>
  )
}
