import React, { useEffect, useState } from 'react'
import { Bot, Database, Globe, RefreshCw, Server, ShieldCheck, Truck } from 'lucide-react'
import { api } from '../../services/api'

export const SettingsSection = () => {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadStatus = async () => {
    setLoading(true)
    setError('')
    try {
      const [health, db, tms, agent] = await Promise.all([
        api.getHealth(),
        api.getDbStatus(),
        api.getTmsStatus(),
        api.getAgentStatus(),
      ])
      setStatus({ health, db, tms, agent })
    } catch (err) {
      setError(err.message || 'Could not fetch integration status.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStatus()
  }, [])

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">SYSTEM CONFIGURATION</div>
          <h1>Settings & Integration Health</h1>
          <p>Accurate live connection status for every backend service and provider.</p>
        </div>
        <div className="cc-actions">
          <button className="cc-btn" onClick={loadStatus}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {error && <div className="cc-alert red">{error}</div>}
      {loading && !status && <div className="cc-card cc-empty">Checking system status…</div>}

      {status && (
        <>
          <div className="cc-grid-3">
            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon"><Server size={18} /></span>
                <span className={status.health.status === 'healthy' ? 'cc-badge success' : 'cc-badge red'}>
                  {status.health.status === 'healthy' ? 'Healthy' : 'Error'}
                </span>
              </div>
              <h2 className="cc-card-title">FastAPI Backend</h2>
              <p className="cc-card-sub">{api.baseUrl}</p>
            </div>

            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon cyan"><Database size={18} /></span>
                <span className={status.db.connected ? 'cc-badge success' : 'cc-badge red'}>
                  {status.db.connected ? 'Connected' : 'Disconnected'}
                </span>
              </div>
              <h2 className="cc-card-title">PostgreSQL Database</h2>
              <p className="cc-card-sub">{status.db.message}</p>
            </div>

            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon"><Bot size={18} /></span>
                <span className={status.agent.gemini_configured ? 'cc-badge success' : 'cc-badge amber'}>
                  {status.agent.gemini_configured ? 'Configured' : 'Not Configured'}
                </span>
              </div>
              <h2 className="cc-card-title">Gemini AI Agent</h2>
              <p className="cc-card-sub">Model: {status.agent.model}</p>
            </div>

            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon amber"><Truck size={18} /></span>
                <span className={status.tms.connected ? 'cc-badge success' : 'cc-badge amber'}>
                  {status.tms.connected ? 'Connected' : status.tms.sample_mode ? 'Sample Mode' : 'Not Connected'}
                </span>
              </div>
              <h2 className="cc-card-title">Dellivery TMS Sandbox</h2>
              <p className="cc-card-sub">{status.tms.message}</p>
            </div>

            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon cyan"><ShieldCheck size={18} /></span>
                <span className={status.agent.eval_endpoints_enabled ? 'cc-badge success' : 'cc-badge muted'}>
                  {status.agent.eval_endpoints_enabled ? 'Enabled' : 'Disabled'}
                </span>
              </div>
              <h2 className="cc-card-title">Evaluation Endpoints</h2>
              <p className="cc-card-sub">Controlled by ENABLE_EVAL_ENDPOINTS</p>
            </div>

            <div className="cc-card">
              <div className="cc-card-head">
                <span className="cc-kpi-icon"><Globe size={18} /></span>
                <span className="cc-badge success">Active</span>
              </div>
              <h2 className="cc-card-title">Supported Languages</h2>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
                {(status.agent.supported_languages || []).map((lang) => (
                  <span key={lang} className="cc-badge cyan">{lang}</span>
                ))}
              </div>
            </div>
          </div>

          <p className="cc-footnote">
            Credentials and API keys are strictly stored in <code>backend/.env</code> and never exposed to the frontend.
          </p>
        </>
      )}
    </div>
  )
}
