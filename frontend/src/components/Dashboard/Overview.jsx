import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  MessageSquare,
  Package,
  RefreshCw,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../../services/api'

const CHART_COLORS = ['#10b981', '#06b6d4', '#f59e0b', '#60a5fa', '#f87171']

const tooltipStyle = {
  background: '#0e1626',
  border: '1px solid #273449',
  borderRadius: 8,
  color: '#f8fafc',
  fontSize: 12,
}

export const OverviewSection = () => {
  const [stats, setStats] = useState(null)
  const [tmsStatus, setTmsStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      const [overview, tms] = await Promise.all([
        api.getAnalyticsOverview(),
        api.getTmsStatus(),
      ])
      setStats(overview)
      setTmsStatus(tms)
    } catch (err) {
      setError(err.message || 'Could not load overview metrics from backend.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const fmtRate = (v) => (v === null || v === undefined ? '—' : `${v}%`)
  const fmtMins = (v) => (v === null || v === undefined ? '—' : `${v}m`)

  const reattemptPending = stats
    ? Math.max(0, stats.reattempt_total - stats.reattempt_completed)
    : 0
  const reattemptPct =
    stats && stats.reattempt_total > 0
      ? Math.round((stats.reattempt_completed / stats.reattempt_total) * 100)
      : 0

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">AI LOGISTICS COMMAND CENTER</div>
          <h1>Rescue Operations Overview</h1>
          <p>Monitor delivery recovery, AI conversations, and shipment performance.</p>
        </div>
        <div className="cc-actions">
          <span className="cc-status-pill">
            <span className={`cc-dot ${tmsStatus?.connected ? '' : 'amber'}`} />
            {tmsStatus?.connected ? 'Live TMS Connected' : 'Local Sample Mode'}
          </span>
          <button className="cc-btn" onClick={loadData} disabled={loading}>
            <RefreshCw size={14} />
            Refresh
          </button>
          <Link className="cc-btn cc-btn-primary" to="/conversations">
            Open Conversations
            <ArrowUpRight size={14} />
          </Link>
        </div>
      </div>

      {error && (
        <div className="cc-alert red" role="alert">
          <span>{error}</span>
        </div>
      )}

      {loading && !stats && (
        <div className="cc-card cc-empty">Loading live metrics from PostgreSQL…</div>
      )}

      {stats && (
        <>
          <div className="cc-kpi-grid">
            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Total Shipments</div>
                <div className="cc-kpi-value">{stats.total_shipments}</div>
                <div className="cc-kpi-sub">
                  {stats.data_sources?.local_sample || 0} sample · {stats.data_sources?.live_tms || 0} live
                </div>
              </div>
              <span className="cc-kpi-icon">
                <Package size={18} />
              </span>
            </div>

            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Open NDR Cases</div>
                <div className="cc-kpi-value">{stats.open_ndr_cases}</div>
                <div className="cc-kpi-sub">Awaiting resolution</div>
              </div>
              <span className="cc-kpi-icon amber">
                <AlertTriangle size={18} />
              </span>
            </div>

            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Customers Contacted</div>
                <div className="cc-kpi-value">{stats.customers_contacted}</div>
                <div className="cc-kpi-sub">{stats.human_queue_count} in human queue</div>
              </div>
              <span className="cc-kpi-icon cyan">
                <MessageSquare size={18} />
              </span>
            </div>

            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Shipments Rescued</div>
                <div className="cc-kpi-value">{stats.rescued_shipments}</div>
                <div className="cc-kpi-sub">{stats.resolved_shipments} conversations resolved</div>
              </div>
              <span className="cc-kpi-icon">
                <CheckCircle2 size={18} />
              </span>
            </div>

            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Rescue Rate</div>
                <div className="cc-kpi-value">{fmtRate(stats.rescue_rate)}</div>
                <div className="cc-kpi-sub">RTO rate: {fmtRate(stats.rto_rate)}</div>
              </div>
              <span className="cc-kpi-icon cyan">
                <TrendingUp size={18} />
              </span>
            </div>

            <div className="cc-kpi">
              <div>
                <div className="cc-kpi-label">Avg Resolution Time</div>
                <div className="cc-kpi-value">{fmtMins(stats.avg_resolution_minutes)}</div>
                <div className="cc-kpi-sub">Resolution rate: {fmtRate(stats.resolution_rate)}</div>
              </div>
              <span className="cc-kpi-icon">
                <Clock size={18} />
              </span>
            </div>
          </div>

          {stats.human_queue_count > 0 && (
            <div className="cc-alert amber">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <AlertTriangle size={17} />
                <strong>{stats.human_queue_count} conversation(s) require human attention.</strong>
                <span>AI automation is paused while an operator handles them.</span>
              </div>
              <Link className="cc-btn" to="/conversations">
                Review queue <ArrowUpRight size={14} />
              </Link>
            </div>
          )}

          <div className="cc-grid-2">
            {/* A. Delivery Recovery Trend */}
            <section className="cc-card">
              <div className="cc-card-head">
                <div>
                  <h2 className="cc-card-title">
                    <Activity size={16} color="#10b981" />
                    Delivery Recovery Trend
                  </h2>
                  <p className="cc-card-sub">Timeline events grouped by date from PostgreSQL</p>
                </div>
              </div>
              {stats.recovery_trend && stats.recovery_trend.length > 0 ? (
                <div className="cc-chart-box">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={stats.recovery_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#273449" />
                      <XAxis dataKey="date" stroke="#8b9bb4" fontSize={12} />
                      <YAxis stroke="#8b9bb4" fontSize={12} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Line type="monotone" dataKey="ndr" name="NDR Received" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 4 }} />
                      <Line type="monotone" dataKey="actions" name="AI / Write-Back" stroke="#06b6d4" strokeWidth={2.5} dot={{ r: 4 }} />
                      <Line type="monotone" dataKey="resolved" name="Resolved" stroke="#10b981" strokeWidth={2.5} dot={{ r: 4 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="cc-empty">Not enough timeline records yet to draw trend.</div>
              )}
            </section>

            {/* B. NDR Resolution Breakdown (Donut) */}
            <section className="cc-card">
              <div className="cc-card-head">
                <div>
                  <h2 className="cc-card-title">NDR Resolution Breakdown</h2>
                  <p className="cc-card-sub">Distribution across actual conversation outcomes</p>
                </div>
              </div>
              {stats.resolution_breakdown && stats.resolution_breakdown.length > 0 ? (
                <div className="cc-chart-box">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={stats.resolution_breakdown}
                        dataKey="count"
                        nameKey="label"
                        innerRadius={58}
                        outerRadius={88}
                        paddingAngle={3}
                      >
                        {stats.resolution_breakdown.map((entry, idx) => (
                          <Cell key={entry.label} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={tooltipStyle} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="cc-empty">No resolution outcomes recorded yet.</div>
              )}
            </section>
          </div>

          <div className="cc-grid-3">
            {/* C. Language Distribution */}
            <section className="cc-card">
              <div className="cc-card-head">
                <div>
                  <h2 className="cc-card-title">Language Distribution</h2>
                  <p className="cc-card-sub">EN · HI · Hinglish · TA conversations</p>
                </div>
              </div>
              {stats.language_distribution && stats.language_distribution.length > 0 ? (
                <div className="cc-chart-box" style={{ height: 210 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats.language_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#273449" />
                      <XAxis dataKey="label" stroke="#8b9bb4" fontSize={12} />
                      <YAxis stroke="#8b9bb4" fontSize={12} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Conversations" fill="#10b981" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="cc-empty">No conversations recorded yet.</div>
              )}
            </section>

            {/* D. Shipment Status Overview */}
            <section className="cc-card">
              <div className="cc-card-head">
                <div>
                  <h2 className="cc-card-title">Shipment Status Overview</h2>
                  <p className="cc-card-sub">Real status distribution from PostgreSQL</p>
                </div>
              </div>
              {(stats.shipment_status_breakdown || []).length > 0 ? (
                stats.shipment_status_breakdown.map((row) => {
                  const pct =
                    stats.total_shipments > 0
                      ? Math.round((row.count / stats.total_shipments) * 100)
                      : 0
                  return (
                    <div className="cc-bar-row" key={row.key}>
                      <span>{row.label}</span>
                      <div className="cc-bar-track">
                        <div className="cc-bar-fill" style={{ width: `${pct}%` }} />
                      </div>
                      <strong style={{ textAlign: 'right' }}>{row.count}</strong>
                    </div>
                  )
                })
              ) : (
                <div className="cc-empty">No shipments in database yet.</div>
              )}
            </section>

            {/* E. Reattempt Performance */}
            <section className="cc-card">
              <div className="cc-card-head">
                <div>
                  <h2 className="cc-card-title">Reattempt Performance</h2>
                  <p className="cc-card-sub">Scheduled vs pending confirmation</p>
                </div>
              </div>
              <div className="cc-kpi-value" style={{ color: 'var(--teal)', marginTop: 8 }}>
                {reattemptPct}%
              </div>
              <p className="cc-card-sub" style={{ marginBottom: 14 }}>
                {stats.reattempt_completed} completed/simulated out of {stats.reattempt_total} total
              </p>
              <div className="cc-bar-track" style={{ height: 10, marginBottom: 16 }}>
                <div className="cc-bar-fill" style={{ width: `${reattemptPct}%` }} />
              </div>
              <dl style={{ margin: 0 }}>
                <div className="cc-kv">
                  <dt>Completed / Simulated</dt>
                  <dd>{stats.reattempt_completed}</dd>
                </div>
                <div className="cc-kv">
                  <dt>Pending confirmation</dt>
                  <dd>{reattemptPending}</dd>
                </div>
              </dl>
            </section>
          </div>

          <p className="cc-footnote">
            All metrics and charts are computed directly from PostgreSQL records. Sample records are explicitly tagged <strong>local_sample</strong>.
          </p>
        </>
      )}
    </div>
  )
}
