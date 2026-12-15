import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import CopyRef from '../components/CopyRef'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import IstTime from '../components/IstTime'
import Money from '../components/Money'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import PlainSummary from '../components/PlainSummary'
import RiskBadge from '../components/RiskBadge'
import StatusBadge from '../components/StatusBadge'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { usePermissions } from '../hooks/usePermissions'
import { usePolling } from '../hooks/usePolling'
import { monitoringService } from '../services/monitoringService'
import { CHART_COLORS } from '../utils/chartColors'
import { formatFriendlyTimeOnly, formatISTTimeOnly, formatNumber } from '../utils/format'
import { ICONS } from '../utils/icons'
import { summarizeMonitoring } from '../utils/summaries'

const SIMPLE_STREAM_COLS = ['transaction_id', 'amount', 'merchant_name', 'status', 'time']

export default function LiveMonitoring() {
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isSimple, isDetailed } = useViewMode()

  const [streamRows, setStreamRows] = useState([])
  const [streamMeta, setStreamMeta] = useState({ state: {}, open_alerts: 0, server_time: null })
  const [health, setHealth] = useState(null)
  const [pollMs, setPollMs] = useState(2000)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [controlBusy, setControlBusy] = useState(false)

  const afterSeqRef = useRef(0)

  const pollOnce = useCallback(async (signal) => {
    try {
      const [res, hRes] = await Promise.all([
        monitoringService.getMonitoringStream({ after_seq: afterSeqRef.current, limit: 60 }, signal),
        monitoringService.getSystemHealth(signal).catch(() => null),
      ])
      if (hRes) setHealth(hRes)
      if (res?.reset) {
        afterSeqRef.current = 0
      }
      if (typeof res?.last_seq === 'number') {
        afterSeqRef.current = res.last_seq
      }
      setStreamMeta({
        state: res?.state || {},
        open_alerts: res?.open_alerts ?? 0,
        server_time: res?.server_time || null,
      })

      const incoming = res?.events || []
      if (incoming.length > 0) {
        setStreamRows((prev) => {
          const map = new Map(prev.map((r) => [r.transaction_id, r]))
          for (const ev of incoming) {
            const tx = ev?.transaction || ev?.row
            if (tx?.transaction_id) {
              map.set(tx.transaction_id, {
                ...tx,
                _event_type: ev.event_type,
                _seq: ev.seq,
                _emitted_at: ev.emitted_at,
              })
            }
          }
          return Array.from(map.values())
            .sort((a, b) => new Date(b.transaction_time || 0) - new Date(a.transaction_time || 0))
            .slice(0, 120)
        })
      }
      setError(null)
    } catch (err) {
      if (err.name === 'CanceledError' || err.name === 'AbortError') return
      setError(err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    pollOnce(controller.signal)
    return () => controller.abort()
  }, [pollOnce])

  usePolling(() => {
    pollOnce()
  }, pollMs, true)

  const simState = streamMeta.state || {}
  const isRunning = Boolean(simState.running)
  const canControl = can('monitoring:control')

  async function handleToggle() {
    setControlBusy(true)
    try {
      if (isRunning) {
        await monitoringService.pauseMonitoring()
        addToast('Simulator paused', 'info')
      } else {
        await monitoringService.resumeMonitoring()
        addToast('Simulator resumed', 'success')
      }
      await pollOnce()
    } catch (err) {
      addToast(err.message || 'Unable to change simulator state', 'error')
    } finally {
      setControlBusy(false)
    }
  }

  async function handleSpeed(e) {
    const mult = Number(e.target.value)
    setControlBusy(true)
    try {
      await monitoringService.setMonitoringSpeed(mult)
      addToast(`Simulator speed set to ${mult}x`, 'info')
      await pollOnce()
    } catch (err) {
      addToast(err.message || 'Unable to change speed', 'error')
    } finally {
      setControlBusy(false)
    }
  }

  const chartBuckets = useMemo(() => {
    const buckets = new Map()
    for (const row of streamRows) {
      const ts = new Date(row.transaction_time || row._emitted_at || Date.now())
      const bucketKey = formatISTTimeOnly(new Date(Math.floor(ts.getTime() / 10000) * 10000))
      const entry = buckets.get(bucketKey) || { bucket: bucketKey, success: 0, failed_or_flagged: 0 }
      if (row.transaction_status === 'FAILED' || row.transaction_status === 'FLAGGED') {
        entry.failed_or_flagged += 1
      } else {
        entry.success += 1
      }
      buckets.set(bucketKey, entry)
    }
    return Array.from(buckets.values()).reverse().slice(-12)
  }, [streamRows])

  const recentAlerts = useMemo(
    () =>
      streamRows.filter(
        (r) =>
          r.transaction_status === 'FLAGGED' ||
          (r.latest_prediction?.risk_level && ['HIGH', 'CRITICAL'].includes(r.latest_prediction.risk_level)),
      ),
    [streamRows],
  )

  const columns = [
    {
      key: 'transaction_id',
      label: isDetailed ? 'Payment ID' : 'Reference',
      render: (r) => (
        <Link
          to={`/transactions?search=${encodeURIComponent(r.transaction_id)}`}
          className="text-on-teal-tint hover:underline tabular-nums"
        >
          <CopyRef id={r.transaction_id} showCopy={false} />
        </Link>
      ),
    },
    { key: 'amount', label: 'Amount', render: (r) => <Money value={r.transaction_amount} /> },
    { key: 'merchant_name', label: 'Merchant', render: (r) => <span>{r.merchant_name || '—'}</span> },
    { key: 'payment_method', label: 'Method', render: (r) => <span className="text-text-secondary">{r.payment_method}</span> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.transaction_status} /> },
    {
      key: 'risk',
      label: 'Risk',
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <RiskBadge level={r.latest_prediction?.risk_level} score={r.latest_prediction?.risk_score} />
          {isDetailed && r.latest_prediction?.anomaly_score !== null && r.latest_prediction?.anomaly_score !== undefined && (
            <span className="font-mono text-mono-sm text-text-secondary">
              A:{Number(r.latest_prediction.anomaly_score).toFixed(2)}
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'time',
      label: isDetailed ? 'Time (IST)' : 'When',
      render: (r) => <IstTime value={r.transaction_time} timeOnly className="text-text-secondary" />,
    },
  ]

  const visibleCols = isSimple ? SIMPLE_STREAM_COLS : columns.map((c) => c.key)

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Live demo feed"
        helpKey="monitoring"
        subtitle="Watch demo payments arrive and get checked in real time."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!canControl || controlBusy}
              title={!canControl ? 'Only fraud analysts or admins can start or pause the demo feed' : undefined}
              onClick={handleToggle}
              className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 disabled:opacity-45 disabled:cursor-not-allowed"
            >
              {isRunning ? 'Pause' : 'Start'}
            </button>
            {isDetailed && (
              <button
                type="button"
                onClick={() => setStreamRows([])}
                className="px-3.5 py-2 rounded bg-card border border-border-subtle text-label-md font-label text-text-primary hover:bg-card-elevated"
              >
                Clear view
              </button>
            )}
          </div>
        }
      />

      <div className="flex items-start gap-2.5 px-4 py-2.5 rounded-md bg-teal-tint/60 border border-border-subtle text-body-sm text-text-primary">
        <ICONS.activity size={18} className="text-on-teal-tint shrink-0 mt-0.5" aria-hidden="true" />
        <p>
          <strong>{isDetailed ? 'Simulated Stream:' : 'Demo payments (simulated):'}</strong>{' '}
          {isDetailed
            ? 'Payments here are generated on demand by the PayGuard simulator (data_source="simulator"). Not connected to any real bank or gateway.'
            : 'Sample payments created for practice. Not connected to any real bank or payment service.'}
          {simState.cap_reached && (
            <span className="text-on-danger-tint font-semibold ml-1">Demo feed paused — safety limit reached.</span>
          )}
        </p>
      </div>

      {error && <ErrorState error={error} onRetry={() => pollOnce()} compact />}

      <PlainSummary
        text={summarizeMonitoring(isRunning, streamMeta.open_alerts)}
        note={`Last check: ${
          streamMeta.server_time
            ? isDetailed
              ? formatISTTimeOnly(streamMeta.server_time)
              : formatFriendlyTimeOnly(streamMeta.server_time)
            : '—'
        } · Rate: ${isRunning ? formatNumber(simState.effective_rate_per_min) : '0'}/min`}
      />

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-headline-md text-text-primary">Recent Simulated Payments</h2>
          <span className="px-2.5 py-0.5 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm">
            SIMULATED · {streamRows.length} IN VIEW
          </span>
        </div>
        <DataTable
          columns={columns}
          visibleColumns={visibleCols}
          rows={streamRows}
          loading={loading && streamRows.length === 0}
          rowKey={(r) => r.transaction_id}
          emptyTitle={isRunning ? 'Waiting for next simulated payment…' : 'Feed is paused'}
          emptyMessage={
            isRunning
              ? 'New demo payments arrive automatically every few seconds.'
              : canControl
                ? 'Click Start above to watch sample payments arrive.'
                : 'Feed is currently paused by an administrator or analyst.'
          }
        />
      </section>

      <MoreDetails count={isDetailed ? 4 : 4} label="More options" collapseLabel="Show fewer options">
        <div className="bg-card border border-border-subtle rounded-md p-4 flex flex-wrap items-center gap-3 text-body-sm">
          {canControl && (
            <label className="inline-flex items-center gap-2">
              <span className="text-text-secondary">Speed:</span>
              <select
                aria-label="Simulation speed"
                value={simState.speed || 1}
                disabled={controlBusy}
                onChange={handleSpeed}
                className="px-3 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
              >
                <option value={1}>1x (Normal)</option>
                <option value={2}>2x (Fast)</option>
              </select>
            </label>
          )}
          <label className="inline-flex items-center gap-2">
            <span className="text-text-secondary">Refresh every:</span>
            <select
              aria-label="Polling interval"
              value={pollMs}
              onChange={(e) => setPollMs(Number(e.target.value))}
              className="px-3 py-1.5 rounded bg-surface border border-border-subtle text-label-md font-label text-text-primary"
            >
              <option value={2000}>2 seconds</option>
              <option value={10000}>10 seconds</option>
            </select>
          </label>
        </div>

        <section className="bg-card border border-border-subtle rounded-md p-4 shadow-[0_1px_2px_rgba(36,59,58,0.04)] grid grid-cols-2 sm:grid-cols-5 gap-4 text-body-sm">
          <div>
            <span className="text-text-secondary block">System Status</span>
            <span className={health?.db === 'connected' ? 'text-on-teal-tint font-semibold' : 'text-on-warning-tint font-semibold'}>
              {health ? `${health.status} (DB: ${health.db})` : 'Checking…'}
            </span>
          </div>
          <div>
            <span className="text-text-secondary block">Feed Status</span>
            <span className={isRunning ? 'text-on-teal-tint font-semibold' : 'text-on-warning-tint font-semibold'}>
              {simState.cap_reached ? 'CAP REACHED' : isRunning ? 'ACTIVE · STREAMING' : 'PAUSED'}
            </span>
          </div>
          <div>
            <span className="text-text-secondary block">Last Updated</span>
            <span className="font-mono text-mono-sm text-text-primary tabular-nums">
              {streamMeta.server_time ? formatISTTimeOnly(streamMeta.server_time) : '—'}
            </span>
          </div>
          <div>
            <span className="text-text-secondary block">Configured Rate / Min</span>
            <span className="font-metric text-metric-md text-text-primary tabular-nums">
              {isRunning ? formatNumber(simState.effective_rate_per_min) : '0'}
            </span>
          </div>
          <div>
            <span className="text-text-secondary block">Open Alerts</span>
            <span className="font-metric text-metric-md text-on-warning-tint tabular-nums">
              {formatNumber(streamMeta.open_alerts)}
            </span>
          </div>
        </section>

        <section className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-md">
          <ChartCard
            className="xl:col-span-8"
            title="Live Throughput per 10-Second Window"
            badge="SIMULATED TELEMETRY"
            empty={chartBuckets.length === 0}
            emptyMessage="Resume the simulator to observe live volume."
          >
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartBuckets} margin={{ top: 6, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#5B6762' }} />
                  <YAxis tick={{ fontSize: 10, fill: '#5B6762' }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="success" name="Went through / Pending" stackId="a" fill={CHART_COLORS.teal} />
                  <Bar dataKey="failed_or_flagged" name="Failed / Flagged" stackId="a" fill={CHART_COLORS.danger} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <section className="xl:col-span-4 bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-headline-md text-text-primary">Flagged Stream Events</h2>
              <Link to="/fraud-detection" className="text-label-sm font-label text-on-teal-tint hover:underline">
                Alerts Queue
              </Link>
            </div>
            {recentAlerts.length === 0 ? (
              <EmptyState title="No high-risk events in view" message="Flagged simulated events appear here immediately." />
            ) : (
              <ul className="flex flex-col gap-2 text-body-sm max-h-52 overflow-y-auto">
                {recentAlerts.slice(0, 6).map((r) => (
                  <li key={r.transaction_id} className="p-2.5 rounded bg-card-elevated border border-border-subtle flex items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-mono-sm font-medium text-text-primary block">{r.transaction_id}</span>
                      <span className="text-text-secondary">
                        <Money value={r.transaction_amount} /> · {r.merchant_name}
                      </span>
                    </div>
                    <RiskBadge level={r.latest_prediction?.risk_level} score={r.latest_prediction?.risk_score} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        </section>
      </MoreDetails>

      {can('fraud:read') && (
        <NextStep
          text="See all payments flagged for double-check across the workspace."
          actionLabel="Open Suspicious Payments"
          to="/fraud-detection"
        />
      )}
    </div>
  )
}
