// Accès à l'API FastAPI. Par défaut, même origine que la page (c'est FastAPI qui la sert) ;
// window.API_URL, défini avant ce script, permet de viser une autre adresse.
const API_URL = window.API_URL || "";

async function request(path, options = {}) {
  const response = await fetch(API_URL + path, options);
  if (!response.ok) {
    let message = `Erreur ${response.status}`;
    try {
      // FastAPI renvoie ses erreurs sous la forme {"detail": ...}
      const body = await response.json();
      if (body.detail) message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch (_) { /* corps vide ou non JSON : le code HTTP suffira */ }
    throw new Error(message);
  }
  return response;
}

// EventSource ne gère que le GET : le flux du POST /chat est donc lu à la main.
// onEvent(nom, données) est appelé pour chaque événement reçu.
async function readSSE(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // Un morceau réseau peut couper un événement en deux : on ne traite
    // que les blocs complets, terminés par une ligne vide.
    let end;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);

      let event = "message";
      let data = "";
      for (const line of raw.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      onEvent(event, data ? JSON.parse(data) : {});
    }
  }
}

window.api = {
  async subjects() {
    return (await request("/subjects")).json();
  },

  async documents() {
    return (await request("/documents")).json();
  },

  async uploadDocument(file, subject, title) {
    const form = new FormData();
    form.append("file", file);
    form.append("subject", subject);
    if (title) form.append("title", title);
    return (await request("/documents", { method: "POST", body: form })).json();
  },

  // Questions avec propositions, indice de la bonne réponse, explication et page source
  async quiz(documentId, nQuestions, topic) {
    const response = await request("/quiz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document_id: documentId, n_questions: nQuestions, topic: topic || null }),
    });
    return (await response.json()).questions;
  },

  // onToken reçoit le texte au fil de la génération, onSources la liste des sources à la fin
  async chat(question, subject, { onToken, onSources }) {
    const response = await request("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, subject: subject || null }),
    });
    await readSSE(response, (event, data) => {
      if (event === "token") onToken(data.text);
      else if (event === "sources") onSources(data.sources);
      else if (event === "error") throw new Error(data.message);
    });
  },
};
