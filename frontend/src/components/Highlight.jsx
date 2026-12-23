// Marks the words of the query that appear in the text, matching whole words the
// way the BM25 tokenizer does, so you can see why a keyword result was found.

const STOP_WORDS = new Set(
  'the and for with what how why does are you your that this from into about have has was were can not but its which when who'.split(' '),
)

function queryTerms(query) {
  const words = query.toLowerCase().match(/\w+/g) || []
  return [...new Set(words.filter((w) => w.length > 2 && !STOP_WORDS.has(w)))]
}

const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

export default function Highlight({ text, query }) {
  const terms = queryTerms(query)
  if (terms.length === 0) return text

  const pattern = new RegExp(`\\b(${terms.map(escapeRegExp).join('|')})\\b`, 'gi')
  // split() with a capturing group puts the matched words at the odd indexes.
  return text.split(pattern).map((part, i) => (i % 2 === 1 ? <mark key={i}>{part}</mark> : part))
}
