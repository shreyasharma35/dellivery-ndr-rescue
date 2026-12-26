import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bot, Plus, RefreshCw, RotateCcw, Send, ShieldCheck, UserCheck } from 'lucide-react'
import { api } from '../../services/api'

function tone(status) {
  if (['resolved', 'completed', 'simulated_local_sample'].includes(status)) return 'cc-badge success'
  if (['human_takeover', 'escalated', 'pending_confirmation'].includes(status)) return 'cc-badge amber'
  if (['closed', 'opt_out'].includes(status)) return 'cc-badge muted'
  return 'cc-badge cyan'
}

export const ConversationsSection = () => {
  const [searchParams] = useSearchParams()
  const [conversations, setConversations] = useState([])
  const [selected, setSelected] = useState(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [newAwb, setNewAwb] = useState('')
  const [newLang, setNewLang] = useState('english')
  const [replyText, setReplyText] = useState('')
  const [operatorText, setOperatorText] = useState('')
  const [sending, setSending] = useState(false)

  const loadList = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getConversations({ page: 1, perPage: 30 })
      setConversations(data.items || [])
    } catch (err) {
      setError(err.message || 'Could not load conversations.')
    } finally {
      setLoading(false)
    }
  }

  const loadDetail = async (id) => {
    setDetailLoading(true)
    setError('')
    try {
      const detail = await api.getConversationDetail(id)
      setSelected(detail)
    } catch (err) {
      setError(err.message || 'Could not load conversation detail.')
    } finally {
      setDetailLoading(false)
    }
  }

  useEffect(() => {
    loadList()
    const targetId = searchParams.get('id')
    if (targetId) {
      loadDetail(targetId)
    }
  }, [searchParams])

  const handleStart = async (e) => {
    e.preventDefault()
    if (!newAwb.trim()) return
    setError('')
    setNotice('')
    setSending(true)
    try {
      const res = await api.startConversation({
        awb: newAwb.trim(),
        preferredLanguage: newLang,
        source: 'auto',
      })
      setNewAwb('')
      setNotice(`Started conversation #${res.conversation_id}.`)
      await loadList()
      await loadDetail(res.conversation_id)
    } catch (err) {
      setError(err.message || 'Failed to start conversation.')
    } finally {
      setSending(false)
    }
  }

  const handleCustomerReply = async (e) => {
    e.preventDefault()
    if (!selected || !replyText.trim()) return
    setError('')
    setNotice('')
    setSending(true)
    try {
      const res = await api.sendCustomerMessage(selected.id, replyText.trim())
      setReplyText('')
      setNotice(`Action status: ${res.resolution?.status || 'noted'} (${res.resolution?.data_source || 'none'}).`)
      await loadList()
      await loadDetail(selected.id)
    } catch (err) {
      setError(err.message || 'Failed to send customer message.')
    } finally {
      setSending(false)
    }
  }

  const handleTakeover = async () => {
    if (!selected) return
    setError('')
    try {
      await api.takeoverConversation(selected.id)
      setNotice('Human takeover active. AI auto-replies are paused.')
      await loadList()
      await loadDetail(selected.id)
    } catch (err) {
      setError(err.message || 'Failed to take over conversation.')
    }
  }

  const handleHandback = async () => {
    if (!selected) return
    setError('')
    try {
      await api.handbackConversation(selected.id)
      setNotice('Conversation handed back to AI assistant.')
      await loadList()
      await loadDetail(selected.id)
    } catch (err) {
      setError(err.message || 'Failed to hand back conversation.')
    }
  }

  const handleOperatorSend = async (e) => {
    e.preventDefault()
    if (!selected || !operatorText.trim()) return
    setError('')
    setSending(true)
    try {
      await api.sendOperatorMessage(selected.id, operatorText.trim())
      setOperatorText('')
      await loadDetail(selected.id)
    } catch (err) {
      setError(err.message || 'Failed to send operator reply.')
    } finally {
      setSending(false)
    }
  }

  return (
    <div>
      <div className="cc-header">
        <div>
          <div className="cc-eyebrow">AI CUSTOMER SUPPORT WORKSPACE</div>
          <h1>Conversations</h1>
          <p>Multilingual Gemini AI recovery threads with live human takeover controls.</p>
        </div>
        <div className="cc-actions">
          <button className="cc-btn" onClick={loadList}>
            <RefreshCw size={14} />
            Refresh
          </button>
        </div>
      </div>

      {notice && <div className="cc-alert teal">{notice}</div>}
      {error && <div className="cc-alert red">{error}</div>}

      <form onSubmit={handleStart} className="cc-card cc-filters" style={{ marginBottom: 18 }}>
        <input
          className="cc-input"
          type="text"
          placeholder="Enter AWB (e.g. SAMPLE-AWB-1001)"
          value={newAwb}
          onChange={(e) => setNewAwb(e.target.value)}
          style={{ minWidth: 250 }}
        />
        <select className="cc-select" value={newLang} onChange={(e) => setNewLang(e.target.value)}>
          <option value="english">English</option>
          <option value="hindi">Hindi</option>
          <option value="hinglish">Hinglish</option>
          <option value="tamil">Tamil</option>
        </select>
        <button type="submit" className="cc-btn cc-btn-primary" disabled={sending}>
          <Plus size={14} />
          Start AI Conversation
        </button>
      </form>

      <div className="cc-inbox">
        {/* Left: Conversation List */}
        <section className="cc-card">
          <div className="cc-card-head">
            <h2 className="cc-card-title">Threads ({conversations.length})</h2>
          </div>
          {loading ? (
            <div className="cc-empty">Loading…</div>
          ) : conversations.length === 0 ? (
            <div className="cc-empty">No conversations yet.</div>
          ) : (
            <div style={{ display: 'grid', gap: 8 }}>
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => loadDetail(conv.id)}
                  className={`cc-conv-item${selected?.id === conv.id ? ' active' : ''}`}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                    <strong>{conv.awb || `#${conv.id}`}</strong>
                    <span className={tone(conv.conversation_status)}>
                      {conv.conversation_status.replaceAll('_', ' ')}
                    </span>
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 6 }}>
                    #{conv.id} · {conv.detected_language} · {conv.resolution_type || 'pending'}
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Middle: WhatsApp-Style Chat Panel */}
        <section className="cc-card">
          {!selected ? (
            <div className="cc-empty">
              Select a conversation from the left panel to view messages and controls.
            </div>
          ) : detailLoading ? (
            <div className="cc-empty">Loading conversation…</div>
          ) : (
            <>
              <div className="cc-card-head" style={{ paddingBottom: 12, borderBottom: '1px solid var(--border)' }}>
                <div>
                  <h2 className="cc-card-title">
                    Conversation #{selected.id} {selected.awb ? `· ${selected.awb}` : ''}
                  </h2>
                  <p className="cc-card-sub">
                    Language: {selected.detected_language} · Resolution: {selected.resolution_type || 'pending'}
                  </p>
                </div>
                <div className="cc-actions">
                  {selected.conversation_status === 'human_takeover' ? (
                    <button className="cc-btn" onClick={handleHandback}>
                      <RotateCcw size={14} /> Hand Back to AI
                    </button>
                  ) : selected.conversation_status !== 'closed' ? (
                    <button className="cc-btn cc-btn-danger" onClick={handleTakeover}>
                      <UserCheck size={14} /> Human Takeover
                    </button>
                  ) : null}
                </div>
              </div>

              <div
                className={`cc-alert ${selected.conversation_status === 'human_takeover' ? 'amber' : 'teal'}`}
                style={{ padding: '8px 12px', marginBottom: 12 }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Bot size={15} />
                  {selected.conversation_status === 'closed'
                    ? 'Conversation closed.'
                    : selected.conversation_status === 'human_takeover'
                    ? 'Human takeover active — automated Gemini AI replies are paused.'
                    : 'Automated Gemini AI agent is actively handling this conversation.'}
                </span>
              </div>

              <div className="cc-chat-box">
                {(selected.messages || []).map((msg) => {
                  const role =
                    msg.sender_type === 'customer'
                      ? 'customer'
                      : msg.sender_type === 'human'
                      ? 'human'
                      : 'agent'
                  const label =
                    role === 'customer' ? 'CUSTOMER' : role === 'human' ? 'OPERATOR' : 'AI AGENT'
                  return (
                    <div key={msg.id} className={`cc-bubble ${role}`}>
                      <div className="cc-bubble-meta">
                        <strong>{label}</strong>
                        <span>
                          {msg.language} · {new Date(msg.created_at).toLocaleTimeString()}
                        </span>
                      </div>
                      <div>{msg.message_text}</div>
                    </div>
                  )
                })}
              </div>

              {selected.conversation_status !== 'closed' && (
                <form onSubmit={handleCustomerReply} style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                  <input
                    className="cc-input"
                    style={{ flex: 1 }}
                    placeholder="Simulate customer message…"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                  />
                  <button type="submit" className="cc-btn cc-btn-primary" disabled={sending}>
                    <Send size={14} /> Send
                  </button>
                </form>
              )}

              {selected.conversation_status === 'human_takeover' && (
                <form onSubmit={handleOperatorSend} style={{ display: 'flex', gap: 8, marginTop: 10 }}>
                  <input
                    className="cc-input"
                    style={{ flex: 1 }}
                    placeholder="Send operator reply…"
                    value={operatorText}
                    onChange={(e) => setOperatorText(e.target.value)}
                  />
                  <button type="submit" className="cc-btn" disabled={sending}>
                    <Send size={14} /> Operator Reply
                  </button>
                </form>
              )}
            </>
          )}
        </section>

        {/* Right: Details & Actions Panel */}
        <section className="cc-card">
          <div className="cc-card-head">
            <h2 className="cc-card-title">
              <ShieldCheck size={16} color="#10b981" />
              Case Details
            </h2>
          </div>
          {!selected ? (
            <div className="cc-empty">No conversation selected.</div>
          ) : (
            <>
              <dl style={{ margin: '0 0 16px' }}>
                <div className="cc-kv">
                  <dt>Status</dt>
                  <dd>
                    <span className={tone(selected.conversation_status)}>
                      {selected.conversation_status.replaceAll('_', ' ')}
                    </span>
                  </dd>
                </div>
                <div className="cc-kv">
                  <dt>Language</dt>
                  <dd>{selected.detected_language}</dd>
                </div>
                <div className="cc-kv">
                  <dt>Resolution</dt>
                  <dd>{selected.resolution_type || 'pending'}</dd>
                </div>
                <div className="cc-kv">
                  <dt>Shipment ID</dt>
                  <dd>#{selected.shipment_id}</dd>
                </div>
              </dl>

              <div className="cc-card-title" style={{ fontSize: 13, marginBottom: 10 }}>
                Agent Actions & Write-Backs
              </div>
              {(selected.agent_actions || []).length === 0 ? (
                <div className="cc-card-sub">No actions recorded yet.</div>
              ) : (
                <div style={{ display: 'grid', gap: 8 }}>
                  {selected.agent_actions.map((act) => (
                    <div
                      key={act.id}
                      style={{
                        padding: 10,
                        borderRadius: 8,
                        border: '1px solid var(--border)',
                        background: 'var(--bg-input)',
                        fontSize: 12,
                      }}
                    >
                      <div style={{ fontWeight: 600, marginBottom: 6 }}>{act.action_type}</div>
                      <span className={tone(act.action_status)}>
                        {act.action_status === 'simulated_local_sample'
                          ? 'SIMULATED — LOCAL SAMPLE'
                          : act.action_status.replaceAll('_', ' ')}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  )
}
