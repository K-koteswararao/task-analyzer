const form = document.getElementById("task-form");
const jsonInput = document.getElementById("json-input");
const analyzeBtn = document.getElementById("analyze");
const suggestBtn = document.getElementById("suggest");
const resultsDiv = document.getElementById("results");
const loading = document.getElementById("loading");
const strategySel = document.getElementById("strategy");

let localTasks = [];

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const t = {
    id: Date.now().toString(),
    title: document.getElementById("title").value,
    due_date: document.getElementById("due_date").value ? new Date(document.getElementById("due_date").value).toISOString() : null,
    estimated_hours: parseFloat(document.getElementById("estimated_hours").value) || null,
    importance: parseFloat(document.getElementById("importance").value) || 5,
    dependencies: (document.getElementById("dependencies").value || "").split(",").map(s=>s.trim()).filter(Boolean)
  };
  localTasks.push(t);
  renderLocalTasks();
  form.reset();
});

function renderLocalTasks() {
  const el = document.createElement("div");
  el.innerHTML = "<h3>Local buffer: " + localTasks.length + " task(s)</h3>";
  resultsDiv.prepend(el);
}

function getTasksPayload(){
  // if json input present, prefer it
  const text = jsonInput.value.trim();
  if(text){
    try {
      const parsed = JSON.parse(text);
      if(Array.isArray(parsed)) return parsed;
      alert("JSON must be an array of tasks");
      return null;
    } catch(e){
      alert("Invalid JSON: "+e.message); return null;
    }
  }
  if(localTasks.length>0) return localTasks;
  alert("No tasks provided. Add via form or paste JSON.");
  return null;
}

async function callAnalyze(){
  const tasks = getTasksPayload();
  if(!tasks) return;
  loading.style.display = "block";
  try {
    const response = await fetch("/api/tasks/analyze/", {
      method:"POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({tasks: tasks, strategy: strategySel.value})
    });
    const data = await response.json();
    showResults(data.results);
  } catch(err){
    alert("Error: "+err.message);
  } finally { loading.style.display="none"; }
}

function showResults(results){
  resultsDiv.innerHTML = "<h3>Sorted Results</h3>";
  results.forEach(r=>{
    const d = document.createElement("div");
    d.className = "task " + (r.score>0.7 ? "priority-high" : (r.score>0.4 ? "priority-med":"priority-low"));
    d.innerHTML = `<strong>${r.title}</strong> — score: ${r.score}
      <div class="meta">components: urgency ${r.components.urgency}, importance ${r.components.importance}, effort ${r.components.effort}, dependency ${r.components.dependency}</div>
      <div class="explain">${r.explanation}</div>
      <pre style="font-size:0.8em">${JSON.stringify(r.raw,null,2)}</pre>`;
    resultsDiv.appendChild(d);
  });
}

async function callSuggest(){
  const tasks = getTasksPayload();
  if(!tasks) return;
  loading.style.display = "block";
  try {
    const q = encodeURIComponent(JSON.stringify(tasks));
    const resp = await fetch(`/api/tasks/suggest/?tasks=${q}&strategy=${strategySel.value}`);
    const data = await resp.json();
    resultsDiv.innerHTML = "<h3>Top 3 Suggestions</h3>";
    data.suggestions.forEach(s=>{
      const d = document.createElement("div");
      d.className = "task " + (s.score>0.7 ? "priority-high" : (s.score>0.4 ? "priority-med":"priority-low"));
      d.innerHTML = `<strong>${s.title}</strong> — score: ${s.score}
        <div class="explain">${s.explanation}</div>`;
      resultsDiv.appendChild(d);
    });
    if(data.cycles && data.cycles.length) {
      const warn = document.createElement("div");
      warn.style.color="red";
      warn.innerText = "Circular dependency detected: " + JSON.stringify(data.cycles);
      resultsDiv.appendChild(warn);
    }
  } catch(err){ alert("Error: "+err.message); }
  finally { loading.style.display = "none"; }
}

analyzeBtn.addEventListener("click", callAnalyze);
suggestBtn.addEventListener("click", callSuggest);
