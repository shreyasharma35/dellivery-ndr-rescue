import React, { useEffect, useState } from 'react'
import { Activity, AlertTriangle, Clock, RefreshCw } from 'lucide-react'
import { api } from '../../services/api'

export const LiveMonitoringSection = () => {
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadMonitoring = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getAnalyticsOverview()
      setOverview(data)
    } catch (err) {
      setError(err.message || 'Could not load monitoring data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadMonitoring()
  }, [])

  const wb = overview?.writeback_summary || {}

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">OPERATIONS MONITORING</div>
          <h1>Live Monitoring</h1>
          <p>Track open NDRs, human takeover queues, write-back results, and recent timeline activity.</p>
        </div>
        <div className="cc-actions">
          <button className="cc-btn" onClick={loadMonitoring}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {error && <div className="cc-alert red">{error}</div>}
      {loading && !overview && <div className="cc-card cc-empty">Loading monitoring feed…</div>}

      {overview && (
        <>
          <div className="cc-kpi-grid">
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Open NDR Queue</div>
                <div className="cc-kpi-value">{overview.open_ndr_cases}</div>
                <div className="cc-kpi-sub">Active failed deliveries</div>
              </div>
              <span className="cc-kpi-icon cyan"><Activity size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Human Takeover Queue</div>
                <div className="cc-kpi-value">{overview.human_queue_count}</div>
                <div className="cc-kpi-sub">AI paused / operator assigned</div>
              </div>
              <span className="cc-kpi-icon amber"><Clock size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Failed Write-Backs</div>
                <div className="cc-kpi-value">{wb.failed || 0}</div>
                <div className="cc-kpi-sub">Require review or retry</div>
              </div>
              <span className="cc-kpi-icon red"><AlertTriangle size={18} /></span>
            </div>
          </div>

          <section className="cc-card" style={{ marginBottom: 18 }}>
            <div className="cc-card-head">
              <h2 className="cc-card-title">Action & Write-Back Status Breakdown</h2>
            </div>
            {Object.keys(wb).length === 0 ? (
              <div className="cc-empty">No agent actions recorded yet.</div>
            ) : (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                {Object.entries(wb).map(([status, count]) => (
                  <span key={status} className="cc-badge cyan">
                    {status.replaceAll('_', ' ')}: {count}
                  </span>
                ))}
              </div>
            )}
          </section>

          <section className="cc-card">
            <div className="cc-card-head">
              <h2 className="cc-card-title">Recent System & Timeline Events</h2>
            </div>
            {overview.recent_events.length === 0 ? (
              <div className="cc-empty">No timeline events recorded yet.</div>
            ) : (
              <div style={{ display: 'grid', gap: 10 }}>
                {overview.recent_events.map((ev) => (
                  <div
                    key={ev.id}
                    style={{
                      padding: 12,
                      borderRadius: 8,
                      border: '1px solid var(--border)',
                      background: 'var(--bg-input)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                      <strong style={{ color: 'var(--text-primary)' }}>
                        {ev.awb} · {ev.event_type.replaceAll('_', ' ')}
                      </strong>
                      <span style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>
                        {ev.event_source} · {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                      {ev.event_description}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}
