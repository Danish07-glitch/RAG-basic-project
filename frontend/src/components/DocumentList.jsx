export default function DocumentList({ documents, onOpen, onDelete }) {
  return (
    <section className="documents" aria-labelledby="documents-heading">
      <h2 id="documents-heading">Your PDFs</h2>
      {documents.length === 0 ? (
        <p className="empty-note">No PDFs yet. Add one above and it will be split and indexed for search.</p>
      ) : (
        <ul className="document-list">
          {documents.map((doc) => (
            <li key={doc.id}>
              <div className="document-info">
                <span className="document-title" title={doc.title}>
                  {doc.title}
                </span>
                <span className="document-meta">
                  {doc.num_pages} {doc.num_pages === 1 ? 'page' : 'pages'}, {doc.num_chunks} chunks of up to{' '}
                  {doc.chunk_size} characters
                </span>
              </div>
              <div className="document-actions">
                <button type="button" className="button-text" onClick={() => onOpen(doc.id)}>
                  View chunks
                </button>
                <button
                  type="button"
                  className="button-text button-danger"
                  onClick={() => onDelete(doc)}
                  aria-label={`Delete ${doc.title}`}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
