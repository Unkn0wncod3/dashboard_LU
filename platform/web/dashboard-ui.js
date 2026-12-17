const roleNames = {admin:"Admin",oberbuergermeister:"Oberbürgermeister",bereichsleitung:"Bereichsleitung",abteilungsleitung:"Abteilungsleitung",mitarbeiter:"Mitarbeiter"};
const capabilityNames = {dashboard_layout:"Persönliches Layout ändern",dashboard_create:"Dashboard erstellen",dashboard_edit:"Dashboard-Inhalt ändern",dashboard_rename:"Dashboard umbenennen",dashboard_assign:"Dashboard zuordnen",dashboard_delete:"Dashboard löschen"};
const can = name => state.user.role === "admin" || state.user.capabilities?.includes(name);
const option = (value,label) => { const item=node("option","",label); item.value=value; return item; };
const action = (label,run,style="secondary") => { const button=node("button",style,label); button.type="button"; button.addEventListener("click",()=>Promise.resolve(run()).catch(error=>message(error.message))); return button; };
const pathFor = (route,detail) => ({overview:"/uebersicht",departments:"/uebersicht",department:`/abteilungen/${encodeURIComponent(detail)}`,dashboard:`/dashboards/${encodeURIComponent(detail)}`,management:"/dashboardverwaltung",manageDashboard:`/dashboardverwaltung/${encodeURIComponent(detail)}`,catalog:"/module",group:`/module/${encodeURIComponent(detail)}`,module:`/teilmodule/${encodeURIComponent(detail)}`,map:"/karte",builder:"/dashboard-erstellen",users:"/benutzer",permissions:"/rechte",account:"/konto",category:`/kategorien/${encodeURIComponent(detail)}`})[route] || "/uebersicht";
function fromPath() { const bits=location.pathname.split("/").filter(Boolean).map(decodeURIComponent); const routes={uebersicht:"overview",abteilungen:"department",dashboards:"dashboard",dashboardverwaltung:bits.length>1?"manageDashboard":"management",module:bits.length>1?"group":"catalog",teilmodule:"module",karte:"map","dashboard-erstellen":"builder",benutzer:"users",rechte:"permissions",konto:"account",kategorien:"category"}; return [routes[bits[0]] || "overview",bits[1] || null]; }
function showWorkspace() { $("#login-view").hidden=true; $("#workspace").hidden=false; $("#identity").hidden=false; $("#user-name").textContent=state.user.display_name||state.user.id; renderNav(); const [route,detail]=fromPath(); navigate(route,detail,false); }
function renderNav() { const nav=$("#navigation"); clear(nav); const views=[["overview","Übersicht"],["map","Karte"],["catalog","Module"]]; if(state.user.role==="admin"||Object.keys(capabilityNames).some(key=>key!=="dashboard_layout"&&can(key)))views.push(["management","Dashboardverwaltung"]); if(state.user.role==="admin")views.push(["users","Benutzerverwaltung"],["permissions","Berechtigungen"]); views.push(["account","Mein Konto"]); for(const [route,label] of views){const button=action(label,()=>navigate(route),"nav-button");button.dataset.route=route;nav.append(button);} }
async function navigate(route,detail=null,push=true) { if(push) history.pushState({},"",pathFor(route,detail)); state.route=route;message(""); const active=({department:"overview",dashboard:"overview",manageDashboard:"management",group:"catalog",module:"catalog",category:"catalog"})[route]||route; document.querySelectorAll(".nav-button").forEach(button=>button.classList.toggle("active",button.dataset.route===active)); const titles={overview:"Übersicht",department:"Abteilung",dashboard:"Dashboard",management:"Dashboardverwaltung",manageDashboard:"Dashboard bearbeiten",catalog:"Module",group:"Modul",module:"Teilmodul",map:"Karte",builder:"Dashboard erstellen",users:"Benutzerverwaltung",permissions:"Berechtigungen",account:"Mein Konto",category:"Meldekategorie"}; $("#page-title").textContent=titles[route]||"Dashboard"; $("#page-intro").textContent=""; const region=$("#content-region");clear(region); try { if(route==="overview") await renderOverview(region); else if(route==="department") await renderDepartmentPage(detail,region); else if(route==="dashboard") await renderDashboardPage(detail,region); else if(route==="management") await renderManagementPage(region); else if(route==="manageDashboard") await renderDashboardPage(detail,region,true); else if(route==="catalog") await renderCatalogPage(region); else if(route==="group") await renderGroupPage(detail,region); else if(route==="module") await renderModuleDetail(detail,region); else if(route==="category") await renderCategory(detail,region); else if(route==="builder") await renderBuilderPage(region); else if(route==="map") await renderMap(region); else if(route==="users") await renderUsersPage(region); else if(route==="permissions") await renderPermissionsPage(region); else if(route==="account") renderAccount(region); } catch(error){message(error.message);} }
window.addEventListener("popstate",()=>{const [route,detail]=fromPath();navigate(route,detail,false);});

async function renderManagementPage(region){
  if(state.user.role!=="admin"&&!Object.keys(capabilityNames).some(key=>key!=="dashboard_layout"&&can(key)))throw new Error("Nicht berechtigt");
  if(can("dashboard_create"))region.append(action("Dashboard erstellen",()=>navigate("builder"),"primary"));
  if(state.user.role==="admin"){
    const form=node("form","toolbar section-space"),input=node("input"),submit=node("button","primary","Abteilung erstellen");
    input.placeholder="Neue Abteilung";input.required=true;input.maxLength=80;submit.type="submit";form.append(input,submit);
    form.addEventListener("submit",async event=>{event.preventDefault();await api("/api/departments",{method:"POST",body:JSON.stringify({title:input.value})});await navigate("management",null,false);});region.append(form);
  }
  const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);
  const panel=node("section","panel section-space");panel.append(node("h2","","Dashboards"));
  for(const dashboard of dashboards){const row=node("div","catalog-row");row.append(node("span","",dashboard.title),action("Bearbeiten →",()=>navigate("manageDashboard",dashboard.id)));panel.append(row);}region.append(panel);
  if(state.user.role==="admin"){
    const section=node("section","panel section-space");section.append(node("h2","","Abteilungen"));
    for(const department of departments){const row=node("div","catalog-row");row.append(node("span","",department.title),action("Umbenennen",async()=>{const title=prompt("Neuer Abteilungsname",department.title);if(title?.trim()){await api(`/api/departments/${encodeURIComponent(department.id)}`,{method:"PATCH",body:JSON.stringify({title:title.trim()})});await navigate("management",null,false);}}));if(!department.dashboard_count)row.append(action("Löschen",async()=>{if(confirm(`Abteilung „${department.title}“ löschen?`)){await api(`/api/departments/${encodeURIComponent(department.id)}`,{method:"DELETE"});await navigate("management",null,false);}}));section.append(row);}region.append(section);
  }
}

async function renderOverview(region){
  const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);
  region.append(node("p","muted",`${dashboards.length} Dashboards · ${departments.length} Abteilungen`));
  const grid=node("div","grid section-space");
  for(const department of departments){
    const card=node("article","panel directory-card");card.append(node("h2","",department.title),node("p","muted",`${department.dashboard_count} Dashboards`),action("Öffnen →",()=>navigate("department",department.id),"module-open"));
    grid.append(card);
  }
  region.append(grid);
}
async function renderDepartmentPage(id,region){const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);const department=departments.find(item=>item.id===id);if(!department)throw new Error("Abteilung nicht gefunden");$("#page-title").textContent=department.title;region.append(action("← Übersicht",()=>navigate("overview")));const grid=node("div","grid section-space");for(const dashboard of dashboards.filter(item=>item.department_ids.includes(id))){const card=node("article","panel directory-card");card.append(node("h2","",dashboard.title),action("Öffnen →",()=>navigate("dashboard",dashboard.id),"module-open"));grid.append(card);}if(!grid.children.length)grid.append(node("p","panel","Hier gibt es noch kein Dashboard."));region.append(grid);}
function blockKey(item){return item.group_id?`g:${item.group_id}`:`m:${item.module_id}`;}
function createBlock(block){
  const wrap=node("section","dashboard-tile");wrap.dataset.id=block.id;
  wrap.style.gridColumn=`span ${Math.min(block.width,innerWidth<1050?2:4)}`;
  wrap.style.gridRow=`span ${block.height}`;
  wrap.append(metricCard(block.submodules[0]));
  return wrap;
}
async function renderDashboardPage(id,region,manage=false){
  if(!id)throw new Error("Dashboard nicht gefunden");
  const dashboard=await api(`/api/dashboards/${encodeURIComponent(id)}`);
  $("#page-title").textContent=dashboard.title;
  const controls=node("div","toolbar");
  controls.append(action(manage?"← Dashboardverwaltung":"← Abteilung",()=>navigate(manage?"management":"department",dashboard.department_id)));
  if(manage&&can("dashboard_rename"))controls.append(action("Umbenennen",async()=>{const title=prompt("Neuer Dashboardtitel",dashboard.title);if(title&&title.trim()){await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"PATCH",body:JSON.stringify({title:title.trim()})});await navigate("manageDashboard",id,false);}}));
  if(manage&&can("dashboard_edit"))controls.append(action("Inhalt bearbeiten",()=>renderBlockEditor(dashboard,region)));
  if(manage&&can("dashboard_assign")){
    const departments=await api("/api/departments"),selected=new Set(dashboard.department_ids),picker=node("select"),tags=node("div","toolbar");
    picker.setAttribute("aria-label","Abteilung hinzufügen");for(const item of departments)picker.append(option(item.id,item.title));
    function draw(){clear(tags);for(const departmentId of selected){const item=departments.find(entry=>entry.id===departmentId);tags.append(action(`${item?.title||departmentId} ×`,()=>{if(selected.size>1){selected.delete(departmentId);draw();}}));}}
    draw();controls.append(picker,action("Hinzufügen",()=>{selected.add(picker.value);draw();}),tags,action("Zuordnung speichern",async()=>{await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"PATCH",body:JSON.stringify({title:dashboard.title,department_id:[...selected][0],department_ids:[...selected]})});message("Abteilungen gespeichert.");}));

    if(state.user.role==="admin"&&dashboard.id==="legacy-maengel")await renderMaengelRefresh(controls,region,id);
  }
  if(manage&&can("dashboard_delete"))controls.append(action("Dashboard löschen",async()=>{if(!confirm(`Dashboard „${dashboard.title}“ löschen?`))return;await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"DELETE"});await navigate("management");}));
  region.append(controls);
  const grid=node("div","dashboard-grid");region.append(grid);
  const blocks=[...dashboard.blocks];let dragged=null;
  async function save(){await api(`/api/dashboards/${encodeURIComponent(id)}/layout`,{method:"PUT",body:JSON.stringify(blocks.map((block,position)=>({block_id:block.block_id,module_id:block.module_id,position,width:block.width,height:block.height})))});}
  function move(block,offset){const from=blocks.findIndex(item=>item.id===block.id),to=Math.max(0,Math.min(blocks.length-1,from+offset));if(from===to)return;blocks.splice(to,0,blocks.splice(from,1)[0]);draw();save().catch(error=>message(error.message));}
  function draw(){
    clear(grid);
    for(const block of blocks){
      const element=createBlock(block);
      if(can("dashboard_layout")){
        const moveHandle=node("button","move-handle","⠿");moveHandle.type="button";moveHandle.draggable=true;
        moveHandle.title="Feld verschieben";moveHandle.setAttribute("aria-label",`${block.title} verschieben`);
        moveHandle.addEventListener("dragstart",event=>{dragged=block.id;event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("text/plain",block.id);element.classList.add("dragging");});
        moveHandle.addEventListener("dragend",()=>{dragged=null;element.classList.remove("dragging");});
        moveHandle.addEventListener("keydown",event=>{if(event.key==="ArrowLeft"||event.key==="ArrowUp"){event.preventDefault();move(block,-1);}if(event.key==="ArrowRight"||event.key==="ArrowDown"){event.preventDefault();move(block,1);}});
        element.addEventListener("dragover",event=>{if(dragged&&dragged!==block.id){event.preventDefault();element.classList.add("drop-target");}});
        element.addEventListener("dragleave",()=>element.classList.remove("drop-target"));
        element.addEventListener("drop",event=>{event.preventDefault();element.classList.remove("drop-target");const from=blocks.findIndex(item=>item.id===dragged),to=blocks.findIndex(item=>item.id===block.id);if(from<0||to<0)return;blocks.splice(to,0,blocks.splice(from,1)[0]);dragged=null;draw();save().catch(error=>message(error.message));});
        const resizeHandle=node("button","resize-handle","↘");resizeHandle.type="button";resizeHandle.title="Feldgröße im Raster ziehen";resizeHandle.setAttribute("aria-label",`${block.title} vergrößern oder verkleinern`);
        resizeHandle.addEventListener("pointerdown",event=>{
          event.preventDefault();event.stopPropagation();const startX=event.clientX,startY=event.clientY,startWidth=block.width,startHeight=block.height;
          resizeHandle.setPointerCapture(event.pointerId);element.classList.add("resizing");
          const columns=innerWidth<720?1:innerWidth<1050?2:4;
          const columnStep=(grid.clientWidth+12)/columns,rowStep=108;
          resizeHandle.onpointermove=next=>{
            block.width=Math.max(1,Math.min(4,startWidth+Math.round((next.clientX-startX)/columnStep)));
            block.height=Math.max(1,Math.min(4,startHeight+Math.round((next.clientY-startY)/rowStep)));
            element.style.gridColumn=`span ${Math.min(block.width,columns)}`;element.style.gridRow=`span ${block.height}`;
          };
          const finish=()=>{resizeHandle.onpointermove=null;resizeHandle.onpointerup=null;resizeHandle.onpointercancel=null;element.classList.remove("resizing");if(block.width!==startWidth||block.height!==startHeight)save().catch(error=>message(error.message));};
          resizeHandle.onpointerup=finish;resizeHandle.onpointercancel=finish;
        });
        resizeHandle.addEventListener("keydown",event=>{if(event.key.startsWith("Arrow")){event.preventDefault();if(event.key==="ArrowRight")block.width=Math.min(4,block.width+1);if(event.key==="ArrowLeft")block.width=Math.max(1,block.width-1);if(event.key==="ArrowDown")block.height=Math.min(4,block.height+1);if(event.key==="ArrowUp")block.height=Math.max(1,block.height-1);draw();save().catch(error=>message(error.message));}});
        element.append(moveHandle,resizeHandle);
      }
      grid.append(element);
    }
  }
  draw();
}
async function renderMaengelRefresh(controls,region,dashboardId){
  const status=node("span","muted");let refreshAfterSuccess=false,lastFinished=null,firstStatus=true;
  const button=action("Webdaten aktualisieren",async()=>{
    await api("/api/admin/sources/maengelmelder/refresh",{method:"POST"});
    refreshAfterSuccess=true;button.disabled=true;status.textContent="Abruf gestartet …";
    setTimeout(update,2000);
  });
  controls.append(button,status);
  async function update(){
    if(!region.isConnected||state.route!=="dashboard")return;
    const info=await api("/api/admin/sources/maengelmelder/refresh");
    const run=info.run;
    button.disabled=!info.available||["queued","running"].includes(run?.state);
    if(!info.available)status.textContent=info.reason;
    else if(run?.state==="queued"||run?.state==="running")status.textContent="Abruf läuft …";
    else if(run?.state==="succeeded")status.textContent=`Letzter Abruf: ${run.summary?.neue_meldungen??0} neue Meldungen`;
    else if(run?.state==="blocked"||run?.state==="failed")status.textContent=run.message||"Abruf nicht abgeschlossen";
    else status.textContent="Noch kein Webabgleich gestartet";
    if(info.schedule?.enabled){
      const interval=info.schedule.interval_minutes;
      status.textContent+=info.available&&info.schedule.next_run_at
        ?` · Automatisch alle ${interval} Min., nächster Abruf ${new Date(info.schedule.next_run_at).toLocaleString("de-DE")}`
        :` · Automatik (${interval} Min.) konfiguriert, aber gesperrt`;
    }
    const finished=run?.finished_at||null;
    const changed=!firstStatus&&finished&&finished!==lastFinished;
    firstStatus=false;lastFinished=finished;
    if(run?.state==="succeeded"&&(refreshAfterSuccess||changed)){
      refreshAfterSuccess=false;await navigate("dashboard",dashboardId,false);return;
    }
    setTimeout(update,["queued","running"].includes(run?.state)?2000:30000);
  }
  await update();
}
async function renderBlockEditor(dashboard,region){const groups=await api("/api/module-groups");const panel=node("section","panel section-space");panel.append(node("h2","","Inhalt auswählen"));const selected=dashboard.selected_items.map(item=>item.group_id?{group_id:item.group_id}:{module_id:item.module_id});const list=node("div");panel.append(list);const picker=modulePicker(groups,selected,()=>draw(),true);panel.append(picker);const save=action("Inhalt speichern",async()=>{await api(`/api/dashboards/${encodeURIComponent(dashboard.id)}/blocks`,{method:"PUT",body:JSON.stringify(selected)});await navigate("manageDashboard",dashboard.id,false);},"primary");panel.append(save);region.prepend(panel);function draw(){clear(list);for(const [index,item] of selected.entries()){const group=item.group_id?groups.find(g=>g.id===item.group_id):null;const child=item.module_id?groups.flatMap(g=>g.submodules).find(m=>m.id===item.module_id):null;const row=node("div","catalog-row");row.append(node("span","",group?.title||child?.title||"Modul"),action("Entfernen",()=>{selected.splice(index,1);draw();}));list.append(row);}}draw();}

function modulePicker(groups,selected,onChange,withGroup){
  const box=node("div","module-picker"),search=node("input"),list=node("div");
  search.type="search";search.placeholder="Module und Teilmodule suchen";search.setAttribute("aria-label","Module suchen");box.append(search,list);
  function draw(){
    clear(list);const term=search.value.toLocaleLowerCase("de").trim();
    for(const group of groups){
      const children=group.submodules.filter(item=>!term||group.title.toLocaleLowerCase("de").includes(term)||item.title.toLocaleLowerCase("de").includes(term));
      if(!children.length)continue;
      const details=node("details","picker-group");details.append(node("summary","",`${group.title} · ${children.length}`));if(term)details.open=true;
      if(withGroup){
        const addGroup=action(selected.some(item=>item.group_id===group.id)?"Ganzes Modul hinzugefügt":"Ganzes Modul hinzufügen",()=>{
          if(selected.some(item=>item.group_id===group.id))return;
          const ids=new Set(group.submodules.map(item=>item.id));
          for(let index=selected.length-1;index>=0;index--)if(ids.has(selected[index].module_id))selected.splice(index,1);
          selected.push({group_id:group.id});onChange();draw();
        });details.append(addGroup);
      }
      for(const child of children){
        const inGroup=selected.some(item=>item.group_id===group.id),added=selected.some(item=>item.module_id===child.id);
        const row=node("div","catalog-row"),add=action(inGroup?"Im ganzen Modul enthalten":added?"Hinzugefügt":"Hinzufügen",()=>{
          if(inGroup||added)return;selected.push({module_id:child.id});onChange();draw();
        },"module-open");add.disabled=inGroup||added;row.append(node("span","",child.title),add);details.append(row);
      }
      list.append(details);
    }
  }
  search.addEventListener("input",draw);draw();return box;
}

async function renderCatalogPage(region){const groups=await api("/api/module-groups");const search=node("input");search.type="search";search.placeholder="Module durchsuchen";search.setAttribute("aria-label","Module durchsuchen");region.append(search);const list=node("div","catalog-groups");region.append(list);function draw(){clear(list);const term=search.value.toLocaleLowerCase("de").trim();for(const group of groups){const children=group.submodules.filter(item=>!term||group.title.toLocaleLowerCase("de").includes(term)||item.title.toLocaleLowerCase("de").includes(term));if(!children.length)continue;const card=node("article","panel");const head=node("div","panel-heading");head.append(node("h2","",group.title),action("Modul öffnen →",()=>navigate("group",group.id),"module-open"));card.append(head);const details=node("details");details.append(node("summary","muted",`${children.length} ${children.length===1?"Teilmodul":"Teilmodule"}`));if(term)details.open=true;for(const child of children){const row=node("div","catalog-row");row.append(node("span","",child.title),action("Öffnen",()=>navigate("module",child.id),"module-open"));details.append(row);}card.append(details);list.append(card);}}search.addEventListener("input",draw);draw();}
async function renderGroupPage(id,region){
  const groups=await api("/api/module-groups");const group=groups.find(item=>item.id===id);
  if(!group)throw new Error("Modul nicht gefunden");
  $("#page-title").textContent=group.title;region.append(action("← Module",()=>navigate("catalog")));
  const list=node("section","panel section-space");list.append(node("h2","","Teilmodule"));for(const child of group.submodules){const row=node("div","catalog-row");row.append(node("span","",child.title),action("Einzeln öffnen →",()=>navigate("module",child.id),"module-open"));list.append(row);}region.append(list);

}

async function renderBuilderPage(region){
  if(!can("dashboard_create"))throw new Error("Nicht berechtigt");
  const departments=await api("/api/departments");
  const panel=node("section","panel"),form=node("form","builder");panel.append(form);
  const title=labeledInput("Titel","text",form);title.required=true;title.maxLength=100;
  const depLabel=node("label","","Abteilung"),department=node("select");
  for(const item of departments)department.append(option(item.id,item.title));depLabel.append(department);form.append(depLabel);
  const selectedDepartments=new Set(),departmentTags=node("div","toolbar");form.append(action("Abteilung hinzufügen",()=>{selectedDepartments.add(department.value);drawDepartments();}),departmentTags);
  function drawDepartments(){clear(departmentTags);for(const id of selectedDepartments)departmentTags.append(action(`${departments.find(item=>item.id===id)?.title||id} ×`,()=>{selectedDepartments.delete(id);drawDepartments();}));}
  const viewLabel=node("label","","Darstellung"),view=node("select");
  view.append(option("overview","Übersicht"),option("department","Dashboard"));viewLabel.append(view);form.append(viewLabel);
  form.append(node("h2","","Inhalt"));const selected=[],selectedList=node("div"),pickerHolder=node("div");form.append(selectedList,pickerHolder);
  function drawSelected(){clear(selectedList);for(const [index,item] of selected.entries()){
    const row=node("div","catalog-row");row.append(node("span","",item.group_id?`Modul: ${item.group_id}`:`Teilmodul: ${item.module_id}`),action("Entfernen",()=>{selected.splice(index,1);drawSelected();}));selectedList.append(row);
  }}
  async function loadPicker(){clear(pickerHolder);selected.splice(0);drawSelected();const groups=await api("/api/module-groups");pickerHolder.append(modulePicker(groups,selected,drawSelected,true));}
  view.addEventListener("change",()=>loadPicker().catch(error=>message(error.message)));await loadPicker();
  const submit=node("button","primary","Dashboard erstellen");submit.type="submit";form.append(submit);
  form.addEventListener("submit",async event=>{event.preventDefault();if(!selected.length){message("Bitte ein Modul oder Teilmodul wählen.");return;}
    try{selectedDepartments.add(department.value);const result=await api("/api/dashboards",{method:"POST",body:JSON.stringify({title:title.value.trim(),view:view.value,department_id:department.value,department_ids:[...selectedDepartments],items:selected})});await navigate("manageDashboard",result.id);}catch(error){message(error.message);}
  });region.append(panel);
}
async function renderPermissionsPage(region){if(state.user.role!=="admin")throw new Error("Nicht berechtigt");const data=await api("/api/admin/permissions");const select=node("select");select.setAttribute("aria-label","Rolle auswählen");for(const role of data.roles)select.append(option(role,roleNames[role]));region.append(select);const content=node("div");region.append(content);function draw(){clear(content);const role=select.value;const capabilityPanel=node("section","panel section-space");capabilityPanel.append(node("h2","","Dashboard-Berechtigungen"));for(const [key,label] of Object.entries(capabilityNames).filter(([key])=>key==="dashboard_layout")){const record=data.capabilities.find(item=>item.role===role&&item.capability===key);const row=node("div","catalog-row");const button=action(record?.enabled?"Erlaubt":"Nicht erlaubt",async()=>{const enabled=!record.enabled;await api(`/api/admin/roles/${role}/capabilities/${key}`,{method:"PUT",body:JSON.stringify({enabled})});record.enabled=enabled;button.textContent=enabled?"Erlaubt":"Nicht erlaubt";});row.append(node("span","",label),button);capabilityPanel.append(row);}content.append(capabilityPanel);const modulePanel=node("section","panel section-space");modulePanel.append(node("h2","","Modulrechte"));const search=node("input");search.type="search";search.placeholder="Teilmodule suchen";modulePanel.append(search);const list=node("div");modulePanel.append(list);function drawModules(){clear(list);const term=search.value.toLocaleLowerCase("de");for(const group of data.groups){const children=data.modules.filter(item=>item.group_id===group.id&&(!term||group.title.toLocaleLowerCase("de").includes(term)||item.title.toLocaleLowerCase("de").includes(term)));if(!children.length)continue;const details=node("details","picker-group");details.append(node("summary","",`${group.title} · ${children.length}`));if(term)details.open=true;for(const child of children){const enabled=data.module_permissions.some(item=>item.role===role&&item.module_id===child.id);const row=node("div","catalog-row");const button=action(enabled?"Erlaubt":"Nicht erlaubt",async()=>{const next=!data.module_permissions.some(item=>item.role===role&&item.module_id===child.id);await api(`/api/admin/roles/${role}/modules/${encodeURIComponent(child.id)}`,{method:"PUT",body:JSON.stringify({can_read:next})});data.module_permissions=data.module_permissions.filter(item=>!(item.role===role&&item.module_id===child.id));if(next)data.module_permissions.push({role,module_id:child.id});button.textContent=next?"Erlaubt":"Nicht erlaubt";});row.append(node("span","",child.title),button);details.append(row);}list.append(details);}}search.addEventListener("input",drawModules);drawModules();content.append(modulePanel);}select.addEventListener("change",draw);draw();}

async function renderUsersPage(region){if(state.user.role!=="admin")throw new Error("Nicht berechtigt");const users=await api("/api/admin/users");const search=node("input");search.type="search";search.placeholder="Nutzer suchen";search.setAttribute("aria-label","Nutzer suchen");region.append(search);const panel=node("section","panel section-space");region.append(panel);const rows=[];for(const user of users){const row=node("div","catalog-row user-row");rows.push(row);const details=node("div","user-details");details.append(node("strong","",user.display_name||user.id),node("span","muted",`${user.id} · ${user.email||"Keine E-Mail"}`),node("span","pill",roleNames[user.role]||user.role));if(user.id!==state.user.id){const role=node("select");role.setAttribute("aria-label",`Rolle von ${user.id}`);for(const name of Object.keys(roleNames))role.append(option(name,roleNames[name]));role.value=user.role;role.addEventListener("change",async()=>{try{await api(`/api/admin/users/${encodeURIComponent(user.id)}/role`,{method:"PATCH",body:JSON.stringify({role:role.value})});await navigate("users",null,false);}catch(error){message(error.message);role.value=user.role;}});details.append(role);const rights=action("Teilmodule",()=>openUserRights(user.id,row));details.append(rights,action("Abteilungen und Rechte",()=>openUserAssignments(user.id,row)),action("Profil",()=>openUserProfile(user,row)));const reset=node("details");reset.append(node("summary","","Passwort setzen"));const form=node("form","reset-form");const password=labeledInput("Neues Passwort","password",form);password.required=true;password.minLength=12;const save=node("button","primary","Speichern");save.type="submit";form.append(save);form.addEventListener("submit",async event=>{event.preventDefault();try{await api(`/api/admin/users/${encodeURIComponent(user.id)}/password`,{method:"POST",body:JSON.stringify({new_password:password.value})});password.value="";reset.open=false;message("Passwort geändert.");}catch(error){message(error.message);}});reset.append(form);details.append(reset,action("Löschen",async()=>{if(!confirm(`Konto ${user.id} löschen?`))return;await api(`/api/admin/users/${encodeURIComponent(user.id)}`,{method:"DELETE"});await navigate("users",null,false);}));}row.append(details);panel.append(row);}search.addEventListener("input",()=>{const term=search.value.toLocaleLowerCase("de");for(const row of rows)row.hidden=!row.textContent.toLocaleLowerCase("de").includes(term);});const form=node("form","builder section-space");form.append(node("h2","","Konto anlegen"));const id=labeledInput("Kennung","text",form);id.required=true;id.pattern="[a-z](?:[a-z0-9._]|-){2,79}";id.maxLength=80;id.title="3 bis 80 Zeichen: Kleinbuchstaben, Ziffern, Punkt, Unterstrich oder Bindestrich; erstes Zeichen ein Kleinbuchstabe";id.autocomplete="off";const roleLabel=node("label","","Rolle");const role=node("select");for(const name of Object.keys(roleNames))role.append(option(name,roleNames[name]));roleLabel.append(role);form.append(roleLabel);const email=labeledInput("E-Mail","email",form);email.required=true;email.maxLength=254;const displayName=labeledInput("Name / Anzeigename","text",form);displayName.required=true;displayName.maxLength=100;const password=labeledInput("Startpasswort (mindestens 12 Zeichen)","password",form);password.required=true;password.minLength=12;password.maxLength=200;password.autocomplete="new-password";const submit=node("button","primary","Konto anlegen");submit.type="submit";form.append(submit);form.addEventListener("submit",async event=>{event.preventDefault();try{await api("/api/admin/users",{method:"POST",body:JSON.stringify({id:id.value,role:role.value,password:password.value,email:email.value,display_name:displayName.value})});await navigate("users",null,false);}catch(error){message(error.message);}});region.append(form);}
function openUserProfile(user,row){
  row.querySelector(".user-profile")?.remove();const form=node("form","user-profile builder"),email=labeledInput("E-Mail","email",form),name=labeledInput("Name / Anzeigename","text",form);
  email.value=user.email||"";email.required=true;email.maxLength=254;name.value=user.display_name||"";name.required=true;name.maxLength=100;
  const save=node("button","primary","Profil speichern");save.type="submit";form.append(save);form.addEventListener("submit",async event=>{event.preventDefault();await api(`/api/admin/users/${encodeURIComponent(user.id)}/profile`,{method:"PATCH",body:JSON.stringify({email:email.value,display_name:name.value})});await navigate("users",null,false);});row.append(form);
}
async function openUserAssignments(userId,row){
  row.querySelector(".user-assignments")?.remove();
  const [departments,grants,capabilities]=await Promise.all([api("/api/departments"),api(`/api/admin/users/${encodeURIComponent(userId)}/departments`),api(`/api/admin/users/${encodeURIComponent(userId)}/capabilities`)]);
  const selected=new Set(grants.map(item=>item.department_id)),allowed=new Set(capabilities.map(item=>item.capability)),box=node("div","user-assignments panel");
  box.append(node("h3","","Abteilungen"));const picker=node("select"),tags=node("div","toolbar");for(const item of departments)picker.append(option(item.id,item.title));
  function draw(){clear(tags);for(const id of selected)tags.append(action(`${departments.find(item=>item.id===id)?.title||id} ×`,()=>{selected.delete(id);draw();}));}
  draw();box.append(picker,action("Hinzufügen",()=>{selected.add(picker.value);draw();}),tags,action("Abteilungen speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(userId)}/departments`,{method:"PUT",body:JSON.stringify({department_ids:[...selected]})});message("Abteilungen gespeichert.");}));
  box.append(node("h3","","Dashboardverwaltung"));for(const key of ["dashboard_create","dashboard_rename","dashboard_edit","dashboard_assign","dashboard_delete"]){const button=action(allowed.has(key)?"Erlaubt":"Nicht erlaubt",()=>{allowed.has(key)?allowed.delete(key):allowed.add(key);button.textContent=allowed.has(key)?"Erlaubt":"Nicht erlaubt";});const line=node("div","catalog-row");line.append(node("span","",capabilityNames[key]),button);box.append(line);}
  box.append(action("Berechtigungen speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(userId)}/capabilities`,{method:"PUT",body:JSON.stringify({capabilities:[...allowed]})});message("Berechtigungen gespeichert.");},"primary"));row.append(box);
}
async function openUserRights(userId,row){
  row.querySelector(".user-rights")?.remove();
  const [grants,data]=await Promise.all([api(`/api/admin/users/${encodeURIComponent(userId)}/modules`),api("/api/admin/permissions")]);
  const enabled=new Set(grants.map(item=>item.module_id));const box=node("div","user-rights");
  box.append(node("h3","",`Zusätzliche Modulrechte für ${userId}`));
  const search=node("input");search.type="search";search.placeholder="Module suchen";box.append(search);
  const list=node("div");box.append(list);
  function draw(){
    clear(list);const term=search.value.toLocaleLowerCase("de");
    const targetRole=data.roles.find(name=>name===row.querySelector("select")?.value)||"admin";
    for(const group of data.groups){
      const allChildren=data.modules.filter(item=>item.group_id===group.id);
      const children=allChildren.filter(item=>!term||group.title.toLocaleLowerCase("de").includes(term)||item.title.toLocaleLowerCase("de").includes(term));
      if(!children.length)continue;
      const details=node("details","picker-group");details.append(node("summary","",group.title));if(term)details.open=true;
      const whole=action(allChildren.every(item=>enabled.has(item.id))?"Ganzes Modul entziehen":"Ganzes Modul freigeben",async()=>{
        const grant=!allChildren.every(item=>enabled.has(item.id));
        await api(`/api/admin/users/${encodeURIComponent(userId)}/groups/${encodeURIComponent(group.id)}`,{method:"PUT",body:JSON.stringify({can_read:grant})});
        for(const child of allChildren)grant?enabled.add(child.id):enabled.delete(child.id);
        draw();
      });details.append(whole);
      for(const child of children){
        const line=node("div","catalog-row");
        const button=action(enabled.has(child.id)?"Zusätzlich erlaubt":"Zusätzlich freigeben",async()=>{
          const grant=!enabled.has(child.id);
          await api(`/api/admin/users/${encodeURIComponent(userId)}/modules/${encodeURIComponent(child.id)}`,{method:"PUT",body:JSON.stringify({can_read:grant})});
          grant?enabled.add(child.id):enabled.delete(child.id);button.textContent=grant?"Zusätzlich erlaubt":"Zusätzlich freigeben";
        });line.append(node("span","",child.title),button);details.append(line);
      }
      list.append(details);
    }
  }
  search.addEventListener("input",draw);draw();row.append(box);
}
initialize();
