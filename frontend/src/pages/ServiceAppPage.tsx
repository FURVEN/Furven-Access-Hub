import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type AccessCheck } from '../api'

interface Props {
  serviceCode: string
  serviceName: string
  blurb: string
}

export default function ServiceAppPage({ serviceCode, serviceName, blurb }: Props) {
  const [check, setCheck] = useState<AccessCheck | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setCheck(null)
    setError('')
    api
      .checkAccess(serviceCode)
      .then(setCheck)
      .catch((err) => setError(err instanceof Error ? err.message : 'Access check failed'))
  }, [serviceCode])

  if (error) {
    return (
      <div className="page">
        <p className="form-error">{error}</p>
      </div>
    )
  }
  if (check === null) {
    return <div className="page-loading">Checking access…</div>
  }
  if (!check.allowed) {
    return (
      <div className="page denied-page">
        <div className="card denied-card">
          <div className="denied-icon">🔒</div>
          <h1>Access denied</h1>
          <p className="muted">
            You don&apos;t have an active license for <strong>{serviceName}</strong>.
          </p>
          <p className="denied-reason">Reason: {check.reason}</p>
          <Link to="/dashboard" className="btn btn-primary">
            Back to dashboard
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="page">
      <h1>{serviceName}</h1>
      <div className="card app-placeholder">
        <p>{blurb}</p>
        <p className="muted">
          This is a placeholder page for the <code>{serviceCode}</code> service. The real
          application would be mounted here.
        </p>
        <Link to="/dashboard" className="btn btn-ghost">
          ← Back to dashboard
        </Link>
      </div>
    </div>
  )
}
