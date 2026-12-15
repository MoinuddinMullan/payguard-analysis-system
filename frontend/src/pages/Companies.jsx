import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listCompanies } from '../services/companyService'

export default function Companies() {
  const [rows, setRows] = useState([])
  const [search, setSearch] = useState('')

  useEffect(() => {
    listCompanies({ search }).then((data) => setRows(data.items || [])).catch(() => setRows([]))
  }, [search])

  return (
    <main className="p-4 lg:p-gutter-lg flex flex-col gap-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-headline text-headline-lg text-text-primary">Companies</h1>
        <input aria-label="Search companies" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search companies" className="min-h-[44px] px-3 rounded border border-border-subtle bg-card" />
      </header>
      <div className="overflow-x-auto bg-card border border-border-subtle rounded-lg">
        <table className="min-w-full text-left">
          <thead><tr><th>Company</th><th>Registered</th><th>Status</th><th>Data source</th><th>Payments</th><th>Open cases</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.company_id}>
                <td><Link className="text-primary-deep" to={`/companies/${row.company_id}`}>{row.company_name}</Link></td>
                <td>{row.registered_at || '—'}</td>
                <td>{row.status}</td>
                <td>{row.data_source}</td>
                <td>{row.payments}</td>
                <td>{row.open_cases}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  )
}
