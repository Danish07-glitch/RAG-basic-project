import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api.js'
import UploadForm from './components/UploadForm.jsx'
import DocumentList from './components/DocumentList.jsx'
import SearchPanel from './components/SearchPanel.jsx'
import ChunkDialog from './components/ChunkDialog.jsx'

export default function App() {
  const [documents, setDocuments] = useState([])
  const [health, setHealth] = useState(null)
  const [error, setError] = useState('')
  const [openDocumentId, setOpenDocumentId] = useState(null)

  const refresh = useCallback(async () => {
    try {
      const [docs, status] = await Promise.all([api.listDocuments(), api.health()])
      setDocuments(docs)
      setHealth(status)
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  const documentsById = useMemo(
    () => Object.fromEntries(documents.map((doc) => [doc.id, doc])),
    [documents],
  )
  const totalChunks = documents.reduce((sum, doc) => sum + doc.num_chunks, 0)

  async function handleDelete(doc) {
    if (!window.confirm(`Delete "${doc.title}" and its ${doc.num_chunks} chunks? This can't be undone.`)) return
    try {
      await api.deleteDocument(doc.id)
      await refresh()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="app">
      <aside className="library">
        <header className="brand">
          <h1>PDF Search</h1>
          <p>Split PDFs into chunks, then find passages with keyword, semantic or hybrid search.</p>
        </header>

        <UploadForm defaults={health?.defaults} onUploaded={refresh} />

        <DocumentList documents={documents} onOpen={setOpenDocumentId} onDelete={handleDelete} />

        {health && (
          <dl className="models">
            <div>
              <dt>Embeddings</dt>
              <dd>{health.embedding_model.split('/').pop()}</dd>
            </div>
            <div>
              <dt>Reranker</dt>
              <dd>{health.rerank_model.split('/').pop()}</dd>
            </div>
          </dl>
        )}
      </aside>

      <main className="workspace">
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        <SearchPanel
          documentCount={documents.length}
          totalChunks={totalChunks}
          documentsById={documentsById}
        />
      </main>

      {openDocumentId !== null && (
        <ChunkDialog documentId={openDocumentId} onClose={() => setOpenDocumentId(null)} />
      )}
    </div>
  )
}
