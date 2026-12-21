const roleNames = {admin:"Admin",oberbuergermeister:"Oberbürgermeister",bereichsleitung:"Bereichsleitung",abteilungsleitung:"Abteilungsleitung",mitarbeiter:"Mitarbeiter"};
const capabilityNames = {dashboard_layout:"Persönliches Layout ändern",dashboard_create:"Dashboard erstellen",dashboard_edit:"Dashboard-Inhalt ändern",dashboard_rename:"Dashboard umbenennen",dashboard_assign:"Dashboard zuordnen",dashboard_delete:"Dashboard löschen",department_create:"Abteilung erstellen",department_rename:"Abteilung umbenennen",department_delete:"Abteilung löschen",user_create:"Nutzerkonto erstellen",user_department_assign:"Nutzer Abteilungen zuweisen",user_module_assign:"Teilmodule für Nutzer freigeben",user_profile_edit:"Nutzerprofil ändern",user_password_reset:"Passwort zurücksetzen",user_role_assign:"Nutzerrolle ändern",user_rights_assign:"Einzelrechte vergeben",user_delete:"Nutzerkonto löschen"};
const can = name => state.user.role === "admin" || state.user.capabilities?.includes(name);
const userLabel = user => user.display_name && user.display_name !== user.id ? user.display_name : user.email || "Nutzer";
const option = (value,label) => { const item=node("option","",label); item.value=value; return item; };
const action = (label,run,style="secondary") => { const button=node("button",style,label); button.type="button"; button.addEventListener("click",()=>Promise.resolve(run()).catch(error=>message(error.message))); return button; };
const pathFor = (route,detail) => ({overview:"/uebersicht",departments:"/uebersicht",department:`/abteilungen/${encodeURIComponent(detail)}`,dashboard:`/dashboards/${encodeURIComponent(detail)}`,management:"/dashboardverwaltung",manageDashboard:`/dashboardverwaltung/${encodeURIComponent(detail)}`,catalog:"/module",group:`/module/${encodeURIComponent(detail)}`,module:`/teilmodule/${encodeURIComponent(detail)}`,map:"/karte",builder:"/dashboard-erstellen",users:"/benutzer",userDetail:`/benutzer/${encodeURIComponent(detail)}`,newUser:"/benutzer/neu",permissions:"/rechte",account:"/konto",category:`/kategorien/${encodeURIComponent(detail)}`})[route] || "/uebersicht";
function fromPath() { const bits=location.pathname.split("/").filter(Boolean).map(decodeURIComponent); const routes={uebersicht:"overview",abteilungen:"department",dashboards:"dashboard",dashboardverwaltung:bits.length>1?"manageDashboard":"management",module:bits.length>1?"group":"catalog",teilmodule:"module",karte:"map","dashboard-erstellen":"builder",benutzer:bits[1]==="neu"?"newUser":bits.length>1?"userDetail":"users",rechte:"permissions",konto:"account",kategorien:"category"}; return [routes[bits[0]] || "overview",bits[1] || null]; }
function showWorkspace() { $("#login-view").hidden=true; $("#workspace").hidden=false; $("#identity").hidden=false; $("#user-name").textContent=userLabel(state.user); renderNav(); const [route,detail]=fromPath(); navigate(route,detail,false); }
function renderNav() {
  const nav=$("#navigation");clear(nav);const views=[["overview","Übersicht"],["map","Karte"],["catalog","Module"]];
  if(Object.keys(capabilityNames).some(key=>(key.startsWith("dashboard_")&&key!=="dashboard_layout"||key.startsWith("department_"))&&can(key)))views.push(["management","Dashboardverwaltung"]);
  if(state.user.role==="admin"||Object.keys(capabilityNames).some(key=>key.startsWith("user_")&&can(key)))views.push(["users","Benutzerverwaltung"]);
  if(can("user_create"))views.push(["newUser","Neuen Nutzer anlegen"]);
  if(state.user.role==="admin")views.push(["permissions","Rollenverwaltung"]);
  views.push(["account","Mein Konto"]);
  for(const [route,label] of views){const button=action(label,()=>navigate(route),"nav-button");button.dataset.route=route;if(route==="newUser")button.classList.add("nav-subitem");nav.append(button);}
}
async function navigate(route,detail=null,push=true) { if(push) history.pushState({},"",pathFor(route,detail)); state.route=route;message(""); const active=({department:"overview",dashboard:"overview",manageDashboard:"management",group:"catalog",module:"catalog",category:"catalog",userDetail:"users"})[route]||route; document.querySelectorAll(".nav-button").forEach(button=>button.classList.toggle("active",button.dataset.route===active)); const titles={overview:"Übersicht",department:"Abteilung",dashboard:"Dashboard",management:"Dashboardverwaltung",manageDashboard:"Dashboard bearbeiten",catalog:"Module",group:"Modul",module:"Teilmodul",map:"Karte",builder:"Dashboard erstellen",users:"Benutzerverwaltung",userDetail:"Nutzer bearbeiten",newUser:"Neuen Nutzer anlegen",permissions:"Rollenverwaltung",account:"Mein Konto",category:"Meldekategorie"}; $("#page-title").textContent=titles[route]||"Dashboard"; $("#page-intro").textContent=""; const region=$("#content-region");clear(region); try { if(route==="overview") await renderOverview(region); else if(route==="department") await renderDepartmentPage(detail,region); else if(route==="dashboard") await renderDashboardPage(detail,region); else if(route==="management") await renderManagementPage(region); else if(route==="manageDashboard") await renderManageDashboardPage(detail,region); else if(route==="catalog") await renderCatalogPage(region); else if(route==="group") await renderGroupPage(detail,region); else if(route==="module") await renderModuleDetail(detail,region); else if(route==="category") await renderCategory(detail,region); else if(route==="builder") await renderBuilderPage(region); else if(route==="map") await renderMap(region); else if(route==="users") await renderUsersPage(region); else if(route==="userDetail") await renderUserDetail(detail,region); else if(route==="newUser") await renderNewUserPage(region); else if(route==="permissions") await renderPermissionsPage(region); else if(route==="account") renderAccount(region); } catch(error){message(error.message);} }
window.addEventListener("popstate",()=>{const [route,detail]=fromPath();navigate(route,detail,false);});

async function renderManagementPage(region){
  if(!Object.keys(capabilityNames).some(key=>(key.startsWith("department_")||key.startsWith("dashboard_")&&key!=="dashboard_layout")&&can(key)))throw new Error("Nicht berechtigt");
  const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);
  const intro=node("section","panel management-intro");intro.append(node("h2","","Dashboards zentral verwalten"),node("p","muted","Hier legen Sie Dashboards an und bearbeiten Name, Abteilungen und Inhalte an einer Stelle."));
  if(can("dashboard_create"))intro.append(action("Neues Dashboard erstellen",()=>navigate("builder"),"primary"));region.append(intro);
  const list=node("section","panel section-space");const heading=node("div","panel-heading");heading.append(node("h2","","Dashboards"),node("span","muted",`${dashboards.length} Einträge`));list.append(heading);
  const search=node("input");search.type="search";search.placeholder="Dashboards suchen";search.setAttribute("aria-label","Dashboards suchen");list.append(search);const rows=node("div","management-list");list.append(rows);
  function draw(){clear(rows);const term=search.value.toLocaleLowerCase("de").trim();for(const dashboard of dashboards.filter(item=>item.title.toLocaleLowerCase("de").includes(term))){const row=node("div","management-row"),info=node("div"),names=dashboard.department_ids.map(id=>departments.find(item=>item.id===id)?.title||id);info.append(node("strong","",dashboard.title),node("small","",names.join(" · ")));row.append(info,action("Verwalten →",()=>navigate("manageDashboard",dashboard.id),"secondary"));rows.append(row);}if(!rows.children.length)rows.append(node("p","muted","Keine Dashboards gefunden."));}
  search.addEventListener("input",draw);draw();region.append(list);
  if(can("department_create")||can("department_rename")||can("department_delete")){
    const panel=node("section","panel section-space");panel.append(node("h2","","Abteilungen"),node("p","muted","Abteilungen bündeln Dashboards und steuern den automatischen Zugriff."));
    if(can("department_create")){const form=node("form","toolbar"),input=node("input"),submit=node("button","primary","Abteilung erstellen");input.placeholder="Name der neuen Abteilung";input.required=true;input.maxLength=80;submit.type="submit";form.append(input,submit);form.addEventListener("submit",async event=>{event.preventDefault();await api("/api/departments",{method:"POST",body:JSON.stringify({title:input.value})});await navigate("management",null,false);});panel.append(form);}
    for(const department of departments){const row=node("div","management-row"),info=node("div"),tools=node("div","management-actions");info.append(node("strong","",department.title),node("small","",`${department.dashboard_count} Dashboards`));if(can("department_rename"))tools.append(action("Umbenennen",async()=>{const title=prompt("Neuer Abteilungsname",department.title);if(title?.trim()){await api(`/api/departments/${encodeURIComponent(department.id)}`,{method:"PATCH",body:JSON.stringify({title:title.trim()})});await navigate("management",null,false);}}));if(can("department_delete")){const remove=action("Löschen",async()=>{if(confirm(`Abteilung „${department.title}“ löschen?`)){await api(`/api/departments/${encodeURIComponent(department.id)}`,{method:"DELETE"});await navigate("management",null,false);}},"danger");remove.disabled=department.dashboard_count>0;remove.title=remove.disabled?"Zuerst alle Dashboards aus der Abteilung entfernen":"Abteilung löschen";tools.append(remove);}row.append(info,tools);panel.append(row);}region.append(panel);
  }
}

async function renderManageDashboardPage(id,region){
  const dashboard=await api(`/api/dashboards/${encodeURIComponent(id)}`),[departments,ownDepartments]=await Promise.all([api("/api/departments"),api("/api/me/departments")]);
  $("#page-title").textContent="Dashboard verwalten";$("#page-intro").textContent=dashboard.title;
  const top=node("div","toolbar");top.append(action("← Dashboardverwaltung",()=>navigate("management")),action("Dashboard ansehen →",()=>navigate("dashboard",id)));region.append(top);
  const general=node("section","panel section-space");general.append(node("h2","","Name"));
  if(can("dashboard_rename")){const form=node("form","management-form"),label=node("label","","Dashboardtitel"),input=node("input"),button=node("button","primary","Namen speichern");input.value=dashboard.title;input.required=true;input.maxLength=100;label.append(input);button.type="submit";form.append(label,button);form.addEventListener("submit",async event=>{event.preventDefault();await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"PATCH",body:JSON.stringify({title:input.value.trim()})});await navigate("manageDashboard",id,false);});general.append(form);}else general.append(node("p","",dashboard.title));region.append(general);
  const assignment=node("section","panel section-space");assignment.append(node("h2","","Abteilungen"),node("p","muted","Nutzer dieser Abteilungen sehen das Dashboard und seine Teilmodule automatisch."));
  const selected=new Set(dashboard.department_ids),tags=node("div","management-tags"),picker=node("select");for(const item of ownDepartments)picker.append(option(item.id,item.title));
  function drawTags(){clear(tags);for(const departmentId of selected){const item=departments.find(entry=>entry.id===departmentId),tag=node("div","management-tag");tag.append(node("span","",item?.title||departmentId));if(can("dashboard_assign"))tag.append(action("Entfernen",()=>{if(selected.size>1){selected.delete(departmentId);drawTags();}}));tags.append(tag);}}
  drawTags();assignment.append(tags);if(can("dashboard_assign"))assignment.append(picker,action("Abteilung hinzufügen",()=>{selected.add(picker.value);drawTags();}),action("Zuordnung speichern",async()=>{const ids=[...selected];await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"PATCH",body:JSON.stringify({title:dashboard.title,department_id:ids[0],department_ids:ids})});message("Zuordnung gespeichert.");},"primary"));region.append(assignment);
  const content=node("section","panel section-space");content.append(node("h2","","Inhalte"));const groups=await api("/api/module-groups"),chosen=dashboard.selected_items.map(item=>item.group_id?{group_id:item.group_id}:{module_id:item.module_id}),chosenList=node("div","management-list");content.append(chosenList);
  function drawChosen(){clear(chosenList);for(const [index,item] of chosen.entries()){const title=item.group_id?groups.find(group=>group.id===item.group_id)?.title:groups.flatMap(group=>group.submodules).find(child=>child.id===item.module_id)?.title;const row=node("div","management-row");row.append(node("span","",title||item.group_id||item.module_id));if(can("dashboard_edit"))row.append(action("Entfernen",()=>{chosen.splice(index,1);drawChosen();}));chosenList.append(row);}if(!chosenList.children.length)chosenList.append(node("p","muted","Keine Inhalte ausgewählt."));}
  drawChosen();if(can("dashboard_edit")){content.append(modulePicker(groups,chosen,drawChosen,true),action("Inhalte speichern",async()=>{if(!chosen.length)throw new Error("Mindestens ein Modul oder Teilmodul wählen.");await api(`/api/dashboards/${encodeURIComponent(id)}/blocks`,{method:"PUT",body:JSON.stringify(chosen)});await navigate("manageDashboard",id,false);},"primary"));}region.append(content);
  if(state.user.role==="admin"&&id==="legacy-maengel"){const source=node("section","panel section-space"),controls=node("div","toolbar");source.append(node("h2","","Datenquelle"),controls);region.append(source);await renderMaengelRefresh(controls,region,id);}
  if(can("dashboard_delete")){const danger=node("section","panel section-space management-danger");danger.append(node("h2","","Dashboard löschen"),node("p","muted","Das Dashboard wird aus allen zugeordneten Abteilungen entfernt."),action("Dashboard endgültig löschen",async()=>{if(confirm(`Dashboard „${dashboard.title}“ löschen?`)){await api(`/api/dashboards/${encodeURIComponent(id)}`,{method:"DELETE"});await navigate("management");}},"danger"));region.append(danger);}
}

async function renderOverview(region){
  const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);
  region.append(node("p","muted",`${dashboards.length} Dashboards · ${departments.length} Abteilungen`));
  const grid=node("div","grid section-space");
  for(const department of departments.filter(item=>state.user.role==="admin"||dashboards.some(dashboard=>dashboard.department_ids.includes(item.id)))){
    const count=dashboards.filter(dashboard=>dashboard.department_ids.includes(department.id)).length;
    const card=node("article","panel directory-card");card.append(node("h2","",department.title),node("p","muted",`${count} Dashboards`),action("Öffnen →",()=>navigate("department",department.id),"module-open"));
    grid.append(card);
  }
  region.append(grid);
}
async function renderDepartmentPage(id,region){const [departments,dashboards]=await Promise.all([api("/api/departments"),api("/api/dashboards")]);const department=departments.find(item=>item.id===id);if(!department)throw new Error("Abteilung nicht gefunden");$("#page-title").textContent=department.title;region.append(action("← Übersicht",()=>navigate("overview")));const grid=node("div","grid section-space");for(const dashboard of dashboards.filter(item=>item.department_ids.includes(id))){const card=node("article","panel directory-card");card.append(node("h2","",dashboard.title),action("Öffnen →",()=>navigate("dashboard",dashboard.id),"module-open"));grid.append(card);}if(!grid.children.length)grid.append(node("p","panel","Hier gibt es noch kein Dashboard."));region.append(grid);}
function blockKey(item){return item.group_id?`g:${item.group_id}`:`m:${item.module_id}`;}
function resizePlacement(blocks,active,width,height){
  const placed=[{id:active.id,x:active.x,y:active.y,width,height}],positions=new Map([[active.id,{x:active.x,y:active.y}]]);
  const overlaps=(left,right)=>left.x<right.x+right.width&&right.x<left.x+left.width&&left.y<right.y+right.height&&right.y<left.y+left.height;
  for(const block of blocks.filter(item=>!item.hidden&&item.id!==active.id).sort((a,b)=>a.y-b.y||a.x-b.x)){
    let y=block.y,candidate={x:block.x,y,width:block.width,height:block.height};
    while(placed.some(item=>overlaps(candidate,item))){candidate.y=++y;if(y+block.height>1000)return null;}
    positions.set(block.id,{x:block.x,y});placed.push(candidate);
  }
  return positions;
}
function createBlock(block,range){
  const wrap=node("section","dashboard-tile");wrap.dataset.id=block.id;
  wrap.style.gridColumn=`${block.x+1} / span ${block.width}`;
  wrap.style.gridRow=`${block.y+1} / span ${block.height}`;
  const module=block.submodules[0];
  const datedSeries=module.value_type==="series"&&!module.date_filter_applied&&Array.isArray(module.value)&&module.value.every(item=>/^\d{4}-\d{2}-\d{2}$/.test(String(item.label)));
  const value=datedSeries?module.value.filter(item=>(!range.from_date||item.label>=range.from_date)&&(!range.to_date||item.label<=range.to_date)):module.value;
  wrap.append(metricCard(datedSeries?{...module,value}:module,"metric",false,range));
  return wrap;
}
async function renderDashboardPage(id,region){
  if(!id)throw new Error("Dashboard nicht gefunden");
  const endpoint=`/api/dashboards/${encodeURIComponent(id)}`;
  const localDate=value=>`${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,"0")}-${String(value.getDate()).padStart(2,"0")}`;
  const today=new Date(),start=new Date(today);start.setDate(start.getDate()-29);
  const range={from_date:localDate(start),to_date:localDate(today)};
  let dashboard=await api(`${endpoint}?${new URLSearchParams(range)}`),blocks=dashboard.blocks;
  $("#page-title").textContent=dashboard.title;
  region.append(action("← Übersicht",()=>navigate("overview")));
  const period=node("section","panel dashboard-period section-space"),periodTitle=node("h2","","Zeitraum"),from=node("input"),to=node("input"),filter=action("Anwenden",loadRange,"primary"),last14=action("Letzte 14 Tage",async()=>{const end=new Date(),begin=new Date(end);begin.setDate(begin.getDate()-13);from.value=localDate(begin);to.value=localDate(end);await loadRange();}),reset=action("Gesamter Zeitraum",async()=>{from.value="";to.value="";await loadRange();});
  from.type=to.type="date";from.setAttribute("aria-label","Von Datum");to.setAttribute("aria-label","Bis Datum");
  from.value=range.from_date;to.value=range.to_date;
  const fromLabel=node("label","","Von"),toLabel=node("label","","Bis");fromLabel.append(from);toLabel.append(to);
  period.append(periodTitle,fromLabel,toLabel,filter,last14,reset,node("p","muted","Der Zeitraum filtert Mängelmelder-Kennzahlen und datierte Zeitreihen. Module ohne Zeitraum bleiben unverändert."));region.append(period);
  const hiddenBar=node("div","dashboard-hidden section-space"),grid=node("div","dashboard-grid");region.append(hiddenBar,grid);
  async function loadRange(){
    if(from.value&&to.value&&from.value>to.value)throw new Error("Der Beginn muss vor dem Ende liegen.");
    range.from_date=from.value;range.to_date=to.value;
    const params=new URLSearchParams();if(range.from_date)params.set("from_date",range.from_date);if(range.to_date)params.set("to_date",range.to_date);
    dashboard=await api(endpoint+(params.size?`?${params}`:""));blocks=dashboard.blocks;draw();
  }
  async function save(){await api(`${endpoint}/layout`,{method:"PUT",body:JSON.stringify(blocks.map((block,position)=>({block_id:block.block_id,module_id:block.module_id,position,width:block.width,height:block.height,x:block.x,y:block.y})))});}
  function canPlace(block,x,y,width=block.width,height=block.height){
    if(x<0||y<0||x+width>4||y+height>1000)return false;
    return blocks.every(other=>other.hidden||other.id===block.id||x+width<=other.x||other.x+other.width<=x||y+height<=other.y||other.y+other.height<=y);
  }
  function cellAt(event){const rect=grid.getBoundingClientRect(),step=(rect.width+12)/4;return [Math.max(0,Math.min(3,Math.floor((event.clientX-rect.left)/step))),Math.max(0,Math.floor((event.clientY-rect.top)/108))];}
  function draw(){
    clear(grid);clear(hiddenBar);
    const hidden=blocks.filter(block=>block.hidden);
    if(hidden.length){hiddenBar.append(node("strong","","Für mich ausgeblendet:"));for(const block of hidden)hiddenBar.append(action(`${block.title} einblenden`,async()=>{await api(`${endpoint}/personal-visibility`,{method:"PUT",body:JSON.stringify({block_id:block.block_id,module_id:block.module_id,hidden:false})});await loadRange();}));}
    hiddenBar.hidden=!hidden.length;
    for(const block of blocks.filter(item=>!item.hidden)){
      const element=createBlock(block,range),hide=action("Ausblenden",async()=>{await api(`${endpoint}/personal-visibility`,{method:"PUT",body:JSON.stringify({block_id:block.block_id,module_id:block.module_id,hidden:true})});block.hidden=true;draw();},"tile-hide");
      const minHeight=["table","series","distribution","schematic","reports"].includes(block.submodules[0].value_type)?2:1;
      hide.setAttribute("aria-label",`${block.title} nur für mich ausblenden`);element.append(hide);
      if(can("dashboard_layout")){
        const moveHandle=node("button","move-handle","⠿");moveHandle.type="button";moveHandle.title="Im Raster verschieben";moveHandle.setAttribute("aria-label",`${block.title} im Raster verschieben`);
        moveHandle.addEventListener("pointerdown",event=>{
          event.preventDefault();moveHandle.setPointerCapture(event.pointerId);element.classList.add("dragging");
          const preview=node("div","grid-preview");grid.append(preview);let target=null;
          moveHandle.onpointermove=next=>{const [x,y]=cellAt(next),valid=canPlace(block,x,y),columnWidth=(grid.clientWidth-36)/4;target=valid?[x,y]:null;preview.classList.toggle("invalid",!valid);preview.style.left=`${x*(columnWidth+12)}px`;preview.style.top=`${y*108}px`;preview.style.width=`${block.width*columnWidth+(block.width-1)*12}px`;preview.style.height=`${block.height*96+(block.height-1)*12}px`;};
          const finish=next=>{moveHandle.onpointermove=moveHandle.onpointerup=moveHandle.onpointercancel=null;preview.remove();element.classList.remove("dragging");if(next.type==="pointercancel"||!target)return;[block.x,block.y]=target;draw();save().catch(error=>message(error.message));};
          moveHandle.onpointerup=finish;moveHandle.onpointercancel=finish;
        });
        moveHandle.addEventListener("keydown",event=>{const deltas={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};if(!deltas[event.key])return;event.preventDefault();const [dx,dy]=deltas[event.key],x=block.x+dx,y=block.y+dy;if(canPlace(block,x,y)){block.x=x;block.y=y;draw();save().catch(error=>message(error.message));}});
        const resizeHandle=node("button","resize-handle","↘");resizeHandle.type="button";resizeHandle.title="Im Raster vergrößern oder verkleinern";resizeHandle.setAttribute("aria-label",`${block.title} im Raster vergrößern oder verkleinern`);
        resizeHandle.addEventListener("pointerdown",event=>{
          event.preventDefault();resizeHandle.setPointerCapture(event.pointerId);element.classList.add("resizing");
          const startX=event.clientX,startY=event.clientY,oldWidth=block.width,oldHeight=block.height;let width=oldWidth,height=oldHeight,positions=null;
          resizeHandle.onpointermove=next=>{
            const nextWidth=Math.max(1,Math.min(4-block.x,oldWidth+Math.round((next.clientX-startX)/((grid.clientWidth+12)/4)))),nextHeight=Math.max(minHeight,Math.min(8,oldHeight+Math.round((next.clientY-startY)/108)));
            const candidate=resizePlacement(blocks,block,nextWidth,nextHeight);if(!candidate)return;
            width=nextWidth;height=nextHeight;positions=candidate;
            for(const tile of grid.querySelectorAll(".dashboard-tile")){const item=blocks.find(entry=>entry.id===tile.dataset.id),position=candidate.get(item.id);tile.style.gridColumn=`${position.x+1} / span ${item.id===block.id?width:item.width}`;tile.style.gridRow=`${position.y+1} / span ${item.id===block.id?height:item.height}`;}
          };
          const finish=next=>{resizeHandle.onpointermove=resizeHandle.onpointerup=resizeHandle.onpointercancel=null;element.classList.remove("resizing");if(next.type==="pointercancel"){draw();return;}if(positions&&(width!==oldWidth||height!==oldHeight)){block.width=width;block.height=height;for(const item of blocks){const position=positions.get(item.id);if(position){item.x=position.x;item.y=position.y;}}draw();save().catch(error=>message(error.message));}};
          resizeHandle.onpointerup=finish;resizeHandle.onpointercancel=finish;
        });
        resizeHandle.addEventListener("keydown",event=>{const deltas={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};if(!deltas[event.key])return;event.preventDefault();const [dw,dh]=deltas[event.key],width=block.width+dw,height=block.height+dh;if(width<1||width>4-block.x||height<minHeight||height>8)return;const positions=resizePlacement(blocks,block,width,height);if(!positions)return;block.width=width;block.height=height;for(const item of blocks){const position=positions.get(item.id);if(position){item.x=position.x;item.y=position.y;}}draw();save().catch(error=>message(error.message));});
        element.append(moveHandle,resizeHandle);
      }
      grid.append(element);
    }
    if(!grid.children.length)grid.append(node("p","muted","Alle Felder sind für dich ausgeblendet."));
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
    if(!region.isConnected||state.route!=="manageDashboard")return;
    const info=await api("/api/admin/sources/maengelmelder/refresh");
    const run=info.run;
    button.disabled=!info.available||["queued","running"].includes(run?.state);
    if(!info.available)status.textContent=info.reason;
    else if(run?.state==="queued")status.textContent="Abruf wartet auf den Worker …";
    else if(run?.state==="running"){
      const progress=run.summary,done=progress?.gepruefte_meldungen,total=progress?.portal_gesamtzahl;
      status.textContent=Number.isInteger(done)&&Number.isInteger(total)&&total>0
        ?`Abruf läuft: Seite ${progress.abgerufene_seiten} · ${done.toLocaleString("de-DE")} von ${total.toLocaleString("de-DE")} Meldungen (${Math.floor(done/total*100)} %)`
        :"Abruf läuft: erste Seite wird geladen …";
    }
    else if(run?.state==="succeeded")status.textContent=run.summary?.portal_gesamtzahl
      ?`Letzter Abruf: ${run.summary.portal_gesamtzahl.toLocaleString("de-DE")} Meldungen auf ${run.summary.abgerufene_seiten} Seiten (${(run.summary.neue_meldungen??0).toLocaleString("de-DE")} neu)`
      :"Letzter Abruf abgeschlossen";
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
      refreshAfterSuccess=false;await navigate("manageDashboard",dashboardId,false);return;
    }
    setTimeout(update,["queued","running"].includes(run?.state)?2000:30000);
  }
  await update();
}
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
  const departments=await api("/api/me/departments"),groups=await api("/api/module-groups");
  region.append(action("← Dashboardverwaltung",()=>navigate("management")));
  const panel=node("section","panel section-space"),form=node("form","builder");panel.append(node("h2","","Neues Dashboard"),node("p","muted","Name, zugeordnete Abteilungen und Inhalte festlegen."),form);
  const title=labeledInput("Dashboardtitel","text",form);title.required=true;title.maxLength=100;
  form.append(node("h2","","Abteilungen"),node("p","muted","Nutzer dieser Abteilungen erhalten automatisch Zugriff auf die Inhalte."));
  const picker=node("select"),selectedDepartments=new Set(),tags=node("div","management-tags");for(const item of departments)picker.append(option(item.id,item.title));
  function drawTags(){clear(tags);for(const id of selectedDepartments){const tag=node("div","management-tag");tag.append(node("span","",departments.find(item=>item.id===id)?.title||id),action("Entfernen",()=>{selectedDepartments.delete(id);drawTags();}));tags.append(tag);}}
  form.append(picker,action("Abteilung hinzufügen",()=>{selectedDepartments.add(picker.value);drawTags();}),tags);
  form.append(node("h2","","Inhalte"));const selected=[],selectedList=node("div","management-list");form.append(selectedList);
  function drawSelected(){clear(selectedList);for(const [index,item] of selected.entries()){const name=item.group_id?groups.find(group=>group.id===item.group_id)?.title:groups.flatMap(group=>group.submodules).find(child=>child.id===item.module_id)?.title;const row=node("div","management-row");row.append(node("span","",name||item.group_id||item.module_id),action("Entfernen",()=>{selected.splice(index,1);drawSelected();}));selectedList.append(row);}}
  form.append(modulePicker(groups,selected,drawSelected,true));const submit=node("button","primary","Dashboard erstellen");submit.type="submit";form.append(submit);
  form.addEventListener("submit",async event=>{event.preventDefault();if(!selected.length){message("Mindestens ein Modul oder Teilmodul wählen.");return;}if(!selectedDepartments.size){message("Mindestens eine Abteilung wählen.");return;}const ids=[...selectedDepartments];try{const result=await api("/api/dashboards",{method:"POST",body:JSON.stringify({title:title.value.trim(),view:"department",department_id:ids[0],department_ids:ids,items:selected})});await navigate("manageDashboard",result.id);}catch(error){message(error.message);}});region.append(panel);
}
async function renderPermissionsPage(region){
  if(state.user.role!=="admin")throw new Error("Nicht berechtigt");
  const data=await api("/api/role-management");
  region.append(node("p","muted","Admin hat immer alle Rechte. Der Rang bestimmt, welche niedrigeren Rollen Nutzer verwalten dürfen."));
  const rankPanel=node("section","panel admin-section section-space");rankPanel.append(node("h2","","Rollenhierarchie"));
  for(const item of data.roles){
    const row=node("div","catalog-row"),input=node("input");input.type="number";input.min="1";input.max="99";input.value=item.rank;input.setAttribute("aria-label",`Rang für ${roleNames[item.role]}`);
    row.append(node("span","",roleNames[item.role]),input,action("Rang speichern",async()=>{await api(`/api/role-management/${item.role}/rank`,{method:"PUT",body:JSON.stringify({rank:Number(input.value)})});message("Rang gespeichert.");}));rankPanel.append(row);
  }
  region.append(rankPanel);
  const roleLabel=node("label","","Rolle auswählen"),select=node("select");for(const item of data.roles)select.append(option(item.role,roleNames[item.role]));roleLabel.append(select);region.append(roleLabel);
  const content=node("div","admin-section");region.append(content);
  const categories={"Dashboards":["dashboard_layout","dashboard_create","dashboard_edit","dashboard_rename","dashboard_assign","dashboard_delete"],"Abteilungen":["department_create","department_rename","department_delete"],"Benutzer":["user_create","user_department_assign","user_module_assign","user_profile_edit","user_password_reset","user_role_assign","user_rights_assign","user_delete"]};
  function draw(){clear(content);for(const [title,keys] of Object.entries(categories)){const panel=node("section","panel section-space");panel.append(node("h2","",title));for(const key of keys){const current=data.capabilities.find(item=>item.role===select.value&&item.capability===key),row=node("div","catalog-row");const button=action(current?.enabled?"Erlaubt":"Nicht erlaubt",async()=>{const enabled=!current?.enabled;await api(`/api/admin/roles/${select.value}/capabilities/${key}`,{method:"PUT",body:JSON.stringify({enabled})});if(current)current.enabled=enabled;else data.capabilities.push({role:select.value,capability:key,enabled});button.textContent=enabled?"Erlaubt":"Nicht erlaubt";});row.append(node("span","",capabilityNames[key]),button);panel.append(row);}content.append(panel);}}
  select.addEventListener("change",draw);draw();
}

async function renderUsersPage(region){
  const users=await api("/api/admin/users"),search=node("input"),list=node("div","admin-list");
  search.type="search";search.placeholder="Nach Name oder E-Mail suchen";search.setAttribute("aria-label","Nutzer suchen");region.append(search,list);
  function draw(){clear(list);const term=search.value.toLocaleLowerCase("de").trim();for(const user of users.filter(item=>`${item.display_name===item.id?"":item.display_name} ${item.email}`.toLocaleLowerCase("de").includes(term))){const row=node("article","admin-list-row"),info=node("div");info.append(node("strong","",userLabel(user)),node("small","",`${user.email||"Keine E-Mail"} · ${roleNames[user.role]||user.role}`));row.append(info,action("Bearbeiten →",()=>navigate("userDetail",user.id)));list.append(row);}if(!list.children.length)list.append(node("p","muted","Keine Nutzer gefunden."));}
  search.addEventListener("input",draw);draw();
}

async function renderNewUserPage(region){
  if(!can("user_create"))throw new Error("Nicht berechtigt");
  const roles=(await api("/api/roles")).roles;
  region.append(action("← Benutzerverwaltung",()=>navigate("users")));
  const form=node("form","builder panel section-space");form.append(node("h2","","Anmeldedaten"));
  const email=labeledInput("E-Mail","email",form),password=labeledInput("Startpasswort","password",form);email.required=true;email.maxLength=254;password.required=true;password.minLength=12;password.maxLength=200;
  form.append(node("h2","","Profil"));const name=labeledInput("Anzeigename","text",form);name.required=true;name.maxLength=100;
  const label=node("label","","Rolle"),role=node("select");if(state.user.role==="admin")role.append(option("admin","Admin"));for(const item of roles)role.append(option(item.role,roleNames[item.role]));label.append(role);form.append(label);
  const submit=node("button","primary","Nutzer anlegen");submit.type="submit";form.append(submit);form.addEventListener("submit",async event=>{event.preventDefault();try{const result=await api("/api/admin/users",{method:"POST",body:JSON.stringify({email:email.value,display_name:name.value,password:password.value,role:role.value})});await navigate("userDetail",result.id);}catch(error){message(error.message);}});region.append(form);
}

async function renderUserDetail(id,region){
  const [users,roleData]=await Promise.all([api("/api/admin/users"),api("/api/roles")]);const user=users.find(item=>item.id===id);if(!user)throw new Error("Nutzer nicht gefunden");
  $("#page-title").textContent=userLabel(user);region.append(node("p","muted",`${user.email||"Keine E-Mail"} · ${roleNames[user.role]||user.role}`),action("← Benutzerverwaltung",()=>navigate("users")));
  const tabs=node("div","admin-tabs"),content=node("div","admin-section");region.append(tabs,content);
  const sections=[["profile","Profil und Rolle",can("user_profile_edit")?"user_profile_edit":"user_role_assign"],["departments","Abteilungen","user_department_assign"],["modules","Teilmodule","user_module_assign"],["rights","Einzelrechte","user_rights_assign"],["security","Sicherheit",can("user_password_reset")?"user_password_reset":"user_delete"]].filter(([key,,cap])=>can(cap)&&!(id===state.user.id&&key==="security"));
  async function show(key){clear(content);for(const button of tabs.children)button.classList.toggle("active",button.dataset.key===key);if(key==="profile")await userProfilePanel(user,roleData.roles,content);else if(key==="departments")await userDepartmentsPanel(id,content);else if(key==="modules")await userModulesPanel(id,content);else if(key==="rights")await userRightsPanel(id,content);else if(key==="security")userSecurityPanel(user,content);}
  for(const [key,label] of sections){const button=action(label,()=>show(key));button.dataset.key=key;tabs.append(button);}if(sections.length)await show(sections[0][0]);
}

async function userProfilePanel(user,roles,region){
  const panel=node("section","panel");panel.append(node("h2","","Profil"));const form=node("form","builder"),email=labeledInput("E-Mail","email",form),name=labeledInput("Anzeigename","text",form);email.value=user.email||"";name.value=user.display_name===user.id?"":user.display_name||"";email.required=name.required=true;form.append(action("Profil speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(user.id)}/profile`,{method:"PATCH",body:JSON.stringify({email:email.value,display_name:name.value})});message("Profil gespeichert.");},"primary"));if(can("user_profile_edit"))panel.append(form);
  if(user.id!==state.user.id&&can("user_role_assign")){const label=node("label","","Rolle"),select=node("select");if(state.user.role==="admin")select.append(option("admin","Admin"));for(const item of roles)select.append(option(item.role,roleNames[item.role]));select.value=user.role;label.append(select);panel.append(label,action("Rolle speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(user.id)}/role`,{method:"PATCH",body:JSON.stringify({role:select.value})});await navigate("userDetail",user.id,false);}));}
  region.append(panel);
}

async function userDepartmentsPanel(id,region){
  const [departments,grants]=await Promise.all([api("/api/departments"),api(`/api/admin/users/${encodeURIComponent(id)}/departments`)]),selected=new Set(grants.map(item=>item.department_id)),panel=node("section","panel");panel.append(node("h2","","Zugewiesene Abteilungen"));
  const picker=node("select"),list=node("div","admin-list");for(const item of departments.filter(item=>item.id!=="allgemein"))picker.append(option(item.id,item.title));
  function draw(){clear(list);for(const item of departments.filter(item=>selected.has(item.id))){const row=node("div","admin-list-row");row.append(node("span","",item.title),action("Entfernen",()=>{selected.delete(item.id);draw();}));list.append(row);}if(!list.children.length)list.append(node("p","muted","Noch keine Fachabteilung zugewiesen."));}
  draw();panel.append(picker,action("Abteilung hinzufügen",()=>{selected.add(picker.value);draw();}),list,action("Zuweisungen speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(id)}/departments`,{method:"PUT",body:JSON.stringify({department_ids:[...selected]})});message("Abteilungen gespeichert.");},"primary"));region.append(panel);
}

async function userModulesPanel(id,region){
  const [catalog,grants,inherited]=await Promise.all([api("/api/user-management/modules"),api(`/api/admin/users/${encodeURIComponent(id)}/modules`),api(`/api/admin/users/${encodeURIComponent(id)}/module-access`)]),enabled=new Set(grants.map(item=>item.module_id)),fromDepartment=new Set(inherited.map(item=>item.module_id)),panel=node("section","panel");panel.append(node("h2","","Teilmodulfreigaben"),node("p","muted","Abteilungen und allgemeine Dashboards gewähren Zugriff automatisch. Persönliche Freigaben bleiben nach einem Abteilungswechsel erhalten."));
  const search=node("input"),group=node("select"),list=node("div","admin-list");search.type="search";search.placeholder="Teilmodule suchen";group.append(option("","Alle Module"));for(const item of catalog.groups)group.append(option(item.id,item.title));panel.append(search,group,list);
  function draw(){clear(list);const term=search.value.toLocaleLowerCase("de").trim();for(const item of catalog.modules.filter(item=>(!group.value||item.group_id===group.value)&&(!term||item.title.toLocaleLowerCase("de").includes(term)))){const row=node("div","admin-list-row"),info=node("div"),button=action(enabled.has(item.id)?"Persönliche Freigabe entfernen":"Persönlich freigeben",async()=>{const grant=!enabled.has(item.id);await api(`/api/admin/users/${encodeURIComponent(id)}/modules/${encodeURIComponent(item.id)}`,{method:"PUT",body:JSON.stringify({can_read:grant})});grant?enabled.add(item.id):enabled.delete(item.id);draw();});info.append(node("strong","",item.title),node("small","",`${fromDepartment.has(item.id)?"Über Abteilung/Allgemein sichtbar":"Kein Abteilungsrecht"} · ${enabled.has(item.id)?"persönlich freigegeben":"keine persönliche Freigabe"}`));row.append(info,button);list.append(row);}if(!list.children.length)list.append(node("p","muted","Keine Teilmodule gefunden."));}
  search.addEventListener("input",draw);group.addEventListener("change",draw);draw();region.append(panel);
}

async function userRightsPanel(id,region){
  const grants=await api(`/api/admin/users/${encodeURIComponent(id)}/capabilities`),enabled=new Set(grants.map(item=>item.capability)),panel=node("section","panel");panel.append(node("h2","","Zusätzliche Dashboardrechte"));
  for(const key of ["dashboard_create","dashboard_edit","dashboard_rename","dashboard_assign","dashboard_delete"]){const row=node("div","catalog-row"),button=action(enabled.has(key)?"Erlaubt":"Nicht erlaubt",()=>{enabled.has(key)?enabled.delete(key):enabled.add(key);button.textContent=enabled.has(key)?"Erlaubt":"Nicht erlaubt";});row.append(node("span","",capabilityNames[key]),button);panel.append(row);}
  panel.append(action("Einzelrechte speichern",async()=>{await api(`/api/admin/users/${encodeURIComponent(id)}/capabilities`,{method:"PUT",body:JSON.stringify({capabilities:[...enabled]})});message("Einzelrechte gespeichert.");},"primary"));region.append(panel);
}

function userSecurityPanel(user,region){
  const panel=node("section","panel"),form=node("form","builder");if(can("user_password_reset")){panel.append(node("h2","","Passwort zurücksetzen"));const password=labeledInput("Neues Passwort","password",form);password.required=true;password.minLength=12;const button=node("button","primary","Passwort speichern");button.type="submit";form.append(button);form.addEventListener("submit",async event=>{event.preventDefault();await api(`/api/admin/users/${encodeURIComponent(user.id)}/password`,{method:"POST",body:JSON.stringify({new_password:password.value})});password.value="";message("Passwort geändert.");});panel.append(form);}
  if(user.id!==state.user.id&&can("user_delete"))panel.append(action("Nutzerkonto löschen",async()=>{if(confirm(`Konto ${userLabel(user)} löschen?`)){await api(`/api/admin/users/${encodeURIComponent(user.id)}`,{method:"DELETE"});await navigate("users");}}));region.append(panel);
}
initialize();
