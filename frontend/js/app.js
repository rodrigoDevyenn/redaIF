const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];
let currentUser = null, classes = [], batches = [], essayTypes = [], activeClassId = null, activeBatchId = null, progressTimer = null;

function toast(message, error=false) {
  const el=$("#toast"); el.textContent=message; el.className=`toast show${error?" error":""}`;
  clearTimeout(toast.timer); toast.timer=setTimeout(()=>el.className="toast",3800);
}
function escapeHtml(value="") {
  return String(value).replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function statusPill(status) {
  const done=["CONCLUIDO","CONCLUIDO_COM_ERROS"].includes(status);
  const error=status==="ERRO"||status==="CONCLUIDO_COM_ERROS";
  return `<span class="pill ${error?"error":done?"done":"wait"}">${escapeHtml(status||"—").replaceAll("_"," ")}</span>`;
}
function showAuth(mode="login") {
  $("#auth-screen").classList.remove("hidden"); $("#app-shell").classList.add("hidden");
  $$(".auth-tab").forEach(b=>b.classList.toggle("active",b.dataset.auth===mode));
  $("#login-form").classList.toggle("hidden",mode!=="login");
  $("#register-form").classList.toggle("hidden",mode!=="register");
}
function showApp(user) {
  currentUser=user;
  $("#auth-screen").classList.add("hidden"); $("#app-shell").classList.remove("hidden");
  const name=user?.nome||user?.email||"Professor";
  $("#profile-name").textContent=name; $("#welcome-name").textContent=name.split(" ")[0];
  $("#avatar").textContent=name.charAt(0).toUpperCase();
  navigate("dashboard"); refreshAll();
}
function navigate(page) {
  $$(".page").forEach(p=>p.classList.add("hidden"));
  $(`#page-${page}`).classList.remove("hidden");
  $$(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
  const titles={dashboard:"Visão geral",classes:"Minhas turmas",batches:"Lotes e redações"};
  $("#page-title").textContent=titles[page]; $("#breadcrumb").textContent=titles[page].toUpperCase();
  if(page==="classes") loadClasses();
  if(page==="batches") loadBatches();
}
async function refreshAll() {
  try {
    currentUser=await Api.get("/auth/eu");
    $("#profile-name").textContent=currentUser.nome; $("#welcome-name").textContent=currentUser.nome.split(" ")[0];
    $("#avatar").textContent=currentUser.nome.charAt(0).toUpperCase();
    await Promise.all([loadClasses(),loadBatches(),loadTypes()]);
    renderDashboard();
  } catch(e) { toast(e.message,true); }
}
async function loadClasses() { classes=await Api.get("/turmas"); renderClasses(); }
async function loadBatches() { batches=await Api.get("/lotes?limite=100"); renderBatches(); }
async function loadTypes() { essayTypes=await Api.get("/tipos-redacao"); }
async function renderDashboard() {
  let studentCount=0;
  for(const c of classes) {
    try { studentCount+=(await Api.get(`/turmas/${c.id}/alunos`)).length; } catch {}
  }
  let done=0;
  for(const b of batches) {
    try { const essays=await Api.get(`/lotes/${b.id}/redacoes`); done+=essays.filter(e=>e.status==="CONCLUIDO").length; } catch {}
  }
  $("#stat-classes").textContent=classes.length;
  $("#stat-students").textContent=studentCount;
  $("#stat-batches").textContent=batches.length;
  $("#stat-done").textContent=done;
  const recent=[...batches].sort((a,b)=>new Date(b.criado_em)-new Date(a.criado_em)).slice(0,5);
  $("#recent-batches").innerHTML=tableBatches(recent);
}
function tableBatches(items) {
  if(!items.length) return `<div class="empty-state">Você ainda não criou nenhum lote. Clique em “Novo lote” para começar.</div>`;
  return `<table class="data-table"><thead><tr><th>Lote</th><th>Tipo</th><th>Tema</th><th>Status</th><th>Data</th><th></th></tr></thead><tbody>${items.map(b=>`<tr><td>#${b.id}</td><td>${escapeHtml(b.tipo_redacao.toUpperCase())}</td><td>${escapeHtml(b.tema||"Sem tema informado")}</td><td>${statusPill(b.status)}</td><td>${new Date(b.criado_em).toLocaleDateString("pt-BR")}</td><td><button class="small-btn" data-detail="${b.id}">Detalhes</button></td></tr>`).join("")}</tbody></table>`;
}
function renderClasses() {
  $("#classes-list").innerHTML=classes.length?classes.map(c=>`<article class="class-card"><span class="pill">ANO ${c.ano}</span><h3>${escapeHtml(c.nome)}</h3><p>${escapeHtml(c.disciplina)} · ${escapeHtml(c.campus)}</p><p>${escapeHtml(c.instituicao)}</p><div class="class-foot"><span>Turma #${c.id}</span><button class="small-btn" data-students="${c.id}">Gerenciar alunos →</button></div></article>`).join(""):`<div class="empty-state">Nenhuma turma cadastrada. Crie sua primeira turma.</div>`;
}
function renderBatches() { $("#batches-list").innerHTML=tableBatches(batches); }
function openBatchDialog() {
  $("#batch-class").innerHTML=classes.map(c=>`<option value="${c.id}">${escapeHtml(c.nome)} — ${escapeHtml(c.disciplina)}</option>`).join("");
  $("#batch-type").innerHTML=essayTypes.map(t=>`<option value="${t.codigo}">${escapeHtml(t.nome)} (até ${t.nota_maxima} pontos)</option>`).join("");
  if(!classes.length) return toast("Cadastre uma turma antes de criar um lote.",true);
  if(!essayTypes.length) return toast("Não foi possível carregar os tipos de redação.",true);
  $("#batch-dialog").showModal();
}
async function openStudents(id) {
  activeClassId=id; const turma=classes.find(c=>c.id===id);
  $("#students-title").textContent=`Alunos — ${turma?.nome||"Turma"}`;
  await loadStudents(); $("#students-dialog").showModal();
}
async function loadStudents() {
  const students=await Api.get(`/turmas/${activeClassId}/alunos`);
  $("#students-list").innerHTML=students.length?`<table class="data-table"><thead><tr><th>Aluno</th><th>Matrícula</th><th>ID</th><th></th></tr></thead><tbody>${students.map(s=>`<tr><td>${escapeHtml(s.nome)}</td><td>${escapeHtml(s.matricula||"—")}</td><td>${s.id}</td><td><button class="small-btn" data-remove-student="${s.id}">Remover</button></td></tr>`).join("")}</tbody></table>`:`<div class="empty-state">Nenhum aluno nesta turma ainda.</div>`;
}
async function openBatchDetail(id) {
  activeBatchId=id; const b=batches.find(x=>x.id===id)||await Api.get(`/lotes/${id}`);
  const [essays,progress]=await Promise.all([Api.get(`/lotes/${id}/redacoes`),Api.get(`/lotes/${id}/progresso`)]);
  $("#detail-title").textContent=`Lote #${id}`;
  $("#detail-content").innerHTML=`<div class="detail-stats"><div class="detail-stat"><b>${progress.total}</b><span>Redações</span></div><div class="detail-stat"><b>${progress.concluidas}</b><span>Concluídas</span></div><div class="detail-stat"><b>${progress.falhas}</b><span>Falhas</span></div><div class="detail-stat"><b>${progress.percentual}%</b><span>Progresso</span></div></div>
  <div class="section-heading"><div><h3>${escapeHtml(b.tipo_redacao.toUpperCase())} · ${escapeHtml(b.tema||"Sem tema")}</h3><p>${statusPill(b.status)}</p></div><div class="essay-actions"><button class="small-btn" data-upload="${id}">＋ Arquivos</button><button class="small-btn" data-process="${id}">Processar lote</button><button class="small-btn" data-refresh="${id}">Atualizar</button></div></div>
  <div class="essay-list">${essays.length?essays.map(e=>`<div class="essay-row"><div><b>${escapeHtml(e.aluno?.nome||e.nome_arquivo)}</b><small>${escapeHtml(e.nome_arquivo)} · ${e.nota_total??"Sem nota"} ${e.requer_revisao?"· Requer revisão":""}</small></div><div class="essay-actions">${statusPill(e.status)} ${e.status==="CONCLUIDO"?`<button class="small-btn" data-review="${e.id}">Ver correção</button>`:""}<button class="small-btn" data-essay="${e.id}">Abrir</button></div></div>`).join(""):`<div class="empty-state">Nenhuma redação enviada para este lote.</div>`}</div>
  <div class="modal-actions"><button class="btn secondary" data-download-pdf="${id}">Baixar pareceres PDF</button><button class="btn secondary" data-download-csv="${id}">Baixar relatório CSV</button></div>`;
  $("#detail-dialog").showModal();
}
function openUpload(id) {
  activeBatchId=id; $("#upload-subtitle").textContent=`Lote #${id}`;
  $("#essay-files").value=""; $("#selected-files").textContent="";
  $("#upload-dialog").showModal();
}
async function processBatch(id) {
  await Api.post(`/lotes/${id}/processar`,{});
  toast("Processamento iniciado. Você pode atualizar o progresso.");
  await loadBatches(); await openBatchDetail(id);
}
async function openEssay(id) {
  const e=await Api.get(`/redacoes/${id}`);
  const correction=e.status==="CONCLUIDO"?await Api.get(`/redacoes/${id}/correcao`):null;
  $("#detail-title").textContent=`Redação #${id}`;
  $("#detail-content").innerHTML=`<div class="detail-stats"><div class="detail-stat"><b>${e.nota_total??"—"}</b><span>Nota atual</span></div><div class="detail-stat"><b>${escapeHtml(e.status)}</b><span>Status</span></div></div>
  <p class="muted"><b>Arquivo:</b> ${escapeHtml(e.nome_arquivo)} · <b>Aluno:</b> ${escapeHtml(e.aluno?.nome||"Não vinculado")}</p>
  <label>Texto extraído<textarea id="essay-text" rows="8" style="width:100%;padding:12px;border:1px solid #dfe5ed;border-radius:9px">${escapeHtml(e.texto_extraido||"")}</textarea></label>
  <div class="modal-actions"><button class="btn secondary" data-save-text="${id}">Salvar texto</button><button class="btn secondary" data-reprocess="${id}">Reprocessar texto</button>${correction?`<button class="btn primary" data-review="${id}">Revisar nota</button>`:""}</div>
  ${correction?`<div class="section-heading"><div><h3>Parecer da correção</h3><p>${escapeHtml(correction.comentario_geral)}</p></div></div><div class="essay-list">${correction.criterios.map(c=>`<div class="essay-row"><div><b>${escapeHtml(c.nome)} (${c.codigo})</b><small>${escapeHtml(c.justificativa)}</small></div><b>${c.nota} / ${c.nota_maxima}</b></div>`).join("")}</div>`:""}`;
  $("#detail-dialog").showModal();
}
async function openReview(id) {
  const c=await Api.get(`/redacoes/${id}/correcao`);
  $("#detail-title").textContent=`Revisar correção #${id}`;
  $("#detail-content").innerHTML=`<p class="muted">A revisão cria uma nova versão e mantém o histórico anterior.</p><form id="review-form"><div class="essay-list">${c.criterios.map((x,i)=>`<div class="essay-row"><div><b>${escapeHtml(x.nome)} (${x.codigo})</b><small>Nota máxima: ${x.nota_maxima}</small></div><input type="number" name="nota_${escapeHtml(x.codigo)}" min="0" max="${x.nota_maxima}" step="1" value="${x.nota}" style="width:100px;padding:8px;border:1px solid #dfe5ed;border-radius:8px"></div>`).join("")}</div><label>Comentário geral<textarea name="comentario_geral" rows="4">${escapeHtml(c.comentario_geral)}</textarea></label><div class="modal-actions"><button class="btn primary">Salvar revisão</button></div></form>`;
  $("#detail-dialog").showModal();
  $("#review-form").addEventListener("submit",async ev=>{
    ev.preventDefault(); const fd=new FormData(ev.currentTarget);
    const criterios=c.criterios.map(x=>({codigo:x.codigo,nota:Number(fd.get(`nota_${x.codigo}`))}));
    await Api.patch(`/correcoes/${c.id}`,{criterios,comentario_geral:fd.get("comentario_geral")});
    toast("Revisão salva em uma nova versão."); await openBatchDetail(activeBatchId);
  });
}

$$(".auth-tab").forEach(b=>b.addEventListener("click",()=>showAuth(b.dataset.auth)));
$("#login-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { const token=await Api.login(f.get("email"),f.get("senha")); localStorage.setItem("redaif_token",token.access_token); showApp(await Api.get("/auth/eu")); }
  catch(err){toast(err.message,true);}
});
$("#register-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { await Api.post("/auth/cadastro",{nome:f.get("nome"),email:f.get("email"),senha:f.get("senha")}); toast("Conta criada. Agora entre com seu e-mail e senha."); showAuth("login"); }
  catch(err){toast(err.message,true);}
});
$("#logout-btn").addEventListener("click",()=>{localStorage.removeItem("redaif_token");showAuth();});
$$(".nav-item").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.page)));
$$("[data-go]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.go)));
$("#new-class-btn").addEventListener("click",()=>$("#class-dialog").showModal());
$("#new-batch-btn").addEventListener("click",openBatchDialog);
$("#class-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { await Api.post("/turmas",{instituicao:f.get("instituicao"),campus:f.get("campus"),disciplina:f.get("disciplina"),nome:f.get("nome"),ano:Number(f.get("ano"))}); $("#class-dialog").close(); e.currentTarget.reset(); await loadClasses(); await renderDashboard(); toast("Turma criada com sucesso."); }
  catch(err){toast(err.message,true);}
});
$("#student-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { await Api.post(`/turmas/${activeClassId}/alunos`,{nome:f.get("nome"),matricula:f.get("matricula")||null}); e.currentTarget.reset(); await loadStudents(); toast("Aluno adicionado."); }
  catch(err){toast(err.message,true);}
});
$("#csv-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { const fd=new FormData(); fd.append("arquivo",f.get("arquivo")); const r=await Api.upload(`/turmas/${activeClassId}/alunos/importar`,fd); await loadStudents(); toast(`Importação concluída: ${r.importados} importados, ${r.ignorados} ignorados.`); }
  catch(err){toast(err.message,true);}
});
$("#batch-form").addEventListener("submit",async e=>{
  e.preventDefault(); const f=new FormData(e.currentTarget);
  try { const b=await Api.post("/lotes",{turma_id:Number(f.get("turma_id")),tipo_redacao:f.get("tipo_redacao"),tema:f.get("tema")||null,textos_motivadores:[]}); $("#batch-dialog").close(); await loadBatches(); await openUpload(b.id); toast(`Lote #${b.id} criado.`); }
  catch(err){toast(err.message,true);}
});
$("#essay-files").addEventListener("change",e=>$("#selected-files").textContent=`${e.target.files.length} arquivo(s) selecionado(s).`);
$("#upload-form").addEventListener("submit",async e=>{
  e.preventDefault(); const files=$("#essay-files").files;
  if(!files.length||files.length>50) return toast("Selecione de 1 a 50 arquivos.",true);
  try { const fd=new FormData(); [...files].forEach(file=>fd.append("arquivos",file)); await Api.upload(`/lotes/${activeBatchId}/redacoes`,fd); $("#upload-dialog").close(); toast("Arquivos enviados. Inicie o processamento quando estiver pronto."); await loadBatches(); await openBatchDetail(activeBatchId); }
  catch(err){toast(err.message,true);}
});
document.addEventListener("click",async e=>{
  const t=e.target.closest("button"); if(!t)return;
  try {
    if(t.dataset.close) $( `#${t.dataset.close}`).close();
    if(t.dataset.students) await openStudents(Number(t.dataset.students));
    if(t.dataset.detail) await openBatchDetail(Number(t.dataset.detail));
    if(t.dataset.upload) openUpload(Number(t.dataset.upload));
    if(t.dataset.process) await processBatch(Number(t.dataset.process));
    if(t.dataset.refresh) await openBatchDetail(Number(t.dataset.refresh));
    if(t.dataset.essay) await openEssay(Number(t.dataset.essay));
    if(t.dataset.review) await openReview(Number(t.dataset.review));
    if(t.dataset.removeStudent){await Api.request(`/turmas/${activeClassId}/alunos/${t.dataset.removeStudent}`,{method:"DELETE",headers:Api.headers(false)});await loadStudents();toast("Aluno removido.");}
    if(t.dataset.downloadPdf) await Api.download(`/lotes/${t.dataset.downloadPdf}/pareceres.pdf`,`pareceres_lote_${t.dataset.downloadPdf}.pdf`);
    if(t.dataset.downloadCsv) await Api.download(`/lotes/${t.dataset.downloadCsv}/relatorio.csv`,`notas_lote_${t.dataset.downloadCsv}.csv`);
    if(t.dataset.saveText){await Api.patch(`/redacoes/${t.dataset.saveText}`,{texto_extraido:$("#essay-text").value});toast("Texto atualizado.");}
    if(t.dataset.reprocess){await Api.post(`/redacoes/${t.dataset.reprocess}/reprocessar`,{etapa:"correcao"});toast("Reprocessamento iniciado.");}
  } catch(err){toast(err.message,true);}
});
document.addEventListener("click",e=>{if(e.target.matches("dialog"))e.target.close();});
(async()=>{
  const token=Api.token();
  if(token){try{showApp(await Api.get("/auth/eu"));}catch{localStorage.removeItem("redaif_token");showAuth();}}
})();
