"use strict";
const $ = (id) => document.getElementById(id);
const state = {user:null, config:null, history:[], task:null, selected:null, tab:"report", register:false, busy:false, poll:null, generation:0};
const active = (t) => t && ["queued","running"].includes(t.status);
const statusNames = {queued:"Queued",running:"Running",completed:"Checks passed",unapproved:"Needs evidence / review",failed:"Failed"};
const stages=["planner","researcher","writer","critic"];

async function api(path, options={}) {
  const res=await fetch(path,{...options,credentials:"same-origin",headers:{"X-AgentFlow-Request":"1",...(options.body?{"Content-Type":"application/json"}:{}),...(options.headers||{})}});
  let data; try {data=await res.json();} catch {data={};}
  if(!res.ok){
    let message=data.detail;
    if(Array.isArray(message)) message=message.map(x=>x.msg).join("; ");
    const err=new Error(typeof message==="string"?message:"Request failed. Please try again.");
    err.status=res.status; throw err;
  }
  return data;
}
function el(tag, cls, text){
  const node=document.createElement(tag);
  if(cls)node.className=cls;
  if(text!==undefined)node.textContent=text;
  return node;
}
function showError(id, message=""){$(id).textContent=message;$(id).hidden=!message;}
function clearPoll(){if(state.poll)clearTimeout(state.poll);state.poll=null;}
function validLink(value){try{const u=new URL(value);return ["http:","https:"].includes(u.protocol)&&!u.username&&!u.password?u.href:null;}catch{return null;}}
function setAuth(register){
  state.register=register;
  $("name-field").hidden=!register;$("name").required=register;
  $("password").autocomplete=register?"new-password":"current-password";
  $("auth-title").textContent=register?"Create your workspace":"Welcome back";
  $("auth-subtitle").textContent=register?"Start your first coordinated research task.":"Sign in to continue your research.";
  $("auth-submit").textContent=register?"Create account →":"Sign in →";
  $("auth-switch-label").textContent=register?"Already have an account?":"New to AgentFlow?";
  $("auth-switch").textContent=register?"Sign in":"Create account";
  showError("auth-error");
}
function showAuth(){
  state.generation++;clearPoll();state.user=null;state.task=null;state.selected=null;state.history=[];state.busy=false;
  $("app-view").hidden=true;$("auth-view").hidden=false;$("password").value="";
  setAuth(false);
}
function showWorkspace(user){
  state.user=user;
  $("auth-view").hidden=true;$("app-view").hidden=false;
  $("user-name").textContent=user.name;$("user-email").textContent=user.email;$("avatar").textContent=(user.name[0]||"A").toUpperCase();
  const c=state.config||{};
  $("side-mode").textContent="Local workspace";
  $("side-model").textContent=c.model||"Local evidence engine";
  $("mode-chip").replaceChildren(el("span","status-dot"),document.createTextNode(" Offline research"));
  $("notice").textContent="Local research · uses built-in notes and your supplied evidence. No live web search or model calls.";
  resetTask();
}
async function refreshHistory(){
  if(!state.user)return;
  const gen=state.generation;
  try {
    const rows=await api("/api/tasks");
    if(gen!==state.generation||!state.user)return;
    state.history=rows;renderHistory();updateRunButton();
    if(!state.selected){const running=rows.find(active);if(running)selectTask(running.id);}
  } catch(err){if(err.status===401)showAuth();else showError("app-error",err.message);}
}
function renderHistory(){
  const node=$("history-list");node.replaceChildren();
  if(!state.history.length){node.append(el("p","side-empty","Your research will appear here."));return;}
  for(const task of state.history){
    const b=el("button","history-item"+(task.id===state.selected?" selected":""));
    b.type="button";b.title=task.goal;
    b.append(el("span","history-icon","▤"),el("span","history-text",task.goal),el("span","history-state "+task.status));
    b.addEventListener("click",()=>{selectTask(task.id);closeSidebar();});node.append(b);
  }
}
function updateRunButton(){
  const running=state.history.some(active)||active(state.task);
  $("run-button").disabled=state.busy||running||!state.config?.configured;
  $("run-button").textContent=running?"Workflow running…":state.busy?"Starting…":"✦  Run workflow  →";
}
function resetTask(){
  state.generation++;clearPoll();state.task=null;state.selected=null;state.tab="report";
  $("goal").value="";$("evidence").value="";$("char-count").textContent="0";showError("app-error");
  renderHistory();renderTask();updateRunButton();closeSidebar();
}
async function selectTask(id){
  clearPoll();showError("app-error");state.selected=id;state.task=null;state.tab="report";$("evidence").value="";const gen=++state.generation;
  renderHistory();renderTask();
  async function fetchTask(){
    try {
      const task=await api("/api/tasks/"+encodeURIComponent(id));
      if(gen!==state.generation||state.selected!==id)return;
      if(!state.task){$("goal").value=task.goal;$("char-count").textContent=task.goal.length;}
      state.task=task;
      if(!task.error)showError("app-error");
      const index=state.history.findIndex(t=>t.id===id);
      if(index>=0)state.history[index]=task;else state.history.unshift(task);
      renderTask();renderHistory();updateRunButton();
      if(active(task))state.poll=setTimeout(fetchTask,500);
    }catch(err){
      if(gen!==state.generation)return;
      if(err.status===401){showAuth();return;}
      showError("app-error",err.message);
      if(!err.status||err.status>=500)state.poll=setTimeout(fetchTask,3000);else if(err.status===404){resetTask();refreshHistory();}
    }
  }
  await fetchTask();
}
function renderTask(){
  const task=state.task;
  const eventsLog=task?.events||[];
  $("workflow-status").textContent=task?statusNames[task.status]||task.status:"Ready";
  $("workflow-status").className="status-pill "+(task?.status||"");
  for(const card of document.querySelectorAll(".agent-card")){
    const name=card.dataset.agent;
    card.classList.remove("done","running","failed");let label="Idle";
    const own=eventsLog.filter(e=>e.stage===name);
    const last=own.at(-1);
    if(last?.type==="finish"){label="Done";card.classList.add("done");}
    else if(last?.type==="start"){
      if(task?.status==="failed"){label="Failed";card.classList.add("failed");}
      else {label="Running";card.classList.add("running");}
    }
    const finished=own.filter(e=>e.type==="finish");
    const ms=finished.reduce((n,e)=>n+(e.duration_ms||0),0);
    card.querySelector(".agent-duration").textContent=finished.length?ms+" ms · "+finished.length+" run"+(finished.length===1?"":"s"):"—";
    card.querySelector(".agent-state").textContent=label;
  }
  $("calls").textContent=task?task.calls:"—";$("rounds").textContent=task?task.rounds:"—";
  $("elapsed").textContent=task?(active(task)?Math.max(0,Math.round((Date.now()-Date.parse(task.created_at))/1000))+"s":(task.elapsed_ms/1000).toFixed(1)+"s"):"—";
  const reviewed=!!task?.rounds;
  $("quality-score").textContent=reviewed?task.score+"/100":"—";
  $("quality-progress").value=reviewed?task.score:0;
  $("source-count").textContent=task?.sources?.length||0;
  $("report-subtitle").textContent=task?task.goal:"Your generated report will appear here.";
  const available=!!task?.report;
  const downloadable=available&&!active(task);
  $("copy-report").disabled=!available;
  $("download-pdf").classList.toggle("disabled",!downloadable);
  $("download-pdf").setAttribute("aria-disabled",String(!downloadable));
  if(downloadable)$("download-pdf").href="/api/tasks/"+encodeURIComponent(task.id)+"/pdf";else $("download-pdf").removeAttribute("href");
  $("delete-task").hidden=!task||active(task);
  $("review-box").hidden=!task?.review;$("review-text").textContent=task?.review||"";
  const events=$("activity-list");events.replaceChildren();
  if(task?.events?.length){
    for(const entry of [...task.events].reverse()){
      const wrapper=el("div","event"),body=el("div","event-body"),title=el("div","event-title",entry.stage);
      title.append(el("span","event-time",new Date(entry.at).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit",second:"2-digit"})));
      body.append(title,el("p","",entry.message));wrapper.append(el("span","event-dot"),body);events.append(wrapper);
    }
  }else events.append(el("p","muted",state.selected?"Waiting for execution updates.":"Waiting for a workflow."));
  if(task?.error)showError("app-error",task.error);
  renderTab();
}
function empty(title,text){const node=el("div","empty-state");node.append(el("div","empty-icon","▤"),el("h3","",title),el("p","",text));return node;}
function renderTab(){
  const area=$("report-content");area.replaceChildren();
  for(const b of document.querySelectorAll(".tab")){const yes=b.dataset.tab===state.tab;b.classList.toggle("active",yes);b.setAttribute("aria-selected",String(yes));}
  const task=state.task;
  if(state.tab==="report"){
    if(task?.report){if(task.status==="failed")area.append(el("div","error","Workflow interrupted. The last available draft is preserved."));if(task.status==="unapproved")area.append(el("div","error","This draft needs more evidence or review. Structural checks did not pass."));area.append(AgentFlowReport.render(task.report,task.sources||[]));}
    else area.append(empty(task?.status==="failed"?"Workflow failed":active(task)?"Report in progress":state.selected?"Loading task":"No report yet",task?.error||"Start a research workflow or select a previous task."));
  }else if(state.tab==="sources"){
    if(!task?.sources?.length)area.append(empty("No matching evidence","Add relevant excerpts or try a topic from the built-in study notes."));
    else for(const s of task.sources){
      const item=el("div","source-item");item.id="source-"+s.id;item.tabIndex=-1;item.append(el("span","source-id",AgentFlowReport.sourceNumber(s.id)));
      const url=validLink(s.url),title=el(url?"a":"span","",s.title);
      if(url){title.href=url;title.target="_blank";title.rel="noopener noreferrer";}item.append(title,el("div","source-meta",(s.kind||"Source")+" · "+(s.relevance||0)+" keyword matches"),el("p","",s.snippet));area.append(item);
    }
  }else{
    if(!task?.plan?.length)area.append(empty("No plan yet","The Planner will create three research subtasks."));
    else {const ol=el("ol");for(const p of task.plan)ol.append(el("li","",p));area.append(ol);}
  }
}
$("auth-switch").addEventListener("click",()=>setAuth(!state.register));
$("auth-form").addEventListener("submit",async e=>{
  e.preventDefault();showError("auth-error");$("auth-submit").disabled=true;
  try{
    const body={email:$("email").value,password:$("password").value};
    if(state.register)body.name=$("name").value;
    const user=await api(state.register?"/api/register":"/api/login",{method:"POST",body:JSON.stringify(body)});
    $("password").value="";if(!state.config)state.config=await api("/api/config");showWorkspace(user);await refreshHistory();
  }catch(err){showError("auth-error",err.message);}finally{$("auth-submit").disabled=false;}
});
$("logout").addEventListener("click",async()=>{
  try{await api("/api/logout",{method:"POST"});showAuth();}
  catch(err){showError("app-error",err.message);}
});
$("new-task").addEventListener("click",()=>{const running=state.history.find(active);if(running){selectTask(running.id);closeSidebar();return;}resetTask();$("goal").focus();});
function closeSidebar(){$("sidebar").classList.remove("open");$("sidebar-overlay").hidden=true;$("menu").setAttribute("aria-expanded","false");}
$("menu").addEventListener("click",()=>{const opened=$("sidebar").classList.toggle("open");$("sidebar-overlay").hidden=!opened;$("menu").setAttribute("aria-expanded",String(opened));});
$("sidebar-overlay").addEventListener("click",closeSidebar);
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeSidebar();});
$("report-content").addEventListener("click",e=>{
  const button=e.target.closest("button[data-source-id]");if(!button)return;
  state.tab="sources";renderTab();
  const target=$("source-"+button.dataset.sourceId);if(target){target.focus();target.scrollIntoView({block:"nearest"});}
});
$("goal").addEventListener("input",()=>$("char-count").textContent=$("goal").value.length);
for(const b of document.querySelectorAll(".suggestion"))b.addEventListener("click",()=>{$("goal").value=b.textContent;$("goal").dispatchEvent(new Event("input"));$("goal").focus();});
$("goal-form").addEventListener("submit",async e=>{
  e.preventDefault();showError("app-error");state.busy=true;updateRunButton();
  try{
    const task=await api("/api/tasks",{method:"POST",body:JSON.stringify({goal:$("goal").value.trim(),evidence:$("evidence").value.trim()})});
    state.history.unshift(task);await selectTask(task.id);
  }catch(err){if(err.status===401)showAuth();else showError("app-error",err.message);}
  finally{state.busy=false;updateRunButton();}
});
for(const b of document.querySelectorAll(".tab"))b.addEventListener("click",()=>{state.tab=b.dataset.tab;renderTab();});
$("copy-report").addEventListener("click",async()=>{
  if(!state.task?.report)return;
  try{await navigator.clipboard.writeText(AgentFlowReport.plainText(state.task.report,state.task.sources||[]));$("copy-report").textContent="Copied";setTimeout(()=>$("copy-report").textContent="Copy",1500);}
  catch{showError("app-error","Clipboard unavailable. Select and copy the report text manually.");}
});
$("delete-task").addEventListener("click",async()=>{
  const id=state.task?.id;if(!id||!window.confirm("Delete this research task and report?"))return;
  try{await api("/api/tasks/"+encodeURIComponent(id),{method:"DELETE"});state.history=state.history.filter(t=>t.id!==id);resetTask();}
  catch(err){showError("app-error",err.message);}
});
function applyTheme(theme){document.documentElement.dataset.theme=theme;$("theme").textContent=theme==="dark"?"☀":"☾";}
try{applyTheme(localStorage.getItem("agentflow-theme")||"dark");}catch{applyTheme("dark");}
$("theme").addEventListener("click",()=>{const theme=document.documentElement.dataset.theme==="dark"?"light":"dark";applyTheme(theme);try{localStorage.setItem("agentflow-theme",theme);}catch{}});
async function init(){
  try{state.config=await api("/api/config");const user=await api("/api/me");showWorkspace(user);await refreshHistory();}
  catch(err){showAuth();if(err.status!==401)showError("auth-error","Unable to connect to the server. Refresh the page to retry.");}
}
init();
