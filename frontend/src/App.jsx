import { Component } from 'react'
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import DashboardLayout from './layouts/DashboardLayout'
import CustomerIntelligence from './pages/CustomerIntelligence'
import FraudDetection from './pages/FraudDetection'
import InvestigationCenter from './pages/InvestigationCenter'
import LiveMonitoring from './pages/LiveMonitoring'
import MerchantAnalytics from './pages/MerchantAnalytics'
import MLModelLab from './pages/MLModelLab'
import Notifications from './pages/Notifications'
import Overview from './pages/Overview'
import PaymentFailureIntelligence from './pages/PaymentFailureIntelligence'
import Reports from './pages/Reports'
import Settings from './pages/Settings'
import SignIn from './pages/SignIn'
import Register from './pages/Register'
import MyData from './pages/MyData'
import MonthlyHistory from './pages/MonthlyHistory'
import Companies from './pages/Companies'
import CompanyDetail from './pages/CompanyDetail'
import TransactionExplorer from './pages/TransactionExplorer'
import ProtectedRoute from './routes/ProtectedRoute'
import RoleGate from './routes/RoleGate'
import { AuthProvider } from './context/AuthContext'
import { FilterProvider } from './context/FilterContext'
import { NotificationProvider } from './context/NotificationContext'
import { ToastProvider } from './context/ToastContext'
import { ViewModeProvider } from './context/ViewModeContext'

class RootErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <main className="min-h-screen bg-surface flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-card border border-border-subtle rounded-lg p-6 flex flex-col gap-3">
            <h1 className="font-headline text-headline-md text-on-danger-tint">Something went wrong</h1>
            <p className="text-body-sm text-text-secondary">
              {this.state.error?.message || 'An unexpected rendering error occurred.'}
            </p>
            <button
              type="button"
              onClick={() => window.location.assign('/overview')}
              className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md self-start"
            >
              Return to Overview
            </button>
          </div>
        </main>
      )
    }
    return this.props.children
  }
}

function NotFoundPage() {
  return (
    <div className="bg-card border border-border-subtle rounded-md p-8 max-w-lg mx-auto my-12 text-center flex flex-col gap-3">
      <h1 className="font-headline text-headline-lg text-text-primary">404 · Page Not Found</h1>
      <p className="text-body-md text-text-secondary">The requested PayGuard view does not exist.</p>
      <Link
        to="/overview"
        className="mx-auto px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md"
      >
        Go to Overview
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <RootErrorBoundary>
      <BrowserRouter>
        <ToastProvider>
          <AuthProvider>
            <NotificationProvider>
              <FilterProvider>
                <ViewModeProvider>
                  <Routes>
                  <Route path="/login" element={<SignIn />} />
                  <Route path="/register" element={<Register />} />

                  <Route
                    element={
                      <ProtectedRoute>
                        <DashboardLayout />
                      </ProtectedRoute>
                    }
                  >
                    <Route index element={<Navigate to="/overview" replace />} />
                    <Route path="/overview" element={<Overview />} />
                    <Route path="/my-data" element={<MyData />} />
                    <Route path="/history" element={<MonthlyHistory />} />
                    <Route path="/companies" element={<Companies />} />
                    <Route path="/companies/:companyId" element={<CompanyDetail />} />
                    <Route path="/transactions" element={<TransactionExplorer />} />
                    <Route
                      path="/payment-analytics"
                      element={
                        <RoleGate perm="analytics:read">
                          <PaymentFailureIntelligence />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/fraud-detection"
                      element={
                        <RoleGate permission="fraud:read">
                          <FraudDetection />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/fraud"
                      element={
                        <RoleGate permission="fraud:read">
                          <FraudDetection />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/investigations"
                      element={
                        <RoleGate perm="cases:read">
                          <InvestigationCenter />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/customers"
                      element={
                        <RoleGate perm="customers:read">
                          <CustomerIntelligence />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/merchants"
                      element={
                        <RoleGate perm="analytics:read">
                          <MerchantAnalytics />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/ml-lab"
                      element={
                        <RoleGate perm="models:read">
                          <MLModelLab />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/monitoring"
                      element={
                        <RoleGate perm="monitoring:read">
                          <LiveMonitoring />
                        </RoleGate>
                      }
                    />
                    <Route
                      path="/reports"
                      element={
                        <RoleGate perm="reports:read">
                          <Reports />
                        </RoleGate>
                      }
                    />
                    <Route path="/notifications" element={<Notifications />} />
                    <Route
                      path="/settings"
                      element={
                        <RoleGate perm="settings:read">
                          <Settings />
                        </RoleGate>
                      }
                    />
                  <Route path="*" element={<NotFoundPage />} />
                </Route>
              </Routes>
              </ViewModeProvider>
            </FilterProvider>
            </NotificationProvider>
          </AuthProvider>
        </ToastProvider>
      </BrowserRouter>
    </RootErrorBoundary>
  )
}
