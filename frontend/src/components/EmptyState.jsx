import React from 'react'
import { Link } from 'react-router-dom'

export default function EmptyState({ icon = '🎮', title = 'No Data', message, actionText, actionLink, extraAction }) {
  return (
    <div className="premium-state empty-state card fade-in" style={{ textAlign: 'center', padding: '60px 20px', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
      <div className="premium-state-icon float-anim" style={{ fontSize: 48, marginBottom: 16 }}>{icon}</div>
      <h2 className="premium-state-title" style={{ fontSize: 24, fontWeight: 700, marginBottom: 8, color: 'var(--text-primary)' }}>{title}</h2>
      {message && <p className="premium-state-message" style={{ color: 'var(--text-muted)', marginBottom: 24, maxWidth: 400, margin: '0 auto 24px', lineHeight: 1.5 }}>{message}</p>}
      <div className="premium-state-actions" style={{ display: 'flex', gap: 12, justifyContent: 'center' }}>
        {actionLink && actionText && (
          <Link to={actionLink} className="btn btn-primary">{actionText}</Link>
        )}
        {extraAction}
      </div>
    </div>
  )
}
