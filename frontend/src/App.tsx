import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth/AuthContext'
import NavBar from './components/NavBar'
import ProtectedRoute from './components/ProtectedRoute'
import AccessDeniedPage from './pages/AccessDeniedPage'
import AdminPage from './pages/AdminPage'
import DashboardPage from './pages/DashboardPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ServiceAppPage from './pages/ServiceAppPage'

function HomeRedirect() {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-loading">Loading…</div>
  return <Navigate to={user ? '/dashboard' : '/login'} replace />
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <NavBar />
        <main className="main">
          <Routes>
            <Route path="/" element={<HomeRedirect />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin"
              element={
                <ProtectedRoute adminOnly>
                  <AdminPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/apps/receipt-ocr"
              element={
                <ProtectedRoute>
                  <ServiceAppPage
                    serviceCode="RECEIPT_OCR"
                    serviceName="Receipt OCR"
                    blurb="Upload receipt images and extract structured expense data."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/apps/rpa-monitor"
              element={
                <ProtectedRoute>
                  <ServiceAppPage
                    serviceCode="RPA_MONITOR"
                    serviceName="RPA Monitor"
                    blurb="Track the health and run history of your RPA bots."
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/apps/prompt-generator"
              element={
                <ProtectedRoute>
                  <ServiceAppPage
                    serviceCode="PROMPT_GENERATOR"
                    serviceName="Prompt Generator"
                    blurb="Build, refine, and share reusable LLM prompts."
                  />
                </ProtectedRoute>
              }
            />
            <Route path="/access-denied" element={<AccessDeniedPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </BrowserRouter>
    </AuthProvider>
  )
}
