export type Role = 'ADMIN' | 'USER'
export type LicenseStatus = 'ACTIVE' | 'EXPIRED' | 'REVOKED'

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  created_at: string
}

export interface Service {
  id: number
  code: string
  name: string
  description: string
  route_path: string
  is_active: boolean
  created_at: string
}

export interface License {
  id: number
  user_id: number
  service_id: number
  status: LicenseStatus
  starts_at: string
  expires_at: string | null
  created_at: string
}

export interface LicenseDetail extends License {
  service: Service
}

export interface AdminLicense extends License {
  user: User
  service: Service
}

export interface AccessCheck {
  service_code: string
  allowed: boolean
  reason: string
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  register: (email: string, password: string, fullName: string) =>
    request<User>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName }),
    }),
  login: (email: string, password: string) =>
    request<User>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ message: string }>('/api/auth/logout', { method: 'POST' }),
  me: () => request<User>('/api/auth/me'),

  myServices: () => request<Service[]>('/api/me/services'),
  myLicenses: () => request<LicenseDetail[]>('/api/me/licenses'),

  checkAccess: (serviceCode: string) => request<AccessCheck>(`/api/access/check/${serviceCode}`),

  adminUsers: () => request<User[]>('/api/admin/users'),
  adminServices: () => request<Service[]>('/api/admin/services'),
  adminLicenses: () => request<AdminLicense[]>('/api/admin/licenses'),
  grantLicense: (userId: number, serviceId: number, expiresAt: string | null = null) =>
    request<AdminLicense>('/api/admin/licenses/grant', {
      method: 'POST',
      body: JSON.stringify({ user_id: userId, service_id: serviceId, expires_at: expiresAt }),
    }),
  revokeLicense: (licenseId: number) =>
    request<AdminLicense>('/api/admin/licenses/revoke', {
      method: 'POST',
      body: JSON.stringify({ license_id: licenseId }),
    }),
}
