import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getMonthlyHistory } from '../services/historyService'

export default function MonthlyHistory() {
  const [data, setData] = useState(null)
  const [year, setYear] = useState(new Date().getFullYear())

  useEffect(() => {
    getMonthlyHistory(year).then(setData).catch(() => setData(null))
  }, [year])

  return (
    <main className="p-4 lg:p-gutter-lg flex flex-col gap-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-headline text-headline-lg text-text-primary">Monthly history</h1>
        <label className="text-label-md text-text-secondary">
          Year
          <input type="number" min="2000" max="2100" value={year} onChange={(e) => setYear(Number(e.target.value))} className="ml-2 min-h-[44px] px-3 rounded border border-border-subtle bg-card" />
        </label>
      </header>
      {!data ? (
        <p className="text-body-sm text-text-secondary">Loading payment history…</p>
      ) : (
        <>
          <section className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="bg-card border border-border-subtle rounded-lg p-4"><span>This year so far</span><strong className="block text-headline-md">{data.year_to_date?.payments ?? 0}</strong></div>
            <div className="bg-card border border-border-subtle rounded-lg p-4"><span>All my data</span><strong className="block text-headline-md">{data.all_time?.payments ?? 0}</strong></div>
            <div className="bg-card border border-border-subtle rounded-lg p-4"><span>Compared with last month</span><strong className="block text-body-md">{data.previous_month_comparison?.delta_percentage_points == null ? 'No comparison yet' : `${data.previous_month_comparison.delta_percentage_points} percentage points`}</strong></div>
          </section>
          <section className="bg-card border border-border-subtle rounded-lg p-4 min-h-[320px]">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={data.months || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="month" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="went_through" name="Went through" fill="#78A69A" />
                <Bar dataKey="failed" name="Failed" fill="#B86565" />
              </BarChart>
            </ResponsiveContainer>
          </section>
          {data.missing_months?.length > 0 && <p className="text-body-sm text-text-secondary">No data for: {data.missing_months.join(', ')}.</p>}
          <div className="overflow-x-auto">
            <table className="min-w-full text-left">
              <thead><tr><th>Month</th><th>Payments</th><th>Went through</th><th>Failed</th><th>Need a second look</th></tr></thead>
              <tbody>{(data.months || []).map((row) => <tr key={row.month}><td>{row.month}</td><td>{row.payments}</td><td>{row.went_through}</td><td>{row.failed}</td><td>{row.flagged_count}</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </main>
  )
}
