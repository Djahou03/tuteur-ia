const LETTERS = ["A", "B", "C", "D"];

function QuizSetup({ documents, onStart, loading, error }) {
  const ready = documents.filter((d) => d.status === "ready");
  const [documentId, setDocumentId] = React.useState("");
  const [count, setCount] = React.useState(5);
  const [topic, setTopic] = React.useState("");

  // Premier cours sélectionné par défaut, une fois la liste chargée
  React.useEffect(() => {
    if (!documentId && ready.length) setDocumentId(String(ready[0].id));
  }, [documents]);

  function submit(event) {
    event.preventDefault();
    if (documentId) onStart(Number(documentId), count, topic.trim());
  }

  if (ready.length === 0) {
    return <div className="card"><p className="empty">Aucun cours indexé. Les cours s'importent depuis « Mes cours ».</p></div>;
  }

  return (
    <form className="card upload" onSubmit={submit}>
      <h2>Nouveau quiz</h2>
      <label>
        Cours
        <select value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
          {ready.map((d) => <option key={d.id} value={d.id}>{d.subject} · {d.title}</option>)}
        </select>
      </label>
      <label>
        Nombre de questions
        <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
          {[3, 5, 10].map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <label>
        Thème (facultatif)
        <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="ex. chemin critique, modèle en V" />
      </label>
      <button type="submit" disabled={loading}>{loading ? "Génération…" : "Générer le quiz"}</button>
      {loading && <div className="hint">Chaque question demande quelques secondes au modèle.</div>}
      {error && <div className="error">{error}</div>}
    </form>
  );
}

function QuizQuestion({ index, item, choice, onChoose, corrected }) {
  const isRight = choice === item.answer;
  return (
    <div className={`card question ${corrected ? (isRight ? "right" : "wrong") : ""}`}>
      <div className="question-head">
        <span className="question-n">{index + 1}</span>
        <span>{item.question}</span>
      </div>
      <div className="options">
        {item.options.map((option, i) => {
          // Après correction : bonne réponse en vert, mauvais choix en rouge
          let state = "";
          if (corrected && i === item.answer) state = "correct";
          else if (corrected && i === choice) state = "chosen-wrong";
          else if (!corrected && i === choice) state = "chosen";
          return (
            <button key={i} type="button" className={`option ${state}`}
                    disabled={corrected} onClick={() => onChoose(i)}>
              <span className="letter">{LETTERS[i]}</span>{option}
            </button>
          );
        })}
      </div>
      {corrected && (
        <div className="explanation">
          {item.explanation} <span className="page-ref">({item.title}, page {item.page})</span>
        </div>
      )}
    </div>
  );
}

function QuizPage() {
  const [documents, setDocuments] = React.useState([]);
  const [questions, setQuestions] = React.useState(null);
  const [choices, setChoices] = React.useState({});
  const [corrected, setCorrected] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState(null);

  React.useEffect(() => {
    api.documents().then(setDocuments).catch((e) => setError(e.message));
  }, []);

  async function start(documentId, count, topic) {
    setLoading(true);
    setError(null);
    try {
      setQuestions(await api.quiz(documentId, count, topic));
      setChoices({});
      setCorrected(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  if (!questions) {
    return <QuizSetup documents={documents} onStart={start} loading={loading} error={error} />;
  }

  const answered = Object.keys(choices).length;
  const score = questions.filter((q, i) => choices[i] === q.answer).length;

  return (
    <div className="quiz">
      {questions.map((item, i) => (
        <QuizQuestion key={i} index={i} item={item} choice={choices[i]} corrected={corrected}
                      onChoose={(c) => setChoices({ ...choices, [i]: c })} />
      ))}

      <div className="quiz-footer">
        {corrected ? (
          <>
            <div className="score">Score : {score} / {questions.length}</div>
            <button onClick={() => setQuestions(null)}>Nouveau quiz</button>
          </>
        ) : (
          <>
            <span className="hint">{answered} / {questions.length} répondues</span>
            <button onClick={() => setCorrected(true)} disabled={answered < questions.length}>Corriger</button>
          </>
        )}
      </div>
    </div>
  );
}
