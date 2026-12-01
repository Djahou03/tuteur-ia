const STORAGE_KEY = "tuteur.conversation";

// La conversation survit au rechargement de la page (stockage local du navigateur)
function loadConversation() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
  } catch (_) {
    return [];
  }
}

function Message({ message }) {
  const [highlighted, setHighlighted] = React.useState(null);

  if (message.role === "user") {
    return <div className="message user">{message.content}</div>;
  }
  return (
    <div className="message assistant">
      {message.content
        ? <AnswerText text={message.content} onCite={setHighlighted} />
        : <div className="thinking">Recherche dans les cours…</div>}
      {message.error && <div className="error">{message.error}</div>}
      <SourceList sources={message.sources} highlighted={highlighted} />
    </div>
  );
}

function ChatPage() {
  const [messages, setMessages] = React.useState(loadConversation);
  const [question, setQuestion] = React.useState("");
  const [subject, setSubject] = React.useState("");
  const [subjects, setSubjects] = React.useState([]);
  const [loading, setLoading] = React.useState(false);
  const bottomRef = React.useRef(null);

  React.useEffect(() => {
    // Sans matières (API injoignable, base vide), le filtre se limite à « Toutes »
    api.subjects().then(setSubjects).catch(() => setSubjects([]));
  }, []);

  React.useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Met à jour la réponse en cours, toujours le dernier message de la liste.
  // La forme fonctionnelle de setMessages évite de travailler sur un état périmé
  // quand les morceaux arrivent très vite.
  function updateLast(change) {
    setMessages((previous) => {
      const copy = [...previous];
      copy[copy.length - 1] = { ...copy[copy.length - 1], ...change(copy[copy.length - 1]) };
      return copy;
    });
  }

  async function send(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;

    setQuestion("");
    setLoading(true);
    // Message vide pour l'assistant : il se remplit au fil du streaming
    setMessages((previous) => [
      ...previous,
      { role: "user", content: text },
      { role: "assistant", content: "", sources: [] },
    ]);

    try {
      await api.chat(text, subject, {
        onToken: (token) => updateLast((last) => ({ content: last.content + token })),
        onSources: (sources) => updateLast(() => ({ sources })),
      });
    } catch (error) {
      updateLast(() => ({ error: `Impossible d'obtenir une réponse : ${error.message}` }));
    } finally {
      setLoading(false);
    }
  }

  function clear() {
    setMessages([]);
  }

  return (
    <div className="chat">
      <div className="toolbar">
        <label>
          Matière{" "}
          <select value={subject} onChange={(e) => setSubject(e.target.value)}>
            <option value="">Toutes</option>
            {subjects.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        {messages.length > 0 && <button className="link" onClick={clear}>Nouvelle conversation</button>}
      </div>

      <div className="messages">
        {messages.length === 0 && (
          <div className="empty">
            Une question sur les cours, par exemple :
            <em> « Comment fonctionne la descente de gradient ? »</em>
          </div>
        )}
        {messages.map((m, i) => <Message key={i} message={m} />)}
        <div ref={bottomRef} />
      </div>

      <form className="composer" onSubmit={send}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Question sur le cours…"
          disabled={loading}
          autoFocus
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? "…" : "Envoyer"}
        </button>
      </form>
    </div>
  );
}
