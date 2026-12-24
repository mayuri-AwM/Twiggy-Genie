import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

const api = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

function App() {
  const [status, setStatus] = useState('Checking connection…')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 8000)
    let active = true
    setStatus('Checking connection…')
    fetch(api + '/health', { signal: controller.signal, cache: 'no-store' })
      .then(async response => {
        if (!response.ok || (await response.json()).status !== 'ok') throw Error()
        if (active) setStatus('API connected')
      })
      .catch(() => { if (active) setStatus('API unavailable') })
      .finally(() => clearTimeout(timer))
    return () => {
      active = false
      clearTimeout(timer)
      controller.abort()
    }
  }, [attempt])

  return (
    <main className="grid min-h-screen place-items-center bg-orange-50 p-6 text-stone-900">
      <section className="w-full max-w-md rounded-3xl bg-white p-9 shadow-sm">
        <p className="text-sm font-semibold text-orange-700">Development preview</p>
        <h1 className="mt-2 text-4xl font-bold tracking-tight">Twiggy Genie</h1>
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-orange-100 pt-5">
          <span role="status">{status}</span>
          <button className="cursor-pointer rounded-full bg-stone-900 px-4 py-2 text-sm text-white hover:bg-orange-800"
            onClick={() => setAttempt(value => value + 1)}>Check again</button>
        </div>
      </section>
    </main>
  )
}

createRoot(document.getElementById('root')).render(<App />)
