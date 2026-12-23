import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

export default function UploadForm({ defaults, onUploaded }) {
  const [file, setFile] = useState(null)
  const [chunkSize, setChunkSize] = useState(1000)
  const [chunkOverlap, setChunkOverlap] = useState(200)
  const [dragging, setDragging] = useState(false)
  const [status, setStatus] = useState({ state: 'idle', message: '' })
  const inputRef = useRef(null)

  // Take the server's defaults once they arrive.
  useEffect(() => {
    if (defaults) {
      setChunkSize(defaults.chunk_size)
      setChunkOverlap(defaults.chunk_overlap)
    }
  }, [defaults?.chunk_size, defaults?.chunk_overlap])

  function pickFile(candidate) {
    if (!candidate) return
    if (!candidate.name.toLowerCase().endsWith('.pdf')) {
      setStatus({ state: 'error', message: `${candidate.name} is not a PDF. Choose a .pdf file.` })
      return
    }
    setFile(candidate)
    setStatus({ state: 'idle', message: '' })
  }

  function handleDrop(event) {
    event.preventDefault()
    setDragging(false)
    pickFile(event.dataTransfer.files[0])
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (!file) return
    setStatus({
      state: 'working',
      message: 'Reading, splitting and embedding. The first upload also downloads the embedding model, so it can take a minute.',
    })
    try {
      const doc = await api.uploadDocument(file, chunkSize, chunkOverlap)
      setStatus({
        state: 'done',
        message: `Added ${doc.title}: ${doc.num_pages} pages split into ${doc.num_chunks} chunks.`,
      })
      setFile(null)
      inputRef.current.value = ''
      onUploaded()
    } catch (err) {
      setStatus({ state: 'error', message: err.message })
    }
  }

  const working = status.state === 'working'

  return (
    <form className="upload" onSubmit={handleSubmit} aria-labelledby="upload-heading">
      <h2 id="upload-heading">Add a PDF</h2>

      <label
        className={`dropzone${dragging ? ' is-dragging' : ''}${file ? ' has-file' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          className="visually-hidden"
          onChange={(e) => pickFile(e.target.files[0])}
          disabled={working}
        />
        {file ? (
          <>
            <span className="dropzone-file">{file.name}</span>
            <span className="dropzone-hint">{(file.size / 1024 / 1024).toFixed(1)} MB. Click to choose a different file.</span>
          </>
        ) : (
          <>
            <span className="dropzone-title">Drop a PDF here or click to choose one</span>
            <span className="dropzone-hint">Text PDFs up to 25 MB. Scanned pages need OCR first.</span>
          </>
        )}
      </label>

      <div className="split-settings">
        <label>
          <span>Chunk size</span>
          <input
            type="number"
            min="100"
            max="4000"
            step="100"
            value={chunkSize}
            onChange={(e) => setChunkSize(Number(e.target.value))}
            disabled={working}
          />
        </label>
        <label>
          <span>Overlap</span>
          <input
            type="number"
            min="0"
            max="1000"
            step="50"
            value={chunkOverlap}
            onChange={(e) => setChunkOverlap(Number(e.target.value))}
            disabled={working}
          />
        </label>
      </div>
      <p className="field-help">
        Both in characters. Overlap repeats the end of one chunk at the start of the next, so text cut at a
        boundary still appears whole in one of them.
      </p>

      <button type="submit" className="button-primary" disabled={!file || working}>
        {working ? 'Splitting and indexing…' : 'Split and index PDF'}
      </button>

      {status.message && (
        <p className={`status status-${status.state}`} role={status.state === 'error' ? 'alert' : 'status'}>
          {status.message}
        </p>
      )}
    </form>
  )
}
