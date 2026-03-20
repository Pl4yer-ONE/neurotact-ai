import React from 'react'

export default function LoadingState({ message = 'Loading...', icon = '⏳' }) {
  return (
    <div className="premium-state fade-in" style={{ padding: '80px 20px' }}>
      <div className="premium-state-icon pulse-glow" style={{ fontSize: 48, marginBottom: 16 }}>{icon}</div>
      <h3 className="premium-state-title" style={{ fontSize: 20, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 8 }}>{message}</h3>
    </div>
  )
}
