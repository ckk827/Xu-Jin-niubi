/* Update existing elements instead of replacing the application on each poll. */
function patchApplication(html,root=document.getElementById('app')){
  const template=document.createElement('template');
  template.innerHTML=html;
  const key=node=>node.nodeType===1?(node.id?'id:'+node.id:node.dataset.pageView?'view:'+node.dataset.pageView:node.dataset.taskId?'task:'+node.dataset.taskId:node.dataset.demandId?'demand:'+node.dataset.demandId:node.dataset.action?'action:'+JSON.stringify(Object.entries(node.dataset).filter(([name])=>name!=='fixedDisabled').sort()):''):'';
  const compatible=(a,b)=>a&&a.nodeType===b.nodeType&&(a.nodeType!==1||a.tagName===b.tagName)&&key(a)===key(b);
  function update(old,fresh){
    if(old.nodeType!==1){if(old.nodeValue!==fresh.nodeValue)old.nodeValue=fresh.nodeValue;return;}
    const focused=old===document.activeElement;
    for(const attr of [...old.attributes])if(!(old.tagName==='DETAILS'&&attr.name==='open'&&old.id)&&!fresh.hasAttribute(attr.name)&&attr.name!=='aria-expanded'&&!(attr.name==='class'&&old.tagName==='SELECT'))old.removeAttribute(attr.name);
    for(const attr of [...fresh.attributes]){
      const value=attr.name==='class'&&old.classList.contains('select-menu-ready')?attr.value+' select-menu-ready':attr.value;
      if(old.getAttribute(attr.name)!==value)old.setAttribute(attr.name,value);
    }
    children(old,fresh);
    if(!focused){
      if(['INPUT','TEXTAREA','SELECT'].includes(old.tagName)&&old.value!==fresh.value)old.value=fresh.value;
      if(old.tagName==='INPUT'&&old.checked!==fresh.checked)old.checked=fresh.checked;
    }
  }
  function children(parent,fresh){
    let cursor=parent.firstChild;
    for(const desired of [...fresh.childNodes]){
      if(!compatible(cursor,desired)){
        let found=null;
        if(key(desired))found=[...parent.childNodes].find(n=>compatible(n,desired));
        if(found){parent.insertBefore(found,cursor);cursor=found;}
        else{const clone=desired.cloneNode(true);parent.insertBefore(clone,cursor);continue;}
      }
      const next=cursor.nextSibling;update(cursor,desired);cursor=next;
    }
    while(cursor){const next=cursor.nextSibling;cursor.remove();cursor=next;}
  }
  children(root,template.content);
}
