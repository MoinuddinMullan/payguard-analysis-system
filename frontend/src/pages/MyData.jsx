import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { createPushKey, getConnection } from '../services/connectionService'

export default function MyData() {
  const [connection, setConnection] = useState(null)
  const [key, setKey] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    getConnection().then(setConnection).catch(() => setConnection(null))
  }, [])

  async function upload(event) {
    const file = event.target.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    try {
      const { data } = await api.post('/transactions/upload', form)
      setMessage(`Upload started: ${data.batch_id}`)
    } catch (err) {
      setMessage(err.message || 'Upload failed.')
    }
  }

  async function makeKey() {
    const result = await createPushKey()
    setKey(result.key)
  }

  return (
    <main className="p-4 lg:p-gutter-lg flex flex-col gap-5">
      <header>
        <h1 className="font-headline text-headline-lg text-text-primary">My data</h1>
        <p className="text-body-sm text-text-secondary">Upload payments or connect a payment source.</p>
      </header>
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <label className="min-h-[44px] bg-card border border-border-subtle rounded-lg p-5 cursor-pointer flex flex-col gap-2">
          <strong>Upload a CSV file</strong>
          <span className="text-body-sm text-text-secondary">Naive dates in your file are read as Indian time.</span>
          <input type="file" accept=".csv,text/csv" onChange={upload} className="mt-2" />
        </label>
        <button type="button" onClick={makeKey} className="min-h-[44px] bg-card border border-border-subtle rounded-lg p-5 text-left flex flex-col gap-2">
          <strong>Send payments to PayGuard</strong>
          <span className="text-body-sm text-text-secondary">Create a push key for your gateway or server.</span>
        </button>
      </section>
      {key && <div className="bg-card border border-border-subtle rounded-lg p-4"><p className="text-body-sm">Copy this key now; it will not be shown in full again.</p><code className="break-all">{key}</code></div>}
      {message && <p className="text-body-sm text-text-secondary">{message}</p>}
      {connection && <p className="text-body-sm text-text-secondary">Gateway status: {connection.status || 'not_connected'}</p>}
    </main>
  )
}
