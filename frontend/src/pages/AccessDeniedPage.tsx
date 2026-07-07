import { Link } from 'react-router-dom'

export default function AccessDeniedPage() {
  return (
    <div className="page denied-page">
      <div className="card denied-card">
        <div className="denied-icon">🚫</div>
        <h1>Access denied</h1>
        <p className="muted">You don&apos;t have permission to view this page.</p>
        <Link to="/dashboard" className="btn btn-primary">
          Back to dashboard
        </Link>
      </div>
    </div>
  )
}
