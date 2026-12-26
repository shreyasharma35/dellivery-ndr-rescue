const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '')

async function request(path, options = {}) {
  const url = `${API_BASE_URL}${path}`
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const message = data?.detail || `Request failed (HTTP ${response.status})`
    const err = new Error(message)
    err.status = response.status
    err.data = data
    throw err
  }
  return data
}

export const api = {
  baseUrl: API_BASE_URL,

  // Health & Status
  getHealth: () => request('/api/health'),
  getDbStatus: () => request('/api/db/status'),
  getTmsStatus: () => request('/api/tms/status'),
  getAgentStatus: () => request('/api/agent/status'),

  // Analytics
  getAnalyticsOverview: () => request('/api/analytics/overview'),

  // Shipments & Timeline
  getShipments: ({
    page = 1,
    perPage = 20,
    status = '',
    view = '',
    paymentMode = '',
    ndrReason = '',
    dataSource = '',
    search = '',
  } = {}) => {
    const params = new URLSearchParams({ page: String(page), per_page: String(perPage) })
    if (status) params.set('status', status)
    if (view && view !== 'all') params.set('view', view)
    if (paymentMode) params.set('payment_mode', paymentMode)
    if (ndrReason) params.set('ndr_reason', ndrReason)
    if (dataSource) params.set('data_source', dataSource)
    if (search) params.set('search', search)
    return request(`/api/shipments?${params.toString()}`)
  },
  getShipmentFull: (awb) => request(`/api/shipments/${encodeURIComponent(awb)}/full`),
  getShipmentTimeline: (awb) => request(`/api/shipments/${encodeURIComponent(awb)}/timeline`),

  // Conversations & AI Agent
  getConversations: ({ page = 1, perPage = 20, status = '', awb = '' } = {}) => {
    const params = new URLSearchParams({ page: String(page), per_page: String(perPage) })
    if (status) params.set('status', status)
    if (awb) params.set('awb', awb)
    return request(`/api/conversations?${params.toString()}`)
  },
  getConversationDetail: (id) => request(`/api/conversations/${id}`),
  startConversation: ({ awb, preferredLanguage, source = 'auto' }) =>
    request('/api/conversations/start', {
      method: 'POST',
      body: JSON.stringify({
        awb,
        preferred_language: preferredLanguage || null,
        source,
      }),
    }),
  sendCustomerMessage: (id, text) =>
    request(`/api/conversations/${id}/messages`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  // Human Takeover & Hand-back
  takeoverConversation: (id, operatorName = 'Operations Operator', note = '') =>
    request(`/api/conversations/${id}/takeover`, {
      method: 'POST',
      body: JSON.stringify({ operator_name: operatorName, note: note || null }),
    }),
  handbackConversation: (id, operatorName = 'Operations Operator') =>
    request(`/api/conversations/${id}/handback`, {
      method: 'POST',
      body: JSON.stringify({ operator_name: operatorName }),
    }),
  sendOperatorMessage: (id, text, operatorName = 'Operations Operator') =>
    request(`/api/conversations/${id}/operator-message`, {
      method: 'POST',
      body: JSON.stringify({ text, operator_name: operatorName }),
    }),

  // Sample mode helper (disabled on backend unless TMS_SAMPLE_MODE=true)
  seedSampleData: () => request('/api/sample/seed', { method: 'POST' }),
}
