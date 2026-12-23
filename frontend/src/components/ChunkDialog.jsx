import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

// How many characters at the start of a chunk repeat the end of the previous one.
// start_index is the chunk's offset within its page, so overlap only exists on the same page.
function overlapWithPrevious(previous, chunk) {
  if (!previous || previous.page !== chunk.page) return 0
  if (previous.start_index == null || chunk.start_index == null) return 0
  return Math.max(0, previous.start_index + previous.char_count - chunk.start_index)
}

export default function ChunkDialog({ documentId, onClose }) {
  const dialogRef = useRef(null)
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog.open) dialog.showModal()
  }, [])

  useEffect(() => {
    api.getDocument(documentId).then(setDoc).catch((err) => setError(err.message))
  }, [documentId])

  const overlapTotal = doc ? doc.chunks.filter((c, i) => overlapWithPrevious(doc.chunks[i - 1], c) > 0).length : 0

  return (
    <dialog
      ref={dialogRef}
      className="chunk-dialog"
      aria-labelledby="chunk-dialog-title"
      onClose={onClose}
      onClick={(e) => {
        // A click on the backdrop lands on the <dialog> element itself.
        if (e.target === dialogRef.current) dialogRef.current.close()
      }}
    >
      <header className="chunk-dialog-head">
        <div>
          <h2 id="chunk-dialog-title">{doc ? doc.title : 'Loading chunks…'}</h2>
          {doc && (
            <p>
              {doc.num_pages} pages split into {doc.num_chunks} chunks, using a chunk size of {doc.chunk_size} and an
              overlap of {doc.chunk_overlap} characters.
            </p>
          )}
        </div>
        <button type="button" className="button-secondary" onClick={() => dialogRef.current.close()}>
          Close
        </button>
      </header>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {doc && (
        <>
          <p className="legend">
            <mark className="overlap">Shaded text</mark> repeats the end of the previous chunk.{' '}
            {overlapTotal === 0 &&
              'No chunks overlap here: the splitter only repeats whole pieces (paragraphs, lines or words) that fit inside the overlap.'}
          </p>
          <ol className="chunk-list">
            {doc.chunks.map((chunk, i) => {
              const overlap = overlapWithPrevious(doc.chunks[i - 1], chunk)
              return (
                <li key={chunk.id}>
                  <p className="chunk-meta">
                    Chunk {chunk.index + 1}, page {chunk.page}, {chunk.char_count} characters
                  </p>
                  <p className="chunk-text">
                    {overlap > 0 && <mark className="overlap">{chunk.content.slice(0, overlap)}</mark>}
                    {chunk.content.slice(overlap)}
                  </p>
                </li>
              )
            })}
          </ol>
        </>
      )}
    </dialog>
  )
}
