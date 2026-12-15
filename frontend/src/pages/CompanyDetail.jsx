import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { getCompany, pauseCompany, reactivateCompany, resetCompanyPassword } from '../services/companyService'

export default function CompanyDetail() {
  const { companyId } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)

  useEffect(() => {
    getCompany(companyId).then(setData).catch(() => setData(null))
  }, [companyId])

  async function toggleStatus() {
    if (data?.company?.status === 'active') await pauseCompany(companyId)
    else await reactivateCompany(companyId)
    setData(await getCompany(companyId))
  }

  async function resetPassword() {
    const result = await resetCompanyPassword(companyId)
    window.prompt('Temporary password (copy now)', result.temporary_password)
  }

  if (!data) return <main className="p-4">Company not found.</main>
  return (
    <main className="p-4 lg:p-gutter-lg flex flex-col gap-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-headline text-headline-lg text-text-primary">{data.company.company_name}</h1>
        <button type="button" onClick={() => { localStorage.setItem('payguard_company_scope', companyId); navigate('/overview') }} className="min-h-[44px] px-4 rounded bg-primary-deep text-on-primary-deep">View their analysis</button>
      </header>
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-card border border-border-subtle rounded-lg p-4"><strong>Connection</strong><p>{data.connection.gateway || 'Not connected'} · {data.connection.status}</p><p>Key ending {data.connection.credentials_last4 || '—'}</p></div>
        <div className="bg-card border border-border-subtle rounded-lg p-4"><strong>Account</strong><p>Status: {data.company.status}</p><div className="flex flex-wrap gap-2 mt-3"><button type="button" onClick={toggleStatus} className="min-h-[44px] px-3 rounded border border-border-subtle">{data.company.status === 'active' ? 'Pause' : 'Reactivate'}</button><button type="button" onClick={resetPassword} className="min-h-[44px] px-3 rounded border border-border-subtle">Reset password</button></div></div>
      </section>
    </main>
  )
}
