import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { api } from '../api'
import LoadingState from '../components/LoadingState'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'

export default function Coaching() {
  const { matchId } = useParams()
  const [matches, setMatches] = useState([])
  const [selectedMatch, setSelectedMatch] = useState(matchId || null)
  const [reports, setReports] = useState([])
  const [currentReport, setCurrentReport] = useState(null)
  const [benchmark, setBenchmark] = useState(null)
  const [activeTab, setActiveTab] = useState('report')
  const [generating, setGenerating] = useState(false)
  const [llmStatus, setLlmStatus] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  // Load matches for selector and check LLM
  useEffect(() => {
    Promise.all([
      api('/matches?limit=20').catch(() => ({ matches: [] })),
      api('/coaching/llm/status').catch(() => null),
    ]).then(([matchData, llm]) => {
      setMatches(matchData.matches || [])
      setLlmStatus(llm)
    })
  }, [])

  // Load existing reports when match is selected
  useEffect(() => {
    if (!selectedMatch) return

    async function loadReports() {
      setLoading(true)
      try {
        const data = await api(`/coaching/${selectedMatch}/reports`)
        setReports(data.reports || [])
        if (data.reports?.length > 0) {
          setCurrentReport(data.reports[0])
        }
      } catch (e) {
        // No reports yet — that's fine
        setReports([])
      } finally {
        setLoading(false)
      }
    }

    loadReports()
  }, [selectedMatch])

  async function handleGenerate() {
    if (!selectedMatch) return

    setGenerating(true)
    setError(null)
    try {
      const result = await api(`/coaching/${selectedMatch}/analyze`, { method: 'POST' })
      setCurrentReport({
        id: result.report_id,
        model: result.model,
        report: result.report,
      })
      setBenchmark(result.benchmark)
      // Refresh reports list
      const data = await api(`/coaching/${selectedMatch}/reports`)
      setReports(data.reports || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setGenerating(false)
    }
  }

  const MAP_NAMES = {
    de_dust2: 'Dust II', de_mirage: 'Mirage', de_inferno: 'Inferno',
    de_nuke: 'Nuke', de_overpass: 'Overpass', de_ancient: 'Ancient',
    de_anubis: 'Anubis', de_vertigo: 'Vertigo',
  }

  return (
    <div className="fade-in">
      <div className="page-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h1>AI Coaching Report</h1>
            <p>Personalized analysis powered by local LLM</p>
          </div>
          <div style={{ display: 'flex', gap: 12 }}>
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
                    {MAP_NAMES[m.map_name] || m.map_name} — {m.score_ct}-{m.score_t}
                    {m.result ? ` (${m.result})` : ''}
                  </option>
                ))}
              </select>
            )}
            <button className="btn btn-primary" onClick={handleGenerate}
              disabled={generating || !selectedMatch || llmStatus?.available === false}>
              {generating ? '⏳ Analyzing...' : '🧠 Generate Report'}
            </button>
          </div>
        </div>
      </div>

      <div className="page-content">
        {/* No match selected */}
        {!selectedMatch && (
          <EmptyState 
            icon="🧠"
            title="Select a Match to Analyze"
            message={matches.length > 0
                ? 'Choose a match from the dropdown above, then click Generate Report.'
                : 'Upload a demo file first, then come back for AI coaching analysis.'}
            actionText={matches.length === 0 ? "Upload Demo" : null}
            actionLink={matches.length === 0 ? "/matches" : null}
          />
        )}

        {selectedMatch && (
          <>
            {/* LLM Status */}
            <div className="card" style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 12, padding: 16 }}>
              <span className="ai-badge">AI</span>
              <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                {llmStatus ? (
                  <>
                    Powered by <strong style={{ color: 'var(--text-primary)' }}>{llmStatus.provider || 'Unknown'}</strong>
                    {' — '}
                    {llmStatus.available ? 'ready' : 'not running'}
                  </>
                ) : (
                  'Checking LLM status...'
                )}
              </span>
              <span className="live-dot" style={{
                marginLeft: 'auto',
                background: llmStatus?.available ? 'var(--success)' : 'var(--danger)',
              }}></span>
            </div>

            {/* LLM not available warning */}
            {llmStatus && !llmStatus.available && (
              <ErrorState 
                title="LLM Not Available" 
                message="Start Ollama to generate AI coaching reports"
                hint="ollama serve && ollama pull mistral"
              />
            )}

            {/* Error */}
            {error && <ErrorState title="Error" message={error} />}

            {/* Tabs */}
            <div className="filter-tabs" style={{ marginBottom: 24 }}>
              <button className={`filter-tab ${activeTab === 'report' ? 'active' : ''}`}
                onClick={() => setActiveTab('report')}>📝 Report</button>
              <button className={`filter-tab ${activeTab === 'benchmark' ? 'active' : ''}`}
                onClick={() => setActiveTab('benchmark')}>📊 Benchmark</button>
              <button className={`filter-tab ${activeTab === 'history' ? 'active' : ''}`}
                onClick={() => setActiveTab('history')}>📋 History ({reports.length})</button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 24 }}>
              {/* Main Content */}
              <div>
                {activeTab === 'report' && (
                  <>
                    {loading && <LoadingState message="Loading reports..." />}

                    {!loading && !currentReport && (
                      <EmptyState 
                        icon="📝"
                        title="No reports generated yet"
                        message="Click 'Generate Report' to analyze this match with AI."
                      />
                    )}

                    {currentReport && (
                      <div>
                        <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 12 }}>
                          Model: {currentReport.model} •
                          {currentReport.created_at ? ` Generated: ${new Date(currentReport.created_at).toLocaleString()}` : ''}
                        </div>
                        <div className="coaching-report markdown-body">
                          <ReactMarkdown>{currentReport.report}</ReactMarkdown>
                        </div>
                      </div>
                    )}
                  </>
                )}

                {activeTab === 'benchmark' && (
                  <div>
                    {benchmark && benchmark.comparisons ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                        <div className="card" style={{ padding: 16 }}>
                          <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>
                            Compared to FACEIT Level {benchmark.faceit_level || 5}
                          </div>
                        </div>

                        {/* Strengths */}
                        {benchmark.strengths?.length > 0 && (
                          <div className="card" style={{ borderLeft: '3px solid var(--success)' }}>
                            <div style={{ fontWeight: 600, color: 'var(--success)', marginBottom: 8 }}>
                              💪 Strengths ({benchmark.strengths.length})
                            </div>
                            {benchmark.strengths.map(s => {
                              const comp = benchmark.comparisons[s]
                              return (
                                <div key={s} style={{ padding: '6px 0', fontSize: 13, color: 'var(--text-secondary)' }}>
                                  <strong>{s}</strong>: {comp?.value} (benchmark: {comp?.benchmark}, +{comp?.pct_diff}%)
                                </div>
                              )
                            })}
                          </div>
                        )}

                        {/* Weaknesses */}
                        {benchmark.weaknesses?.length > 0 && (
                          <div className="card" style={{ borderLeft: '3px solid var(--danger)' }}>
                            <div style={{ fontWeight: 600, color: 'var(--danger)', marginBottom: 8 }}>
                              📉 Weaknesses ({benchmark.weaknesses.length})
                            </div>
                            {benchmark.weaknesses.map(w => {
                              const comp = benchmark.comparisons[w]
                              return (
                                <div key={w} style={{ padding: '6px 0', fontSize: 13, color: 'var(--text-secondary)' }}>
                                  <strong>{w}</strong>: {comp?.value} (benchmark: {comp?.benchmark}, {comp?.pct_diff}%)
                                </div>
                              )
                            })}
                          </div>
                        )}

                        {/* All metrics */}
                        <div className="card">
                          <div className="card-title" style={{ marginBottom: 12 }}>All Metrics</div>
                          {Object.entries(benchmark.comparisons || {}).map(([key, comp]) => (
                            <div key={key} style={{ marginBottom: 10 }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                                <span style={{ fontSize: 12, color: 'var(--text-secondary)', textTransform: 'capitalize' }}>
                                  {key.replace(/_/g, ' ')}
                                </span>
                                <span style={{
                                  fontSize: 12, fontWeight: 600,
                                  color: comp.verdict === 'above' ? 'var(--success)' : comp.verdict === 'below' ? 'var(--danger)' : 'var(--text-primary)',
                                }}>
                                  {comp.value} / {comp.benchmark}
                                </span>
                              </div>
                              <div className="progress-bar">
                                <div className="progress-fill" style={{
                                  width: `${Math.min((comp.value / Math.max(comp.benchmark * 1.5, 1)) * 100, 100)}%`,
                                  background: comp.verdict === 'above' ? 'var(--success)' : comp.verdict === 'below' ? 'var(--danger)' : 'var(--accent-primary)',
                                }} />
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <EmptyState 
                        icon="📊"
                        title="No benchmark data"
                        message="Generate a report first to see benchmark comparisons."
                      />
                    )}
                  </div>
                )}

                {activeTab === 'history' && (
                  <div>
                    {reports.length > 0 ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                        {reports.map((r, i) => (
                          <div key={r.id || i} className="card" style={{
                            cursor: 'pointer',
                            border: currentReport?.id === r.id ? '1px solid var(--accent-primary)' : undefined,
                          }} onClick={() => { setCurrentReport(r); setActiveTab('report') }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <div>
                                <div style={{ fontSize: 14, fontWeight: 600 }}>{r.model || 'AI Report'}</div>
                                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                                  {r.created_at ? new Date(r.created_at).toLocaleString() : 'Unknown date'}
                                </div>
                              </div>
                              <button className="btn btn-ghost btn-sm">View</button>
                            </div>
                            {r.report && (
                              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 8, lineHeight: 1.5 }}>
                                {r.report.substring(0, 150)}...
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <EmptyState 
                        icon="📋"
                        title="No history"
                        message="No reports generated yet. Click 'Generate Report' to start."
                      />
                    )}
                  </div>
                )}
              </div>

              {/* Right Sidebar */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                {/* Match Info */}
                {selectedMatch && (() => {
                  const m = matches.find(mx => mx.id === selectedMatch)
                  if (!m) return null
                  return (
                    <div className="card">
                      <div className="card-title" style={{ marginBottom: 12 }}>🎮 Match Context</div>
                      {[
                        { label: 'Map', value: MAP_NAMES[m.map_name] || m.map_name },
                        { label: 'Result', value: m.result ? `${m.result === 'win' ? '✅' : m.result === 'loss' ? '❌' : '➖'} ${m.result} (${m.score_ct}-${m.score_t})` : '—' },
                        { label: 'Rounds', value: m.total_rounds || '—' },
                        { label: 'Source', value: m.source || '—' },
                      ].map((item, i) => (
                        <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', fontSize: 13 }}>
                          <span style={{ color: 'var(--text-muted)' }}>{item.label}</span>
                          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{item.value}</span>
                        </div>
                      ))}
                    </div>
                  )
                })()}

                {/* Quick Links */}
                {selectedMatch && (
                  <div className="card">
                    <div className="card-title" style={{ marginBottom: 12 }}>🔗 Quick Links</div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      <Link to={`/match/${selectedMatch}`} className="btn btn-secondary btn-sm" style={{ justifyContent: 'flex-start' }}>
                        📋 Match Detail
                      </Link>
                      <Link to={`/heatmaps/${selectedMatch}`} className="btn btn-secondary btn-sm" style={{ justifyContent: 'flex-start' }}>
                        🔥 Heatmap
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
