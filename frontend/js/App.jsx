// Trois écrans : un simple état suffit, pas besoin de routeur
const PAGES = [
  { id: "chat", label: "Chat", component: () => <ChatPage /> },
  { id: "quiz", label: "Quiz", component: () => <QuizPage /> },
  { id: "courses", label: "Mes cours", component: () => <CoursesPage /> },
];

function App() {
  const [page, setPage] = React.useState("chat");
  const current = PAGES.find((p) => p.id === page);

  return (
    <div className="app">
      <header>
        <h1>Tuteur IA</h1>
        <nav>
          {PAGES.map((p) => (
            <button key={p.id} className={page === p.id ? "active" : ""} onClick={() => setPage(p.id)}>
              {p.label}
            </button>
          ))}
        </nav>
      </header>
      <main>{current.component()}</main>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
