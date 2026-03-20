import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../api';

const CT_COLOR = '#5b9bd5';
const T_COLOR = '#e6c84c';
const CT_BG = 'rgba(91,155,213,0.25)';
const T_BG = 'rgba(230,200,76,0.25)';
const DEAD_COLOR = '#555';

export default function RadarReplayer() {
  const { matchId } = useParams();
  const canvasRef = useRef(null);
  const mapImgRef = useRef(null);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [currentRound, setCurrentRound] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [eventIndex, setEventIndex] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [resolvedId, setResolvedId] = useState(matchId);
  const playRef = useRef(false);
  const animRef = useRef(null);
  const lastTickRef = useRef(0);

  useEffect(() => {
    loadData();
  }, [matchId]);

  async function loadData() {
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
          setError('No matches found');
          return;
        }
      } catch {
        setLoading(false);
        setError('Could not load matches');
        return;
      }
    } else {
      setResolvedId(id);
    }
    try {
      const result = await api(`/analysis/${id}/radar-data`);
      setData(result);
      const mapName = result.map_name || 'de_dust2';
      const img = new Image();
      img.onload = () => { mapImgRef.current = img; setMapLoaded(true); };
      img.onerror = () => setMapLoaded(true);
      img.src = `/maps/${mapName}.png`;
    } catch (e) {
      setError(e.message || 'Failed to load radar data');
    } finally {
      setLoading(false);
    }
  }

  const roundEvents = data?.rounds?.[String(currentRound)] || [];
  const totalRounds = data?.total_rounds || Object.keys(data?.rounds || {}).length || 1;

  // Draw radar
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width;
    const H = canvas.height;

    ctx.clearRect(0, 0, W, H);

    // Draw map background
    if (mapImgRef.current) {
      ctx.drawImage(mapImgRef.current, 0, 0, W, H);
    } else {
      ctx.fillStyle = '#1a1a2e';
      ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = '#333';
      ctx.lineWidth = 1;
      for (let i = 0; i < W; i += 50) {
        ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, H); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(W, i); ctx.stroke();
      }
    }

    // Draw events up to current index
    const eventsToShow = roundEvents.slice(0, eventIndex + 1);

    // Collect alive/dead player positions
    const playerPos = {};
    const deadPlayers = new Set();
    const killFeedItems = [];

    eventsToShow.forEach(ev => {
      const rx = ev.radar_x ?? ev.x;
      const ry = ev.radar_y ?? ev.y;
      const sx = (rx / 1024) * W;
      const sy = (ry / 1024) * H;

      if (ev.player && rx && ry) {
        playerPos[ev.player] = { x: sx, y: sy, team: ev.team };
      }

      if (ev.type === 'kill' || ev.type === 'death') {
        const victim = ev.victim || ev.player;
        deadPlayers.add(victim);
        // Draw death X
        ctx.strokeStyle = '#ff3232';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(sx - 5, sy - 5); ctx.lineTo(sx + 5, sy + 5); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(sx + 5, sy - 5); ctx.lineTo(sx - 5, sy + 5); ctx.stroke();

        killFeedItems.push({
          attacker: ev.type === 'kill' ? ev.player : (ev.metadata?.killer || '?'),
          victim: ev.type === 'kill' ? ev.victim : ev.player,
          weapon: ev.weapon || '?',
          headshot: ev.headshot,
          team: ev.team,
        });
      }

      // Smoke circles
      if (ev.type === 'smoke') {
        ctx.fillStyle = 'rgba(180,180,180,0.3)';
        ctx.beginPath(); ctx.arc(sx, sy, 18, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = 'rgba(200,200,200,0.5)';
        ctx.stroke();
      }

      // Molly areas
      if (ev.type === 'molotov' || ev.type === 'inferno') {
        ctx.fillStyle = 'rgba(255,120,30,0.3)';
        ctx.beginPath(); ctx.arc(sx, sy, 14, 0, Math.PI * 2); ctx.fill();
      }

      // Flash events
      if (ev.type === 'flash') {
        ctx.fillStyle = 'rgba(255,255,200,0.5)';
        ctx.beginPath(); ctx.arc(sx, sy, 8, 0, Math.PI * 2); ctx.fill();
      }
    });

    // Draw alive player dots
    Object.entries(playerPos).forEach(([name, pos]) => {
      const isDead = deadPlayers.has(name);
      const isCT = pos.team === 'CT';
      const color = isDead ? DEAD_COLOR : (isCT ? CT_COLOR : T_COLOR);

      // Dot
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, isDead ? 4 : 6, 0, Math.PI * 2);
      ctx.fill();

      // Ring
      if (!isDead) {
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(pos.x, pos.y, 9, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Name label
      ctx.fillStyle = isDead ? '#666' : '#fff';
      ctx.font = '10px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(name.substring(0, 12), pos.x, pos.y - 12);
    });

    // Draw kill feed overlay
    ctx.fillStyle = 'rgba(0,0,0,0.7)';
    ctx.fillRect(W - 220, 4, 216, Math.min(killFeedItems.length * 18 + 4, 130));
    ctx.font = '11px Inter, monospace';
    const visibleKills = killFeedItems.slice(-6);
    visibleKills.forEach((k, i) => {
      const y = 18 + i * 18;
      ctx.fillStyle = k.team === 'CT' ? CT_COLOR : T_COLOR;
      ctx.textAlign = 'right';
      ctx.fillText(k.attacker.substring(0, 10), W - 130, y);
      ctx.fillStyle = '#888';
      ctx.textAlign = 'center';
      ctx.fillText(k.headshot ? '💀' : '→', W - 118, y);
      ctx.fillStyle = '#ff6b6b';
      ctx.textAlign = 'left';
      ctx.fillText(k.victim.substring(0, 10), W - 106, y);
    });

  }, [roundEvents, eventIndex, mapLoaded]);

  useEffect(() => { draw(); }, [draw]);

  // Playback logic
  useEffect(() => {
    playRef.current = playing;
    if (playing) {
      const interval = setInterval(() => {
        if (!playRef.current) return;
        setEventIndex(prev => {
          if (prev >= roundEvents.length - 1) {
            setPlaying(false);
            return prev;
          }
          return prev + 1;
        });
      }, 300 / speed);
      return () => clearInterval(interval);
    }
  }, [playing, speed, roundEvents.length]);

  function changeRound(r) {
    setCurrentRound(r);
    setEventIndex(0);
    setPlaying(false);
  }

  if (loading) {
    return <div className="page-loading"><div className="spinner" /><p>Loading radar data...</p></div>;
  }

  if (error || !data) {
    return (
      <div className="analysis-page">
        <h1>📡 Radar Replayer</h1>
        <div className="analysis-empty">
          <p>{error || 'No data available. Run a deep analysis first.'}</p>
          <Link to={`/analysis/${resolvedId}`} className="btn-primary">🎯 Run Analysis</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="radar-page">
      <div className="page-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <h1>📡 Radar Replayer</h1>
          <span className="map-badge">{data.map_name}</span>
          <span className="score-badge">{data.score_ct} — {data.score_t}</span>
          <Link to={`/analysis/${resolvedId}`} className="btn-ghost" style={{ marginLeft: 'auto' }}>
            🎯 Deep Analysis →
          </Link>
        </div>
      </div>

      <div className="radar-layout">
        <div className="radar-canvas-container">
          <canvas
            ref={canvasRef}
            width={600}
            height={600}
            className="radar-canvas"
          />

          {/* Playback Controls */}
          <div className="radar-controls">
            <button onClick={() => { setEventIndex(0); setPlaying(false); }} title="Reset">⏪</button>
            <button onClick={() => setEventIndex(Math.max(0, eventIndex - 1))} title="Previous">◀</button>
            <button onClick={() => setPlaying(!playing)} className="play-btn">
              {playing ? '⏸' : '▶'}
            </button>
            <button onClick={() => setEventIndex(Math.min(roundEvents.length - 1, eventIndex + 1))} title="Next">▶</button>
            <button onClick={() => setEventIndex(roundEvents.length - 1)} title="End">⏩</button>

            <div className="speed-control">
              <label>Speed:</label>
              <select value={speed} onChange={e => setSpeed(Number(e.target.value))}>
                <option value={0.5}>0.5×</option>
                <option value={1}>1×</option>
                <option value={2}>2×</option>
                <option value={4}>4×</option>
              </select>
            </div>

            <span className="event-counter">
              Event {eventIndex + 1} / {roundEvents.length}
            </span>
          </div>

          {/* Seek bar */}
          <input
            type="range"
            min={0}
            max={Math.max(0, roundEvents.length - 1)}
            value={eventIndex}
            onChange={e => { setEventIndex(Number(e.target.value)); setPlaying(false); }}
            className="radar-seekbar"
          />
        </div>

        {/* Round Selector */}
        <div className="round-selector">
          <h3>Rounds</h3>
          <div className="round-grid">
            {Array.from({ length: totalRounds }, (_, i) => i + 1).map(r => (
              <button
                key={r}
                className={`round-btn ${currentRound === r ? 'active' : ''}`}
                onClick={() => changeRound(r)}
              >
                R{r}
              </button>
            ))}
          </div>

          <div className="round-events-list">
            <h4>Events ({roundEvents.length})</h4>
            <div className="events-scroll">
              {roundEvents.map((ev, i) => (
                <div
                  key={i}
                  className={`event-item ${i === eventIndex ? 'active' : ''} ${i <= eventIndex ? 'past' : ''}`}
                  onClick={() => { setEventIndex(i); setPlaying(false); }}
                >
                  <span className="event-type">{ev.type}</span>
                  <span className="event-player">{ev.player}</span>
                  {ev.victim && <span className="event-victim">→ {ev.victim}</span>}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
