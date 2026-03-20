import { Suspense, lazy } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import LoadingState from './components/LoadingState'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const MatchHistory = lazy(() => import('./pages/MatchHistory'))
const MatchDetail = lazy(() => import('./pages/MatchDetail'))
const Heatmap = lazy(() => import('./pages/Heatmap'))
const Coaching = lazy(() => import('./pages/Coaching'))
const PlayerSearch = lazy(() => import('./pages/PlayerSearch'))
const Analysis = lazy(() => import('./pages/Analysis'))
const RadarReplayer = lazy(() => import('./pages/RadarReplayer'))

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Suspense fallback={<LoadingState message="Loading Dashboard..." />}><Dashboard /></Suspense>} />
          <Route path="/matches" element={<Suspense fallback={<LoadingState message="Loading Match History..." />}><MatchHistory /></Suspense>} />
          <Route path="/match/:matchId" element={<Suspense fallback={<LoadingState message="Loading Match Detail..." />}><MatchDetail /></Suspense>} />
          <Route path="/heatmaps" element={<Suspense fallback={<LoadingState message="Loading Heatmaps..." />}><Heatmap /></Suspense>} />
          <Route path="/heatmaps/:matchId" element={<Suspense fallback={<LoadingState message="Loading Heatmaps..." />}><Heatmap /></Suspense>} />
          <Route path="/coaching" element={<Suspense fallback={<LoadingState message="Loading AI Coaching..." />}><Coaching /></Suspense>} />
          <Route path="/coaching/:matchId" element={<Suspense fallback={<LoadingState message="Loading AI Coaching..." />}><Coaching /></Suspense>} />
          <Route path="/players" element={<Suspense fallback={<LoadingState message="Loading Player Search..." />}><PlayerSearch /></Suspense>} />
          <Route path="/analysis/:matchId" element={<Suspense fallback={<LoadingState message="Loading Analysis..." />}><Analysis /></Suspense>} />
          <Route path="/radar/:matchId" element={<Suspense fallback={<LoadingState message="Loading Radar..." />}><RadarReplayer /></Suspense>} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
