import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ChartCard from '../components/ChartCard'
import ConfirmDialog from '../components/ConfirmDialog'
import EmptyState from '../components/EmptyState'
import ErrorState from '../components/ErrorState'
import ExportButton from '../components/ExportButton'
import LoadingState from '../components/LoadingState'
import MoreDetails from '../components/MoreDetails'
import NextStep from '../components/NextStep'
import PageHeader from '../components/PageHeader'
import PlainSummary from '../components/PlainSummary'
import ProgressBar from '../components/ProgressBar'
import Tabs from '../components/Tabs'
import Term from '../components/Term'
import { useToast } from '../context/ToastContext'
import { useViewMode } from '../context/ViewModeContext'
import { usePermissions } from '../hooks/usePermissions'
import { usePolling } from '../hooks/usePolling'
import { modelService } from '../services/modelService'
import { CHART_COLORS } from '../utils/chartColors'
import { formatIST, formatNumber, formatPercent } from '../utils/format'
import { ICONS } from '../utils/icons'
import { summarizeModels } from '../utils/summaries'

const f3 = (v) => (v !== null && v !== undefined && Number.isFinite(Number(v)) ? Number(v).toFixed(3) : '—')
const f2 = (v) => (v !== null && v !== undefined && Number.isFinite(Number(v)) ? Number(v).toFixed(2) : '—')
const f4 = (v) => (v !== null && v !== undefined && Number.isFinite(Number(v)) ? Number(v).toFixed(4) : '—')

export default function MLModelLab() {
  const { can } = usePermissions()
  const { addToast } = useToast()
  const { isSimple, isDetailed } = useViewMode()

  const [overview, setOverview] = useState(null)
  const [datasets, setDatasets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [selectedDataset, setSelectedDataset] = useState('synthetic_demo')
  const [testStrategy, setTestStrategy] = useState('time_based')
  const [primaryMetric, setPrimaryMetric] = useState('pr_auc')
  const [useAnalystLabels, setUseAnalystLabels] = useState(false)
  const [selectedModels, setSelectedModels] = useState([
    'Logistic Regression',
    'Decision Tree',
    'Random Forest',
    'XGBoost',
    'K-Nearest Neighbors',
    'Isolation Forest',
    'Local Outlier Factor',
  ])

  const [activeExperiment, setActiveExperiment] = useState(null)
  const [trainBusy, setTrainBusy] = useState(false)

  const [familyTab, setFamilyTab] = useState('supervised')
  const [selectedModelId, setSelectedModelId] = useState(null)
  const [curveView, setCurveView] = useState('roc')
  const [deployModalOpen, setDeployModalOpen] = useState(false)
  const [deployBusy, setDeployBusy] = useState(false)

  const loadOverview = useCallback(async (signal) => {
    setLoading(true)
    setError(null)
    try {
      const [ov, ds] = await Promise.all([
        modelService.listModels(signal),
        modelService.listDatasets(signal),
      ])
      setOverview(ov)
      const dsItems = ds?.items || []
      setDatasets(dsItems)
      if (dsItems.length > 0 && !dsItems.some((d) => d.name === selectedDataset)) {
        setSelectedDataset(dsItems[0].name)
      }
      const runningExp = (ov?.experiments || []).find((e) => ['QUEUED', 'RUNNING'].includes(e.status))
      if (runningExp) setActiveExperiment(runningExp)
      if (!selectedModelId && ov?.metrics?.length > 0) {
        const pref = ov.active_supervised_model_id || ov.metrics[0].model_id
        setSelectedModelId(pref)
      }
    } catch (err) {
      if (err.name === 'CanceledError' || err.name === 'AbortError') return
      setError(err)
    } finally {
      setLoading(false)
    }
  }, [selectedDataset, selectedModelId])

  useEffect(() => {
    const controller = new AbortController()
    loadOverview(controller.signal)
    return () => controller.abort()
  }, [loadOverview])

  const isRunning = Boolean(activeExperiment && ['QUEUED', 'RUNNING'].includes(activeExperiment.status))

  usePolling(
    async () => {
      if (!activeExperiment?.experiment_id) return
      try {
        const exp = await modelService.getExperiment(activeExperiment.experiment_id)
        setActiveExperiment(exp)
        if (!['QUEUED', 'RUNNING'].includes(exp.status)) {
          addToast(
            exp.status === 'COMPLETED'
              ? `Training ${exp.experiment_id} completed`
              : `Training ${exp.experiment_id} failed`,
            exp.status === 'COMPLETED' ? 'success' : 'error',
          )
          loadOverview()
        }
      } catch {
        // retry next tick
      }
    },
    2000,
    isRunning,
  )

  async function handleStartTraining() {
    if (selectedModels.length === 0) {
      addToast('Select at least one model to train.', 'warning')
      return
    }
    setTrainBusy(true)
    try {
      const exp = await modelService.trainModels({
        dataset: selectedDataset,
        test_strategy: testStrategy,
        primary_metric: primaryMetric,
        models: selectedModels,
        use_analyst_labels: useAnalystLabels,
      })
      setActiveExperiment(exp)
      addToast(`Training job ${exp.experiment_id} queued`, 'info')
    } catch (err) {
      addToast(err.message || 'Unable to start training', 'error')
    } finally {
      setTrainBusy(false)
    }
  }

  async function handleDeploy(note) {
    if (!selectedRegistryDoc) return
    setDeployBusy(true)
    try {
      await modelService.deployModel(selectedRegistryDoc.model_id, note)
      addToast(`Deployed ${selectedRegistryDoc.model_name} v${selectedRegistryDoc.model_version}`, 'success')
      setDeployModalOpen(false)
      await loadOverview()
    } catch (err) {
      addToast(err.message || 'Deploy failed', 'error')
    } finally {
      setDeployBusy(false)
    }
  }

  const allRegistry = useMemo(
    () => [...(overview?.supervised || []), ...(overview?.anomaly || [])],
    [overview],
  )
  const selectedRegistryDoc = allRegistry.find((m) => m.model_id === selectedModelId) || null
  const selectedMetricDoc = useMemo(
    () => (overview?.metrics || []).find((m) => m.model_id === selectedModelId) || null,
    [overview, selectedModelId],
  )
  const activeSupervisedMetric = useMemo(() => {
    const activeId = overview?.active_supervised_model_id
    return (
      (overview?.metrics || []).find((m) => m.model_id === activeId) ||
      (overview?.metrics || []).find((m) => m.model_family === 'supervised') ||
      null
    )
  }, [overview])

  const familyMetrics = useMemo(
    () => (overview?.metrics || []).filter((m) => m.model_family === familyTab),
    [overview, familyTab],
  )
  const supervisedMetrics = useMemo(
    () => (overview?.metrics || []).filter((m) => m.model_family === 'supervised'),
    [overview],
  )

  const curveData = useMemo(() => {
    if (!selectedMetricDoc?.curves) return []
    const pts = curveView === 'roc' ? selectedMetricDoc.curves.roc || [] : selectedMetricDoc.curves.pr || []
    return pts.map(([x, y]) => ({
      x: Number(x),
      y: Number(y),
      baseline: curveView === 'roc' ? Number(x) : null,
    }))
  }, [selectedMetricDoc, curveView])

  const selectedDatasetMeta = datasets.find((d) => d.name === selectedDataset)
  const canTrain = can('models:train')
  const canDeploy = can('models:deploy')
  const canDeploySelected =
    canDeploy &&
    selectedRegistryDoc &&
    selectedRegistryDoc.deployable !== false &&
    selectedRegistryDoc.status === 'READY' &&
    !selectedRegistryDoc.is_active

  function toggleModelChoice(name) {
    setSelectedModels((prev) =>
      prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name],
    )
  }

  const allChoices = [
    ...(overview?.supported_supervised || []),
    ...(overview?.supported_anomaly || []),
  ]

  return (
    <div className="flex flex-col gap-gutter-lg">
      <PageHeader
        title="Fraud Models"
        helpKey="models"
        subtitle="Check how well fraud models perform on demo data or run a new training check."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <ExportButton
              label="Download results"
              disabled={(overview?.metrics?.length || 0) === 0}
              onExport={async () => {
                await modelService.downloadComparisonCsv({ family: familyTab })
                addToast('Model comparison CSV downloaded', 'success')
              }}
            />
            {canDeploy && (
              <button
                type="button"
                disabled={!canDeploySelected}
                onClick={() => setDeployModalOpen(true)}
                className="px-4 py-2 rounded bg-primary-deep text-on-primary-deep font-label text-label-md hover:opacity-95 disabled:opacity-45 disabled:cursor-not-allowed"
              >
                Deploy Selected Model
              </button>
            )}
          </div>
        }
      />

      {/* Advanced Banner (Always Visible) */}
      <div
        data-testid="advanced-banner"
        className="flex items-center gap-2.5 px-4 py-2.5 rounded-md bg-info-tint/60 border border-border-subtle text-body-sm text-text-primary"
      >
        <ICONS.info size={18} className="text-on-info-tint shrink-0" aria-hidden="true" />
        <span>
          <strong>Advanced.</strong> You do not need this page for daily work.
        </span>
      </div>

      {loading && !overview ? (
        <LoadingState lines={6} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => loadOverview()} />
      ) : (
        <>
          <PlainSummary
            text={`${supervisedMetrics.length} fraud classifiers and ${overview?.anomaly?.length || 0} unusual-behaviour detectors evaluated on synthetic demo data.`}
            note="Synthetic demo dataset benchmark — measured on held-out test payments only. Anomaly detectors are separate and not fraud probabilities."
          />

          {/* Active Model Card */}
          <section
            aria-label="Active model"
            className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="font-label text-label-sm uppercase text-on-teal-tint">Active model</span>
                <h2 className="font-headline text-headline-md text-text-primary">
                  {activeSupervisedMetric
                    ? `${activeSupervisedMetric.model_name} v${activeSupervisedMetric.model_version}`
                    : 'No active model deployed yet'}
                </h2>
                <p className="text-body-sm text-text-secondary mt-1">{summarizeModels(activeSupervisedMetric)}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={!canTrain || trainBusy || isRunning || datasets.length === 0}
                  title={!canTrain ? 'Requires Fraud Analyst or Admin role' : undefined}
                  onClick={handleStartTraining}
                  className="py-2 px-4 rounded bg-primary-deep text-on-primary-deep font-label text-label-md font-semibold hover:opacity-95 disabled:opacity-45 disabled:cursor-not-allowed"
                >
                  {trainBusy || isRunning ? 'Training…' : 'Train Models (Defaults)'}
                </button>
              </div>
            </div>

            {activeExperiment && (
              <div className="pt-2 border-t border-border-subtle flex flex-col gap-2">
                <ProgressBar
                  value={activeExperiment.progress ?? (activeExperiment.status === 'COMPLETED' ? 100 : 0)}
                  label={`${activeExperiment.experiment_id} · ${activeExperiment.current_step || activeExperiment.status}`}
                />
                {Array.isArray(activeExperiment.results) && activeExperiment.results.length > 0 && (
                  <div className="flex flex-wrap gap-2 text-label-sm font-label">
                    {activeExperiment.results.map((r, i) => (
                      <span
                        key={i}
                        className={`px-2 py-0.5 rounded-sm ${
                          r.status === 'COMPLETED'
                            ? 'bg-teal-tint text-on-teal-tint'
                            : r.status === 'FAILED'
                              ? 'bg-danger-tint text-on-danger-tint'
                              : 'bg-surface text-text-secondary'
                        }`}
                      >
                        {r.model_name}: {r.status}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* Simple View: 3 plain scores table */}
          {isSimple && (
            <section className="bg-card border border-border-subtle rounded-md shadow-[0_1px_2px_rgba(36,59,58,0.04)] overflow-hidden flex flex-col">
              <div className="px-gutter-lg py-4 border-b border-border-subtle flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-headline text-headline-md text-text-primary">How Models Compare (Test Split)</h2>
                  <p className="text-body-sm text-text-secondary">
                    Tested on synthetic demo payments the models did not train on.
                  </p>
                </div>
              </div>
              {supervisedMetrics.length === 0 ? (
                <EmptyState
                  compact
                  title="No trained models yet"
                  message="Run Train Models above to score and compare models on demo data."
                />
              ) : (
                <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
                  <table className="w-full text-left border-collapse">
                    <thead className="bg-card-elevated border-b border-border-subtle">
                      <tr>
                        <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">Model</th>
                        <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">
                          <Term termKey="recall" label="Fraud caught" />
                        </th>
                        <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">
                          <Term termKey="precision" label="Alerts that are right" />
                        </th>
                        <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">
                          <Term termKey="prAuc" label="Fraud-finding quality" />
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle text-body-sm tabular-nums">
                      {supervisedMetrics.map((m) => {
                        const isActive = m.model_id && m.model_id === overview?.active_supervised_model_id
                        return (
                          <tr
                            key={`${m.experiment_id}-${m.model_id || m.model_name}`}
                            onClick={() => m.model_id && setSelectedModelId(m.model_id)}
                            className={`cursor-pointer hover:bg-card-elevated ${
                              m.model_id && m.model_id === selectedModelId ? 'bg-teal-tint/40' : ''
                            }`}
                          >
                            <td className="px-4 py-3 font-medium text-text-primary">
                              {m.model_name}{' '}
                              {isActive && (
                                <span className="ml-1.5 px-2 py-0.5 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm">
                                  ACTIVE
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-3">{formatPercent((m.recall || 0) * 100, 1)}</td>
                            <td className="px-4 py-3">{formatPercent((m.precision || 0) * 100, 1)}</td>
                            <td className="px-4 py-3 font-semibold text-on-teal-tint">{f3(m.pr_auc)}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          <MoreDetails label="Customize & technical details" collapseLabel="Hide technical details" count={5}>
            <section className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-headline text-headline-md text-text-primary">Experiment & Training Controls</h2>
                <span className="px-2.5 py-0.5 rounded-sm bg-teal-tint text-on-teal-tint font-label text-label-sm">
                  {isRunning
                    ? `TRAINING · ${activeExperiment.experiment_id}`
                    : selectedDatasetMeta
                      ? `${selectedDatasetMeta.trainable ? 'READY' : 'LOW POSITIVES'} · ${formatNumber(selectedDatasetMeta.rows)} ROWS (${formatNumber(selectedDatasetMeta.positives)} POS)`
                      : 'NO DATASET LOADED'}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-text-secondary">Dataset</span>
                  <select
                    value={selectedDataset}
                    onChange={(e) => setSelectedDataset(e.target.value)}
                    className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                  >
                    {datasets.length === 0 ? (
                      <option value="synthetic_demo">No labelled dataset loaded</option>
                    ) : (
                      datasets.map((d) => (
                        <option key={d.name} value={d.name}>
                          {d.label} ({formatNumber(d.rows)} rows · {formatNumber(d.positives)} fraud)
                        </option>
                      ))
                    )}
                  </select>
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-text-secondary">Target Variable</span>
                  <input
                    type="text"
                    readOnly
                    value="is_fraud (Binary)"
                    className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-secondary"
                  />
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-text-secondary">
                    <Term termKey="timeBasedSplit" label="Test Strategy" />
                  </span>
                  <select
                    value={testStrategy}
                    onChange={(e) => setTestStrategy(e.target.value)}
                    className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                  >
                    <option value="time_based">Time-Based Split (Default · 60/15/25)</option>
                    <option value="time_cv">Time-Based Expanding-Window CV</option>
                    <option value="stratified_cv">Stratified 80/20 + 5-Fold CV (random split — may leak temporal patterns)</option>
                  </select>
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-label text-label-sm text-text-secondary">Primary Metric</span>
                  <select
                    value={primaryMetric}
                    onChange={(e) => setPrimaryMetric(e.target.value)}
                    className="px-3 py-2 rounded bg-surface border border-border-subtle text-body-sm text-text-primary"
                  >
                    <option value="pr_auc">PR-AUC (Imbalanced)</option>
                    <option value="f1_score">F1-Score</option>
                    <option value="roc_auc">ROC-AUC</option>
                  </select>
                </label>
              </div>

              {allChoices.length > 0 && (
                <div className="flex flex-wrap items-center gap-3 text-body-sm">
                  <span className="font-label text-label-sm text-text-secondary">Models:</span>
                  {allChoices.map((name) => (
                    <label key={name} className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={selectedModels.includes(name)}
                        onChange={() => toggleModelChoice(name)}
                      />
                      <span>{name}</span>
                    </label>
                  ))}
                  <label className="inline-flex items-center gap-1.5 ml-auto text-text-secondary cursor-pointer">
                    <input
                      type="checkbox"
                      checked={useAnalystLabels}
                      onChange={(e) => setUseAnalystLabels(e.target.checked)}
                    />
                    <span>Include analyst-confirmed labels (selection bias note applies)</span>
                  </label>
                </div>
              )}

              {testStrategy === 'stratified_cv' && (
                <div className="px-3.5 py-2.5 rounded bg-warning-tint border border-warning/40 text-body-sm text-on-warning-tint flex items-center gap-2">
                  <ICONS.alert size={16} aria-hidden="true" />
                  <span>
                    Random stratified splitting may leak temporal customer/merchant patterns across train and test sets. Prefer <strong>Time-Based Split</strong> for deployment decisions.
                  </span>
                </div>
              )}
            </section>

            {allRegistry.length === 0 && (overview?.metrics?.length || 0) === 0 ? (
              <EmptyState
                title="No trained models or experiment results yet"
                message="Select a labelled dataset above and run Train Models to populate measured comparisons and curves."
              />
            ) : (
              <>
                <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md">
                  <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <h2 className="font-headline text-headline-md text-text-primary">Supervised Classifiers (Fraud Probability)</h2>
                      <span className="px-2 py-0.5 rounded-sm bg-purple-tint text-on-purple-tint font-label text-label-sm">
                        {overview?.supervised?.length || 0} TRAINED
                      </span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-body-sm">
                      {(overview?.supervised || []).map((m) => {
                        const isSel = m.model_id === selectedModelId
                        return (
                          <button
                            key={m.model_id}
                            type="button"
                            onClick={() => setSelectedModelId(m.model_id)}
                            className={`text-left p-3 rounded border transition-colors ${
                              isSel || m.is_active
                                ? 'bg-teal-tint/40 border-primary'
                                : 'bg-card-elevated border-border-subtle hover:border-border-active'
                            }`}
                          >
                            <div className="flex justify-between font-medium text-text-primary">
                              <span>{m.model_name}</span>
                              <span className={`font-label text-label-sm ${m.is_active ? 'text-on-teal-tint font-semibold' : 'text-text-secondary'}`}>
                                {m.is_active ? 'DEPLOYED' : m.status}
                              </span>
                            </div>
                            <span className="text-text-secondary block mt-1 tabular-nums">
                              v{m.version} · PR-AUC {f3(m.pr_auc)}
                            </span>
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <h2 className="font-headline text-headline-md text-text-primary">Unsupervised Detectors (Anomaly Score)</h2>
                      <span className="px-2 py-0.5 rounded-sm bg-info-tint text-on-info-tint font-label text-label-sm">
                        {overview?.anomaly?.length || 0} TRAINED
                      </span>
                    </div>
                    <div className="flex flex-col gap-2.5 text-body-sm">
                      {(overview?.anomaly || []).map((m) => {
                        const isSel = m.model_id === selectedModelId
                        const isOffline = m.deployable === false || m.status === 'NOT_DEPLOYABLE'
                        return (
                          <button
                            key={m.model_id}
                            type="button"
                            onClick={() => setSelectedModelId(m.model_id)}
                            className={`text-left p-3 rounded border transition-colors ${
                              isSel
                                ? 'bg-info-tint/40 border-primary'
                                : 'bg-card-elevated border-border-subtle hover:border-border-active'
                            }`}
                          >
                            <div className="flex justify-between font-medium text-text-primary">
                              <span>{m.model_name}</span>
                              <span className={`font-label text-label-sm ${m.is_active ? 'text-on-teal-tint font-semibold' : 'text-text-secondary'}`}>
                                {m.is_active ? 'ACTIVE' : isOffline ? 'OFFLINE ONLY' : m.status}
                              </span>
                            </div>
                            <span className="text-text-secondary block mt-1">
                              v{m.version} · Outputs anomaly score (0–1), not fraud probability
                            </span>
                          </button>
                        )
                      })}
                    </div>
                  </div>
                </section>

                <section className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-md">
                  {isDetailed && (
                    <div className="xl:col-span-7 bg-card border border-border-subtle rounded-md shadow-[0_1px_2px_rgba(36,59,58,0.04)] overflow-hidden flex flex-col">
                      <div className="px-gutter-lg py-4 border-b border-border-subtle flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <h2 className="font-headline text-headline-md text-text-primary">Measured Model Comparison (Held-Out Test Split)</h2>
                          {familyMetrics.some((m) => m.synthetic_data_warning) && (
                            <span className="text-label-sm font-label text-on-warning-tint">
                              Synthetic demo dataset benchmark — not real customer fraud performance
                            </span>
                          )}
                        </div>
                        <Tabs
                          activeTab={familyTab}
                          onChange={setFamilyTab}
                          tabs={[
                            { id: 'supervised', label: 'Supervised' },
                            { id: 'anomaly', label: 'Anomaly (Benchmark)' },
                          ]}
                        />
                      </div>
                      <div tabIndex={0} className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-deep">
                        <table className="w-full text-left border-collapse">
                          <thead className="bg-card-elevated border-b border-border-subtle">
                            <tr>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">Model</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">Precision</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">Recall</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">F1</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">ROC-AUC</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">PR-AUC</th>
                              <th className="px-4 py-3 font-label text-label-md text-text-secondary uppercase">Time</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border-subtle text-body-sm tabular-nums">
                            {familyMetrics.map((m) => (
                              <tr
                                key={`${m.experiment_id}-${m.model_id || m.model_name}`}
                                onClick={() => m.model_id && setSelectedModelId(m.model_id)}
                                className={`cursor-pointer hover:bg-card-elevated ${
                                  m.model_id && m.model_id === selectedModelId ? 'bg-teal-tint/40' : ''
                                }`}
                              >
                                <td className="px-4 py-3 font-medium text-text-primary">
                                  {m.model_name}
                                  <span className="block text-label-sm text-text-secondary font-mono">{m.experiment_id} · v{m.model_version}</span>
                                </td>
                                <td className="px-4 py-3">{f3(m.precision)}</td>
                                <td className="px-4 py-3">{f3(m.recall)}</td>
                                <td className="px-4 py-3">{f3(m.f1_score)}</td>
                                <td className="px-4 py-3">{f3(m.roc_auc)}</td>
                                <td className="px-4 py-3 font-semibold text-on-teal-tint">{f3(m.pr_auc)}</td>
                                <td className="px-4 py-3 text-text-secondary">{f2(m.training_seconds)}s</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  <div className={`${isDetailed ? 'xl:col-span-5' : 'xl:col-span-12'} flex flex-col gap-gutter-md`}>
                    <div className="bg-card border border-border-subtle rounded-md p-gutter-lg shadow-[0_1px_2px_rgba(36,59,58,0.04)] flex flex-col gap-4">
                      <div>
                        <h2 className="font-headline text-headline-md text-text-primary">
                          {selectedMetricDoc ? `${selectedMetricDoc.model_name} v${selectedMetricDoc.model_version}` : 'Select a Model'}
                        </h2>
                        <p className="text-body-sm text-text-secondary">
                          {selectedMetricDoc
                            ? `Decision cut-off ${f3(selectedMetricDoc.decision_threshold)} (F1-optimal on validation; alert bands in Settings control alert creation)`
                            : 'Click any model card or row to inspect its confusion matrix and top features.'}
                        </p>
                      </div>
                      {selectedMetricDoc?.confusion_matrix && (
                        <div className="grid grid-cols-2 gap-2.5 text-center text-body-sm tabular-nums">
                          <div className="p-3 rounded bg-teal-tint text-on-teal-tint">
                            <span className="block text-label-sm font-label">True Negative</span>
                            <strong className="text-headline-md">{formatNumber(selectedMetricDoc.confusion_matrix.tn)}</strong>
                          </div>
                          <div className="p-3 rounded bg-warning-tint text-on-warning-tint">
                            <span className="block text-label-sm font-label">False Positive</span>
                            <strong className="text-headline-md">{formatNumber(selectedMetricDoc.confusion_matrix.fp)}</strong>
                          </div>
                          <div className="p-3 rounded bg-warning-tint text-on-warning-tint">
                            <span className="block text-label-sm font-label">False Negative</span>
                            <strong className="text-headline-md">{formatNumber(selectedMetricDoc.confusion_matrix.fn)}</strong>
                          </div>
                          <div className="p-3 rounded bg-teal-tint text-on-teal-tint">
                            <span className="block text-label-sm font-label">True Positive</span>
                            <strong className="text-headline-md">{formatNumber(selectedMetricDoc.confusion_matrix.tp)}</strong>
                          </div>
                        </div>
                      )}
                      {(selectedMetricDoc?.feature_importance || []).length > 0 && (
                        <div className="flex flex-col gap-1.5 text-body-sm pt-2 border-t border-border-subtle">
                          <span className="font-label text-label-md text-text-secondary">Top Feature Importance</span>
                          {selectedMetricDoc.feature_importance.slice(0, 6).map((fi, idx) => (
                            <div key={idx} className="flex justify-between">
                              <span className="font-mono text-mono-sm text-text-primary">{fi.feature}</span>
                              <span className="tabular-nums text-on-purple-tint font-semibold">{f4(fi.importance)}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <ChartCard
                      title={curveView === 'roc' ? 'ROC Curve (Test Split)' : 'Precision-Recall Curve (Test Split)'}
                      empty={curveData.length === 0}
                      actions={
                        <Tabs
                          activeTab={curveView}
                          onChange={setCurveView}
                          tabs={[
                            { id: 'roc', label: 'ROC' },
                            { id: 'pr', label: 'PR' },
                          ]}
                        />
                      }
                    >
                      <div className="h-52 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={curveData} margin={{ top: 6, right: 12, bottom: 4, left: -12 }}>
                            <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
                            <XAxis
                              type="number"
                              dataKey="x"
                              domain={[0, 1]}
                              tick={{ fontSize: 10, fill: '#5B6762' }}
                            />
                            <YAxis domain={[0, 1]} tick={{ fontSize: 10, fill: '#5B6762' }} />
                            <Tooltip />
                            <Legend />
                            <Line
                              type="monotone"
                              dataKey="y"
                              name={curveView === 'roc' ? 'True Positive Rate' : 'Precision'}
                              stroke={CHART_COLORS.tealDeep}
                              strokeWidth={2}
                              dot={false}
                            />
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                      {selectedMetricDoc?.completed_at && (
                        <span className="text-label-sm font-label text-text-secondary">
                          Evaluated {formatIST(selectedMetricDoc.completed_at)}
                        </span>
                      )}
                    </ChartCard>
                  </div>
                </section>
              </>
            )}
          </MoreDetails>

          {can('fraud:read') && (
            <NextStep
              text="Go back to Suspicious Payments to inspect alerts created by the active model."
              actionLabel="Open Suspicious Payments"
              to="/fraud-detection"
            />
          )}
        </>
      )}

      <ConfirmDialog
        open={deployModalOpen}
        title="Deploy Selected Model"
        message={
          selectedRegistryDoc
            ? `Deploy ${selectedRegistryDoc.model_name} v${selectedRegistryDoc.model_version} (${selectedRegistryDoc.model_family}) as the active scoring model? The previous active model stays READY for one-click rollback.`
            : ''
        }
        confirmLabel="Deploy Model"
        requireReason
        minReasonLength={5}
        reasonLabel="Deployment Note"
        reasonPlaceholder="e.g. Highest held-out test PR-AUC and calibrated probabilities…"
        busy={deployBusy}
        onCancel={() => setDeployModalOpen(false)}
        onConfirm={handleDeploy}
      />
    </div>
  )
}
