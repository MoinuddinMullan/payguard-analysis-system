import { useCallback, useEffect, useState } from 'react'
import ConfirmDialog from '../components/ConfirmDialog'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import IstTime from '../components/IstTime'
import LoadingState from '../components/LoadingState'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import Pagination from '../components/Pagination'
import PlainSummary from '../components/PlainSummary'
import StatusBadge from '../components/StatusBadge'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { usePermissions } from '../hooks/usePermissions'
import { authService } from '../services/authService'
import { settingsService } from '../services/settingsService'
import { userService } from '../services/userService'
import { NOTIFICATION_CATEGORY_VALUES, ROLE_VALUES } from '../utils/constants'
import { formatIST } from '../utils/format'
import { ICONS } from '../utils/icons'
import { getEnumLabel, plainTextCleanup } from '../utils/labels'

const RISK_PRESETS = [
  { id: 'relaxed', label: 'Relaxed', desc: 'Fewer alerts — only strong warning signs', medium_min: 50, high_min: 80, critical_min: 95 },
  { id: 'balanced', label: 'Balanced', desc: 'Recommended default mix of safety and noise', medium_min: 40, high_min: 70, critical_min: 90 },
  { id: 'strict', label: 'Strict', desc: 'More alerts — flags smaller warning signs', medium_min: 30, high_min: 60, critical_min: 85 },
]

const ME_SECTIONS = [
  { id: 'profile', label: 'Profile' },
  { id: 'security', label: 'Password' },
  { id: 'notifications', label: 'Notifications' },
]

const WORKSPACE_SECTIONS = [
  { id: 'thresholds', label: 'Risk levels' },
  { id: 'users', label: 'Team', adminOnly: true },
  { id: 'api', label: 'Connect another system', adminOnly: true },
  { id: 'audit', label: 'Activity history' },
]

export default function Settings() {
  const { user, refreshUser } = useAuth()
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isDetailed } = useViewMode()

  const [activeSection, setActiveSection] = useState('profile')
  const [settingsData, setSettingsData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [fullName, setFullName] = useState('')
  const [notifPrefs, setNotifPrefs] = useState({})
  const [profileBusy, setProfileBusy] = useState(false)

  const [currPwd, setCurrPwd] = useState('')
  const [newPwd, setNewPwd] = useState('')
  const [confirmPwd, setConfirmPwd] = useState('')
  const [pwdBusy, setPwdBusy] = useState(false)
  const [pwdError, setPwdError] = useState('')

  const [riskForm, setRiskForm] = useState({
    medium_min: 40,
    high_min: 70,
    critical_min: 90,
    anomaly_alerts_enabled: true,
    anomaly_alert_percentile: 99.5,
  })
  const [slaForm, setSlaForm] = useState({ CRITICAL: 1, HIGH: 4, MEDIUM: 24, LOW: 72 })
  const [retryRate, setRetryRate] = useState(0.3)
  const [defaultRange, setDefaultRange] = useState('30d')
  const [fieldErrors, setFieldErrors] = useState({})
  const [globalBusy, setGlobalBusy] = useState(false)

  const [rotateConfirmOpen, setRotateConfirmOpen] = useState(false)
  const [rotateBusy, setRotateBusy] = useState(false)
  const [plaintextKeyModal, setPlaintextKeyModal] = useState(null)

  const [usersList, setUsersList] = useState({ items: [], page: 1, total: 0, total_pages: 1 })
  const [usersPage, setUsersPage] = useState(1)
  const [newUser, setNewUser] = useState({
    full_name: '',
    email: '',
    role: 'company',
    temporary_password: '',
    must_change_password: true,
  })
  const [userBusy, setUserBusy] = useState(false)

  const [auditList, setAuditList] = useState({ items: [], page: 1, total: 0, total_pages: 1 })
  const [auditPage, setAuditPage] = useState(1)

  const canEditGlobal = Boolean(settingsData?.can_edit_global)
  const canManageUsers = can('users:manage')

  const loadSettings = useCallback(async (signal) => {
    setLoading(true)
    setError(null)
    try {
      const res = await settingsService.getSettings(signal)
      setSettingsData(res)
      setFullName(res.profile?.full_name || '')
      setNotifPrefs(res.profile?.notification_prefs || {})
      const gs = res.global_settings || {}
      if (gs.risk) setRiskForm(gs.risk)
      if (gs.sla_hours) setSlaForm(gs.sla_hours)
      if (gs.reports?.retry_recovery_rate !== undefined) setRetryRate(gs.reports.retry_recovery_rate)
      if (gs.display?.default_range) setDefaultRange(gs.display.default_range)
    } catch (err) {
      if (err.name === 'CanceledError' || err.name === 'AbortError') return
      setError(err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    loadSettings(controller.signal)
    return () => controller.abort()
  }, [loadSettings])

  const loadAudit = useCallback(
    async (signal) => {
      try {
        const res = await settingsService.listAuditLogs({ page: auditPage, page_size: 15 }, signal)
        setAuditList(res)
      } catch {
        // ignore if unauthorized
      }
    },
    [auditPage],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadAudit(controller.signal)
    return () => controller.abort()
  }, [loadAudit])

  const loadUsers = useCallback(
    async (signal) => {
      if (!canManageUsers) return
      try {
        const res = await userService.listUsers({ page: usersPage, page_size: 15 }, signal)
        setUsersList(res)
      } catch {
        // ignore
      }
    },
    [canManageUsers, usersPage],
  )

  useEffect(() => {
    const controller = new AbortController()
    loadUsers(controller.signal)
    return () => controller.abort()
  }, [loadUsers])

  async function handleSaveProfile(e) {
    e.preventDefault()
    setProfileBusy(true)
    try {
      await settingsService.updateSettings({
        profile: { full_name: fullName.trim(), notification_prefs: notifPrefs },
      })
      await refreshUser()
      await loadSettings()
      addToast('Profile updated', 'success')
    } catch (err) {
      addToast(err.message || 'Unable to update profile', 'error')
    } finally {
      setProfileBusy(false)
    }
  }

  async function handleSaveGlobal(e) {
    e.preventDefault()
    setGlobalBusy(true)
    setFieldErrors({})
    try {
      await settingsService.updateSettings({
        risk: {
          medium_min: Number(riskForm.medium_min),
          high_min: Number(riskForm.high_min),
          critical_min: Number(riskForm.critical_min),
          anomaly_alerts_enabled: Boolean(riskForm.anomaly_alerts_enabled),
          anomaly_alert_percentile: Number(riskForm.anomaly_alert_percentile),
        },
        sla_hours: {
          CRITICAL: Number(slaForm.CRITICAL),
          HIGH: Number(slaForm.HIGH),
          MEDIUM: Number(slaForm.MEDIUM),
          LOW: Number(slaForm.LOW),
        },
        reports: { retry_recovery_rate: Number(retryRate) },
        display: { default_range: defaultRange },
      })
      addToast('Settings saved', 'success')
      await Promise.all([loadSettings(), loadAudit()])
    } catch (err) {
      const errs = {}
      for (const d of err.details || []) {
        if (d.field) errs[d.field] = d.message
      }
      setFieldErrors(errs)
      addToast(err.message || 'Settings validation failed', 'error')
    } finally {
      setGlobalBusy(false)
    }
  }

  async function handleChangePassword(e) {
    e.preventDefault()
    setPwdError('')
    if (newPwd.length < 8) {
      setPwdError('New password must be at least 8 characters.')
      return
    }
    if (newPwd !== confirmPwd) {
      setPwdError('New passwords do not match.')
      return
    }
    setPwdBusy(true)
    try {
      await authService.changePassword(currPwd, newPwd)
      await refreshUser()
      setCurrPwd('')
      setNewPwd('')
      setConfirmPwd('')
      addToast('Password changed successfully', 'success')
    } catch (err) {
      setPwdError(err.message || 'Unable to change password')
    } finally {
      setPwdBusy(false)
    }
  }

  async function handleRotateApiKey() {
    setRotateBusy(true)
    try {
      const res = await settingsService.rotateApiKey()
      setPlaintextKeyModal(res)
      setRotateConfirmOpen(false)
      await Promise.all([loadSettings(), loadAudit()])
    } catch (err) {
      addToast(err.message || 'API key rotation failed', 'error')
    } finally {
      setRotateBusy(false)
    }
  }

  async function handleCreateUser(e) {
    e.preventDefault()
    setUserBusy(true)
    try {
      await userService.createUser(newUser)
      addToast(`Created user ${newUser.email}`, 'success')
      setNewUser({ full_name: '', email: '', role: 'company', temporary_password: '', must_change_password: true })
      await loadUsers()
    } catch (err) {
      addToast(err.message || 'Unable to create user', 'error')
    } finally {
      setUserBusy(false)
    }
  }

  async function handleToggleUserActive(u) {
    try {
      await userService.updateUser(u.id, { is_active: !u.is_active })
      addToast(`${u.full_name} is now ${!u.is_active ? 'active' : 'inactive'}`, 'success')
      await loadUsers()
    } catch (err) {
      addToast(err.message || 'Unable to update user', 'error')
    }
  }

  const visibleWorkspace = WORKSPACE_SECTIONS.filter((s) => !s.adminOnly || canManageUsers)
  const apiKeyMeta = settingsData?.global_settings?.api_key

  const auditColumns = [
    {
      key: 'action',
      label: 'Action',
      render: (r) => (
        <span className={isDetailed ? 'font-mono text-mono-sm text-text-primary' : 'text-body-sm text-text-primary font-medium'}>
          {isDetailed ? r.action : plainTextCleanup(String(r.action || '').replace(/\./g, ' '))}
        </span>
      ),
    },
    {
      key: 'actor',
      label: 'Person',
      render: (r) => (
        <span>
          {r.actor_name} ({getEnumLabel('ROLES', r.actor_role)})
        </span>
      ),
    },
    {
      key: 'entity',
      label: 'Item',
      render: (r) => (
        <span className={isDetailed ? 'font-mono text-mono-sm' : 'text-body-sm text-text-secondary'}>
          {isDetailed ? `${r.entity_type} ${r.entity_id || ''}` : plainTextCleanup(`${r.entity_type || ''} ${r.entity_id || ''}`)}
        </span>
      ),
    },
    {
      key: 'time',
      label: isDetailed ? 'Time (IST)' : 'When',
      render: (r) => <IstTime value={r.created_at} className="text-text-secondary" />,
    },
  ]

  const medPct = Math.max(0, Math.min(100, Number(riskForm.medium_min) || 0))
  const highPct = Math.max(medPct, Math.min(100, Number(riskForm.high_min) || 0))
  const critPct = Math.max(highPct, Math.min(100, Number(riskForm.critical_min) || 0))

  return (
    <div className="flex flex-col gap-gutter-lg max-w-6xl">
      <PageHeader
        title="Settings"
        helpKey="settings"
        subtitle="Update your profile, password, notifications, and workspace risk cut-offs."
      />

      {user?.must_change_password && (
        <div className="px-4 py-3 rounded-md bg-warning-tint border border-warning/40 text-body-sm text-on-warning-tint flex items-center gap-2">
          <ICONS.lock size={18} aria-hidden="true" />
          <span>Please update your temporary password under Password before using the rest of the app.</span>
        </div>
      )}

      {loading && !settingsData ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => loadSettings()} />
      ) : (
        <>
          <PlainSummary
            text={`Signed in as ${settingsData?.profile?.full_name || user?.full_name} (${getEnumLabel('ROLES', settingsData?.profile?.role || user?.role)}).${canEditGlobal ? ' You can edit workspace risk cut-offs and team access.' : ' Workspace risk levels are read-only for your role.'}`}
          />

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-start">
            <aside className="lg:col-span-3 bg-card border border-border-subtle rounded-md p-3 shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3 font-label text-label-md">
              <div>
                <span className="px-2 py-1 text-label-sm uppercase tracking-wider text-text-secondary block">
                  My account
                </span>
                <div className="flex flex-col gap-0.5 mt-1">
                  {ME_SECTIONS.map((sec) => {
                    const active = activeSection === sec.id
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        onClick={() => setActiveSection(sec.id)}
                        className={`text-left px-3 py-2 rounded transition-colors ${
                          active
                            ? 'bg-teal-tint text-on-teal-tint font-semibold'
                            : 'text-text-secondary hover:bg-card-elevated hover:text-text-primary'
                        }`}
                      >
                        {sec.label}
                      </button>
                    )
                  })}
                </div>
              </div>

              <div className="pt-2 border-t border-border-subtle">
                <span className="px-2 py-1 text-label-sm uppercase tracking-wider text-text-secondary block">
                  Workspace
                </span>
                <div className="flex flex-col gap-0.5 mt-1">
                  {visibleWorkspace.map((sec) => {
                    const active = activeSection === sec.id
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        onClick={() => setActiveSection(sec.id)}
                        className={`text-left px-3 py-2 rounded transition-colors ${
                          active
                            ? 'bg-teal-tint text-on-teal-tint font-semibold'
                            : 'text-text-secondary hover:bg-card-elevated hover:text-text-primary'
                        }`}
                      >
                        {sec.label}
                      </button>
                    )
                  })}
                </div>
              </div>
            </aside>

            <div className="lg:col-span-9 flex flex-col gap-gutter-md">
              {activeSection === 'profile' && (
                <form onSubmit={handleSaveProfile} className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
                  <h2 className="font-headline text-headline-md text-text-primary">My Profile</h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-text-secondary">Full Name</span>
                      <input
                        type="text"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-md text-text-primary"
                      />
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-text-secondary">Role</span>
                      <input
                        type="text"
                        readOnly
                        value={getEnumLabel('ROLES', settingsData?.profile?.role || '')}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-md text-text-secondary"
                      />
                    </label>
                    <label className="flex flex-col gap-1 sm:col-span-2">
                      <span className="font-label text-label-md text-text-secondary">Email</span>
                      <input
                        type="email"
                        readOnly
                        value={settingsData?.profile?.email || ''}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-md text-text-secondary"
                      />
                    </label>
                  </div>
                  <div className="flex justify-end gap-2 pt-2 border-t border-border-subtle">
                    <button
                      type="submit"
                      disabled={profileBusy}
                      className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep text-label-md font-label hover:opacity-95 disabled:opacity-50"
                    >
                      {profileBusy ? 'Saving…' : 'Save profile'}
                    </button>
                  </div>
                </form>
              )}

              {activeSection === 'security' && (
                <form onSubmit={handleChangePassword} className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
                  <h2 className="font-headline text-headline-md text-text-primary">Change Password</h2>
                  <p className="text-body-sm text-text-secondary">Use at least 8 characters. Passwords are stored securely hashed.</p>
                  {pwdError && (
                    <div role="alert" className="px-3 py-2 rounded bg-danger-tint text-on-danger-tint text-body-sm">
                      {pwdError}
                    </div>
                  )}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-text-secondary">Current password</span>
                      <input
                        type="password"
                        required
                        value={currPwd}
                        onChange={(e) => setCurrPwd(e.target.value)}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                      />
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-text-secondary">New password</span>
                      <input
                        type="password"
                        required
                        minLength={8}
                        value={newPwd}
                        onChange={(e) => setNewPwd(e.target.value)}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                      />
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-text-secondary">Confirm new password</span>
                      <input
                        type="password"
                        required
                        minLength={8}
                        value={confirmPwd}
                        onChange={(e) => setConfirmPwd(e.target.value)}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                      />
                    </label>
                  </div>
                  <div className="flex justify-end pt-2 border-t border-border-subtle">
                    <button
                      type="submit"
                      disabled={pwdBusy}
                      className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep text-label-md font-label disabled:opacity-50"
                    >
                      {pwdBusy ? 'Updating…' : 'Change password'}
                    </button>
                  </div>
                </form>
              )}

              {activeSection === 'notifications' && (
                <form onSubmit={handleSaveProfile} className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
                  <h2 className="font-headline text-headline-md text-text-primary">Notification Preferences</h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-body-sm">
                    {NOTIFICATION_CATEGORY_VALUES.map((cat) => (
                      <label key={cat} className="flex items-center justify-between p-3 rounded bg-card-elevated border border-border-subtle cursor-pointer">
                        <span className="font-label text-label-md text-text-primary">{getEnumLabel('NOTIFICATION_CATEGORIES', cat)}</span>
                        <input
                          type="checkbox"
                          checked={notifPrefs[cat] !== false}
                          onChange={(e) => setNotifPrefs((prev) => ({ ...prev, [cat]: e.target.checked }))}
                        />
                      </label>
                    ))}
                  </div>
                  <div className="flex justify-end pt-2 border-t border-border-subtle">
                    <button
                      type="submit"
                      disabled={profileBusy}
                      className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep text-label-md font-label disabled:opacity-50"
                    >
                      Save preferences
                    </button>
                  </div>
                </form>
              )}

              {activeSection === 'users' && canManageUsers && (
                <div className="flex flex-col gap-4">
                  <form onSubmit={handleCreateUser} className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
                    <h2 className="font-headline text-headline-md text-text-primary">Add Team Member</h2>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-body-sm">
                      <input
                        type="text"
                        required
                        placeholder="Full Name"
                        value={newUser.full_name}
                        onChange={(e) => setNewUser((p) => ({ ...p, full_name: e.target.value }))}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle"
                      />
                      <input
                        type="email"
                        required
                        placeholder="Email"
                        value={newUser.email}
                        onChange={(e) => setNewUser((p) => ({ ...p, email: e.target.value }))}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle"
                      />
                      <select
                        value={newUser.role}
                        onChange={(e) => setNewUser((p) => ({ ...p, role: e.target.value }))}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle"
                      >
                        {ROLE_VALUES.map((r) => (
                          <option key={r} value={r}>{getEnumLabel('ROLES', r)}</option>
                        ))}
                      </select>
                      <input
                        type="password"
                        required
                        minLength={8}
                        placeholder="Temp Password (8+ chars)"
                        value={newUser.temporary_password}
                        onChange={(e) => setNewUser((p) => ({ ...p, temporary_password: e.target.value }))}
                        className="px-3 py-2 rounded bg-surface border border-border-subtle"
                      />
                    </div>
                    <div className="flex items-center justify-between">
                      <label className="inline-flex items-center gap-2 text-body-sm text-text-secondary cursor-pointer">
                        <input
                          type="checkbox"
                          checked={newUser.must_change_password}
                          onChange={(e) => setNewUser((p) => ({ ...p, must_change_password: e.target.checked }))}
                        />
                        <span>Require password change on first login</span>
                      </label>
                      <button
                        type="submit"
                        disabled={userBusy}
                        className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep text-label-md font-label disabled:opacity-50"
                      >
                        {userBusy ? 'Adding…' : 'Add team member'}
                      </button>
                    </div>
                  </form>

                  <DataTable
                    columns={[
                      { key: 'full_name', label: 'Name' },
                      { key: 'email', label: 'Email', render: (u) => <span className="font-mono text-mono-sm">{u.email}</span> },
                      { key: 'role', label: 'Role', render: (u) => <StatusBadge status={u.role.toUpperCase()} /> },
                      {
                        key: 'is_active',
                        label: 'Status',
                        render: (u) => <StatusBadge status={u.is_active ? 'ACTIVE' : 'PAUSED'} />,
                      },
                      {
                        key: 'actions',
                        label: 'Actions',
                        render: (u) => (
                          <button
                            type="button"
                            onClick={() => handleToggleUserActive(u)}
                            className="text-label-md font-label text-on-teal-tint hover:underline"
                          >
                            {u.is_active ? 'Deactivate' : 'Activate'}
                          </button>
                        ),
                      },
                    ]}
                    rows={usersList.items || []}
                    rowKey={(u) => u.id}
                  />
                  <Pagination
                    page={usersList.page || usersPage}
                    totalPages={usersList.total_pages || 1}
                    total={usersList.total || 0}
                    onPageChange={setUsersPage}
                  />
                </div>
              )}

              {activeSection === 'thresholds' && (
                <form onSubmit={handleSaveGlobal} className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-5">
                  <div className="flex items-center justify-between">
                    <div>
                      <h2 className="font-headline text-headline-md text-text-primary">How careful should PayGuard be?</h2>
                      <p className="text-body-sm text-text-secondary">
                        Choose how early payments are marked as worth a glance, review soon, or review now.
                      </p>
                    </div>
                    {!canEditGlobal && (
                      <span
                        title="Only admins can change workspace settings"
                        className="px-2.5 py-0.5 rounded-sm bg-surface text-text-secondary font-label text-label-sm"
                      >
                        Read-only
                      </span>
                    )}
                  </div>

                  <div>
                    <span className="font-label text-label-sm text-text-secondary block mb-1.5">Current risk levels</span>
                    <div className="h-6 w-full rounded overflow-hidden flex border border-border-subtle text-[11px] font-label">
                      <div style={{ width: `${medPct}%` }} className="bg-teal-tint text-on-teal-tint flex items-center justify-center">Looks normal</div>
                      <div style={{ width: `${highPct - medPct}%` }} className="bg-info-tint text-on-info-tint flex items-center justify-center">Worth a glance</div>
                      <div style={{ width: `${critPct - highPct}%` }} className="bg-warning-tint text-on-warning-tint flex items-center justify-center">Review soon</div>
                      <div style={{ width: `${100 - critPct}%` }} className="bg-danger-tint text-on-danger-tint flex items-center justify-center">Review now</div>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-2 text-label-sm text-text-secondary">
                      <span>Looks normal: below {medPct}</span>
                      <span>Worth a glance: {medPct}–{highPct - 1}</span>
                      <span>Review soon: {highPct}–{critPct - 1}</span>
                      <span>Review now: {critPct}+</span>
                    </div>
                  </div>

                  {canEditGlobal && (
                    <div className="flex flex-col gap-2">
                      <span className="font-label text-label-sm text-text-secondary">Quick presets</span>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                        {RISK_PRESETS.map((preset) => {
                          const selected =
                            Number(riskForm.medium_min) === preset.medium_min &&
                            Number(riskForm.high_min) === preset.high_min &&
                            Number(riskForm.critical_min) === preset.critical_min
                          return (
                            <button
                              key={preset.id}
                              type="button"
                              onClick={() =>
                                setRiskForm((p) => ({
                                  ...p,
                                  medium_min: preset.medium_min,
                                  high_min: preset.high_min,
                                  critical_min: preset.critical_min,
                                }))
                              }
                              className={`text-left p-3 rounded border transition-colors ${
                                selected
                                  ? 'border-primary-deep bg-teal-tint/35'
                                  : 'border-border-subtle bg-surface hover:border-border-active'
                              }`}
                            >
                              <span className="font-label text-label-md text-text-primary block">{preset.label}</span>
                              <span className="text-label-sm text-text-secondary block mt-0.5">{preset.desc}</span>
                            </button>
                          )
                        })}
                      </div>
                    </div>
                  )}

                  <MoreDetails label="More options" collapseLabel="Show fewer options" count={4}>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-body-sm pt-2 border-t border-border-subtle">
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-md text-text-secondary">Worth a glance starts at</span>
                        <input
                          type="number"
                          disabled={!canEditGlobal}
                          value={riskForm.medium_min}
                          onChange={(e) => setRiskForm((p) => ({ ...p, medium_min: e.target.value }))}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle text-text-primary tabular-nums"
                        />
                        {fieldErrors['risk.medium_min'] && <span className="text-on-danger-tint text-label-sm">{fieldErrors['risk.medium_min']}</span>}
                      </label>
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-md text-text-secondary">Review soon starts at</span>
                        <input
                          type="number"
                          disabled={!canEditGlobal}
                          value={riskForm.high_min}
                          onChange={(e) => setRiskForm((p) => ({ ...p, high_min: e.target.value }))}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle text-text-primary tabular-nums"
                        />
                        {fieldErrors['risk.high_min'] && <span className="text-on-danger-tint text-label-sm">{fieldErrors['risk.high_min']}</span>}
                      </label>
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-md text-text-secondary">Review now starts at</span>
                        <input
                          type="number"
                          disabled={!canEditGlobal}
                          value={riskForm.critical_min}
                          onChange={(e) => setRiskForm((p) => ({ ...p, critical_min: e.target.value }))}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle text-text-primary tabular-nums"
                        />
                        {fieldErrors['risk.critical_min'] && <span className="text-on-danger-tint text-label-sm">{fieldErrors['risk.critical_min']}</span>}
                      </label>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-body-sm pt-2 border-t border-border-subtle">
                      {['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((p) => (
                        <label key={p} className="flex flex-col gap-1">
                          <span className="font-label text-label-sm text-text-secondary">
                            {getEnumLabel('PRIORITIES', p)} review target (hours)
                          </span>
                          <input
                            type="number"
                            disabled={!canEditGlobal}
                            value={slaForm[p]}
                            onChange={(e) => setSlaForm((prev) => ({ ...prev, [p]: e.target.value }))}
                            className="px-3 py-2 rounded bg-surface border border-border-subtle tabular-nums"
                          />
                        </label>
                      ))}
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-body-sm pt-2 border-t border-border-subtle">
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-md text-text-secondary">Report Retry Recovery Assumption (0–1)</span>
                        <input
                          type="number"
                          step="0.05"
                          min="0"
                          max="1"
                          disabled={!canEditGlobal}
                          value={retryRate}
                          onChange={(e) => setRetryRate(e.target.value)}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle tabular-nums"
                        />
                      </label>
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-md text-text-secondary">Default Time Period</span>
                        <select
                          disabled={!canEditGlobal}
                          value={defaultRange}
                          onChange={(e) => setDefaultRange(e.target.value)}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle"
                        >
                          <option value="today">Today</option>
                          <option value="7d">7 Days</option>
                          <option value="30d">30 Days</option>
                          <option value="90d">90 Days</option>
                        </select>
                      </label>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-body-sm pt-2 border-t border-border-subtle">
                      <label className="inline-flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          disabled={!canEditGlobal}
                          checked={Boolean(riskForm.anomaly_alerts_enabled)}
                          onChange={(e) => setRiskForm((p) => ({ ...p, anomaly_alerts_enabled: e.target.checked }))}
                        />
                        <span>Flag unusual payment behaviour automatically</span>
                      </label>
                      <label className="flex flex-col gap-1">
                        <span className="font-label text-label-sm text-text-secondary">Unusual-behaviour alert percentile</span>
                        <input
                          type="number"
                          step="0.1"
                          min="90"
                          max="99.9"
                          disabled={!canEditGlobal}
                          value={riskForm.anomaly_alert_percentile}
                          onChange={(e) => setRiskForm((p) => ({ ...p, anomaly_alert_percentile: e.target.value }))}
                          className="px-3 py-2 rounded bg-surface border border-border-subtle tabular-nums"
                        />
                      </label>
                    </div>
                  </MoreDetails>

                  {canEditGlobal && (
                    <div className="flex justify-end pt-2 border-t border-border-subtle">
                      <button
                        type="submit"
                        disabled={globalBusy}
                        className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep text-label-md font-label disabled:opacity-50"
                      >
                        {globalBusy ? 'Saving…' : 'Save'}
                      </button>
                    </div>
                  )}
                </form>
              )}

              {activeSection === 'api' && canManageUsers && (
                <section className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                  <h2 className="font-headline text-headline-md text-text-primary">Connect another system</h2>
                  <p className="text-body-sm text-text-secondary">
                    Demo key for sending sample payments from another app. Not connected to any real bank.
                  </p>
                  <div className="p-3.5 rounded bg-card-elevated border border-border-subtle flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-label text-label-md text-text-primary block">
                        {isDetailed ? 'Demo Ingestion API Key' : 'System connection key'}
                      </span>
                      <span className="font-mono text-mono-sm text-text-secondary">
                        {apiKeyMeta?.configured
                          ? `${apiKeyMeta.prefix || 'pg_demo_'}••••••••••••••••${apiKeyMeta.last4 || ''}`
                          : 'Not yet created'}
                      </span>
                      {apiKeyMeta?.rotated_at && (
                        <span className="text-label-sm text-text-secondary block mt-0.5">
                          Last updated {isDetailed ? formatIST(apiKeyMeta.rotated_at) : 'earlier'}
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setRotateConfirmOpen(true)}
                      className="px-3.5 py-2 rounded bg-danger-tint text-on-danger-tint font-label text-label-md hover:opacity-90"
                    >
                      Create new key
                    </button>
                  </div>
                </section>
              )}

              {activeSection === 'audit' && (
                <section className="flex flex-col gap-3">
                  <div className="bg-card border border-border-subtle rounded-md px-gutter-lg py-4 flex items-center justify-between">
                    <div>
                      <h2 className="font-headline text-headline-md text-text-primary">Activity history</h2>
                      <p className="text-body-sm text-text-secondary">
                        Permanent record of key actions ({canManageUsers || can('audit:read_all') ? 'whole workspace' : 'your own actions'}).
                      </p>
                    </div>
                  </div>
                  {(auditList.items || []).length === 0 ? (
                    <EmptyState title="No activity recorded yet" />
                  ) : (
                    <DataTable columns={auditColumns} rows={auditList.items} rowKey={(r) => r.id} />
                  )}
                  <Pagination
                    page={auditList.page || auditPage}
                    totalPages={auditList.total_pages || 1}
                    total={auditList.total || 0}
                    onPageChange={setAuditPage}
                  />
                </section>
              )}
            </div>
          </div>

          <NextStep text="Done updating your settings? Head back to Home." actionLabel="Go to Home" to="/overview" />
        </>
      )}

      <ConfirmDialog
        open={rotateConfirmOpen}
        title="Create new connection key"
        message="Making a new key stops the old key from working right away. Copy the new key immediately because it is shown once."
        confirmLabel="Create new key"
        tone="danger"
        busy={rotateBusy}
        onCancel={() => setRotateConfirmOpen(false)}
        onConfirm={handleRotateApiKey}
      />

      {plaintextKeyModal && (
        <div
          className="fixed inset-0 z-50 bg-primary-deep/40 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="New connection key"
        >
          <div className="bg-card border border-border-subtle rounded-lg p-gutter-lg max-w-lg w-full shadow-xl flex flex-col gap-4">
            <h3 className="font-headline text-headline-md text-text-primary">Your new connection key</h3>
            <p className="text-body-sm text-on-warning-tint bg-warning-tint/60 p-2.5 rounded">
              Copy this key now. We keep only a safe scrambled check, so it will not be shown again.
            </p>
            <div className="p-3 rounded bg-surface border border-border-subtle font-mono text-mono-sm break-all select-all text-text-primary">
              {plaintextKeyModal.api_key}
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(plaintextKeyModal.api_key)
                  addToast('Copied connection key', 'success')
                }}
                className="px-3.5 py-2 rounded bg-card border border-border-subtle font-label text-label-md"
              >
                Copy key
              </button>
              <button
                type="button"
                onClick={() => setPlaintextKeyModal(null)}
                className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
