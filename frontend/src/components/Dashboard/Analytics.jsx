import React, { useEffect, useState } from 'react'
import { BarChart3, CheckCircle2, Clock, RefreshCw, RotateCcw, TrendingUp } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../../services/api'

const COLORS = ['#10b981', '#06b6d4', '#f59e0b', '#60a5fa', '#f87171']
const tooltipStyle = {
  background: '#0e1626',
  border: '1px solid #273449',
  borderRadius: 8,
  color: '#f8fafc',
  fontSize: 12,
}

export const AnalyticsSection = () => {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadAnalytics = async () => {
    setLoading(true)
    setError('')
    try {
      const overview = await api.getAnalyticsOverview()
      setData(overview)
    } catch (err) {
      setError(err.message || 'Could not load analytics.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAnalytics()
  }, [])

  const fmtRate = (v) => (v === null || v === undefined ? '—' : `${v}%`)

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">PERFORMANCE ANALYTICS</div>
          <h1>Delivery Recovery Analytics</h1>
          <p>Real operational metrics aggregated directly from PostgreSQL.</p>
        </div>
        <div className="cc-actions">
          <button className="cc-btn" onClick={loadAnalytics}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {error && <div className="cc-alert red">{error}</div>}
      {loading && !data && <div className="cc-card cc-empty">Loading analytics…</div>}

      {data && (
        <>
          <div className="cc-kpi-grid">
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Delivered</div>
                <div className="cc-kpi-value">{data.delivered_shipments}</div>
                <div className="cc-kpi-sub">{data.failed_shipments} failed / NDR</div>
              </div>
              <span className="cc-kpi-icon"><CheckCircle2 size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Rescue Rate</div>
                <div className="cc-kpi-value">{fmtRate(data.rescue_rate)}</div>
                <div className="cc-kpi-sub">{data.rescued_shipments} / {data.total_shipments} shipments</div>
              </div>
              <span className="cc-kpi-icon"><TrendingUp size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Resolution Rate</div>
                <div className="cc-kpi-value">{fmtRate(data.resolution_rate)}</div>
                <div className="cc-kpi-sub">{data.resolved_shipments} / {data.customers_contacted} contacted</div>
              </div>
              <span className="cc-kpi-icon cyan"><CheckCircle2 size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">RTO Rate</div>
                <div className="cc-kpi-value">{fmtRate(data.rto_rate)}</div>
                <div className="cc-kpi-sub">{data.rto_shipments} confirmed RTO</div>
              </div>
              <span className="cc-kpi-icon red"><RotateCcw size={18} /></span>
            </div>
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Avg Resolution Time</div>
                <div className="cc-kpi-value">
                  {data.avg_resolution_minutes === null ? '—' : `${data.avg_resolution_minutes}m`}
                </div>
                <div className="cc-kpi-sub">Reattempts: {data.reattempt_completed}/{data.reattempt_total}</div>
              </div>
              <span className="cc-kpi-icon amber"><Clock size={18} /></span>
            </div>
          </div>

          <div className="cc-grid-2">
            <section className="cc-card">
              <div className="cc-card-head">
                <h2 className="cc-card-title">
                  <BarChart3 size={16} color="#10b981" />
                  Language Distribution
                </h2>
              </div>
              {(data.language_distribution || []).length > 0 ? (
                <div className="cc-chart-box">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.language_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#273449" />
                      <XAxis dataKey="label" stroke="#8b9bb4" fontSize={12} />
                      <YAxis stroke="#8b9bb4" fontSize={12} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Conversations" fill="#06b6d4" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="cc-empty">No conversations recorded yet.</div>
              )}
            </section>

            <section className="cc-card">
              <div className="cc-card-head">
                <h2 className="cc-card-title">Resolution Breakdown</h2>
              </div>
              {(data.resolution_breakdown || []).length > 0 ? (
                <div className="cc-chart-box">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.resolution_breakdown}
                        dataKey="count"
                        nameKey="label"
                        innerRadius={60}
                        outerRadius={92}
                        paddingAngle={3}
                      >
                        {data.resolution_breakdown.map((entry, idx) => (
                          <Cell key={entry.label} fill={COLORS[idx % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={tooltipStyle} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="cc-empty">No resolutions recorded yet.</div>
              )}
            </section>
          </div>

          <section className="cc-card" style={{ marginTop: 18 }}>
            <div className="cc-card-head">
              <h2 className="cc-card-title">NDR Failure Reason Distribution</h2>
            </div>
            {(data.ndr_reason_distribution || []).length > 0 ? (
              <div className="cc-chart-box" style={{ height: 220 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.ndr_reason_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#273449" />
                    <XAxis dataKey="label" stroke="#8b9bb4" fontSize={11} />
                    <YAxis stroke="#8b9bb4" fontSize={12} allowDecimals={false} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="count" name="NDR Events" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="cc-empty">No NDR events recorded yet.</div>
            )}
          </section>
        </>
      )}
    </div>
  )
}
