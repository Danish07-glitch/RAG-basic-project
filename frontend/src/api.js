// Thin wrapper around the Django API. Vite proxies /api to http://127.0.0.1:8000.

function describeError(data, status) {
  if (data?.detail) return data.detail
  const fields = Object.entries(data || {})
  if (fields.length) {
    return fields.map(([field, messages]) => `${field}: ${[].concat(messages).join(' ')}`).join(' ')
  }
  return `The server answered with status ${status}. Check that Django is running on port 8000.`
}

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(`/api${path}`, options)
  } catch {
    throw new Error('Could not reach the server. Start Django with: python manage.py runserver')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(describeError(data, response.status))
  return data
}

export const api = {
  health: () => request('/health/'),

  listDocuments: () => request('/documents/'),

  getDocument: (id) => request(`/documents/${id}/`),

  deleteDocument: (id) => request(`/documents/${id}/`, { method: 'DELETE' }),

  uploadDocument: (file, chunkSize, chunkOverlap) => {
    const form = new FormData()
    form.append('file', file)
    form.append('chunk_size', chunkSize)
    form.append('chunk_overlap', chunkOverlap)
    return request('/documents/', { method: 'POST', body: form })
  },

  search: (params) =>
    request('/search/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    }),
}
