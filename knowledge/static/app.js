const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[char]));
const api = async (path, options = {}) => {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" }, ...options
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || response.statusText);
  return data;
};
let currentView = "dashboard";
let activeProposal = null;
let currentKnowledge = [];

function toast(message) {
  const el = $("#toast"); el.textContent = message; el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3200);
}
async function updateSemanticReview(control) {
  control.disabled=true;
  try {
    const current=await api("/llm/settings");
    await api("/llm/settings",{method:"PUT",body:JSON.stringify({
      provider:current.provider,model:current.model,
      semantic_review_required:control.checked
    })});
    toast(control.checked?"La revue humaine est activée.":"La revue humaine est désactivée; seules les propositions sémantiques validées seront auto-publiées.");
  } catch(error) {
    control.checked=!control.checked;
    toast(error.message);
  } finally { control.disabled=false; }
}
function status(value) {
  return `<span class="status ${esc(value)}">${esc(value || "unknown")}</span>`;
}
function pageHead(title, subtitle, action = "") {
  return `<div class="page-head"><div><div class="eyebrow">Knowledge workspace</div><h1>${title}</h1><p>${subtitle}</p></div>${action}</div>`;
}
async function loadView(view = currentView) {
  currentView = view;
  $$(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.view === view));
  const titles = {dashboard:"Dashboard",sources:"Sources",studio:"Agent Studio",explorer:"Knowledge Explorer",chat:"Knowledge Chat",map:"Knowledge Map",review:"Review & Governance",monitoring:"Monitoring",llm:"Modèles & clés"};
  $("#page-title").textContent = titles[view] || "Dashboard";
  try {
    await ({dashboard:dashboardPage,sources:sourcesPage,studio:studioPage,explorer:explorerPage,chat:chatPage,map:mapPage,review:reviewPage,monitoring:monitoringPage,llm:llmPage}[view] || dashboardPage)();
  } catch (error) {
    $("#content").innerHTML = `<div class="empty-state"><div class="big">!</div><b>Impossible de charger cette vue</b><p>${esc(error.message)}</p><button class="btn" onclick="loadView()">Réessayer</button></div>`;
  }
}
async function dashboardPage() {
  const [data, sources, proposals, runs] = await Promise.all([
    api("/dashboard"), api("/sources"), api("/proposals?status=pending"), api("/runs?limit=5")
  ]);
  $("#source-count").textContent = data.sources;
  $("#proposal-count").textContent = data.pending_proposals;
  $("#footer-commit").textContent = `Bundle ${esc(data.bundle_commit.slice(0,8))}`;
  const cards = [
    ["Sources suivies",data.sources,"Dépôts et répertoires locaux","▤"],
    ["Documents indexés",data.documents,"Recherche lexicale locale","⌕"],
    ["Connaissances publiées",data.knowledge,"Bundles OKF dans Git","◈"],
    ["Propositions à revoir",data.pending_proposals,"Validation humaine requise","◉"]
  ];
  const activities = data.recent_events.length ? data.recent_events.map(event =>
    `<div class="activity-row"><span class="activity-dot"></span><div>${esc(event.kind.replaceAll("."," "))}<small>${esc(new Date(event.created_at).toLocaleString())}</small></div></div>`
  ).join("") : `<div class="muted">Aucune activité. Ajoutez une source locale pour commencer.</div>`;
  $("#content").innerHTML = `${pageHead("Knowledge Dashboard","Vue d’ensemble du référentiel local et de son activité.",'<button class="btn primary" data-action="add-source">＋ Ajouter une source</button>')}
    <div class="stats-grid">${cards.map(([label,value,foot,icon])=>`<div class="stat-card"><span class="stat-icon">${icon}</span><div class="stat-label">${label}</div><div class="stat-value">${value}</div><div class="stat-foot">${foot}</div></div>`).join("")}</div>
    <div class="dashboard-grid">
      <div class="panel"><div class="panel-head"><h2>Sources récentes</h2><button class="btn subtle" data-view="sources">Toutes les sources →</button></div>
       ${sources.length?`<table class="data-table"><thead><tr><th>Source</th><th>Documents</th><th>État</th></tr></thead><tbody>${sources.slice(0,5).map(s=>`<tr><td><span class="file-title">${esc(s.name)}</span><span class="subline">${esc(s.path)}</span></td><td>${s.documents}</td><td>${status(s.status)}</td></tr>`).join("")}</tbody></table>`:`<div class="empty-state"><div class="big">▤</div><b>Votre référentiel commence ici</b><p>Déclarez le dépôt parent ou un répertoire documentaire puis lancez une ingestion.</p><button class="btn primary" data-action="add-source">Ajouter une source</button></div>`}
      </div>
      <div class="panel"><div class="panel-head"><h2>À faire</h2><small>Gouvernance</small></div>
        <div class="activity"><div class="activity-row"><span class="activity-dot" style="background:var(--orange)"></span><div><b>${data.pending_proposals} proposition(s)</b><small>À valider avant publication dans le bundle</small></div></div>
        <div class="activity-row"><span class="activity-dot" style="background:var(--cyan)"></span><div><b>${runs.length} exécution(s) récente(s)</b><small>Dernière ingestion : ${esc(data.last_successful_ingestion ? new Date(data.last_successful_ingestion).toLocaleString() : "jamais")}</small></div></div></div>
        <div style="margin-top:19px" class="panel-head"><h2>Activité récente</h2><button class="btn subtle" data-view="monitoring">Journal →</button></div><div class="activity">${activities}</div>
      </div>
    </div>`;
}
async function sourcesPage() {
  const [sources,extractions,llm,github] = await Promise.all([api("/sources"),api("/extractions?limit=20"),api("/llm/settings"),api("/github/settings")]);
  $("#content").innerHTML = `${pageHead("Sources","Sources configurées en lecture seule; chaque synchronisation conserve l’index et sa provenance.",'<button class="btn primary" data-action="add-source">＋ Ajouter une source</button>')}
    <div class="notice info">Pour les dépôts GitHub privés, configurez une seule fois le PAT dans <button class="btn subtle" data-view="llm">Modèles &amp; clés</button>. Le token reste dans le trousseau système et sera réutilisé pour les sources GitHub. Les connecteurs distants lisent les ressources configurées. Une recherche de concept envoie le brief et ses réorientations à OpenAI uniquement après action explicite. Les pages JavaScript/authentifiées et SharePoint non configuré ne sont pas pris en charge.</div>
    <div class="panel" style="margin-bottom:14px"><div class="panel-head"><h2>Compiler la wiki sémantique</h2><label class="muted">Lot <select class="select" id="extract-limit" style="width:auto;padding:6px"><option value="5" selected>5 documents</option><option value="10">10 documents</option></select></label></div><div class="toolbar"><label class="muted">Profil <select class="select" id="extract-profile" style="width:auto"><option value="business">Métier &amp; produit</option><option value="technical">Technique &amp; architecture</option></select></label><span class="muted" id="extract-coverage">Couverture chargée à la sélection d’une source.</span></div><p class="muted">Regroupe plusieurs documents nouveaux ou modifiés, les compare aux pages wiki existantes et prépare des propositions de création ou mise à jour avec citations exactes vérifiées. Par lot : jusqu’à 10 documents × 12 000 caractères et 12 pages wiki de contexte. Les contenus sélectionnés seront envoyés à OpenAI.</p><label class="check-row"><input type="checkbox" id="semantic-review-required" ${llm.semantic_review_required?"checked":""}><span><b>Exiger une revue humaine</b><small>Activée par défaut. Si désactivée, seules les propositions du compilateur sémantique validées sont publiées automatiquement et journalisées.</small></span></label></div>
    ${sources.length?`<div class="table-wrap"><table class="data-table"><thead><tr><th>Source</th><th>Type</th><th>Documents</th><th>Dernière ingestion</th><th>État</th><th>Actions</th></tr></thead><tbody>${sources.map(s=>`<tr><td><span class="file-title">${esc(s.name)}</span><span class="subline">${esc(s.locator||s.path)}</span>${s.kind==="github"?`<span class="subline">${github.token_configured||s.github_credential_configured?"Accès GitHub configuré":"Un PAT est requis si le dépôt est privé"}</span>`:""}</td><td><span class="tag">${esc(s.kind)}</span></td><td>${s.documents}</td><td>${esc(s.last_ingested_at?new Date(s.last_ingested_at).toLocaleString():"—")}</td><td>${status(s.status)}</td><td><div class="toolbar">${s.kind==="concept"?`<button class="btn primary" data-research="${esc(s.id)}">⌕ Rechercher sur le web</button>`:`<button class="btn" data-ingest="${esc(s.id)}">⟳ Synchroniser</button><button class="btn primary" data-extract="${esc(s.id)}">✳ Compiler</button>`}<button class="btn" data-directives="${esc(s.id)}">Réorientations (${(s.directives||[]).length})</button>${s.kind==="directory"?`<button class="btn" data-edit-source="${esc(s.id)}">Modifier</button>`:""}<button class="btn danger" data-disable-source="${esc(s.id)}">Retirer</button></div></td></tr>`).join("")}</tbody></table></div>`:`<div class="empty-state"><div class="big">▤</div><b>Aucune source déclarée</b><p>Ajoutez un dépôt, une URL, une spécification ou un document pour commencer.</p><button class="btn primary" data-action="add-source">Ajouter une source</button></div>`}
    <div class="panel" style="margin-top:14px"><div class="panel-head"><h2>Historique des extractions</h2><small>${extractions.length} runs</small></div>
      ${extractions.length?`<table class="data-table"><thead><tr><th>Début</th><th>Source</th><th>Documents traités</th><th>Propositions</th><th>État</th></tr></thead><tbody>${extractions.map(run=>`<tr><td>${esc(new Date(run.started_at).toLocaleString())}<span class="subline">${esc(run.id.slice(0,8))}</span></td><td>${esc(run.source_name)}</td><td>${run.files_processed}/${run.files_selected}</td><td>${run.proposals_created}</td><td>${status(run.status)}${run.error?`<span class="subline">${esc(run.error)}</span>`:""}</td></tr>`).join("")}</tbody></table>`:`<div class="muted">Aucune extraction sémantique n’a encore été lancée.</div>`}
    </div>`;
}
async function studioPage() {
  const [sources,runs,extractions,llm] = await Promise.all([api("/sources"),api("/runs"),api("/extractions?limit=10"),api("/llm/settings")]);
  $("#content").innerHTML = `${pageHead("Agent Studio","Lancez une ingestion et inspectez ses résultats. Les connaissances structurées attendent une revue.",'<button class="btn primary" data-action="add-source">＋ Nouvelle source</button>')}
    <div class="panel" style="margin-bottom:14px"><div class="panel-head"><h2>Lancer un traitement</h2><span class="tag">Local · lecture seule</span></div>
    ${sources.length?`<div class="toolbar">${sources.map(s=>`<button class="btn" data-ingest="${esc(s.id)}">⟳ Ingest ${esc(s.name)}</button>`).join("")}</div>`:`<p class="muted">Ajoutez une source avant de lancer un traitement.</p>`}
    <p class="muted" style="margin-bottom:0">Pipeline : découverte → indexation → extraction sémantique explicite → propositions sourcées → revue humaine.</p></div>
    <div class="panel" style="margin-bottom:14px"><div class="panel-head"><h2>Compiler la wiki sémantique</h2><span class="tag">${llm.api_key_configured?esc(llm.model):"Clé OpenAI requise"}</span></div>
    <p class="muted">Une requête regroupe plusieurs documents et pages wiki existantes; les citations exactes sont vérifiées avant de créer ou mettre à jour une proposition. Limites par lot : 10 documents × 12 000 caractères et 12 pages de contexte. Le profil métier raconte le produit; le profil technique décrit son architecture. Le contenu sélectionné sera envoyé à OpenAI.</p>
    <label class="check-row"><input type="checkbox" id="semantic-review-required" ${llm.semantic_review_required?"checked":""}><span><b>Exiger une revue humaine</b><small>Activée par défaut; si désactivée, les propositions sémantiques validées sont publiées automatiquement et auditées.</small></span></label>
    ${sources.length?`<div class="toolbar"><select class="select" id="extract-limit" style="width:auto"><option value="5" selected>5 documents</option><option value="10">10 documents</option></select><select class="select" id="extract-profile" style="width:auto"><option value="business">Métier &amp; produit</option><option value="technical">Technique &amp; architecture</option></select>${sources.map(s=>`<button class="btn primary" data-extract="${esc(s.id)}">✳ Compiler ${esc(s.name)}</button>`).join("")}</div>`:`<span class="muted">Ajoutez une source pour commencer.</span>`}</div>
    <div class="panel"><div class="panel-head"><h2>Historique des traitements</h2><small>${runs.length} runs</small></div>
    ${runs.length?`<table class="data-table"><thead><tr><th>Début</th><th>Source</th><th>Fichiers lus</th><th>Modifiés</th><th>État</th></tr></thead><tbody>${runs.map(r=>`<tr><td>${esc(new Date(r.started_at).toLocaleString())}<span class="subline">${esc(r.id.slice(0,8))}</span></td><td>${esc(sources.find(s=>s.id===r.source_id)?.name||r.source_id)}</td><td>${r.files_seen}</td><td>${r.files_changed}</td><td>${status(r.status)}</td></tr>`).join("")}</tbody></table>`:`<div class="empty-state"><b>Aucun traitement</b><p>Une ingestion ajoute les documents consultables et crée une proposition de référence.</p></div>`}</div>`;
}

async function startExtraction(sourceId, button) {
  const maxDocuments = Number($("#extract-limit")?.value || 5);
  const profile = $("#extract-profile")?.value || "business";
  button.disabled = true;
  button.dataset.originalLabel = button.textContent;
  button.textContent = "Mise en file…";
  try {
    const coverageLabel = $("#extract-coverage");
    const showCoverage = async () => {
      const coverage = await api(`/sources/${sourceId}/extraction-coverage?profile=${profile}`);
      if (coverageLabel) coverageLabel.textContent =
        `Couverture ${profile === "business" ? "métier" : "technique"} : ${coverage.analyzed}/${coverage.total} documents`;
    };
    await showCoverage();
    const run = await api(`/sources/${sourceId}/extract`, {
      method:"POST", body:JSON.stringify({max_documents:maxDocuments,profile})
    });
    button.textContent = `Analyse ${run.files_processed}/${run.files_selected}…`;
    let current = run;
    for (let attempt=0; attempt<600 && ["queued","running"].includes(current.status); attempt++) {
      await new Promise(resolve=>setTimeout(resolve,2000));
      current = await api(`/extractions/${run.id}`);
      button.textContent = `Analyse ${current.files_processed}/${current.files_selected}…`;
    }
    if (["queued","running"].includes(current.status)) {
      toast(`L’extraction continue en arrière-plan (${run.id.slice(0,8)}).`);
    } else if (current.status === "awaiting_review") {
      toast(`${current.proposals_created} proposition(s) créée(s); ouvrez Review & Governance.`);
    } else if (current.status === "succeeded") {
      toast(current.proposals_published
        ? `${current.proposals_published} page(s) wiki publiée(s) automatiquement.`
        : "Lot terminé : aucun concept nouveau n’a été compilé.");
    } else {
      toast(current.error || `Extraction terminée avec l’état ${current.status}.`);
    }
    await showCoverage();
    if (currentView === "sources") await sourcesPage();
    if (currentView === "studio") await studioPage();
  } catch(error) {
    toast(error.message);
  } finally {
    button.disabled = false;
    button.textContent = button.dataset.originalLabel || "✳ Extraire";
  }
}
async function explorerPage(query = "") {
  const [concepts,results] = await Promise.all([api(`/knowledge?q=${encodeURIComponent(query)}`),query?api(`/search?q=${encodeURIComponent(query)}&limit=30`):Promise.resolve([])]);
  currentKnowledge=concepts;
  $("#content").innerHTML = `${pageHead("Knowledge Explorer","Recherchez les sources indexées et consultez les connaissances publiées avec leur provenance.")}
    <div class="searchbar"><input class="input" id="explorer-query" placeholder="Chercher une règle, un composant, un document…" value="${esc(query)}"><button class="btn primary" id="explorer-search">Rechercher</button></div>
    ${query?`<h2 class="panel-head" style="font-size:13px;margin:18px 0 10px">Documents sources (${results.length})</h2><div class="results">${results.map(r=>`<article class="result-card" data-document="${esc(r.id)}"><h3>${esc(lastSegment(r.path))}</h3><div class="result-meta"><span>${esc(r.source)}</span><span>›</span><span>${esc(r.path)}</span></div><p>${esc(r.excerpt.replace(/<\/?mark>/g,""))}</p></article>`).join("")||'<div class="muted">Aucun passage trouvé.</div>'}</div>`:""}
    <h2 style="font:600 13px Manrope;margin:22px 0 10px">Connaissances publiées <span class="muted">(${concepts.length})</span></h2>
    ${concepts.length?`<div class="results">${concepts.map(c=>`<article class="result-card" data-concept="${esc(c.id)}"><h3>${esc(c.title)}</h3><div class="result-meta"><span class="tag">${esc(c.type)}</span><span>${esc(c.path)}</span></div><p>${esc(c.description||c.preview||"")}</p></article>`).join("")}</div>`:`<div class="empty-state"><b>Pas encore de connaissances publiées</b><p>Les documents indexés restent consultables ci-dessus. Les propositions doivent être approuvées avant d’entrer dans le bundle canonique.</p><button class="btn" data-view="review">Ouvrir Review</button></div>`}`;
  $("#explorer-search")?.addEventListener("click",()=>explorerPage($("#explorer-query").value));
  $("#explorer-query")?.addEventListener("keydown",e=>{if(e.key==="Enter") explorerPage(e.target.value)});
}
function lastSegment(path) { return path.split("/").pop(); }
async function chatPage() {
  const llm = await api("/llm/settings");
  const chatNotice = llm.api_key_configured
    ? `Génération active via OpenAI · ${esc(llm.model)}. Les extraits pertinents de votre corpus seront envoyés à OpenAI pour générer la réponse.`
    : "Aucune clé API n’est configurée. Le chat renvoie uniquement les extraits retrouvés, sans synthèse.";
  $("#content").innerHTML = `${pageHead("Knowledge Chat","Questionnez le corpus local. Cette version récupère des passages sourcés sans générer de réponse non vérifiée.")}
    <div class="notice info">${chatNotice} <button class="btn subtle" data-view="llm">Configurer</button></div>
    <div class="chat-wrap"><div id="chat-messages" class="chat-messages"><div class="message assistant">Bonjour. Posez une question sur les sources indexées; je retournerai les passages trouvés, leur chemin et le snapshot du bundle.</div></div>
    <form id="chat-form" class="chat-compose"><input class="input" id="chat-question" placeholder="Ex. Où est défini le workflow SDLC ?" required><button class="btn primary">Envoyer ↑</button></form></div>`;
  $("#chat-form").addEventListener("submit",async event=>{
    event.preventDefault(); const question=$("#chat-question").value.trim(); if(!question)return;
    const box=$("#chat-messages"); box.insertAdjacentHTML("beforeend",`<div class="message user">${esc(question)}</div>`);
    $("#chat-question").value="";
    try {
      const answer=await api("/chat",{method:"POST",body:JSON.stringify({question})});
      box.insertAdjacentHTML("beforeend",`<div class="message assistant">${esc(answer.answer)}<div class="evidence">${answer.evidence.map(e=>`<div class="evidence-item"><b>${esc(e.source)} · ${esc(e.path)}</b><br>${esc(e.excerpt.replace(/<\/?mark>/g,""))}</div>`).join("")||"Pas de preuve trouvée."}<small class="subline">Snapshot ${esc(answer.snapshot.slice(0,12))} · ${esc(answer.mode)}</small></div></div>`);
      box.scrollTop=box.scrollHeight;
    } catch(error){toast(error.message)}
  });
}
async function llmPage() {
  const [config,github] = await Promise.all([api("/llm/settings"),api("/github/settings")]);
  const keyStatus = config.api_key_configured
    ? `<span class="status approved">Clé enregistrée dans le trousseau système</span>`
    : `<span class="status pending">Aucune clé configurée</span>`;
  const backendNotice = config.keyring_available
    ? "La clé est conservée dans le trousseau sécurisé du système. Elle n’est jamais renvoyée par l’API ni enregistrée dans la base Knowledge."
    : "Le trousseau système est inaccessible. Déverrouillez GNOME Keyring puis actualisez cette page; aucune clé ne sera enregistrée dans un fichier de secours.";
  $("#content").innerHTML = `${pageHead("Modèles & clés","Configurez les fournisseurs LLM et le modèle utilisé par Knowledge.")}
    <div class="notice info">${esc(backendNotice)}</div>
    <div class="settings-grid">
      <section class="panel settings-card"><div class="panel-head"><h2>Fournisseur et modèle</h2><span class="tag">Chat Knowledge</span></div>
        <form id="llm-settings-form">
          <div class="field"><label for="llm-provider">Fournisseur</label><select class="select" id="llm-provider" disabled><option value="openai" selected>OpenAI API</option></select><small class="muted">D’autres fournisseurs pourront être ajoutés ultérieurement.</small></div>
          <div class="field"><label for="llm-model">Identifiant du modèle</label><input class="input" id="llm-model" name="model" value="${esc(config.model)}" maxlength="100" required><small class="muted">Modèle par défaut : <code>gpt-6-luna</code> (GPT-6 Luna).</small></div>
          <button class="btn primary">Enregistrer le modèle</button>
        </form>
      </section>
      <section class="panel settings-card"><div class="panel-head"><h2>Clé API OpenAI</h2>${keyStatus}</div>
        <p class="muted">${esc(backendNotice)}</p>
        <form id="llm-key-form">
          <div class="field"><label for="llm-api-key">${config.api_key_configured ? "Remplacer la clé API" : "Clé API"}</label><input class="input" id="llm-api-key" name="api_key" type="password" autocomplete="new-password" spellcheck="false" placeholder="${config.api_key_configured ? "Saisir une nouvelle clé pour la remplacer" : "Coller la clé API OpenAI"}" required></div>
          <div class="toolbar"><button type="submit" class="btn primary" ${config.keyring_available ? "" : "disabled"}>Enregistrer dans le trousseau</button>
          ${config.api_key_configured ? '<button type="button" class="btn danger" id="llm-delete-key">Supprimer la clé</button>' : ""}</div>
        </form>
        ${config.api_key_configured ? '<div style="margin-top:12px"><button class="btn" id="llm-test">Tester clé et accès au modèle</button></div>' : ""}
      </section>
      <section class="panel settings-card"><div class="panel-head"><h2>Accès GitHub</h2><span class="status ${github.token_configured?"approved":"pending"}">${github.token_configured?"PAT enregistré dans le trousseau":"Aucun PAT configuré"}</span></div>
        <p class="muted">Un seul PAT est réutilisé par toutes les sources GitHub. Créez un PAT finement limité aux dépôts nécessaires avec la permission <code>Contents: read</code>. Le test vérifie l’authentification du compte; l’accès à chaque dépôt est confirmé lors de sa synchronisation. Le secret reste uniquement dans le trousseau système.</p>
        <form id="github-token-form">
          <div class="field"><label for="github-token">${github.token_configured?"Remplacer le PAT":"Personal access token GitHub"}</label><input class="input" id="github-token" name="token" type="password" autocomplete="new-password" spellcheck="false" placeholder="${github.token_configured?"Saisir un nouveau PAT pour le remplacer":"Coller le PAT GitHub"}" required></div>
          <div class="toolbar"><button type="submit" class="btn primary" ${github.keyring_available?"":"disabled"}>Enregistrer dans le trousseau</button>
          <button type="button" class="btn" id="github-test" ${github.keyring_available?"":"disabled"}>Tester la connexion</button>
          ${github.token_configured?'<button type="button" class="btn danger" id="github-delete">Supprimer le PAT</button>':""}</div>
        </form>
        <p id="github-test-result" class="muted" aria-live="polite"></p>
      </section>
    </div>
    <div class="notice" style="margin-top:14px">Confidentialité : quand le chat utilise OpenAI, seuls les extraits retrouvés et la question sont envoyés à l’API Responses avec le paramètre <code>store=false</code>. Ne configurez pas de clé si le contenu indexé ne doit pas quitter cette machine.</div>`;
  $("#llm-settings-form").addEventListener("submit", async event => {
    event.preventDefault();
    try {
      const saved = await api("/llm/settings", {method:"PUT", body:JSON.stringify({provider:"openai",model:$("#llm-model").value})});
      toast(`Modèle enregistré : ${saved.model}`);
      await llmPage();
    } catch(error) { toast(error.message); }
  });
  $("#llm-key-form").addEventListener("submit", async event => {
    event.preventDefault();
    const input=$("#llm-api-key"), button=$("button[type=submit]",event.currentTarget);
    button.disabled=true;
    try {
      await api("/llm/key", {method:"POST", body:JSON.stringify({api_key:input.value})});
      input.value="";
      toast("Clé enregistrée dans le trousseau système.");
      await llmPage();
    } catch(error) { toast(error.message); }
    finally { button.disabled=false; }
  });
  $("#llm-delete-key")?.addEventListener("click", async () => {
    if(!confirm("Supprimer la clé OpenAI du trousseau système ?")) return;
    try { await api("/llm/key", {method:"DELETE"}); toast("Clé supprimée."); await llmPage(); }
    catch(error) { toast(error.message); }
  });
  $("#llm-test")?.addEventListener("click", async event => {
    const button=event.currentTarget; button.disabled=true; button.textContent="Vérification…";
    try { const result=await api("/llm/test",{method:"POST",body:"{}"}); toast(`Connexion OpenAI confirmée · ${result.model}`); }
    catch(error) { toast(error.message); }
    finally { button.disabled=false; button.textContent="Tester clé et accès au modèle"; }
  });
  $("#github-token-form").addEventListener("submit",async event=>{
    event.preventDefault();
    const input=$("#github-token"),button=$("button[type=submit]",event.currentTarget);
    button.disabled=true;
    try{
      await api("/github/token",{method:"POST",body:JSON.stringify({token:input.value})});
      input.value="";
      toast("PAT GitHub enregistré dans le trousseau système.");
      await llmPage();
    }catch(error){toast(error.message)}
    finally{button.disabled=false}
  });
  $("#github-test").addEventListener("click",async event=>{
    const button=event.currentTarget,input=$("#github-token"),result=$("#github-test-result");
    button.disabled=true;button.textContent="Vérification…";result.textContent="";
    try{
      if(input.value){
        await api("/github/token",{method:"POST",body:JSON.stringify({token:input.value})});
        input.value="";
      }
      const connection=await api("/github/test",{method:"POST",body:"{}"});
      result.textContent=`Connexion confirmée pour le compte ${connection.login}.`;
      result.style.color="var(--green)";
    }catch(error){
      result.textContent=error.message;
      result.style.color="var(--red)";
    }finally{button.disabled=false;button.textContent="Tester la connexion"}
  });
  $("#github-delete")?.addEventListener("click",async()=>{
    if(!confirm("Supprimer le PAT GitHub du trousseau système ?"))return;
    try{await api("/github/token",{method:"DELETE"});toast("PAT GitHub supprimé.");await llmPage()}
    catch(error){toast(error.message)}
  });
}
async function mapPage() {
  const concepts=await api("/knowledge"); currentKnowledge=concepts;
  const tree=concepts.length?concepts.map(c=>`<button class="tree-item" data-concept="${esc(c.id)}">◈ ${esc(c.title)}</button>`).join(""):'<span class="muted">Aucun concept publié. Approuvez une proposition pour voir les connaissances ici.</span>';
  $("#content").innerHTML=`${pageHead("Knowledge Map","Arbre de navigation et graphe des liens Markdown du bundle OKF.",'<div class="toolbar"><button class="btn active" id="map-graph">Graphe</button><button class="btn" id="map-tree">Arbre</button></div>')}
    <div class="map-layout"><div class="panel tree-list"><h3>CONNAISSANCES (${concepts.length})</h3>${tree}</div><div class="panel graph-area" id="graph-area"><svg id="graph-svg" role="img" aria-label="Graphe des connaissances"></svg></div></div>`;
  renderGraph(concepts);
  $("#map-graph").onclick=()=>{$("#graph-area").classList.remove("hidden");$("#map-graph").classList.add("primary");$("#map-tree").classList.remove("primary")};
  $("#map-tree").onclick=()=>{$("#graph-area").classList.toggle("hidden");$("#map-tree").classList.add("primary");$("#map-graph").classList.remove("primary")};
}
function renderGraph(concepts) {
  const svg=$("#graph-svg"); if(!svg)return;
  if(!concepts.length){svg.outerHTML='<div class="empty-state" style="position:absolute;inset:22% 10% auto"><b>Le graphe est vide</b><p>Les liens apparaîtront ici après publication de concepts OKF liés.</p></div>';return}
  const width=800,height=480,cx=width/2,cy=height/2,r=Math.min(width,height)*.35;
  const nodes=concepts.slice(0,35).map((item,i)=>({...item,x:cx+r*Math.cos((i*2*Math.PI/Math.max(1,Math.min(concepts.length,35)))-Math.PI/2),y:cy+r*Math.sin((i*2*Math.PI/Math.max(1,Math.min(concepts.length,35)))-Math.PI/2)}));
  const byId=new Map(nodes.map(n=>[n.id,n]));
  let lines="",circles="";
  for(const node of nodes){
    const links=[...(node.preview.matchAll(/\]\(([^)#]+\.md)(?:#[^)]*)?\)/g))].map(match=>match[1]);
    for(const link of links){const resolved=resolveConceptLink(node.path,link),target=byId.get(resolved);if(target)lines+=`<line class="graph-line" x1="${node.x}" y1="${node.y}" x2="${target.x}" y2="${target.y}"/>`}
    circles+=`<g class="graph-node" data-concept="${esc(node.id)}"><circle cx="${node.x}" cy="${node.y}" r="19"/><text x="${node.x}" y="${node.y+35}">${esc(node.title.slice(0,18))}</text></g>`;
  }
  svg.setAttribute("viewBox",`0 0 ${width} ${height}`);svg.innerHTML=lines+circles;
}
function resolveConceptLink(source,link){if(link.startsWith("/"))return link.slice(1,-3);const parts=(source.split("/").slice(0,-1).concat(link.split("/")));const out=[];for(const p of parts){if(p==="..")out.pop();else if(p!==".")out.push(p)}return out.join("/").slice(0,-3)}
async function reviewPage() {
  const proposals=await api("/proposals?status=pending");
  $("#proposal-count").textContent=proposals.length;
  if(!activeProposal||!proposals.some(p=>p.id===activeProposal)) activeProposal=proposals[0]?.id||null;
  const chosen=proposals.find(p=>p.id===activeProposal);
  const inputs=chosen?.metadata?.["x-knowledge-inputs"]||[];
  const legacyInput=chosen?.metadata?.["x-knowledge-input"];
  const evidence=chosen?.metadata?.["x-knowledge-evidence"]||[];
  const provenance=inputs.length||legacyInput||evidence.length?`<div class="notice info"><b>Provenance de compilation</b>${inputs.map(input=>`<div>Source : <code>${esc(input.source_path||input.relative_path)}</code> · SHA-256 <code>${esc(input.sha256)}</code>${input.truncated?" · document tronqué pour l’analyse":""}</div>`).join("")}${!inputs.length&&legacyInput?`<div>Source : <code>${esc(legacyInput.relative_path)}</code> · SHA-256 <code>${esc(legacyInput.sha256)}</code></div>`:""}${evidence.map(item=>`<blockquote>${item.source_path?`<small>${esc(item.source_path)}</small><br>`:""}${esc(item.quote)}</blockquote>`).join("")}</div>`:"";
  $("#content").innerHTML=`${pageHead("Review & Governance","Chaque connaissance proposée est validée et approuvée avant publication dans le bundle.")}
    <div class="notice">Les agents ne peuvent pas publier directement. Une approbation crée un commit Git local; un rejet conserve la décision dans l’historique.</div>
    ${proposals.length?`<div class="review-grid"><div class="panel proposal-list">${proposals.map(p=>`<button class="proposal-choice ${p.id===activeProposal?"active":""}" data-proposal="${esc(p.id)}"><b>${esc(p.title)}</b><small>${esc(p.source_name||"Agent")} · ${esc(new Date(p.created_at).toLocaleDateString())}</small><small style="display:block;margin-top:7px">${status(p.status)}</small></button>`).join("")}</div>
      <div class="panel proposal-detail"><h2>${esc(chosen?.title||"")}</h2><div class="result-meta"><span>${esc(chosen?.concept_path||"")}</span><span>·</span><span>${esc(chosen?.source_name||"Proposition agent")}</span></div>
      ${provenance}
      <div class="toolbar" style="margin:15px 0"><span class="tag">type: ${esc(chosen?.metadata.type)}</span><button class="btn" data-validate="${esc(chosen?.id||"")}">Vérifier</button><span id="validation-result" class="muted"></span></div>
      <pre>${esc(chosen?.body||"")}</pre><div class="toolbar"><button class="btn danger" data-review="rejected" data-id="${esc(chosen?.id||"")}">Rejeter</button><button class="btn primary" data-review="approved" data-id="${esc(chosen?.id||"")}">Approuver &amp; publier</button></div></div></div>`:
      `<div class="empty-state"><div class="big">✓</div><b>Aucune proposition en attente</b><p>Les prochaines ingestions ou propositions d’agents apparaîtront ici.</p></div>`}`;
}
async function monitoringPage() {
  const [events,runs]=await Promise.all([api("/events?limit=100"),api("/runs?limit=30")]);
  $("#content").innerHTML=`${pageHead("Monitoring","Événements structurés, runs d’ingestion et état canonique du bundle.")}
    <div class="stats-grid"><div class="stat-card"><div class="stat-label">Événements</div><div class="stat-value">${events.length}</div><div class="stat-foot">Journal local</div></div><div class="stat-card"><div class="stat-label">Runs</div><div class="stat-value">${runs.length}</div><div class="stat-foot">Exécutions enregistrées</div></div><div class="stat-card"><div class="stat-label">Dernier état</div><div class="stat-value" style="font-size:18px">${esc(runs[0]?.status||"—")}</div><div class="stat-foot">${esc(runs[0]?.finished_at?new Date(runs[0].finished_at).toLocaleString():"")}</div></div><div class="stat-card"><div class="stat-label">Index</div><div class="stat-value" style="font-size:18px">SQLite FTS</div><div class="stat-foot">Local · reconstructible</div></div></div>
    <div class="panel"><div class="panel-head"><h2>Journal des événements</h2><small>Événements techniques et de gouvernance</small></div>
    <div class="event-list">${events.map(e=>`<div class="event-row"><time>${esc(new Date(e.created_at).toLocaleString())}</time><b>${esc(e.kind)}</b><span class="code">${esc(JSON.stringify(e.payload))}</span></div>`).join("")||'<span class="muted">Aucun événement.</span>'}</div></div>`;
}
function showModal(title,description,fields,submitLabel,handler) {
  const host=document.createElement("div");host.className="modal-backdrop";
  host.innerHTML=`<form class="modal"><h2>${title}</h2><p>${description}</p>${fields}<div class="modal-actions"><button type="button" class="btn subtle" data-cancel>Annuler</button><button class="btn primary">${submitLabel}</button></div></form>`;
  document.body.append(host);$("[data-cancel]",host).onclick=()=>host.remove();
  $(".modal",host).onsubmit=async event=>{event.preventDefault();try{await handler(new FormData(event.target));host.remove()}catch(error){toast(error.message)}};
  return host;
}
function addSourceModal() {
  const modal=showModal("Ajouter une source","Choisissez un type et son locator. Les connecteurs distants sont lus en lecture seule.",`
    <div class="field"><label>Type</label><select class="select" name="kind"><option value="directory">Dossier local</option><option value="github">Repository GitHub</option><option value="url">Page web HTTP(S)</option><option value="openapi">Swagger / OpenAPI</option><option value="document">Word / Excel</option><option value="concept">Concept (brief)</option><option value="sharepoint" disabled>SharePoint (auth Graph à configurer)</option></select></div>
    <div class="field"><label>Chemin, URL, repository owner/name ou concept</label><input class="input" name="locator" value="../" list="github-repositories" required><datalist id="github-repositories"></datalist><small class="muted" data-repository-status></small></div>
    <div class="field"><label>Nom d’affichage (facultatif)</label><input class="input" name="name" placeholder="Harness SDLC"></div>
    `,
    "Ajouter",async data=>{
      const source=await api("/sources",{method:"POST",body:JSON.stringify({kind:data.get("kind"),locator:data.get("locator"),name:data.get("name")||null})});
      toast(`Source ${source.name} ajoutée. Lancez sa synchronisation quand vous le souhaitez.`);
      await loadView("sources");
    });
  const kind=modal.querySelector("[name=kind]");
  const locator=modal.querySelector("[name=locator]");
  const repositoryList=modal.querySelector("#github-repositories");
  const repositoryStatus=modal.querySelector("[data-repository-status]");
  const loadRepositories=async()=>{
    repositoryStatus.textContent="Chargement des dépôts accessibles…";
    repositoryList.replaceChildren();
    try{
      const repositories=await api("/github/repositories");
      for(const repository of repositories){
        const option=document.createElement("option");
        option.value=repository.full_name;
        option.label=`${repository.full_name}${repository.private?" · privé":""}${repository.description?` — ${repository.description}`:""}`;
        repositoryList.append(option);
      }
      repositoryStatus.textContent=repositories.length
        ?`${repositories.length} dépôts chargés. Recherchez en saisissant leur nom.`
        :"Aucun dépôt accessible avec ce PAT.";
    }catch(error){repositoryStatus.textContent=error.message}
  };
  kind.addEventListener("change",async()=>{
    locator.placeholder=kind.value==="github"?"owner/repository":"Chemin ou URL";
    locator.value=kind.value==="directory"?"../":"";
    if(kind.value==="github")await loadRepositories();
    else {repositoryList.replaceChildren();repositoryStatus.textContent=""}
  });
}
async function directivesModal(sourceId) {
  const source=(await api("/sources")).find(item=>item.id===sourceId);
  if(!source)return;
  const history=source.directives||[];
  showModal(`Réorientations · ${esc(source.name)}`,"Les directives restent historisées; une nouvelle directive remplace la directive active sans effacer l’historique.",`
    <div class="notice info">${history.map(item=>`<p><b>${item.active?"Active":"Remplacée"}</b> · ${esc(new Date(item.created_at).toLocaleString())}<br>${esc(item.body)}</p>`).join("")||"Aucune réorientation enregistrée."}</div>
    <div class="field"><label>Nouvelle réorientation</label><textarea class="input" name="body" rows="4" required></textarea></div>`,
    "Ajouter",async data=>{
      await api(`/sources/${sourceId}/directives`,{method:"POST",body:JSON.stringify({body:data.get("body")})});
      toast("Réorientation ajoutée à l’historique.");await loadView("sources");
    });
}
async function editSourceModal(sourceId) {
  const source=(await api("/sources")).find(item=>item.id===sourceId);
  if(!source){toast("Source introuvable.");return}
  showModal("Modifier la source","Le changement de répertoire efface l’index dérivé précédent; l’historique des traitements est conservé.",`
    <div class="field"><label>Chemin du répertoire</label><input class="input" name="path" value="${esc(source.path)}" required></div>
    <div class="field"><label>Nom d’affichage</label><input class="input" name="name" value="${esc(source.name)}"></div>`,
    "Enregistrer",async data=>{
      await api(`/sources/${sourceId}`,{method:"PUT",body:JSON.stringify({path:data.get("path"),name:data.get("name")})});
      toast("Source mise à jour.");await loadView("sources");
    });
}
document.addEventListener("click",async event=>{
  const view=event.target.closest("[data-view]")?.dataset.view;if(view){loadView(view);return}
  if(event.target.closest("#refresh")){loadView();return}
  if(event.target.closest('[data-action="add-source"]')){addSourceModal();return}
  const directiveSource=event.target.closest("[data-directives]")?.dataset.directives;
  if(directiveSource){directivesModal(directiveSource);return}
  const researchSource=event.target.closest("[data-research]")?.dataset.research;
  if(researchSource){
    const button=event.target.closest("[data-research]");button.disabled=true;button.textContent="Recherche…";
    try {
      const result=await api(`/sources/${researchSource}/research`,{method:"POST",body:"{}"});
      const citations=result.citations.map(item=>`<li><a href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">${esc(item.title||item.url)}</a></li>`).join("");
      showModal("Brief de concept · résultat",`Modèle ${esc(result.model)} · empreinte de la réponse ${esc(result.answer_hash)}`,
        `<pre class="code" style="white-space:pre-wrap;max-height:45vh;overflow:auto">${esc(result.answer)}</pre><h3>Citations web</h3><ul>${citations||"<li>Aucune annotation fournie</li>"}</ul>`,
        "Fermer",async()=>{});
      $(".modal-actions .btn.primary")?.remove();const close=document.createElement("button");close.className="btn primary";close.textContent="Fermer";close.onclick=()=>$(".modal-backdrop")?.remove();$(".modal-actions")?.append(close);
    } catch(error){toast(error.message)}
    finally{button.disabled=false;button.textContent="⌕ Rechercher sur le web"}
    return;
  }
  const editSource=event.target.closest("[data-edit-source]")?.dataset.editSource;
  if(editSource){editSourceModal(editSource);return}
  const disableSource=event.target.closest("[data-disable-source]")?.dataset.disableSource;
  if(disableSource){
    if(!confirm("Retirer cette source de Knowledge ? Son index et les propositions en attente seront supprimés/rejetés; l’historique et le bundle publié seront conservés."))return;
    try{await api(`/sources/${disableSource}`,{method:"DELETE"});activeProposal=null;toast("Source retirée; l’historique est conservé.");await loadView("sources")}catch(error){toast(error.message)}
    return;
  }
  const ingest=event.target.closest("[data-ingest]")?.dataset.ingest;
  if(ingest){const button=event.target.closest("[data-ingest]");button.disabled=true;button.textContent="Ingestion…";try{const result=await api(`/sources/${ingest}/ingest`,{method:"POST",body:"{}"});toast(`${result.files_seen} parcourus · ${result.files_changed} modifiés · ${result.files_removed||0} retirés`);activeProposal=null;await loadView()}catch(error){toast(error.message);button.disabled=false;button.textContent="Réessayer"}return}
  const extract=event.target.closest("[data-extract]")?.dataset.extract;
  if(extract){startExtraction(extract,event.target.closest("[data-extract]"));return}
  const proposal=event.target.closest("[data-proposal]")?.dataset.proposal;if(proposal){activeProposal=proposal;reviewPage();return}
  const decision=event.target.closest("[data-review]");if(decision){const id=decision.dataset.id,choice=decision.dataset.review;try{const reason=choice==="rejected"?prompt("Motif du rejet (facultatif) :")||"":"";await api(`/proposals/${id}/review`,{method:"POST",body:JSON.stringify({decision:choice,reason})});activeProposal=null;toast(choice==="approved"?"Proposition publiée dans le bundle Git.":"Proposition rejetée.");await reviewPage()}catch(error){toast(error.message)}return}
  const validate=event.target.closest("[data-validate]");if(validate){try{const result=await api(`/proposals/${validate.dataset.validate}/validate`,{method:"POST",body:"{}"});$("#validation-result").textContent=result.valid?"OK — proposition conforme":result.errors.join("; ");$("#validation-result").style.color=result.valid?"var(--green)":"var(--red)"}catch(error){toast(error.message)}return}
  const doc=event.target.closest("[data-document]")?.dataset.document;if(doc){try{const item=await api(`/documents/${doc}`);showModal(esc(item.relative_path),`Source : ${esc(item.source_name)}`,`<pre class="code" style="white-space:pre-wrap;max-height:55vh;overflow:auto">${esc(item.content)}</pre>`,"Fermer",async()=>{});$("[data-cancel]")?.replaceWith(Object.assign(document.createElement("button"),{type:"button",className:"btn primary",textContent:"Fermer",onclick:()=>$(".modal-backdrop")?.remove()}));$(".modal-actions")?.querySelector(".btn.primary")?.remove()}catch(error){toast(error.message)}return}
  const concept=event.target.closest("[data-concept]")?.dataset.concept;if(concept){try{const item=await api(`/knowledge/${concept}`);showModal(esc(item.title),`${esc(item.type)} · ${esc(item.path)} · commit ${esc(item.commit.slice(0,8))}`,`<pre class="code" style="white-space:pre-wrap;max-height:55vh;overflow:auto">${esc(item.body)}</pre>`,"Fermer",async()=>{});$(".modal-actions .btn.primary")?.remove();const close=document.createElement("button");close.className="btn primary";close.textContent="Fermer";close.onclick=()=>$(".modal-backdrop")?.remove();$(".modal-actions")?.append(close)}catch(error){toast(error.message)}}
});
document.addEventListener("change",event=>{
  if(event.target.matches("#semantic-review-required")) updateSemanticReview(event.target);
});
$("#navigation").addEventListener("click",event=>{const button=event.target.closest("[data-view]");if(button)loadView(button.dataset.view)});
loadView();
