import { useState } from 'react'
import Highlight from './Highlight.jsx'

const LONG_CHUNK = 480

function RankShift({ rank, before }) {
  if (before == null) return null
  const moved = before - rank
  if (moved === 0) {
    return <span className="shift shift-same">Kept #{before} after reranking</span>
  }
  const up = moved > 0
  return (
    <span className={`shift ${up ? 'shift-up' : 'shift-down'}`}>
      <span aria-hidden="true">{up ? '▲' : '▼'}</span> {up ? 'Up' : 'Down'} {Math.abs(moved)}, was #{before}
    </span>
  )
}

export default function ResultItem({ result, query, fileUrl }) {
  const [expanded, setExpanded] = useState(false)
  const isLong = result.content.length > LONG_CHUNK
  const source = `${result.document_title}, page ${result.page}`

  return (
    <li className="result">
      <span className="result-rank" aria-label={`Rank ${result.rank}`}>
        {result.rank}
      </span>
      <div className="result-body">
        <div className="result-head">
          {fileUrl ? (
            <a href={`${fileUrl}#page=${result.page}`} target="_blank" rel="noreferrer">
              {source}
            </a>
          ) : (
            <span>{source}</span>
          )}
          <RankShift rank={result.rank} before={result.rank_before_rerank} />
          {result.rerank_score != null && (
            <span
              className="score"
              title="Cross-encoder relevance score. Higher means more relevant. It is not a probability, so compare it only within one search."
            >
              Relevance {result.rerank_score.toFixed(2)}
            </span>
          )}
        </div>
        <p className={`chunk-text${isLong && !expanded ? ' is-clamped' : ''}`}>
          <Highlight text={result.content} query={query} />
        </p>
        {isLong && (
          <button type="button" className="button-text" onClick={() => setExpanded(!expanded)} aria-expanded={expanded}>
            {expanded ? 'Show less' : 'Show the whole chunk'}
          </button>
        )}
      </div>
    </li>
  )
}
