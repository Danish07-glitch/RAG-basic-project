import { useEffect, useState } from 'react'
import { api } from '../api.js'
import ResultItem from './ResultItem.jsx'

const MODES = [
  { id: 'keyword', label: 'Keyword', hint: 'BM25 ranks chunks that share your exact words.' },
  { id: 'semantic', label: 'Semantic', hint: 'Embeddings rank chunks by meaning, even when the words differ.' },
  { id: 'hybrid', label: 'Hybrid', hint: 'Runs both and merges the two rankings.' },
]

function pipelineSteps({ mode, rerank, topK, fetchK }) {
  const steps = []
  if (mode === 'keyword') steps.push(`Keyword search (BM25) finds ${fetchK} candidates`)
  if (mode === 'semantic') steps.push(`Semantic search (FAISS) finds ${fetchK} candidates`)
  if (mode === 'hybrid') {
    steps.push(`Keyword (BM25) and semantic (FAISS) search each find ${fetchK} candidates`)
    steps.push('Reciprocal rank fusion merges the two lists')
  }
  if (rerank) steps.push('A cross-encoder rereads each candidate with your question and reorders them')
  steps.push(`You see the top ${topK}`)
  return steps
}

export default function SearchPanel({ documentCount, totalChunks, documentsById }) {
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState('hybrid')
  const [rerank, setRerank] = useState(true)
  const [topK, setTopK] = useState(5)
  const [fetchK, setFetchK] = useState(20)
  const [keywordWeight, setKeywordWeight] = useState(0.5)
  const [response, setResponse] = useState(null)
  const [loading, setLoading] = useState(false)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState('')

  // If a search takes a while, say why (the first reranked search downloads a model).
  useEffect(() => {
    if (!loading) return undefined
    const timer = setTimeout(() => setSlow(true), 2500)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [loading])

  async function handleSubmit(event) {
    event.preventDefault()
    if (!query.trim()) return
    setLoading(true)
    setError('')
    try {
      const data = await api.search({
        query: query.trim(),
        mode,
        rerank,
        top_k: topK,
        fetch_k: fetchK,
        keyword_weight: keywordWeight,
      })
      setResponse(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const noDocuments = documentCount === 0
  const keywordPercent = Math.round(keywordWeight * 100)

  return (
    <section className="search" aria-labelledby="search-heading">
      <h2 id="search-heading" className="visually-hidden">
        Search
      </h2>

      <form onSubmit={handleSubmit} className="search-form">
        <div className="query-row">
          <label htmlFor="query" className="visually-hidden">
            Question or keywords
          </label>
          <input
            id="query"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={noDocuments ? 'Add a PDF to start searching' : `Ask a question about your ${totalChunks} chunks`}
            disabled={noDocuments}
            maxLength={500}
            autoComplete="off"
          />
          <button type="submit" className="button-primary" disabled={noDocuments || loading || !query.trim()}>
            {loading ? 'Searching…' : 'Search'}
          </button>
        </div>

        <div className="controls">
          <fieldset className="segmented">
            <legend className="visually-hidden">Search mode</legend>
            {MODES.map((m) => (
              <label key={m.id} title={m.hint}>
                <input
                  type="radio"
                  name="mode"
                  value={m.id}
                  checked={mode === m.id}
                  onChange={() => setMode(m.id)}
                />
                <span>{m.label}</span>
              </label>
            ))}
          </fieldset>

          <label className="checkbox">
            <input type="checkbox" checked={rerank} onChange={(e) => setRerank(e.target.checked)} />
            <span>Rerank results</span>
          </label>

          <label className="inline-field">
            <span>Show</span>
            <select value={topK} onChange={(e) => setTopK(Number(e.target.value))}>
              {[3, 5, 10, 20].map((n) => (
                <option key={n} value={n} disabled={n > fetchK}>
                  {n}
                </option>
              ))}
            </select>
          </label>

          <label className="inline-field">
            <span>Candidates</span>
            <input
              type="number"
              min={topK}
              max="100"
              value={fetchK}
              onChange={(e) => setFetchK(Number(e.target.value))}
            />
          </label>
        </div>

        <p className="mode-hint">{MODES.find((m) => m.id === mode).hint}</p>

        {mode === 'hybrid' && (
          <div className="weight">
            <label htmlFor="weight">
              Keyword {keywordPercent}%, semantic {100 - keywordPercent}%
            </label>
            <input
              id="weight"
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={keywordWeight}
              onChange={(e) => setKeywordWeight(Number(e.target.value))}
            />
          </div>
        )}

        <ol className="pipeline" aria-label="What this search will do">
          {pipelineSteps({ mode, rerank, topK, fetchK }).map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      </form>

      <div className="results" aria-live="polite" aria-busy={loading}>
        {loading && <div className="progress" aria-hidden="true" />}
        {loading && slow && (
          <p className="status status-working">
            Still working. The first reranked search downloads the reranking model, which can take a minute.
          </p>
        )}
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}

        {!response && !loading && !error && (
          <p className="empty-note">
            {noDocuments
              ? 'Your results will appear here. Start by adding a PDF on the left.'
              : 'Try the same question in each mode to see how keyword, semantic and hybrid search differ.'}
          </p>
        )}

        {response && (
          <>
            <p className="results-summary">
              {response.results.length === 0
                ? 'No chunks matched.'
                : `${response.results.length} ${response.results.length === 1 ? 'chunk' : 'chunks'} for “${response.query}”`}{' '}
              <span>
                {MODES.find((m) => m.id === response.mode).label} search
                {response.rerank ? ' with reranking' : ''}, {response.took_ms} ms
              </span>
            </p>
            {response.results.length === 0 && response.mode === 'keyword' && (
              <p className="empty-note">Keyword search needs at least one word in common. Try semantic or hybrid.</p>
            )}
            <ol className="result-list">
              {response.results.map((result) => (
                <ResultItem
                  key={result.chunk_id}
                  result={result}
                  query={response.query}
                  fileUrl={documentsById[result.document_id]?.file_url}
                />
              ))}
            </ol>
          </>
        )}
      </div>
    </section>
  )
}
