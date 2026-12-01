const STATUS_LABELS = { pending: "Indexation…", ready: "Prêt", error: "Erreur" };

function CoursesPage() {
  const [documents, setDocuments] = React.useState([]);
  const [file, setFile] = React.useState(null);
  const [subject, setSubject] = React.useState("");
  const [message, setMessage] = React.useState(null);
  const [sending, setSending] = React.useState(false);
  const fileInput = React.useRef(null);

  function refresh() {
    api.documents().then(setDocuments).catch((e) => setMessage({ type: "error", text: e.message }));
  }

  React.useEffect(refresh, []);

  // L'indexation tourne côté serveur : la liste est relue toutes les 2 s
  // tant qu'un document est encore « pending », puis le minuteur s'arrête.
  React.useEffect(() => {
    if (!documents.some((d) => d.status === "pending")) return;
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [documents]);

  async function upload(event) {
    event.preventDefault();
    if (!file) return setMessage({ type: "error", text: "Aucun fichier PDF sélectionné." });
    if (!subject.trim()) return setMessage({ type: "error", text: "Matière manquante." });

    setSending(true);
    setMessage(null);
    try {
      await api.uploadDocument(file, subject.trim());
      setMessage({ type: "ok", text: `« ${file.name} » importé, indexation en cours.` });
      setFile(null);
      fileInput.current.value = "";  // l'état React ne vide pas un champ fichier
      refresh();
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setSending(false);
    }
  }

  // Matières déjà utilisées, proposées en suggestion dans le champ de saisie
  const subjects = [...new Set(documents.map((d) => d.subject))];

  return (
    <div className="courses">
      <form className="card upload" onSubmit={upload}>
        <h2>Importer un cours</h2>
        <label>
          Fichier PDF
          <input ref={fileInput} type="file" accept=".pdf" onChange={(e) => setFile(e.target.files[0] || null)} />
        </label>
        <label>
          Matière
          <input list="subjects" value={subject} onChange={(e) => setSubject(e.target.value)}
                 placeholder="ex. deep_learning" />
          <datalist id="subjects">{subjects.map((s) => <option key={s} value={s} />)}</datalist>
        </label>
        <button type="submit" disabled={sending}>{sending ? "Envoi…" : "Importer"}</button>
        {message && <div className={message.type === "error" ? "error" : "success"}>{message.text}</div>}
      </form>

      <div className="card">
        <h2>Mes cours</h2>
        {documents.length === 0 ? (
          <p className="empty">Aucun cours pour l'instant.</p>
        ) : (
          <table>
            <thead>
              <tr><th>Matière</th><th>Titre</th><th>Pages</th><th>Passages</th><th>Statut</th></tr>
            </thead>
            <tbody>
              {documents.map((d) => (
                <tr key={d.id}>
                  <td>{d.subject}</td>
                  <td>{d.title}</td>
                  <td>{d.n_pages ?? "–"}</td>
                  <td>{d.n_chunks}</td>
                  <td>
                    <span className={`badge ${d.status}`}>{STATUS_LABELS[d.status] || d.status}</span>
                    {d.error && <div className="error small">{d.error}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
