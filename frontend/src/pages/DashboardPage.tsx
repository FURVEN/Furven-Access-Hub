import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type LicenseDetail, type Service } from '../api'
import { useAuth } from '../auth/AuthContext'

export default function DashboardPage() {
  const { user } = useAuth()
  const [services, setServices] = useState<Service[] | null>(null)
  const [licenses, setLicenses] = useState<LicenseDetail[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.myServices(), api.myLicenses()])
      .then(([svcs, lics]) => {
        setServices(svcs)
        setLicenses(lics)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard'))
  }, [])

  if (!user) return null

  return (
    <div className="page">
      <h1>Dashboard</h1>

      <section className="card profile-card">
        <h2>Profile</h2>
        <dl className="profile-grid">
          <dt>Name</dt>
          <dd>{user.full_name || '—'}</dd>
          <dt>Email</dt>
          <dd>{user.email}</dd>
          <dt>Role</dt>
          <dd>
            <span className={`badge badge-${user.role.toLowerCase()}`}>{user.role}</span>
          </dd>
          <dt>Joined</dt>
          <dd>{new Date(user.created_at).toLocaleDateString()}</dd>
        </dl>
      </section>

      <section>
        <h2>My services</h2>
        {error && <p className="form-error">{error}</p>}
        {services === null ? (
          <p className="muted">Loading…</p>
        ) : services.length === 0 ? (
          <div className="card empty-state">
            <h3>No services yet</h3>
            <p className="muted">
              You don&apos;t have access to any services. Contact an administrator to request a
              license.
            </p>
          </div>
        ) : (
          <div className="card-grid">
            {services.map((svc) => (
              <Link key={svc.id} to={svc.route_path} className="card service-card">
                <h3>{svc.name}</h3>
                <p className="muted">{svc.description}</p>
                <span className="service-card-cta">Open →</span>
              </Link>
            ))}
          </div>
        )}
      </section>

      {licenses !== null && licenses.length > 0 && (
        <section>
          <h2>My licenses</h2>
          <div className="card table-card">
            <table>
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Status</th>
                  <th>Starts</th>
                  <th>Expires</th>
                </tr>
              </thead>
              <tbody>
                {licenses.map((lic) => (
                  <tr key={lic.id}>
                    <td>{lic.service.name}</td>
                    <td>
                      <span className={`badge badge-${lic.status.toLowerCase()}`}>{lic.status}</span>
                    </td>
                    <td>{new Date(lic.starts_at).toLocaleDateString()}</td>
                    <td>{lic.expires_at ? new Date(lic.expires_at).toLocaleDateString() : 'Never'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
