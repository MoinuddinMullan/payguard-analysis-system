import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { formatINR, formatIST, formatPercent } from '../utils/format'

function useApi(path) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  async function reload() {
    setLoading(true)
    setError(null)
    try {
      const response = await api.get(path)
      setData(response.data)
    } catch (err) {
      setError(err)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { reload() }, [path])
  return { data, loading, error, reload }
}

function Page({ title, subtitle, path, tableKey = 'items' }) {
  const state = useApi(path)
  return (
    <main className="page">
      <header className="page-header"><div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div></header>
      {state.loading && <div className="loading" role="status">Loading…</div>}
      {state.error && <div className="error-state" role="alert"><strong>Unable to load data</strong><span>{state.error.message}</span><button onClick={state.reload}>Retry</button></div>}
      {!state.loading && !state.error && <DataView data={state.data} tableKey={tableKey} />}
    </main>
  )
}

function DataView({ data, tableKey }) {
  if (!data) return <div className="empty-state">No data available.</div>
  const items = Array.isArray(data) ? data : data[tableKey]
  if (items && !items.length) return <div className="empty-state">No records match the current view.</div>
  if (Array.isArray(items)) return (
    <div className="table-wrap">
      <table><tbody>
        {items.slice(0, 100).map((item, index) => (
          <tr key={item.id || item.transaction_id || item.case_id || item.notification_id || index}>
            {Object.entries(item).filter(([key]) => !key.includes('hash') && !key.includes('password')).slice(0, 8).map(([key, value]) =>
              <td key={key}><small>{key}</small><strong>{formatValue(key, value)}</strong></td>
            )}
          </tr>
        ))}
      </tbody></table>
    </div>
  )
  return (
    <section className="metric-grid">
      {Object.entries(data).filter(([key]) => !/id|hash|password|secret/i.test(key)).slice(0, 12).map(([key, value]) =>
        <article className="metric-card" key={key}><small>{key.replaceAll('_', ' ')}</small><strong>{formatValue(key, value)}</strong></article>
      )}
    </section>
  )
}

function formatValue(key, value) {
  if (value === null || value === undefined) return '—'
  if (key.includes('amount') || key.includes('value')) return formatINR(value)
  if (key.includes('time') || key.includes('at')) return formatIST(value)
  if (key.includes('rate') || key.includes('percent')) return formatPercent(value)
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function Overview() { return <Page title="Payment Intelligence Overview" subtitle="Database-backed payment health" path="/analytics/overview" /> }
export function TransactionExplorer() { return <Page title="Transaction Explorer" subtitle="Search, filter and inspect transactions" path="/transactions" /> }
export function PaymentFailureIntelligence() { return <Page title="Payment Failure Intelligence" subtitle="Reliability analytics independent of fraud" path="/analytics/failures" /> }
export function FraudDetection() { return <Page title="Fraud Detection Intelligence" subtitle="Risk indicators and anomaly views" path="/fraud" /> }
export function InvestigationCenter() { return <Page title="Investigation Center" subtitle="Human review and disposition workflow" path="/investigations" /> }
export function CustomerIntelligence() { return <Page title="Customer Intelligence" subtitle="Behavioural aggregates" path="/customers" /> }
export function MerchantAnalytics() { return <Page title="Merchant Analytics" subtitle="Merchant performance" path="/merchants" /> }
export function MLModelLab() { return <Page title="ML Model Intelligence Lab" subtitle="Measured experiments and deployed models" path="/models" /> }
export function LiveMonitoring() { return <Page title="Live Transaction Monitoring" subtitle="SIMULATED stream — no real payment gateway" path="/monitoring" /> }
export function Reports() { return <Page title="Reports & Intelligence" subtitle="Generated database-backed reports" path="/reports" /> }
export function Notifications() { return <Page title="Notifications Center" subtitle="Operational and investigation notifications" path="/notifications" /> }
export function Settings() { return <Page title="Settings" subtitle="Profile and administrator configuration" path="/settings" /> }
