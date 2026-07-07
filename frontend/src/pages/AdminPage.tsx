import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, type AdminLicense, type Service, type User } from '../api'

export default function AdminPage() {
  const [users, setUsers] = useState<User[]>([])
  const [services, setServices] = useState<Service[]>([])
  const [licenses, setLicenses] = useState<AdminLicense[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [grantUserId, setGrantUserId] = useState('')
  const [grantServiceId, setGrantServiceId] = useState('')
  const [grantExpiresAt, setGrantExpiresAt] = useState('')
  const [granting, setGranting] = useState(false)

  const load = useCallback(async () => {
    try {
      const [u, s, l] = await Promise.all([api.adminUsers(), api.adminServices(), api.adminLicenses()])
      setUsers(u)
      setServices(s)
      setLicenses(l)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load admin data')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const handleGrant = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setNotice('')
    if (!grantUserId || !grantServiceId) {
      setError('Select both a user and a service.')
      return
    }
    setGranting(true)
    try {
      const lic = await api.grantLicense(
        Number(grantUserId),
        Number(grantServiceId),
        grantExpiresAt ? new Date(grantExpiresAt).toISOString() : null,
      )
      setNotice(`Granted ${lic.service.name} to ${lic.user.email}.`)
      setGrantExpiresAt('')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Grant failed')
    } finally {
      setGranting(false)
    }
  }

  const handleRevoke = async (lic: AdminLicense) => {
    setError('')
    setNotice('')
    try {
      await api.revokeLicense(lic.id)
      setNotice(`Revoked ${lic.service.name} from ${lic.user.email}.`)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Revoke failed')
    }
  }

  return (
    <div className="page">
      <h1>Admin</h1>
      {error && <p className="form-error">{error}</p>}
      {notice && <p className="form-notice">{notice}</p>}

      <section>
        <h2>Grant a license</h2>
        <form className="card grant-form" onSubmit={handleGrant}>
          <label>
            User
            <select value={grantUserId} onChange={(e) => setGrantUserId(e.target.value)} required>
              <option value="">Select user…</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.email} ({u.role})
                </option>
              ))}
            </select>
          </label>
          <label>
            Service
            <select
              value={grantServiceId}
              onChange={(e) => setGrantServiceId(e.target.value)}
              required
            >
              <option value="">Select service…</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Expires at <span className="muted">(optional)</span>
            <input
              type="datetime-local"
              value={grantExpiresAt}
              onChange={(e) => setGrantExpiresAt(e.target.value)}
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={granting}>
            {granting ? 'Granting…' : 'Grant license'}
          </button>
        </form>
      </section>

      <section>
        <h2>Licenses</h2>
        <div className="card table-card">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>User</th>
                <th>Service</th>
                <th>Status</th>
                <th>Expires</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {licenses.length === 0 && (
                <tr>
                  <td colSpan={6} className="muted">
                    No licenses yet.
                  </td>
                </tr>
              )}
              {licenses.map((lic) => (
                <tr key={lic.id}>
                  <td>{lic.id}</td>
                  <td>{lic.user.email}</td>
                  <td>{lic.service.name}</td>
                  <td>
                    <span className={`badge badge-${lic.status.toLowerCase()}`}>{lic.status}</span>
                  </td>
                  <td>{lic.expires_at ? new Date(lic.expires_at).toLocaleString() : 'Never'}</td>
                  <td>
                    {lic.status === 'ACTIVE' ? (
                      <button className="btn btn-danger" onClick={() => handleRevoke(lic)}>
                        Revoke
                      </button>
                    ) : (
                      <button
                        className="btn btn-ghost"
                        onClick={() =>
                          api
                            .grantLicense(lic.user_id, lic.service_id)
                            .then(load)
                            .catch((err) =>
                              setError(err instanceof Error ? err.message : 'Grant failed'),
                            )
                        }
                      >
                        Re-grant
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Users</h2>
        <div className="card table-card">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Email</th>
                <th>Name</th>
                <th>Role</th>
                <th>Active</th>
                <th>Joined</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.email}</td>
                  <td>{u.full_name || '—'}</td>
                  <td>
                    <span className={`badge badge-${u.role.toLowerCase()}`}>{u.role}</span>
                  </td>
                  <td>{u.is_active ? 'Yes' : 'No'}</td>
                  <td>{new Date(u.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Services</h2>
        <div className="card table-card">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Code</th>
                <th>Name</th>
                <th>Route</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {services.map((s) => (
                <tr key={s.id}>
                  <td>{s.id}</td>
                  <td>
                    <code>{s.code}</code>
                  </td>
                  <td>{s.name}</td>
                  <td>
                    <code>{s.route_path}</code>
                  </td>
                  <td>{s.is_active ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
