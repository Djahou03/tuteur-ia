// Texte de la réponse, où chaque [n] devient une pastille qui ouvre la source n
function AnswerText({ text, onCite }) {
  // Le groupe capturant dans le split conserve les [n] dans le tableau obtenu
  const parts = text.split(/(\[\d+\])/g);
  return (
    <div className="answer-text">
      {parts.map((part, i) => {
        const match = part.match(/^\[(\d+)\]$/);
        if (!match) return <React.Fragment key={i}>{part}</React.Fragment>;
        const n = Number(match[1]);
        return (
          <button key={i} className="cite" onClick={() => onCite(n)} title={`Voir la source ${n}`}>
            {n}
          </button>
        );
      })}
    </div>
  );
}

// Sources affichées sous la réponse ; celle qui vient d'être citée est ouverte et surlignée
function SourceList({ sources, highlighted }) {
  if (!sources || sources.length === 0) return null;
  return (
    <div className="sources">
      <div className="sources-title">Sources</div>
      {sources.map((s) => (
        <details key={s.n} className={`source ${highlighted === s.n ? "highlight" : ""}`} open={highlighted === s.n}>
          <summary>
            <span className="source-n">{s.n}</span>
            {s.title} · {s.subject} · page {s.page}
          </summary>
          {/* L'API tronque les extraits à 300 caractères */}
          <p className="excerpt">{s.excerpt}{s.excerpt.length >= 300 ? "…" : ""}</p>
        </details>
      ))}
    </div>
  );
}
