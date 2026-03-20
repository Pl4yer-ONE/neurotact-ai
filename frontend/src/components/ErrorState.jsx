import React from 'react'

export default function ErrorState({ title = 'Error', message, hint }) {
  return (
    <div className="premium-state error-state fade-in card">
      <div className="premium-state-icon" style={{ fontSize: 40, marginBottom: 16 }}>⚠️</div>
      <h3 className="premium-state-title error-title" style={{ fontWeight: 600, color: 'var(--danger)', marginBottom: 8 }}>{title}</h3>
      <p className="premium-state-message" style={{ fontSize: 14, color: 'var(--text-secondary)', marginBottom: hint ? 16 : 0 }}>{message}</p>
      {hint && (
        <code className="premium-state-hint" style={{ fontSize: 12, display: 'inline-block', padding: '10px 16px', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-sm)', color: 'var(--text-muted)' }}>
          {hint}
        </code>
      )}
    </div>
  )
}
