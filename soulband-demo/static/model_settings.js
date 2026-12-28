'use strict';

function modelPanel(firstRun=false){
  if(!ui.state.identity?.local_demo)return `<section class="card panel"><div class="panel-title">模型连接</div><p class="panel-sub">${esc(modelLabel())}。由宿主在本机管理模型连接。</p></section>`;
  const mode=ui.modelChoice??(ui.state.mode==='unconfigured'?'':ui.state.mode);
  const same=mode===ui.state.mode;
  const local=mode==='ollama', external=mode==='external';
  const name=same?ui.state.model:local?'qwen3:8b':'';
  return `<section class="card panel model-panel">

    <form id="settings-form" autocomplete="off"><div class="field"><label for="model-mode">模型来源</label><select id="model-mode" required>
      <option value="" disabled ${!mode?'selected':''}>请选择模型来源</option>
      <option value="ollama" ${local?'selected':''}>本地大模型 · Ollama + Qwen</option>
      <option value="external" ${external?'selected':''}>外部大模型 · OpenAI 兼容 API</option>
       ${firstRun||ui.state.identity.edition==='user'?'':`<option value="demo" ${mode==='demo'?'selected':''}>演示模式 · 模拟结果</option>`}</select></div>
    ${external?`<div class="field"><label for="model-base-url">API 地址（Base URL）</label><input id="model-base-url" type="url" required value="${esc(ui.state.api_base_url||'')}" placeholder="例如：https://api.openai.com/v1"></div>`:''}
    ${mode?`<div class="field"><label for="model-name">${external?'模型名称（Model ID，不是网址）':'模型名称'}</label><input id="model-name" value="${esc(name)}" required maxlength="100" ${external?'pattern="(?![Hh][Tt][Tt][Pp][Ss]?://).*" title="这里填写服务商的模型 ID，例如 deepseek-chat，网址请填在 API 地址中。"':''} placeholder="${local?'qwen3:8b':external?'例如：deepseek-chat':'演示模型标记'}">${external?'<small class="model-field-help">请从服务商的模型列表复制模型 ID；https:// 开头的网址应填在上面的 API 地址中。</small>':''}</div>`:''}
    ${external?`${/^https?:\/\//i.test(name)?'<div class="notice amber">当前保存的模型名称是网址，请改成服务商提供的模型 ID 后再保存。</div>':''}
      <div class="field"><label for="model-api-key">API Key</label><input id="model-api-key" type="password" autocomplete="new-password" ${ui.state.api_key_saved?'':'required'} placeholder="${ui.state.api_key_saved?'已保存；留空保留该地址的密钥':'填写服务商提供的 API Key'}"></div>
      <div class="notice amber">模型任务所需的诉求、聊天与私密表达会发送到你选择的服务商，可能产生 API 费用。密钥仅保存在宿主本机，不回显给成员端。</div>
      <p class="fineprint">支持 OpenAI Chat Completions 兼容接口和 JSON 输出。Base URL 应包含服务商要求的路径（如 /v1）；也可填写完整 /chat/completions 地址。</p>`:''}
    ${local?'<div class="notice">保存后自动补齐缺少的组件。首次下载 Qwen3 8B 需数 GB 空间。</div>':''}
    <div class="model-actions"><button class="btn small" type="submit" ${!mode?'disabled':''}>${local?'保存并准备本地模型':'保存模型连接'}</button>
      ${local||external?'<button class="btn small secondary" type="button" data-model-test>测试连接</button>':''}
      ${local&&ui.state.mode==='ollama'?'<button class="btn small secondary" type="button" data-model-prepare>准备 / 重试本地模型</button>':''}</div></form>
    ${window.milkTheme&&ui.state.cache_settings?`<details id="cache-options" class="more-info"><summary>更改模型与缓存位置</summary>${cachePanel()}</details>`:cachePanel()}<div id="model-setup-progress" aria-live="polite">${modelSetupProgress()}</div></section>`;
}

function modelLabel(){return ({demo:'演示模式 · 模拟推断',ollama:'本地模型 · Ollama',external:'外部模型 · API',unconfigured:'尚未选择模型'})[ui.state.mode]||'尚未选择模型';}

function modelsPage(){
  if(window.milkTheme)return milkTheme.settings();
  return heading('模型连接')+modelPanel();
}

function modelSetupPage(){
  if(!ui.state.identity?.local_demo)return `<main class="model-onboarding"><h1>等待宿主配置模型</h1><p class="panel-sub">请在宿主电脑选择本地模型或外部 API。</p></main>`;
  if(window.milkTheme)return `<main class="model-onboarding"><h1>为寝室选择 AI</h1>
    ${modelPanel(true)}
    <div class="inline-actions" style="justify-content:center;margin-top:12px;flex-wrap:wrap">
      <button type="button" class="btn small secondary" data-action="skip-model-setup">暂不配置模型，先进入宿伴</button>
      <button type="button" class="btn small secondary" data-action="onboarding-to-connection">前往寝室联机（云端 / 局域网）</button>
    </div></main>`;
  return `<main class="model-onboarding"><h1>选择你的大模型</h1>${modelPanel(true)}${button('设备联机','to-connection','secondary')}</main>`;
}

function modelSetupProgress(){
  const s=ui.localSetup;
  if(!s||(!s.running&&!s.error&&!s.ready))return '';
  return `<div class="panel-tip"><strong>${s.running?'本地模型正在准备…':s.ready?'本地模型已准备好':esc(s.error)}</strong><details><summary>查看准备详情</summary><pre class="model-setup-log">${esc(s.output.join('\n'))}</pre></details></div>`;
}

function modelFormPayload(){
  const get=id=>document.getElementById(id)?.value.trim()||'';
  return {mode:get('model-mode'),model:get('model-name'),api_base_url:get('model-base-url'),api_key:get('model-api-key')||null};
}

document.addEventListener('change',event=>{
  if(event.target.id!=='model-mode')return;
  ui.modelChoice=event.target.value;
  render();
});

document.addEventListener('submit',event=>{
  if(event.target.id!=='settings-form')return;
  event.preventDefault();event.stopImmediatePropagation();
  const payload=modelFormPayload();
  const wasOnboarding=window.milkTheme&&ui.state.mode==='unconfigured'&&!ui.skipModelSetup;
  ui.page=wasOnboarding?'overview':'models';
  act(async()=>{
    if(payload.mode==='ollama'&&!ui.state.cache_settings?.managed){ui.state.cache_settings=await api('/cache/settings','PUT',{directory:ui.state.cache_settings.directory});}
    await api('/settings','PUT',payload);
    ui.skipModelSetup=false;
    if(wasOnboarding)ui.page='overview';
    const input=document.getElementById('model-api-key');if(input)input.value='';
    if(payload.mode==='ollama')ui.localSetup=await api('/settings/local-setup','POST');
  },wasOnboarding?'':payload.mode==='ollama'?'已选择本地模型，准备进度见下方。':'模型连接已保存。');
});

document.addEventListener('click',async event=>{
  const source=event.target.closest('[data-model-source]');
  if(source){if(!ui.busy){ui.modelChoice=source.dataset.modelSource;render();}return;}
  const test=event.target.closest('[data-model-test]'), prepare=event.target.closest('[data-model-prepare]');
  if(!test&&!prepare)return;
  event.preventDefault();event.stopImmediatePropagation();
  const button=test||prepare;
  if(ui.busy||button.disabled)return;
  if(test){
    if(!document.getElementById('settings-form').reportValidity())return;
    const payload=modelFormPayload();button.disabled=true;ui.busy=true;
    try{const result=await api('/settings/test','POST',payload);toast(result.message);}
    catch(error){toast(error.message);}
    finally{button.disabled=false;ui.busy=false;}
  }else{
    act(async()=>{ui.localSetup=await api('/settings/local-setup','POST');},'已开始准备本地模型。');
  }
});

setInterval(async()=>{
  if(typeof ui==='undefined'||!ui.state?.identity?.local_demo||ui.state.mode!=='ollama'||!['settings','models'].includes(ui.page)||ui.busy||ui.gift||ui.bookOpen||ui.tour)return;
  const progress=document.getElementById('model-setup-progress');
  if(!progress)return;
  if(ui.localSetup&&ui.localSetup.running===false)return;
  try{
    ui.localSetup=await api('/settings/local-setup');
    const el=document.getElementById('model-setup-progress');if(el)el.innerHTML=modelSetupProgress();
  }catch{/* Connection errors are reported by the main room poller. */}
},2500);


function cachePanel(){
  const c=ui.state.cache_settings;if(!c)return '';
  return `<section class="panel-tip cache-panel"><strong>软件缓存目录</strong><p>用于模型、运行包和网页缓存。</p>
  <form id="cache-form"><div class="field"><label for="cache-directory">缓存根目录</label><input id="cache-directory" required value="${esc(ui.cacheDraft??c.directory)}" placeholder="例如 D:\SoulbandCache"></div>
  <div class="model-actions"><button class="btn small secondary" type="submit">保存缓存目录</button>${window.qt?.webChannelTransport?'<button class="btn small secondary" type="button" data-cache-browse>选择文件夹</button>':''}</div></form>
  <p class="fineprint">更改后需重新准备本地模型并重启桌面；旧文件不自动迁移或删除。</p></section>`;
}
document.addEventListener('input',event=>{if(event.target.id==='cache-directory')ui.cacheDraft=event.target.value;});
document.addEventListener('submit',event=>{
  if(event.target.id!=='cache-form')return;
  event.preventDefault();event.stopImmediatePropagation();
  const directory=document.getElementById('cache-directory').value;
  act(async()=>{ui.state.cache_settings=await api('/cache/settings','PUT',{directory});ui.cacheDraft=null;ui.localSetup=null;},'缓存目录已保存。模型请重新准备，桌面网页缓存重启生效；旧文件保留原位。');
});
document.addEventListener('click',async event=>{
  if(!event.target.closest('[data-cache-browse]'))return;
  event.preventDefault();
  try{
    if(!window.QWebChannel)throw new Error('Qt bridge unavailable');
    const channel=await new Promise(resolve=>new QWebChannel(qt.webChannelTransport,resolve));
    channel.objects.cacheChooser.choose(path=>{if(path){ui.cacheDraft=path;document.getElementById('cache-directory').value=path;}});
  }catch{toast('文件夹选择不可用，请在输入框填写完整路径。');}
});
