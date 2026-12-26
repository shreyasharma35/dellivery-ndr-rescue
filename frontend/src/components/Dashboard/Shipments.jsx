import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bot,
  ChevronLeft,
  ChevronRight,
  Clock,
  Database,
  ExternalLink,
  MessageSquare,
  Package,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react'
import { api } from '../../services/api'

const VIEW_CHIPS = [
  { key: 'all', label: 'All Shipments' },
  { key: 'delivered', label: 'Delivered' },
  { key: 'failed', label: 'Delivery Failed' },
  { key: 'open_ndr', label: 'NDR Open' },
  { key: 'reattempt_scheduled', label: 'Reattempt Scheduled' },
  { key: 'address_updated', label: 'Address Updated' },
  { key: 'rto', label: 'RTO' },
  { key: 'rescued', label: 'Rescued' },
  { key: 'unresolved', label: 'Unresolved' },
]

function statusTone(status) {
  if (['reattempt_scheduled', 'delivered', 'rescued'].includes(status)) return 'cc-badge success'
  if (['rto_confirmed', 'rto'].includes(status)) return 'cc-badge red'
  if (['ndr', 'failed'].includes(status)) return 'cc-badge amber'
  return 'cc-badge blue'
}

export const ShipmentsSection = () => {
  const navigate = useNavigate()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)

  const [view, setView] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [ndrReason, setNdrReason] = useState('')
  const [paymentFilter, setPaymentFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [drawerOpen, setDrawerOpen] = useState(false)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detail, setDetail] = useState(null)
  const [startingConv, setStartingConv] = useState(false)

  const perPage = 10

  const loadShipments = async (targetPage = page) => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getShipments({
        page: targetPage,
        perPage,
        view,
        paymentMode: paymentFilter,
        ndrReason: ndrReason.trim(),
        dataSource: sourceFilter,
        search: searchQuery.trim(),
      })
      setItems(data.items || [])
      setTotal(data.total || 0)
    } catch (err) {
      setError(err.message || 'Failed to load shipments.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadShipments(page)
  }, [page, view, paymentFilter, sourceFilter])

  const handleSearch = (e) => {
    e.preventDefault()
    setPage(1)
    loadShipments(1)
  }

  const handleSeed = async () => {
    setNotice('')
    setError('')
    try {
      const res = await api.seedSampleData()
      setNotice(
        `Seeded ${res.created_shipments} sample shipment(s), skipped ${res.skipped_duplicates} duplicate(s).`
      )
      setPage(1)
      loadShipments(1)
    } catch (err) {
      setError(err.message || 'Could not seed sample records.')
    }
  }

  const openDetails = async (awb) => {
    setDrawerOpen(true)
    setDetailLoading(true)
    setDetail(null)
    try {
      const full = await api.getShipmentFull(awb)
      setDetail(full)
    } catch (err) {
      setError(err.message || 'Could not load shipment details.')
      setDrawerOpen(false)
    } finally {
      setDetailLoading(false)
    }
  }

  const handleStartConversation = async (awb) => {
    setStartingConv(true)
    setError('')
    try {
      const res = await api.startConversation({ awb, source: 'auto' })
      await openDetails(awb)
      loadShipments(page)
      setNotice(`Started AI conversation #${res.conversation_id} for ${awb}.`)
    } catch (err) {
      setError(err.message || 'Failed to start AI conversation.')
    } finally {
      setStartingConv(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / perPage))

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">SHIPMENT MANAGEMENT</div>
          <h1>All Shipments & NDR Queue</h1>
          <p>Click any shipment to inspect full delivery attempts, NDR history, resolution actions, and AI conversations.</p>
        </div>
        <div className="cc-actions">
          <button className="cc-btn" onClick={handleSeed}>
            <Database size={14} />
            Seed Local Sample
          </button>
          <button className="cc-btn" onClick={() => loadShipments(page)}>
            <RefreshCw size={14} />
            Refresh
          </button>
        </div>
      </div>

      {notice && <div className="cc-alert teal">{notice}</div>}
      {error && <div className="cc-alert red">{error}</div>}

      <section className="cc-card">
        {/* Quick View Chips */}
        <div className="cc-chips">
          {VIEW_CHIPS.map((chip) => (
            <button
              key={chip.key}
              type="button"
              className={`cc-chip${view === chip.key ? ' active' : ''}`}
              onClick={() => {
                setPage(1)
                setView(chip.key)
              }}
            >
              {chip.label}
            </button>
          ))}
        </div>

        {/* Search & Secondary Filters */}
        <form onSubmit={handleSearch} className="cc-filters">
          <div className="cc-search">
            <Search size={15} color="#8b9bb4" />
            <input
              placeholder="Search AWB or customer name…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button
                type="button"
                className="cc-btn"
                style={{ padding: 2, border: 'none', background: 'transparent' }}
                onClick={() => {
                  setSearchQuery('')
                  setPage(1)
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>

          <input
            className="cc-input"
            placeholder="Filter by NDR reason…"
            value={ndrReason}
            onChange={(e) => setNdrReason(e.target.value)}
            style={{ width: 190 }}
          />

          <select
            className="cc-select"
            value={paymentFilter}
            onChange={(e) => {
              setPage(1)
              setPaymentFilter(e.target.value)
            }}
          >
            <option value="">All payment modes</option>
            <option value="COD">COD</option>
            <option value="PREPAID">Prepaid</option>
          </select>

          <select
            className="cc-select"
            value={sourceFilter}
            onChange={(e) => {
              setPage(1)
              setSourceFilter(e.target.value)
            }}
          >
            <option value="">All sources</option>
            <option value="live_tms">Live TMS</option>
            <option value="imported_dataset">Imported Dataset</option>
            <option value="local_sample">Local Sample</option>
          </select>

          <button type="submit" className="cc-btn cc-btn-primary">
            Apply
          </button>
        </form>

        <div className="cc-table-wrap">
          {loading ? (
            <div className="cc-empty">Loading shipments from PostgreSQL…</div>
          ) : items.length === 0 ? (
            <div className="cc-empty">No shipments match your current filters.</div>
          ) : (
            <table className="cc-table">
              <thead>
                <tr>
                  <th>AWB</th>
                  <th>Customer</th>
                  <th>Address & Pincode</th>
                  <th>Payment</th>
                  <th>Attempts</th>
                  <th>NDR Status & Reason</th>
                  <th>Shipment Status</th>
                  <th>Resolution</th>
                  <th>Source</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((shp) => (
                  <tr
                    key={shp.id}
                    className="clickable"
                    onClick={() => openDetails(shp.awb)}
                  >
                    <td style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{shp.awb}</td>
                    <td>
                      <div style={{ color: 'var(--text-primary)', fontWeight: 500 }}>
                        {shp.customer_name}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>
                        {shp.customer_phone}
                      </div>
                    </td>
                    <td>
                      <div style={{ maxWidth: 210, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {shp.delivery_address || '—'}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>{shp.pincode}</div>
                    </td>
                    <td>{shp.payment_mode}</td>
                    <td>{shp.attempt_count}</td>
                    <td>
                      {shp.ndr_status ? (
                        <div>
                          <span className={`cc-badge ${shp.ndr_status === 'open' ? 'amber' : 'muted'}`}>
                            {shp.ndr_status}
                          </span>
                          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
                            {shp.ndr_reason || '—'}
                          </div>
                        </div>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      <span className={statusTone(shp.shipment_status)}>
                        {shp.shipment_status.replaceAll('_', ' ')}
                      </span>
                    </td>
                    <td>
                      <span className="cc-badge cyan">
                        {(shp.resolution_status || 'none').replaceAll('_', ' ')}
                      </span>
                    </td>
                    <td>
                      <span
                        className={
                          shp.data_source === 'local_sample'
                            ? 'cc-badge amber'
                            : shp.data_source === 'imported_dataset'
                            ? 'cc-badge blue'
                            : 'cc-badge success'
                        }
                      >
                        {shp.data_source === 'local_sample'
                          ? 'Local Sample'
                          : shp.data_source === 'imported_dataset'
                          ? 'Imported'
                          : 'Live TMS'}
                      </span>
                    </td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button className="cc-btn" onClick={() => openDetails(shp.awb)}>
                          Details
                        </button>
                        {shp.conversation_id && (
                          <button
                            className="cc-btn"
                            onClick={() => navigate(`/conversations?id=${shp.conversation_id}`)}
                            title="Open AI Conversation"
                          >
                            <MessageSquare size={13} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="cc-pagination">
          <span>
            Total: {total} · Page {page} of {totalPages}
          </span>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="cc-btn"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft size={14} /> Prev
            </button>
            <button
              className="cc-btn"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </section>

      {/* Shipment Details & Complete History Drawer */}
      {drawerOpen && (
        <div className="cc-drawer-backdrop" onClick={() => setDrawerOpen(false)}>
          <aside className="cc-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="cc-card-head" style={{ marginBottom: 0 }}>
              <div>
                <div className="cc-eyebrow">SHIPMENT RECORD</div>
                <h2 className="cc-card-title" style={{ fontSize: 19 }}>
                  <Package size={18} color="#10b981" />
                  {detail?.shipment?.awb || 'Loading…'}
                </h2>
              </div>
              <button className="cc-btn" onClick={() => setDrawerOpen(false)}>
                <X size={15} /> Close
              </button>
            </div>

            {detailLoading ? (
              <div className="cc-card cc-empty">Loading full shipment history from PostgreSQL…</div>
            ) : detail ? (
              <>
                {/* A. Shipment & Customer Information */}
                <section className="cc-card">
                  <div className="cc-card-head">
                    <h3 className="cc-card-title">Shipment & Customer Information</h3>
                    <span className={detail.is_sample_data ? 'cc-badge amber' : 'cc-badge success'}>
                      {detail.is_sample_data ? 'Local Sample' : detail.data_source}
                    </span>
                  </div>
                  <dl style={{ margin: 0 }}>
                    <div className="cc-kv">
                      <dt>Customer</dt>
                      <dd>{detail.shipment.customer_name}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Phone (Masked)</dt>
                      <dd>{detail.shipment.customer_phone}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Address</dt>
                      <dd>{detail.shipment.delivery_address || '—'}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Pincode</dt>
                      <dd>{detail.shipment.pincode}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Payment Mode</dt>
                      <dd>{detail.shipment.payment_mode}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Shipment Status</dt>
                      <dd>
                        <span className={statusTone(detail.shipment.shipment_status)}>
                          {detail.shipment.shipment_status.replaceAll('_', ' ')}
                        </span>
                      </dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Preferred Language</dt>
                      <dd>{detail.customer?.preferred_language || 'english'}</dd>
                    </div>
                    <div className="cc-kv">
                      <dt>Opted Out</dt>
                      <dd>{detail.customer?.opt_out ? 'Yes (STOP)' : 'No'}</dd>
                    </div>
                  </dl>
                </section>

                {/* B. NDR & Delivery Attempt History */}
                <section className="cc-card">
                  <div className="cc-card-head">
                    <h3 className="cc-card-title">
                      <Clock size={15} color="#f59e0b" />
                      NDR & Delivery Attempt History ({detail.ndr_events.length})
                    </h3>
                  </div>
                  {detail.ndr_events.length === 0 ? (
                    <div className="cc-empty">No NDR events recorded for this shipment.</div>
                  ) : (
                    <div style={{ display: 'grid', gap: 8 }}>
                      {detail.ndr_events.map((ndr, idx) => (
                        <div
                          key={ndr.id}
                          style={{
                            padding: 12,
                            borderRadius: 8,
                            border: '1px solid var(--border)',
                            background: 'var(--bg-input)',
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                            <strong>Attempt #{idx + 1} · {ndr.reason_code}</strong>
                            <span className={`cc-badge ${ndr.event_status === 'open' ? 'amber' : 'muted'}`}>
                              {ndr.event_status}
                            </span>
                          </div>
                          <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                            Reason: {ndr.reason_description}
                          </div>
                          <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 4 }}>
                            Language: {ndr.language} · {new Date(ndr.created_at).toLocaleString()}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                {/* C. AI Conversation History */}
                <section className="cc-card">
                  <div className="cc-card-head">
                    <h3 className="cc-card-title">
                      <Bot size={15} color="#10b981" />
                      AI Customer Conversation History ({detail.conversations.length})
                    </h3>
                    {detail.conversations.length === 0 ? (
                      <button
                        className="cc-btn cc-btn-primary"
                        disabled={startingConv}
                        onClick={() => handleStartConversation(detail.shipment.awb)}
                      >
                        <Plus size={14} />
                        {startingConv ? 'Starting…' : 'Start Conversation'}
                      </button>
                    ) : (
                      <button
                        className="cc-btn"
                        onClick={() =>
                          navigate(`/conversations?id=${detail.conversations[detail.conversations.length - 1].id}`)
                        }
                      >
                        Open Workspace <ExternalLink size={13} />
                      </button>
                    )}
                  </div>

                  {detail.conversations.length === 0 ? (
                    <div className="cc-empty">
                      No AI conversation has been started for this shipment yet.
                    </div>
                  ) : (
                    detail.conversations.map((conv) => (
                      <div key={conv.id} style={{ marginBottom: 14 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, fontSize: 12 }}>
                          <span>
                            Conversation #{conv.id} · Language: <strong>{conv.detected_language}</strong>
                          </span>
                          <span className="cc-badge cyan">
                            {conv.conversation_status.replaceAll('_', ' ')}
                          </span>
                        </div>
                        <div className="cc-chat-box" style={{ maxHeight: 280 }}>
                          {(conv.messages || []).map((msg) => {
                            const role =
                              msg.sender_type === 'customer'
                                ? 'customer'
                                : msg.sender_type === 'human'
                                ? 'human'
                                : 'agent'
                            return (
                              <div key={msg.id} className={`cc-bubble ${role}`}>
                                <div className="cc-bubble-meta">
                                  <strong>{role.toUpperCase()}</strong>
                                  <span>{new Date(msg.created_at).toLocaleTimeString()}</span>
                                </div>
                                <div>{msg.message_text}</div>
                              </div>
                            )
                          })}
                        </div>
                        {(conv.agent_actions || []).length > 0 && (
                          <div style={{ display: 'grid', gap: 6, marginTop: 10 }}>
                            {conv.agent_actions.map((act) => (
                              <div
                                key={act.id}
                                style={{
                                  display: 'flex',
                                  justifyContent: 'space-between',
                                  padding: '7px 10px',
                                  borderRadius: 6,
                                  border: '1px solid var(--border)',
                                  background: 'var(--bg-input)',
                                  fontSize: 12,
                                }}
                              >
                                <span>
                                  <ShieldCheck size={13} style={{ marginRight: 6 }} />
                                  {act.action_type}
                                </span>
                                <span className="cc-badge cyan">
                                  {act.action_status === 'simulated_local_sample'
                                    ? 'SIMULATED — LOCAL SAMPLE'
                                    : act.action_status.replaceAll('_', ' ')}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </section>

                {/* D. Resolution & Timeline History */}
                <section className="cc-card">
                  <div className="cc-card-head">
                    <h3 className="cc-card-title">Timeline & Resolution Events ({detail.timeline_events.length})</h3>
                  </div>
                  {detail.timeline_events.length === 0 ? (
                    <div className="cc-empty">No timeline events recorded yet.</div>
                  ) : (
                    <div style={{ display: 'grid', gap: 8 }}>
                      {detail.timeline_events.map((ev) => (
                        <div
                          key={ev.id}
                          style={{
                            padding: 10,
                            borderRadius: 8,
                            border: '1px solid var(--border)',
                            background: 'var(--bg-input)',
                            fontSize: 12.5,
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 3 }}>
                            <strong>{ev.event_type.replaceAll('_', ' ')}</strong>
                            <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                              {ev.event_source} · {new Date(ev.created_at).toLocaleString()}
                            </span>
                          </div>
                          <div style={{ color: 'var(--text-secondary)' }}>{ev.event_description}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </>
            ) : null}
          </aside>
        </div>
      )}
    </div>
  )
}
