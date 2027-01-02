"""Self-contained script injected into the original Olivia settings surface."""

from __future__ import annotations

from pathlib import Path


SETTINGS_UI_VERSION = "p03.original-settings-manage.v58"

BOOTSTRAP_JAVASCRIPT = r'''(() => {
  "use strict";
  const t = (zh, vars) => window.oliviaI18n ? window.oliviaI18n.t(zh, vars) : String(zh).replace(/\{(\w+)\}/g, (m, k) => vars && k in vars ? vars[k] : m);

  window.__oliviaReplyFailureMessage = (code, part = "title") => {
    const titles = {
      REPLY_REWRITE_FAILED: t("这封回信在修改时遇到了问题，暂时没能寄回。你的信仍保留在信箱里。"),
      REPLY_QUALITY_BLOCKED: t("这封回信检查后仍有问题，暂时没能寄回。你的信仍保留在信箱里。"),
      LLM_TIMEOUT: t("这封回信的服务请求超时，暂时没能完成。你的信仍保留在信箱里。"),
      LLM_UNAVAILABLE: t("回信服务暂时不可用，这封回信还未完成。你的信仍保留在信箱里。")
    };
    if (!Object.hasOwn(titles, code)) return null;
    const transient = code === "LLM_TIMEOUT" || code === "LLM_UNAVAILABLE";
    if (part === "category") return transient ? "transient_reply" : "quality";
    return part === "hint" ? (transient ? t("请保留诊断包并稍后查看信件状态，避免重复寄信。") : t("请导出诊断包并反馈，修复后可重新寄信。")) : titles[code];
  };

  window.__oliviaExplainRelayFailure = payload => {
    const data = payload?.data || payload;
    const messages = {
      OLIVIA_KEY_REQUIRED: t("还没有连接 Olivia 账户 Key，请先在设置的“回信服务 → Olivia 账户”获取或导入 Key，再寄信。"),
      REPLY_SERVICE_NOT_CONNECTED: t("回信服务还没有连上你的 Olivia 账户 Key，请在设置的“回信服务 → Olivia 账户”点“连接并保存”，再寄信。"),
      LLM_QUOTA_EXHAUSTED: t("Olivia 余额不足，请在“回信服务 → Olivia 账户”充值后再寄信；重复寄信不会恢复余额。"),
      LLM_AUTH_FAILED: t("大模型服务认证失败，请检查当前账户或 Key 是否有效。"),
      LLM_USAGE_PENDING: t("这次模型请求中断，用量正在等待核对。请保留诊断包，暂勿反复寄信。"),
      LLM_REQUEST_DUPLICATE: t("这次请求已经提交，请先查看原信件状态，避免重复寄出。"),
      REPLY_REWRITE_FAILED: window.__oliviaReplyFailureMessage("REPLY_REWRITE_FAILED"),
      REPLY_QUALITY_BLOCKED: window.__oliviaReplyFailureMessage("REPLY_QUALITY_BLOCKED"),
      LLM_TIMEOUT: window.__oliviaReplyFailureMessage("LLM_TIMEOUT"),
      LLM_UNAVAILABLE: window.__oliviaReplyFailureMessage("LLM_UNAVAILABLE"),
      COVER_SOURCE_REQUIRED: t("请先选好要翻唱的歌，再寄出")
    };
    const message = messages[data?.error_code] || messages[payload?.message];
    if (!message || document.getElementById("olivia-relay-error")) return;
    const box = document.createElement("div");
    box.id = "olivia-relay-error"; box.setAttribute("role", "alert");
    box.style.cssText = "position:fixed;bottom:24px;left:50%;transform:translateX(-50%);z-index:2147483647;max-width:calc(100vw - 48px);padding:16px 20px;border:1px solid #777;border-radius:12px;background:#202124;color:#f3f0e8;box-shadow:0 4px 24px #0008;line-height:1.6";
    const text = document.createElement("span"); text.textContent = message;
    const close = document.createElement("button"); close.type = "button";
    close.textContent = t("知道了"); close.style.cssText = "margin-left:16px;padding:4px 12px;cursor:pointer";
    close.addEventListener("click", () => box.remove());
    box.append(text, close); document.body.append(box);
  };

  const loader = document.currentScript;
  const rawApiBase = loader && loader.dataset ? loader.dataset.apiBase : "";
  const ROOT_ATTR = "data-olivia-companion-settings-root";
  const DIALOG_ATTR = "data-olivia-companion-settings-dialog";
  const STATUS_PATH = "/toy/companion/status";
  const MEMORY_PATH = "/toy/companion/memory";
  const PRIVATE_WORLD_PATH = "/toy/companion/private-world";
  const DAILY_LIFE_PATH = PRIVATE_WORLD_PATH + "/life";
  const PROACTIVE_STATUS_PATH = "/toy/proactive/status";
  const PROACTIVE_SETTINGS_PATH = "/toy/proactive/settings";
  const VIDEO_REPLY_SETTINGS_PATH = "/toy/settings/video-reply";
  let refreshVideoReplySetting = async () => {};
  const VIDEO_CAPABILITY_PATH = "/toy/capabilities/video";
  const VIDEO_CAPABILITY_ACTION_PATH = "/toy/capabilities/video/action";
  const DIAGNOSTIC_EXPORT_PATH = "/toy/diagnostics/export";
  const DIAGNOSTIC_SAVE_PATH = "/toy/diagnostics/save";
  const LOCAL_LETTER_IMPORT_PATH = "/toy/letter/legacy/local-import";
  const OFFICIAL_IMPORT_CONFIRM_ATTR = "data-olivia-companion-official-import-confirm";
  const MEMORY_CORRECT_PATH = "/toy/companion/memory/correct";
  const MEMORY_DELETE_PATH = "/toy/companion/memory/delete";
  const MEMORY_CLEAR_PATH = "/toy/companion/memory/clear";
  const MEMORY_PAUSE_PATH = "/toy/companion/memory/pause";
  const MEMORY_RESUME_PATH = "/toy/companion/memory/resume";
  const MEMORY_RETRY_PATH = "/toy/companion/memory/retry";
  const SETUP_STATUS_PATH = "/toy/setup/status";
  const LLM_DELETE_PATH = "/toy/setup/llm/delete";
  const SETUP_COMPLETE_PATH = "/toy/setup/complete";
  const UI_LANGUAGE_PATH = "/api/ui-language";
  const MEM0_CAPABILITY_PATH = "/toy/capabilities/mem0";
  const MEM0_CAPABILITY_ACTION_PATH = "/toy/capabilities/mem0/action";
  const UPDATE_ACTION_PATH = "/toy/updates/local/action";
  const CONFIRM_HEADER = "X-Olivia-Companion-Action";
  const CONFIRM_VALUE = "confirmed";
  const SETUP_CONFIRM_HEADER = "X-Olivia-Setup-Action";
  const SETUP_SESSION_HEADER = "X-Olivia-Setup-Session";
  const CAPABILITY_CONFIRM_HEADER = "X-Olivia-Capability-Action";
  const UPDATE_CONFIRM_HEADER = "X-Olivia-Update-Action";
  const LETTER_CHARACTER_LIMIT = 1200;
  let proactiveState = {
    enabled: true,
    allow_voice: true,
    login_check_enabled: false,
    busy: false,
    remaining: 0,
    reason: "",
    next_check_at: null,
  };
  let proactiveStatusPending = false;
  let proactiveStatusTimer = null;
  const proactiveStateListeners = new Set();
  let mem0RuntimeProgressStartedAt = null;
  const LETTER_COMPOSER_TITLE = "写下你的感受";
  const LETTER_SUBMIT_LABEL = "寄出信件";
  // The native composer is found by its labels. They follow the interface language, so the Chinese label and
  // the English wording both identify it; the English patterns apply in English mode only.
  const nativeEnglish = () => Boolean(window.oliviaI18n) && window.oliviaI18n.lang() === "en";
  const isComposerTitle = (label) => label === LETTER_COMPOSER_TITLE
    || (nativeEnglish() && (label === "Write down how you feel" || /\bfeel/i.test(label)));
  const isSubmitLabel = (label) => label === LETTER_SUBMIT_LABEL
    || (nativeEnglish() && (label === "Send letter" || /^(send|mail|post)\b/i.test(label)));
  const parseApiBase = (value) => {
    let url;
    try {
      url = new URL(value);
    } catch (_error) {
      return null;
    }
    const loopback = url.hostname === "127.0.0.1" || url.hostname === "localhost";
    if (
      url.protocol !== "http:" ||
      !loopback ||
      !url.port ||
      url.username ||
      url.password ||
      url.search ||
      url.hash ||
      (url.pathname !== "/" && url.pathname !== "")
    ) {
      return null;
    }
    return url;
  };

  const apiBase = parseApiBase(rawApiBase);
  if (!apiBase) {
    return;
  }
  let setupSessionToken = "";
  // Her photo is found by its letter (letter-id); a picture the user put in the letter is given directly (src).
  if (typeof customElements !== 'undefined' && typeof HTMLElement !== 'undefined' && !customElements.get('olivia-photo')) customElements.define('olivia-photo', class extends HTMLElement {
    static get observedAttributes(){return ['letter-id','src'];}
    connectedCallback(){
      this.parentElement?.classList.add('olivia-photo-stack');
      this.removeAttribute('data-open');
      this.outside=e=>{if(!this.contains(e.target))this.setOpen(false);};
      this.escape=e=>{if(e.key==='Escape')this.setOpen(false);};
      this.refresh();
    }
    disconnectedCallback(){clearTimeout(this.timer);this.controller?.abort();this.setOpen(false);}
    attributeChangedCallback(){if(this.isConnected){this.setOpen(false);this.refresh();}}
    setOpen(open){
      if(open===this.hasAttribute('data-open'))return;
      this.motion?.cancel();
      const before=this.getBoundingClientRect();
      const paper=this.parentElement?.querySelector('.mail-box-reply-content,.mail-box-write-content');
      if(open&&paper)this.style.setProperty('--photo-open-height',Math.max(120,paper.clientHeight-48)+'px');
      this.toggleAttribute('data-open',open);
      if(this.isConnected&&this.animate&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
        const after=this.getBoundingClientRect(),base=getComputedStyle(this).transform;
        this.setAttribute('data-moving','');
        this.motion=this.animate([
          {transform:`translate(${before.x-after.x}px,${before.y-after.y}px) scale(${before.width/Math.max(1,after.width)},${before.height/Math.max(1,after.height)}) ${base==='none'?'':base}`},
          {transform:base}
        ],{duration:280,easing:'cubic-bezier(.22,.61,.36,1)'});
        this.motion.onfinish=()=>this.removeAttribute('data-moving');
      }else this.removeAttribute('data-moving');
      const button=this.querySelector('button');
      if(button){button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',open?t('收起随信照片'):t('查看随信照片'));}
      const caption=this.querySelector('.olivia-letter-photo-print span');
      if(caption)caption.textContent=open?t('收起照片'):t('查看照片');
      document.removeEventListener('pointerdown',this.outside);
      document.removeEventListener('keydown',this.escape);
      if(open){document.addEventListener('pointerdown',this.outside);document.addEventListener('keydown',this.escape);this.ackPhoto();}
    }
    ackPhoto(){
      const img=this.querySelector('img');
      if(!this.isConnected||!this.hasAttribute('data-open')||!img?.naturalWidth||this.hasAttribute('src'))return;
      fetch(new URL('/toy/image/ack',apiBase),{method:'POST',headers:{'Content-Type':'application/json','X-Olivia-Companion-Action':'confirmed'},body:JSON.stringify({filename:new URL(img.src).pathname.split('/').pop()})}).catch(()=>{});
    }
    async refresh(){
      clearTimeout(this.timer);this.controller?.abort();
      const controller=new AbortController();this.controller=controller;
      const id=this.getAttribute('letter-id'),own=this.getAttribute('src');if(!id&&!own)return;
      try {
        let data={imageStatus:'COMPLETED',replyImageUrl:own};
        if(!own){
          const endpoint=new URL('/toy/image/status',apiBase);endpoint.searchParams.set('letter_id',id);
          const response=await fetch(endpoint,{signal:controller.signal});const raw=await response.json();data=raw.data;
          if(!response.ok||raw.code!==0||!data?.imageStatus)throw new Error('PHOTO_STATUS_UNAVAILABLE');
        }
        if(controller.signal.aborted||!this.isConnected||id!==this.getAttribute('letter-id'))return;
        if(data?.imageStatus==='COMPLETED' && data.replyImageUrl){
          if(this.dataset.loaded===data.replyImageUrl)return;
          const url=new URL(data.replyImageUrl);if(url.origin!==new URL(apiBase).origin)return;
          const link=document.createElement('button');link.type='button';link.setAttribute('aria-expanded','false');
          link.onclick=e=>{e.stopPropagation();this.setOpen(!this.hasAttribute('data-open'));};
          link.title=t('查看随信照片');link.setAttribute('aria-label',t('查看随信照片'));link.className='olivia-letter-photo-print';
          const img=document.createElement('img');img.alt=t('随信照片，点击查看大图');
          const caption=document.createElement('span');caption.textContent=t('查看照片');
          img.onload=()=>{if(id===this.getAttribute('letter-id'))this.ackPhoto();};
          img.onerror=()=>{if(this.isConnected&&id===this.getAttribute('letter-id')){this.setOpen(false);delete this.dataset.loaded;this.textContent=t('照片读取暂时中断，正在重试…');this.timer=setTimeout(()=>this.refresh(),5000);}};
          img.src=url.href;link.append(img,caption);this.replaceChildren(link);this.dataset.loaded=url.href;return;
        }
        this.setOpen(false);
        if(['SKIPPED','NOT_REQUESTED'].includes(data?.imageStatus)){this.replaceChildren();return;}
        if(data?.imageStatus==='FAILED'){
          const reasons={GPU_NOT_CONFIGURED:t('请先连接 Olivia 账户。'),GPU_AUTH_FAILED:t('照片服务验证失败，请检查 Olivia 账户。'),GPU_INSUFFICIENT_BALANCE:t('云端余额不足，请检查云服务余额。'),GPU_BILLING_CONSENT_REQUIRED:t('请先在设置中确认使用云端服务。'),IMAGE_DEPENDENCY_MISSING:t('照片组件不完整，请更新或修复客户端。'),IMAGE_WARDROBE_UNAVAILABLE:t('照片服务暂不支持所选穿衣风格。请在衣橱选回原版日常后重试。'),IMAGE_WARDROBE_NOT_APPLIED:t('照片服务未确认这次换装，请稍后重试。')};
          const code=/^[A-Z][A-Z0-9_]{0,95}$/.test(data.imageErrorCode||'')?data.imageErrorCode:'';
          this.textContent=t('照片这次没能附上。')+(reasons[code]||'');this.title=code;return;
        }
        this.textContent=data.imageStatus==='RETRY_PENDING'?t('照片连接暂时中断，正在自动重试…'):data.imagePhase==='waiting'||data.imageCloudStatus==='queued'?t('照片正在排队，完成后会附在正文后…'):t('照片正在准备…');
      } catch(_){if(controller.signal.aborted)return;if(this.isConnected&&id===this.getAttribute('letter-id'))this.textContent=t('暂时无法获取照片状态，正在重试…');}
      if(this.isConnected)this.timer=setTimeout(()=>this.refresh(),5000);
    }
  });

  const text = (tag, value, className) => {
    const element = document.createElement(tag);
    element.textContent = value;
    if (className) {
      element.className = className;
    }
    return element;
  };

  const button = (label, onClick) => {
    const element = document.createElement("button");
    element.type = "button";
    element.textContent = label;
    element.className = "px-6 py-2.5 rounded-full border border-grey-5 text-text-body text-label-m font-medium cursor-pointer hover:bg-surface-1 transition-colors";
    element.style.pointerEvents = "auto";
    element.style.webkitAppRegion = "no-drag";
    element.addEventListener("click", onClick);
    return element;
  };

  const setButtonsBusy = (buttons, busy) => {
    for (const item of buttons) {
      item.disabled = busy;
      item.style.opacity = busy ? "0.55" : "1";
      item.style.cursor = busy ? "default" : "pointer";
    }
  };

  // The letters-and-memories window is a modal dialog, and a confirmation drawn in the page behind it could not be
  // reached. While the window is open it installs its own nested confirmation here.
  let confirmHost = null;
  const confirmAction = (message) => confirmHost ? confirmHost(message) : confirmInPage(message);
  const confirmInPage = (message) => new Promise((resolve) => {
    document.querySelector(`[${OFFICIAL_IMPORT_CONFIRM_ATTR}]`)?.remove();
    const backdrop = document.createElement("div");
    backdrop.setAttribute(OFFICIAL_IMPORT_CONFIRM_ATTR, "");
    backdrop.style.position = "fixed";
    backdrop.style.inset = "0";
    backdrop.style.zIndex = "2147483000";
    backdrop.style.display = "grid";
    backdrop.style.placeItems = "center";
    backdrop.style.padding = "24px";
    backdrop.style.backgroundColor = "rgba(0, 0, 0, 0.72)";
    backdrop.style.pointerEvents = "auto";
    backdrop.style.webkitAppRegion = "no-drag";

    const confirmation = document.createElement("section");
    confirmation.setAttribute("role", "dialog");
    confirmation.setAttribute("aria-modal", "true");
    confirmation.setAttribute("aria-labelledby", "olivia-companion-confirm-message");
    confirmation.style.width = "min(520px, calc(100vw - 48px))";
    confirmation.style.padding = "24px";
    confirmation.style.borderRadius = "12px";
    confirmation.style.backgroundColor = "#18191c";
    confirmation.style.color = "#f9fafb";
    confirmation.style.colorScheme = "dark";
    confirmation.style.boxShadow = "0 24px 80px rgba(0, 0, 0, 0.45)";
    confirmation.style.pointerEvents = "auto";
    confirmation.style.webkitAppRegion = "no-drag";

    const finish = (accepted) => {
      backdrop.remove();
      resolve(accepted);
    };
    const messageNode = text("p", message, "text-text-body text-body-m font-regular");
    messageNode.id = "olivia-companion-confirm-message";
    messageNode.style.color = "#f9fafb";
    const actionsNode = actions();
    actionsNode.style.justifyContent = "flex-end";
    const cancel = button(t("取消"), () => finish(false));
    const confirm = button(t("确定"), () => finish(true));
    for (const item of [cancel, confirm]) {
      item.style.color = "#f9fafb";
      item.style.backgroundColor = "#111827";
      item.style.borderColor = "#6b7280";
      item.style.pointerEvents = "auto";
      item.style.webkitAppRegion = "no-drag";
    }
    confirm.style.backgroundColor = "#2563eb";
    confirm.style.color = "#ffffff";
    actionsNode.append(cancel, confirm);
    confirmation.append(messageNode, actionsNode);
    backdrop.append(confirmation);
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) {
        event.preventDefault();
        finish(false);
      }
    });
    backdrop.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        finish(false);
      }
    });
    (document.body || document.documentElement).append(backdrop);
    confirm.focus();
  });

  const card = () => {
    const element = document.createElement("article");
    element.style.padding = "14px";
    element.style.borderRadius = "10px";
    element.style.background = "#2b2e35";
    element.style.display = "grid";
    element.style.gap = "8px";
    return element;
  };

  const stack = () => {
    const element = document.createElement("div");
    element.style.display = "grid";
    element.style.gap = "10px";
    return element;
  };

  const actions = () => {
    const element = document.createElement("div");
    element.style.display = "flex";
    element.style.flexWrap = "wrap";
    element.style.gap = "8px";
    element.style.alignItems = "center";
    return element;
  };

  const field = (label, value) => {
    const row = document.createElement("div");
    row.style.display = "grid";
    row.style.gridTemplateColumns = "minmax(110px, 0.7fr) minmax(0, 1.3fr)";
    row.style.gap = "12px";
    row.append(
      text("span", label, "text-text-secondary text-body-m font-regular"),
      text("span", value, "text-text-body text-body-m font-medium")
    );
    return row;
  };

  const formatTime = (value) => {
    if (typeof value !== "string" || !value) {
      return "";
    }
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return "";
    }
    try {
      return parsed.toLocaleString(t("zh-CN"), { hourCycle: "h23" });
    } catch (_error) {
      return value;
    }
  };

  const stateLabels = {
    available: t("可用"),
    degraded: t("部分可用"),
    unavailable: t("暂不可用"),
    disabled: t("未启用"),
  };

  const capabilityState = (value) => {
    const state = value && typeof value.state === "string" ? value.state : "unavailable";
    return Object.hasOwn(stateLabels, state) ? state : "unavailable";
  };

  const privateWorldState = (value) => {
    const state = value && typeof value.state === "string" ? value.state : "unavailable";
    return state === "available" || state === "disabled" || state === "unavailable"
      ? state
      : "unavailable";
  };

  const requestId = (prefix) => {
    let token = "";
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      token = window.crypto.randomUUID();
    } else {
      token = `${Date.now().toString(36)}.${Math.random().toString(36).slice(2)}`;
    }
    return `${prefix}.${token}`
      .replace(/[^A-Za-z0-9._:-]/g, ".")
      .slice(0, 160);
  };
  const videoReplyRequestId = () => requestId("video_reply_setting").replace("video_reply_setting.", "video_reply_setting:");

  const requestJson = async (path, params = {}) => {
    const endpoint = new URL(path, apiBase);
    for (const [key, value] of Object.entries(params)) {
      if (value !== null && value !== undefined && value !== "") {
        endpoint.searchParams.set(key, String(value));
      }
    }
    const controller = new AbortController();
    const timeoutMs = path === VIDEO_CAPABILITY_PATH || path === VIDEO_REPLY_SETTINGS_PATH
      ? 300000
      : path === MEMORY_PATH ? 45000
      : path === DAILY_LIFE_PATH || path === STATUS_PATH || path === PROACTIVE_STATUS_PATH ? 15000 : 5000;
    const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
    let failureStage = 'request', httpStatus;
    try {
      const response = await fetch(endpoint, {
        method: "GET",
        cache: "no-store",
        credentials: "omit",
        headers: { "Accept": "application/json" },
        signal: controller.signal,
      });
      httpStatus = response.status; failureStage = 'response';
      const responseBody = await response.json();
      const payload = (path === VIDEO_REPLY_SETTINGS_PATH
          || path === '/toy/relationship'
          || path === LOCAL_LETTER_IMPORT_PATH
          || path === PROACTIVE_STATUS_PATH)
        && responseBody && responseBody.data
        ? responseBody.data
        : responseBody;
      const valid = path === LOCAL_LETTER_IMPORT_PATH
        ? params.relationship === "1"
          ? payload && ["PENDING", "RUNNING", "APPLIED", "FAILED", "UNAVAILABLE"].includes(payload.status)
          : params.progress === "1"
          ? payload && ["IDLE", "RUNNING", "APPLIED", "FAILED", "UNAVAILABLE"].includes(payload.status)
          : payload && payload.status === "READY"
          && Number.isInteger(payload.seen)
          && Number.isInteger(payload.would_insert)
          && Number.isInteger(payload.would_update)
          && Number.isInteger(payload.would_remove)
          && Number.isInteger(payload.duplicates)
        : path === VIDEO_REPLY_SETTINGS_PATH
        ? payload && (payload.state === "available" && typeof payload.enabled === "boolean"
          || payload.state === "unavailable" && typeof payload.reason_code === "string")
        : path === PROACTIVE_STATUS_PATH
        ? payload
          && typeof payload.enabled === "boolean"
          && typeof payload.allow_voice === "boolean"
          && typeof payload.login_check_enabled === "boolean"
          && typeof payload.busy === "boolean"
          && Number.isInteger(payload.remaining)
          && typeof payload.reason === "string"
        : payload && ["READY", "PAUSED", "UNAVAILABLE"].includes(payload.status);
      if (!response.ok || !valid) {
        const error = new Error("unavailable");
        failureStage = response.ok ? 'response' : 'request';
        error.code = payload && typeof payload.error_code === "string"
          ? payload.error_code
          : "COMPANION_READ_UNAVAILABLE";
        throw error;
      }
      return payload;
    } catch (error) {
      if (path === DAILY_LIFE_PATH || path === STATUS_PATH) {
        error.dailyLifeStage = failureStage; error.httpStatus = httpStatus;
      }
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  const publishProactiveState = (payload) => {
    proactiveState = {
      ...proactiveState,
      enabled: true,
      allow_voice: true,
      login_check_enabled: payload.login_check_enabled === true,
      busy: payload.busy === true,
      remaining: Number.isInteger(payload.remaining) && payload.remaining >= 0 ? payload.remaining : 0,
      reason: typeof payload.reason === "string" ? payload.reason : "",
      next_check_at: Number.isFinite(payload.next_check_at) ? payload.next_check_at : null,
    };
    for (const listener of proactiveStateListeners) {
      try { listener(proactiveState); } catch (_error) { /* one view cannot break the poll */ }
    }
    try {
      const event = new Event("olivia-proactive-status");
      event.proactiveState = proactiveState;
      window.dispatchEvent(event);
    } catch (_error) { /* older CEF may not expose Event constructors */ }
  };

  const refreshProactiveStatus = async () => {
    if (proactiveStatusPending || !apiBase) return proactiveState;
    proactiveStatusPending = true;
    try {
      publishProactiveState(await requestJson(PROACTIVE_STATUS_PATH));
    } catch (_error) {
      publishProactiveState({ ...proactiveState, busy: false, reason: "PROACTIVE_STATUS_UNAVAILABLE" });
    } finally {
      proactiveStatusPending = false;
    }
    return proactiveState;
  };

  const saveProactiveSettings = async (body) => {
    const endpoint = new URL(PROACTIVE_SETTINGS_PATH, apiBase);
    const response = await fetch(endpoint, {
      method: "POST",
      cache: "no-store",
      credentials: "omit",
      headers: { "Accept": "application/json", "Content-Type": "application/json", [CONFIRM_HEADER]: CONFIRM_VALUE },
      body: JSON.stringify({
        enabled: body.enabled === true,
        allow_voice: true,
        login_check_enabled: body.login_check_enabled === true,
      }),
    });
    let responseBody = null;
    try { responseBody = await response.json(); } catch (_error) { /* malformed response */ }
    const payload = responseBody && responseBody.data && typeof responseBody.data === "object"
      ? responseBody.data : responseBody;
    if (!response.ok || (responseBody?.code != null && responseBody.code !== 0) || !payload || typeof payload.enabled !== "boolean") {
      const error = new Error("PROACTIVE_SETTINGS_UNAVAILABLE");
      error.code = payload && typeof payload.error_code === "string"
        ? payload.error_code : "PROACTIVE_SETTINGS_UNAVAILABLE";
      throw error;
    }
    publishProactiveState(payload);
    return payload;
  };

  const requestDiagnosticExport = async () => {
    const endpoint = new URL(DIAGNOSTIC_EXPORT_PATH, apiBase);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(endpoint, {
        method: "GET",
        cache: "no-store",
        credentials: "omit",
        headers: { "Accept": "application/zip" },
        signal: controller.signal,
      });
      if (!response.ok) {
        let payload = null;
        try {
          payload = await response.json();
        } catch (_error) {
          payload = null;
        }
        const error = new Error("diagnostic-export-unavailable");
        error.code = payload && typeof payload.error_code === "string"
          ? payload.error_code
          : "DIAGNOSTIC_EXPORT_UNAVAILABLE";
        throw error;
      }
      const blob = await response.blob();
      if (!blob || blob.size < 1) {
        const error = new Error("diagnostic-export-empty");
        error.code = "DIAGNOSTIC_EXPORT_UNAVAILABLE";
        throw error;
      }
      return blob;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  // The app writes the file itself: some webviews leave blob downloads as unnamed .tmp files.
  const requestDiagnosticSave = async () => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(new URL(DIAGNOSTIC_SAVE_PATH, apiBase), {
        method: "POST", cache: "no-store", credentials: "omit", signal: controller.signal,
      });
      let payload = null;
      try { payload = await response.json(); } catch (_error) { payload = null; }
      if (!response.ok || !payload || payload.status !== "SAVED" || typeof payload.file_name !== "string") {
        const error = new Error("diagnostic-save-unavailable");
        error.code = payload && typeof payload.error_code === "string" ? payload.error_code : "DIAGNOSTIC_EXPORT_UNAVAILABLE";
        throw error;
      }
      return payload;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  const requestMutation = async (path, body) => {
    const endpoint = new URL(path, apiBase);
    const controller = new AbortController();
    const timeoutMs = (
      path === VIDEO_REPLY_SETTINGS_PATH
      || path === LOCAL_LETTER_IMPORT_PATH
      || path === MEMORY_CLEAR_PATH
      || path.startsWith("/toy/letter/backup/")
      || path.startsWith("/toy/letter/maintenance/")
    )
      ? 300000
      : 8000;
    const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
    let failureStage = 'request', httpStatus;
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        cache: "no-store",
        credentials: "omit",
        headers: {
          "Accept": "application/json",
          "Content-Type": "application/json",
          [CONFIRM_HEADER]: CONFIRM_VALUE,
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      httpStatus = response.status;
      let responseBody = null;
      try {
        responseBody = await response.json();
      } catch (_error) {
        if (path === DAILY_LIFE_PATH) {
          failureStage = 'response';
          throw _error;
        }
        responseBody = null;
      }
      const payload = (path === VIDEO_REPLY_SETTINGS_PATH
          || path === LOCAL_LETTER_IMPORT_PATH
          || path === MEMORY_RETRY_PATH || path === '/toy/letter/composing' || path.startsWith("/toy/letter/backup/")
          || path.startsWith("/toy/letter/maintenance/"))
        && responseBody && responseBody.data && typeof responseBody.data === "object"
        ? responseBody.data
        : responseBody;
      if (!response.ok || !payload || typeof payload.status !== "string") {
        const error = new Error("mutation-unavailable");
        failureStage = response.ok ? 'response' : 'request';
        error.code = payload && typeof payload.error_code === "string"
          ? payload.error_code
          : "COMPANION_MUTATION_UNAVAILABLE";
        error.missingDependencies = payload && Array.isArray(payload.missing_dependencies)
          ? payload.missing_dependencies.filter((item) => typeof item === "string")
          : [];
        throw error;
      }
      return payload;
    } catch (error) {
      if (path === DAILY_LIFE_PATH) {
        error.dailyLifeStage = failureStage; error.httpStatus = httpStatus;
      }
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  const reportDailyLifeFailure = (error, stage, endpoint = 'daily_life', method = 'GET') => {
    const kinds = ['Error','TypeError','SyntaxError','RangeError','ReferenceError','AbortError'];
    const body = {endpoint, method, failure_stage: error?.dailyLifeStage || stage,
      exception_type: kinds.includes(error?.name) ? error.name : 'OTHER'};
    if (Number.isInteger(error?.httpStatus) && error.httpStatus >= 100 && error.httpStatus <= 599) body.http_status = error.httpStatus;
    // Only finite metadata reaches the loopback backend; diagnostics never
    // replace the original error or include its message, stack, URL or payload.
    void requestMutation(DAILY_LIFE_PATH + '/diagnostic', body).catch(() => {});
  };

  const requestSetup = async (path, body = null) => {
    if ((path === "/toy/relay/action" || path === "/toy/generation/action") && !setupSessionToken) {
      await requestSetup(SETUP_STATUS_PATH);
    }
    const endpoint = new URL(path, apiBase);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), path === "/toy/cloud/action" ? 45000 : 25000);
    const options = {
      cache: "no-store",
      credentials: "omit",
      headers: { "Accept": "application/json" },
      signal: controller.signal,
    };
    if (body !== null) {
      options.method = "POST";
      options.headers["Content-Type"] = "application/json";
      options.headers[SETUP_CONFIRM_HEADER] = CONFIRM_VALUE;
      options.headers[SETUP_SESSION_HEADER] = setupSessionToken;
      options.body = JSON.stringify(body);
    }
    try {
      const response = await fetch(endpoint, options);
      let payload = null;
      try {
        payload = await response.json();
      } catch (_error) {
        payload = null;
      }
      if (!response.ok || !payload || (path !== "/toy/relay/action" && typeof payload.status !== "string")) {
        const error = new Error("setup-unavailable");
        error.code = payload && typeof payload.error_code === "string"
          ? payload.error_code
          : "LLM_SETUP_UNAVAILABLE";
        throw error;
      }
      if (
        path === SETUP_STATUS_PATH
        && typeof payload.session_token === "string"
        && payload.session_token.length >= 32
      ) {
        setupSessionToken = payload.session_token;
      }
      return payload;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  // The local backend follows the interface language (its own notices and the header it sends to Olivia's cloud
  // services). It is told at start and again whenever the language is switched; the switch waits for this call.
  const reportUiLanguage = (language) => requestSetup(UI_LANGUAGE_PATH, { language }).catch(() => {});
  if (window.oliviaI18n && typeof window.oliviaI18n.onChange === "function") {
    window.oliviaI18n.onChange(reportUiLanguage);
    void reportUiLanguage(window.oliviaI18n.lang());
  }

  const requestCapability = async (path, body = null, timeoutMs = 25000) => {
    if (body !== null && !setupSessionToken) {
      await requestSetup(SETUP_STATUS_PATH);
    }
    const endpoint = new URL(path, apiBase);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
    const options = {
      cache: "no-store",
      credentials: "omit",
      headers: { "Accept": "application/json" },
      signal: controller.signal,
    };
    if (body !== null) {
      options.method = "POST";
      options.headers["Content-Type"] = "application/json";
      options.headers[CAPABILITY_CONFIRM_HEADER] = CONFIRM_VALUE;
      options.headers[SETUP_SESSION_HEADER] = setupSessionToken;
      options.body = JSON.stringify(body);
    }
    try {
      const response = await fetch(endpoint, options);
      const payload = await response.json();
      if (
        !response.ok
        || !payload
        || typeof payload.status !== "string"
        || (path === MEM0_CAPABILITY_PATH && payload.capability !== "long_term_memory")
      ) {
        const error = new Error("capability-unavailable");
        error.code = payload && typeof payload.error_code === "string"
          && /^[A-Z][A-Z0-9_]{0,95}$/.test(payload.error_code)
          ? payload.error_code : "CAPABILITY_UNAVAILABLE";
        throw error;
      }
      return payload;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  const requestUpdate = async (body, path = UPDATE_ACTION_PATH) => {
    if (!setupSessionToken) {
      await requestSetup(SETUP_STATUS_PATH);
    }
    const endpoint = new URL(path, apiBase);
    const controller = new AbortController();
    const timeoutMs = body.action === "select" ? 310000 : 120000;
    const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        cache: "no-store",
        credentials: "omit",
        headers: {
          "Accept": "application/json",
          "Content-Type": "application/json",
          [UPDATE_CONFIRM_HEADER]: CONFIRM_VALUE,
          [SETUP_SESSION_HEADER]: setupSessionToken,
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      const payload = await response.json();
      if (!response.ok || !payload || typeof payload.status !== "string") {
        const error = new Error("update-unavailable");
        error.code = payload && typeof payload.error_code === "string"
          ? payload.error_code
          : "UPDATE_ACTION_UNAVAILABLE";
        throw error;
      }
      return payload;
    } finally {
      window.clearTimeout(timeout);
    }
  };

  const setDiagnosticDetails = (target, values) => {
    const codes = [...new Set((Array.isArray(values) ? values : [values])
      .filter(value => typeof value === "string" && /^[A-Z][A-Z0-9_]{0,95}$/.test(value)))].slice(0, 5);
    let details = target.__oliviaDiagnosticDetails;
    if (!details && !codes.length) return;
    if (!details) {
      details = document.createElement("details");
      details.__oliviaCodeNode = text("p", "");
      details.append(text("summary", t("诊断详情")), details.__oliviaCodeNode);
      target.__oliviaDiagnosticDetails = details;
    }
    details.hidden = !codes.length;
    details.__oliviaCodeNode.textContent = codes.join(" · ");
    if (target.parentElement && details.parentElement !== target.parentElement) {
      target.parentElement.append(details);
    }
  };

  const memoryClearFailureMessage = (error) => {
    if (error && error.code === "MEMORY_ADMIN_BUSY") {
      return t("正在导入或写入记忆，请完成后再清空；本次未执行清空。");
    }
    return t("长期记忆清空未完成，原始信件和林离世界保持不变。请稍后重试。");
  };

  const mutationMessage = (payload, appliedText) => {
    if (!payload || typeof payload.status !== "string") {
      return t("操作结果无法确认。");
    }
    if (payload.status === "APPLIED") {
      return appliedText;
    }
    if (payload.status === "DUPLICATE") {
      return t("该操作已经完成。");
    }
    if (payload.status === "NOOP") {
      return t("没有需要修改的内容。");
    }
    return t("操作未执行，请刷新后重试。");
  };

  const renderUnavailable = (panel, state, label) => {
    panel.replaceChildren(
      text("h3", label, "text-text-title text-title-m"),
      text(
        "p",
        state === "disabled" ? t("{label}未启用。", {label}) : t("{label}暂时不可用。", {label}),
        "text-text-secondary text-body-m font-regular"
      )
    );
  };

  const renderMemories = (list, memories, reload, resultState) => {
    list.replaceChildren();
    if (!Array.isArray(memories) || memories.length === 0) {
      list.append(
        text("p", t("暂无提取记忆。历史信件原文不计入此列表。"), "text-text-secondary text-body-m font-regular")
      );
      return;
    }
    for (const memory of memories) {
      if (!memory || typeof memory.text !== "string") {
        continue;
      }
      const item = card();
      const memoryText = text(
        "p",
        memory.text,
        "text-text-body text-body-m font-regular"
      );
      item.append(memoryText);
      const created = memory.created_at == null ? t("时间未知") : formatTime(memory.created_at);
      if (created) {
        item.append(
          text("p", created, "text-text-secondary text-caption-m font-regular")
        );
      }

      if (typeof memory.memory_id === "string" && memory.memory_id) {
        const controls = actions();
        let editor = null;
        const correct = button(t("纠正"), () => {
          if (editor) {
            editor.querySelector("textarea")?.focus();
            return;
          }
          editor = stack();
          const input = document.createElement("textarea");
          input.value = memory.text;
          input.maxLength = 2000;
          input.rows = 4;
          input.setAttribute("aria-label", t("正确的长期记忆内容"));
          input.className = "w-full rounded-3 border border-grey-5 bg-transparent px-4 py-3 text-text-body text-body-m";

          const editorActions = actions();
          const save = button(t("保存更正"), async () => {
            const replacement = input.value.trim();
            if (!replacement) {
              resultState.textContent = t("正确内容不能为空。");
              input.focus();
              return;
            }
            if (replacement === memory.text.trim()) {
              resultState.textContent = t("内容没有变化。");
              return;
            }
            if (!await confirmAction(t("确认用新内容替换这条长期记忆？"))) {
              return;
            }
            setButtonsBusy([save, cancel, correct, remove], true);
            resultState.textContent = t("正在更正长期记忆……");
            try {
              const payload = await requestMutation(MEMORY_CORRECT_PATH, {
                memory_id: memory.memory_id,
                replacement_text: replacement,
                request_id: requestId("memory.correct"),
                reason: "用户在原版 Olivia 设置中明确纠正长期记忆。",
              });
              await reload();
              resultState.textContent = mutationMessage(payload, t("长期记忆已更正。"));
            } catch (_error) {
              resultState.textContent = t("长期记忆更正失败，原记录保持不变。");
            } finally {
              setButtonsBusy([save, cancel, correct, remove], false);
            }
          });
          const cancel = button(t("取消"), () => {
            editor?.remove();
            editor = null;
            correct.focus();
          });
          editorActions.append(save, cancel);
          editor.append(
            text(
              "p",
              t("先写入正确事实，确认成功后再删除旧事实。"),
              "text-text-secondary text-caption-m font-regular"
            ),
            input,
            editorActions
          );
          item.append(editor);
          input.focus();
        });

        const remove = button(t("删除"), async () => {
          if (!await confirmAction(t("确认删除这条长期记忆？原始信件不会被删除。"))) {
            return;
          }
          setButtonsBusy([correct, remove], true);
          resultState.textContent = t("正在删除长期记忆……");
          try {
            const payload = await requestMutation(MEMORY_DELETE_PATH, {
              memory_id: memory.memory_id,
              request_id: requestId("memory.delete"),
              reason: "用户在原版 Olivia 设置中明确删除长期记忆。",
            });
            await reload();
            resultState.textContent = mutationMessage(payload, t("长期记忆已删除。"));
          } catch (_error) {
            resultState.textContent = t("长期记忆删除失败，原记录保持不变。");
          } finally {
            setButtonsBusy([correct, remove], false);
          }
        });
        const more = document.createElement("details");
        more.className = "olivia-memory-more";
        more.append(text("summary", t("更多")), remove);
        controls.className += " om-record-actions";
        controls.append(correct, more);
        item.append(controls);
      }
      list.append(item);
    }
    if (!list.childElementCount) {
      list.append(
        text("p", t("暂无可显示的长期记忆。"), "text-text-secondary text-body-m font-regular")
      );
    }
  };

  const renderCompanionStatus = (statusNode, capabilities) => {
    if (!statusNode) return;
    statusNode.textContent = t("本机陪伴服务已连接。");
    setDiagnosticDetails(statusNode, []);
    statusNode.dataset.state = "available";
    const failed = Object.entries(capabilities).filter(([, value]) =>
      value && (value.state === "unavailable" || value.state === "degraded"));
    if (failed.length) {
      const labels = {memory: t("长期记忆"), private_world: t("林离世界"), candidates: t("记忆候选")};
      statusNode.textContent = t("本机陪伴服务已连接；{items}。", {items: failed.map(([name, value]) => {
        return t("{feature}尚未准备好", {feature: labels[name] || t("部分功能")});
      }).join(t("；"))});
      setDiagnosticDetails(statusNode, failed.map(([, value]) => value.reason_code));
      statusNode.dataset.state = "degraded";
    }
  };

  const scheduleMemoryStatusRefresh = (panel, delay = 1000) => {
    window.clearTimeout(panel.__oliviaMemoryStatusTimer);
    panel.__oliviaMemoryStatusTimer = window.setTimeout(async () => {
      if (!panel.isConnected) return;
      try {
        const status = await requestJson(STATUS_PATH);
        renderCompanionStatus(panel.__oliviaCompanionStatusNode, status.capabilities);
        await renderMemoryPanel(panel, status.capabilities.memory);
      } catch (_error) {
        scheduleMemoryStatusRefresh(panel, Math.min(delay * 2, 5000));
      }
    }, delay);
  };

  // THESIS: Accumulated memories stay browsable in a fixed-height local browser.
  // OWN-WORLD: Olivia dark surfaces, warm white text, restrained separators.
  // STORY: Search the archive, select a record, inspect its source, correct it.
  // FIRST VIEWPORT: Desktop list/detail columns; fixed paging and record actions.
  // FORM: User-approved HTML prototype; narrow windows switch list/detail views.
  // FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, and DESIGN.md
  // The browser lives in the memory tab of the letters-and-memories window. Original letter text is read and searched
  // in that window's letter tab; `openOriginal(source_id)` hands a memory's source over to it.
  const createMemoryBrowser = (panel, capability, summary, resultState, updateSummary, openOriginal) => {
    const el = (tag, className) => {
      const node = document.createElement(tag); node.className = className; return node;
    };
    const root = el("div", "om-browser");
    root.setAttribute("data-olivia-memory-browser", "");
    const style = document.createElement("style");
    style.textContent = `
      [data-olivia-memory-browser]{display:flex;flex-direction:column;min-width:0;min-height:0;height:100%;position:relative;color:#e8e3db;font-size:14px}
      [data-olivia-memory-browser] *{box-sizing:border-box}
      [data-olivia-memory-browser] [hidden]{display:none!important}
      [data-olivia-memory-browser] p{margin:0;line-height:1.8}
      [data-olivia-memory-browser] button,[data-olivia-memory-browser] input,[data-olivia-memory-browser] select,[data-olivia-memory-browser] textarea{font:inherit;border-radius:8px!important;background:#1a1b1d!important;border:1px solid #4c5055!important;color:#e8e3db!important;padding:8px 12px;min-width:0}
      [data-olivia-memory-browser] button{cursor:pointer}
      [data-olivia-memory-browser] button:disabled{opacity:.45;cursor:default}
      [data-olivia-memory-browser] button:hover:not(:disabled){background:#2b2e31!important}
      [data-olivia-memory-browser] :focus-visible{outline:2px solid #dfc99f;outline-offset:3px}
      .om-heading{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:20px;flex-shrink:0}
      .om-heading p{font-size:13px;color:#b3b5b8}
      .om-shell{display:flex;flex-direction:column;flex:1;min-width:0;min-height:0;border-radius:12px;background:#1a1b1d;overflow:hidden}
      .om-toolbar{padding:16px 20px;border-bottom:1px solid #383b3e;flex-shrink:0}
      .om-tools{display:flex;gap:10px;align-items:center}
      .om-search{display:flex;flex:1;min-width:0}
      [data-olivia-memory-browser] .om-search input{width:100%;background:#111213!important}
      [data-olivia-memory-browser] input::placeholder{color:#b3b5b8}
      .om-filter{display:flex;align-items:center;gap:6px;min-width:0;color:#b3b5b8;font-size:12px;white-space:nowrap}
      .om-workspace{display:grid;grid-template-columns:minmax(240px,.84fr) minmax(0,1.16fr);flex:1;min-width:0;min-height:0}
      .om-list-panel{display:flex;flex-direction:column;min-width:0;min-height:0;border-right:1px solid #383b3e}
      .om-count{font-size:12px;color:#b3b5b8;padding:12px 20px;flex-shrink:0}
      .om-rows{overflow-y:auto;min-height:0;flex:1;padding:0 10px;scrollbar-width:thin;scrollbar-color:#54585c transparent}
      [data-olivia-memory-browser] .om-row{display:block;width:100%;text-align:left;border:0!important;border-radius:8px!important;padding:12px!important;margin:2px 0;border-bottom:1px solid #303337!important;background:transparent!important}
      [data-olivia-memory-browser] .om-row[aria-current="true"]{background:#2c3031!important}
      .om-row-title{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600;font-size:14px}
      .om-row-excerpt{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:#b3b5b8;font-size:12px;line-height:1.6;margin-top:4px}
      .om-row-time{display:block;color:#a4a9af;font-size:11px;margin-top:6px}
      .om-pagination{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 16px;border-top:1px solid #383b3e;flex-shrink:0;font-size:12px;color:#b3b5b8}
      [data-olivia-memory-browser] .om-pagination button{padding:5px 8px;font-size:12px}
      .om-detail{display:flex;flex-direction:column;overflow:hidden;min-width:0;min-height:0}
      .om-detail-scroll{flex:1;min-height:0;overflow-y:auto;padding:24px 28px;scrollbar-width:thin}
      .om-detail-footer{flex-shrink:0;border-top:1px solid #383b3e;padding:16px 28px}
      .om-detail-footer>div{display:flex;flex-wrap:wrap;gap:10px}
      .om-detail-footer .olivia-memory-more>button{top:auto;bottom:48px}
      .om-detail h3{font-size:21px;line-height:1.6;margin:0 0 18px;overflow-wrap:anywhere}
      [data-olivia-memory-browser] .om-detail article{padding:0!important;background:transparent!important;border:0!important;margin:0!important}
      [data-olivia-memory-browser] .om-detail article>p:first-child{font-size:16px;line-height:1.95;white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 20px}
      [data-olivia-memory-browser] .om-detail article>p:not(:first-child){font-size:12px;color:#b3b5b8}
      .om-detail article>div{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
      .om-detail article>div:has(textarea){display:grid;grid-template-columns:minmax(0,1fr)}
      .om-detail textarea{width:100%;min-height:140px;resize:vertical;line-height:1.8}
      .om-detail article>div:has(textarea)>div{display:flex;gap:10px}
      .om-provenance{padding-top:20px;border-top:1px solid #383b3e;margin-top:24px;color:#b3b5b8;font-size:12px}
      .om-result{flex-shrink:0;color:#b3b5b8;font-size:12px;padding-top:10px;min-height:24px}
      .om-management{position:absolute;right:0;top:44px;z-index:4;background:#232527;border-radius:12px;padding:22px;width:min(430px,100%);max-height:calc(100% - 44px);overflow:auto;box-shadow:0 12px 40px #0007}
      .om-management h3{font-size:20px;margin:0 0 15px}
      .om-management-controls{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}
      .om-management p{font-size:12px;color:#b3b5b8}
      .olivia-memory-more{position:relative}
      .olivia-memory-more>summary{cursor:pointer;list-style:none;padding:8px 12px;border:1px solid #4c5055;border-radius:8px}
      .olivia-memory-more>button{position:absolute;top:48px;right:0;min-width:100px;z-index:2;color:#ecaaa2!important;background:#282b2e!important}
      .om-empty{color:#b3b5b8;font-size:14px;padding:30px 12px}
      [data-olivia-memory-browser] .om-back{display:none}
      @media(max-width:700px){
        .om-tools{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
        .om-search{grid-column:1/-1}.om-filter select{flex:1}
        .om-tools>button{grid-column:1/-1;justify-self:start}
        .om-workspace{display:flex;flex-direction:column}.om-list-panel{flex:1;border-right:0}.om-detail{display:none}
        [data-olivia-memory-browser][data-reading="true"] .om-list-panel{display:none}
        [data-olivia-memory-browser][data-reading="true"] .om-toolbar{display:none}
        [data-olivia-memory-browser][data-reading="true"] .om-detail{display:flex;flex:1}
        [data-olivia-memory-browser] .om-back{display:block;align-self:flex-start;flex-shrink:0;margin:20px 20px 0}
        .om-detail-scroll{padding:20px}.om-detail-footer{padding:14px 20px}
        .om-toolbar{padding:14px}
      }`.replaceAll("[data-olivia-memory-browser]", "[data-letter-deletion] [data-olivia-memory-browser]");
    const state = panel.__oliviaMemoryBrowserState || {
      memories: {query: "", page: 1, days: 0, sort: "new", selected: null, scroll: 0},
    };
    panel.__oliviaMemoryBrowserState = state;
    const view = state.memories;
    let generation = 0;
    const heading = el("div", "om-heading"), management = el("aside", "om-management");
    management.hidden = true; management.setAttribute("aria-label", t("记忆管理"));
    const originalProgress = text("p", t("展开管理后可刷新信件接入进度。"));
    const managementControls = el("div", "om-management-controls");
    const manage = button(t("记忆设置"), async () => {
      management.hidden = !management.hidden; manage.setAttribute("aria-expanded", String(!management.hidden));
      if (management.hidden || capability?.reason_code === "MEMORY_ADMIN_PAUSED") return;
      try {
        const payload = await requestJson(MEMORY_PATH, {browse: 1, collection: "originals", limit: 1});
        originalProgress.textContent = t("已接入 {count} 封信。", {count: payload.indexed_letters}) +
          (Number.isInteger(payload.archive_total) ? t("历史信件 {indexed}/{total} 封。", {indexed: payload.archive_indexed, total: payload.archive_total}) : t("历史信件总量尚未确定。"));
      } catch (_) { originalProgress.textContent = t("接入进度暂时无法读取，可关闭管理后重新打开。"); }
    });
    manage.setAttribute("aria-expanded", "false");
    const closeManagement = button(t("收起管理"), () => { management.hidden = true; manage.setAttribute("aria-expanded", "false"); manage.focus(); });
    management.append(text("h3", t("记忆管理")), originalProgress, managementControls, closeManagement);
    heading.append(summary, manage);
    const shell = el("div", "om-shell"), toolbar = el("div", "om-toolbar");
    const tools = el("div", "om-tools"), searchWrap = el("label", "om-search");
    const input = document.createElement("input"); input.type = "search"; input.maxLength = 500;
    searchWrap.append(input);
    const select = (label, values) => {
      const wrapper = el("label", "om-filter"), control = document.createElement("select");
      control.setAttribute("aria-label", label);
      for (const [value, name] of values) { const option = text("option", name); option.value = value; control.append(option); }
      wrapper.append(text("span", label), control); tools.append(wrapper); return control;
    };
    tools.append(searchWrap);
    const days = select(t("时间"), [["0",t("全部时间")],["7",t("最近 7 天")],["30",t("最近 30 天")],["90",t("最近 90 天")]]);
    const sort = select(t("排序"), [["new",t("最近记录")],["old",t("最早记录")]]);
    const workspace = el("div", "om-workspace"), listPanel = el("section", "om-list-panel");
    const count = text("p", "", "om-count"), list = el("div", "om-rows"), pagination = el("nav", "om-pagination");
    list.setAttribute("aria-label", t("记忆列表")); pagination.setAttribute("aria-label", t("分页"));
    const detail = el("section", "om-detail"); detail.setAttribute("aria-label", t("选中条目的详情"));
    const pageLabel = text("span", "");
    const saveScroll = () => { view.scroll = list.scrollTop || 0; };
    const previous = button(t("上一页"), () => { saveScroll(); view.page--; view.scroll = 0; load(); });
    const next = button(t("下一页"), () => { saveScroll(); view.page++; view.scroll = 0; load(); });
    const selectRow = row => {
      view.selected = row.memory_id;
      for (const item of list.querySelectorAll("button")) item.setAttribute("aria-current", String(item.dataset.memoryKey === row.memory_id));
      detail.replaceChildren(button(t("返回列表"), () => {
        root.setAttribute("data-reading", "false");
        Array.from(list.querySelectorAll("button")).find(item => item.dataset.memoryKey === view.selected)?.focus();
      }));
      detail.children[0].className = "om-back";
      const reading = el("div", "om-detail-scroll");
      detail.append(reading);
      reading.append(text("h3", row.text.split(/\r?\n/)[0].slice(0, 45)));
      const record = el("div", "om-record");
      renderMemories(record, [row], load, resultState); reading.append(record);
      const recordActions = record.querySelector(".om-record-actions");
      if (recordActions) {
        const footer = el("div", "om-detail-footer"); footer.append(recordActions); detail.append(footer);
      }
      if (row.updated_at) reading.append(text("p", t("最近更新：{time}", {time: formatTime(row.updated_at)}), "om-count"));
      if (openOriginal && row.source_id) {
        const provenance = el("div", "om-provenance");
        provenance.append(button(t("查看关联原文"), () => { saveScroll(); openOriginal(row.source_id); }));
        reading.append(provenance);
      }
      root.setAttribute("data-reading", "true");
    };
    const syncTools = () => {
      input.value = view.query;
      input.placeholder = t("搜索全部记忆");
      input.setAttribute("aria-label", input.placeholder); days.value = String(view.days); sort.value = view.sort;
    };
    const load = async () => {
      const id = ++generation;
      syncTools(); previous.disabled = true; next.disabled = true;
      resultState.textContent = t("正在读取……"); setDiagnosticDetails(resultState, []);
      if (capability?.reason_code === "MEMORY_ADMIN_PAUSED") {
        list.replaceChildren(text("p", t("长期记忆已暂停。恢复后可继续浏览。"), "om-empty"));
        detail.replaceChildren(); pageLabel.textContent = ""; resultState.textContent = ""; return;
      }
      try {
        const payload = await requestJson(MEMORY_PATH, {browse: 1, collection: "memories", query: view.query,
          page: view.page, limit: 20, days: view.days, sort: view.sort});
        if (id !== generation || panel.isConnected === false) return;
        const loaded = payload.memories || [];
        const total = Number.isInteger(payload.total) ? payload.total : loaded.length;
        const pages = Math.max(1, Math.ceil(total / 20)); view.page = payload.page || 1;
        count.textContent = (view.query ? t("找到 {total} 条匹配结果", {total}) : t("共 {total} 条记忆", {total})) + t(" · 每页 20 条");
        pageLabel.textContent = t("第 {page} / {pages} 页", {page: view.page, pages}); previous.disabled = view.page <= 1; next.disabled = view.page >= pages;
        list.replaceChildren();
        for (const row of loaded) {
          // On a narrow window the record replaces the list; focus moves with it, so that Escape reaches the browser first.
          const item = button("", () => { selectRow(row); if (window.matchMedia?.("(max-width:700px)").matches) detail.children[0]?.focus(); });
          item.className = "om-row"; item.dataset.memoryKey = row.memory_id;
          item.append(text("span", row.text.split(/\r?\n/)[0], "om-row-title"),
            text("span", row.text, "om-row-excerpt"), text("span", (row.updated_at || row.created_at) ? formatTime(row.updated_at || row.created_at) : t("时间未知"), "om-row-time"));
          list.append(item);
        }
        const selected = loaded.find(row => row.memory_id === view.selected) || loaded[0];
        if (selected) selectRow(selected);
        else {
          list.append(text("p", view.query ? t("没有匹配结果，请尝试其他关键词或时间范围。") : t("暂无记录，可更换时间范围查看。"), "om-empty"));
          detail.replaceChildren(text("p", t("选中一条记录，在这里阅读完整内容。"), "om-empty"));
        }
        root.setAttribute("data-reading", "false"); list.scrollTop = view.scroll;
        if (Number.isInteger(payload.total_count)) updateSummary({...capability, count: payload.total_count});
        if (id === generation) resultState.textContent = "";
      } catch (error) {
        if (id !== generation || panel.isConnected === false) return;
        updateSummary({state: "unavailable"});
        resultState.textContent = t("读取失败，已显示的记录保留。请点击重试。");
        setDiagnosticDetails(resultState, error?.code || "COMPANION_READ_UNAVAILABLE");
      }
    };
    let searchTimer;
    input.addEventListener("input", () => {
      window.clearTimeout(searchTimer); generation++;
      view.query = input.value.trim(); view.page = 1; view.scroll = 0;
      searchTimer = window.setTimeout(load, 250);
    });
    input.addEventListener("keydown", event => { if (event.key === "Enter") { event.preventDefault(); window.clearTimeout(searchTimer); load(); } });
    for (const [control, name] of [[days,"days"],[sort,"sort"]]) control.addEventListener("change", () => {
      view[name] = name === "days" ? Number(control.value) : control.value; view.page = 1; view.scroll = 0; load();
    });
    // The window around the browser closes on Escape; the first press only closes what the browser itself opened.
    root.addEventListener("keydown", event => {
      if (event.key === "Escape" && !management.hidden) { event.preventDefault(); event.stopPropagation(); closeManagement.click(); }
      else if (event.key === "Escape" && root.getAttribute("data-reading") === "true" && window.matchMedia?.("(max-width:700px)").matches) {
        event.preventDefault(); event.stopPropagation(); root.setAttribute("data-reading", "false");
      }
    });
    pagination.append(previous, pageLabel, next); listPanel.append(count, list, pagination); workspace.append(listPanel, detail);
    toolbar.append(tools); shell.append(toolbar, workspace); resultState.className = "om-result";
    tools.append(button(t("刷新 / 重试"), () => { saveScroll(); load(); }));
    root.append(style, heading, shell, resultState, management);
    return {root, load, managementControls};
  };

  const renderMemoryPanel = async (panel, capability, options) => {
    window.clearTimeout(panel.__oliviaMemoryStatusTimer);
    // `options` tell how the panel is used and stay with the panel for its later renders: the settings page shows a
    // launcher (status line and a button), the letters-and-memories window shows the browser, and `openOriginal` hands
    // a memory's source letter over to that window's letter tab.
    if (options) panel.__oliviaMemoryOptions = options;
    const {launcher = false, openOriginal = null} = panel.__oliviaMemoryOptions || {};
    const state = capabilityState(capability);
    const confirmClear = async () => await confirmAction(t("确认清空当前用户的 Mem0 长期记忆？"))
      && await confirmAction(t("清空后无法恢复。原始信件和林离世界不会受影响，仍要继续吗？"));
    if (state === "disabled" || state === "unavailable") {
      if (state === "unavailable" && capability && capability.reason_code === "MEM0_INITIALIZING") {
        panel.replaceChildren(
          text("h3", t("长期记忆"), "text-text-title text-title-m"),
          text("p", t("长期记忆正在准备，其他功能可正常使用。需要长期记忆的回信会在准备完成后继续。"), "text-text-secondary text-body-m font-regular")
        );
        scheduleMemoryStatusRefresh(panel);
        return;
      }
      if (state === "unavailable" && capability && capability.reason_code === "MEMORY_ADMIN_CLEAR_PENDING") {
        const heading = text("h3", t("长期记忆"), "text-text-title text-title-m");
        const summary = text("p", t("上次清空尚未完成。"), "text-text-secondary text-body-m font-regular");
        const resultState = text("p", "", "text-text-secondary text-body-m font-regular");
        const resume = button(t("继续完成清空"), async () => {
          if (!await confirmClear()) return;
          setButtonsBusy([resume], true);
          resultState.textContent = t("正在继续清空当前用户记忆……");
          setDiagnosticDetails(resultState, []);
          try {
            const payload = await requestMutation(MEMORY_CLEAR_PATH, {
              request_id: requestId("memory.clear"),
              reason: "用户在原版 Olivia 设置中确认继续清空当前长期记忆。",
              confirmed: true,
            });
            resultState.textContent = mutationMessage(payload, t("当前用户长期记忆已清空。"));
            const status = await requestJson(STATUS_PATH);
            await renderMemoryPanel(panel, status.capabilities.memory);
          } catch (_error) {
            resultState.textContent = memoryClearFailureMessage(_error);
            setDiagnosticDetails(resultState, _error?.code);
          } finally {
            setButtonsBusy([resume], false);
          }
        });
        panel.replaceChildren(heading, summary, resume, resultState);
        return;
      }
      if (state === "unavailable" && capability && capability.reason_code === "MEM0_EMBEDDING_CACHE_UNAVAILABLE") {
        const heading = text("h3", t("长期记忆"), "text-text-title text-title-m");
        const embedding = capability.embedding && typeof capability.embedding === "object"
          ? capability.embedding
          : { state: "missing" };
        const installState = typeof embedding.state === "string" ? embedding.state : "error";
        const summary = text(
          "p",
          installState === "ready"
            ? t("Embedding 已就绪。重启本机服务后，长期记忆会离线运行。")
            : installState === "installing"
            ? t("正在安装 Embedding，请保持此页面打开。")
            : installState === "error"
            ? t("Embedding 安装失败，请重试。")
            : t("Embedding 尚未安装，长期记忆暂不可用。"),
          "text-text-secondary text-body-m font-regular"
        );
        const resultState = text(
          "p",
          "",
          "text-text-secondary text-body-m font-regular"
        );
        resultState.setAttribute("aria-live", "polite");
        const refresh = async () => {
          try {
            const payload = await requestJson(STATUS_PATH);
            const capabilities = payload.capabilities && typeof payload.capabilities === "object"
              ? payload.capabilities
              : {};
            const latest = capabilities.memory;
            await renderMemoryPanel(panel, latest);
          } catch (_error) {
            resultState.textContent = t("安装仍在进行，可稍后刷新。");
            window.setTimeout(refresh, 1000);
          }
        };
        if (installState === "installing") {
          panel.replaceChildren(heading, summary, resultState);
          window.setTimeout(refresh, 1000);
          return;
        }
        if (installState === "ready") {
          panel.replaceChildren(heading, summary, resultState);
          return;
        }
        const install = button(t("导入记忆离线包"), async () => {
          setButtonsBusy([install], true);
          resultState.textContent = t("正在安装 Embedding……");
          try {
            const payload = await requestCapability(MEM0_CAPABILITY_ACTION_PATH, {
              action: "import_offline",
            });
            if (payload.status === "CANCELLED") {
              resultState.textContent = t("已取消导入。");
            } else if (["APPLIED", "NOOP"].includes(payload.status) || ["queued", "downloading", "verifying", "ready"].includes(payload.state)) {
              resultState.textContent = t("已提交离线导入，可在“本地组件”查看进度。");
            } else {
              resultState.textContent = t("Embedding 安装失败，请重试。");
            }
          } catch (_error) {
            resultState.textContent = t("Embedding 安装失败，请重试。");
          } finally {
            setButtonsBusy([install], false);
          }
        });
        panel.replaceChildren(heading, summary, install, resultState);
        return;
      }
      if (state === "unavailable") {
        const resultState = text("p", "", "text-text-secondary text-body-m font-regular");
        const retry = button(t("重新准备长期记忆"), async () => {
          const exhausted = capability && capability.reason_code === "MEMORY_OUTBOX_RETRY_EXHAUSTED";
          if (exhausted && !await confirmAction(t("为重试耗尽的记忆任务各重试一次？这会调用已配置的大模型并消耗额度，已有记忆会保留。"))) return;
          setButtonsBusy([retry], true);
          try {
            const payload = await requestMutation(MEMORY_RETRY_PATH, exhausted ? {retry_failed_writes: true} : {});
            if (payload.retried_count > 0) {
              resultState.textContent = t("已安排 {count} 项记忆任务重试，请稍后查看。", {count: payload.retried_count});
              return;
            }
            if (["INITIALIZING", "AVAILABLE"].includes(payload.status)) {
              const status = await requestJson(STATUS_PATH);
              await renderMemoryPanel(panel, status.capabilities.memory);
              return;
            }
            resultState.textContent = t("当前配置仍未就绪，请检查长期记忆下载状态。");
          } catch (_error) {
            resultState.textContent = t("长期记忆仍未准备好，请稍后重试。");
          } finally {
            setButtonsBusy([retry], false);
          }
        });
        panel.replaceChildren(
          text("h3", t("长期记忆"), "text-text-title text-title-m"),
          text("p", t("长期记忆没有准备成功，其他功能仍可使用；等待中的回信会保留。"), "text-text-secondary text-body-m font-regular"),
          retry,
          resultState
        );
        return;
      }
      renderUnavailable(panel, state, t("长期记忆"));
      return;
    }


    const paused = capability && capability.reason_code === "MEMORY_ADMIN_PAUSED";
    const summary = text("p", "", "text-text-secondary text-body-m font-regular");
    const updateSummary = (latest) => {
      const count = latest && latest.count;
      const isPaused = latest && latest.reason_code === "MEMORY_ADMIN_PAUSED";
      summary.textContent = t("状态：{state}", {state: isPaused ? t("已暂停") : stateLabels[capabilityState(latest)]}) +
        (Number.isInteger(count) ? t(" · {count} 条记忆", {count}) : "");
    };
    updateSummary(capability);
    if (launcher) {
      const open = button(t("打开信件与记忆"), () => openLettersAndMemories({tab: "memory"}));
      open.style.justifySelf = "start";
      panel.replaceChildren(summary, open);
      return;
    }
    const resultState = text("p", "", "text-text-secondary text-body-m font-regular");
    resultState.setAttribute("aria-live", "polite");
    const browser = createMemoryBrowser(panel, capability, summary, resultState, updateSummary, openOriginal);
    const load = browser.load;

    const lifecycleControls = actions();
    const refreshLifecyclePanel = async () => {
      const payload = await requestJson(STATUS_PATH);
      const capabilities = payload.capabilities && typeof payload.capabilities === "object"
        ? payload.capabilities
        : {};
      await renderMemoryPanel(panel, capabilities.memory);
    };
    const toggle = button(paused ? t("恢复长期记忆") : t("暂停长期记忆"), async () => {
      const action = paused ? "恢复" : "暂停";
      if (!await confirmAction(paused ? t("确认恢复 Mem0 长期记忆？Archive 和林离世界不会受影响。") : t("确认暂停 Mem0 长期记忆？Archive 和林离世界不会受影响。"))) {
        return;
      }
      setButtonsBusy([toggle, clear], true);
      resultState.textContent = paused ? t("正在恢复长期记忆……") : t("正在暂停长期记忆……");
      try {
        const payload = await requestMutation(
          paused ? MEMORY_RESUME_PATH : MEMORY_PAUSE_PATH,
          {
            request_id: requestId(paused ? "memory.resume" : "memory.pause"),
            reason: `用户在原版 Olivia 设置中明确${action} Mem0 长期记忆。`,
          }
        );
        resultState.textContent = mutationMessage(payload, paused ? t("长期记忆已恢复。") : t("长期记忆已暂停。"));
        await refreshLifecyclePanel();
      } catch (_error) {
        resultState.textContent = paused ? t("长期记忆恢复失败。") : t("长期记忆暂停失败。");
      } finally {
        setButtonsBusy([toggle, clear], false);
      }
    });
    const clear = button(t("清空当前用户记忆"), async () => {
      if (!await confirmClear()) return;
      setButtonsBusy([toggle, clear], true);
      resultState.textContent = t("正在清空当前用户记忆……");
      setDiagnosticDetails(resultState, []);
      try {
        const payload = await requestMutation(MEMORY_CLEAR_PATH, {
          request_id: requestId("memory.clear"),
          reason: "用户在原版 Olivia 设置中明确清空当前长期记忆。",
          confirmed: true,
        });
        resultState.textContent = mutationMessage(payload, t("当前用户长期记忆已清空。")
        );
        await refreshLifecyclePanel();
      } catch (_error) {
        resultState.textContent = memoryClearFailureMessage(_error);
        setDiagnosticDetails(resultState, _error?.code);
      } finally {
        setButtonsBusy([toggle, clear], false);
      }
    });
    const retryWrites = button(t("重试未写入的记忆"), async () => {
      if (!await confirmAction(t("为重试耗尽的记忆任务各重试一次？这会调用已配置的大模型并消耗额度；已有信件和记忆会保留。"))) return;
      setButtonsBusy([retryWrites], true);
      try {
        const payload = await requestMutation(MEMORY_RETRY_PATH, {retry_failed_writes: true});
        resultState.textContent = payload.retried_count > 0
          ? t("已安排 {count} 项记忆任务重试，请稍后查看。", {count: payload.retried_count})
          : t("没有可重试的任务；若长期记忆已暂停，请先恢复。");
      } catch (_error) {
        resultState.textContent = t("未能安排重试，请导出诊断包。");
      } finally {
        setButtonsBusy([retryWrites], false);
      }
    });
    lifecycleControls.append(toggle, clear, retryWrites);
    browser.managementControls.append(lifecycleControls);
    panel.replaceChildren(browser.root);
    await load();
  };

  const renderPrivateWorldPanel = async (panel, privateCapability) => {
    if (!panel) return;
    const rawPrivateWorldState = privateCapability
      && typeof privateCapability.state === "string"
      ? privateCapability.state
      : null;
    const privateState = privateWorldState(privateCapability);
    const heading = text("h3", t("林离的生活"), "text-text-title text-title-m");
    const summary = text(
      "p",
      t("状态：{state}", {state: stateLabels[privateState]}),
      "text-text-secondary text-body-m font-regular"
    );
    const reasonCode = rawPrivateWorldState === "unavailable"
      && privateCapability
      && typeof privateCapability.reason_code === "string"
      && /^[A-Z][A-Z0-9_]{0,95}$/.test(privateCapability.reason_code)
      ? privateCapability.reason_code
      : null;
    if (privateState !== "available") {
      panel.replaceChildren(
        heading,
        summary,
        text(
          "p",
          t("生活记录暂时无法读取，请稍后重新打开此页面。"),
          "text-text-secondary text-body-m font-regular"
        )
      );
      setDiagnosticDetails(summary, reasonCode);
      return;
    }
    const requestToken = {};
    panel._lifeRequest = requestToken;
    const alive = () => panel.isConnected !== false && panel._lifeRequest === requestToken;
    // The wide gap that separates a time from its title in Chinese is an ordinary space in English.
    const gap = () => window.oliviaI18n && window.oliviaI18n.lang() === "en" ? " " : "　";
    const labels = { planned: t("打算做"), ongoing: t("进行中"), paused: t("暂时搁下"), completed: t("已完成"), cancelled: t("已取消"), awaiting_user: t("等你说说后续") };
    const when = (value) => {
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(t("zh-CN"), { timeZone: "Asia/Shanghai", year: "numeric", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
    };
    const card = () => {
      const el = document.createElement("article");
      el.style.cssText = "padding:16px;border-radius:12px;background:rgba(255,255,255,.045);display:grid;gap:10px;min-width:0;overflow-wrap:anywhere";
      return el;
    };
    const section = (title, subtitle) => {
      const el = document.createElement("section");
      el.style.cssText = "display:grid;gap:12px;margin-top:20px";
      el.append(text("h4", title, "text-text-title text-title-s"));
      if (subtitle) el.append(text("p", subtitle, "text-text-secondary text-caption-m"));
      return el;
    };
    const topic = (el, item) => {
      const draft = document.createElement("textarea");
      draft.readOnly = true;
      draft.hidden = true;
      draft.setAttribute("aria-label", t("写信开头，可复制到信箱"));
      draft.style.cssText = "width:100%;min-height:80px;background:transparent;color:inherit;padding:10px;border:1px solid #555;border-radius:8px";
      draft.value = t("林离，我看到你{time}留下的近况：「{detail}」想跟你聊聊这件事。", {time: when(item.updated_at || item.occurred_at), detail: item.detail || item.note});
      const hint = text("p", t("复制到信箱，再写下你想说的话；不会自动寄出。"), "text-text-secondary text-caption-m");
      hint.hidden = true;
      el.append(button(t("围绕这件事写信"), () => {
        draft.hidden = false;
        hint.hidden = false;
        draft.focus();
        draft.select();
      }), draft, hint);
    };
    const status = text("p", t("读取近况…"), "text-text-secondary text-body-m");
    // A failed reload keeps the last status on screen; this line, at the top, says how old it is.
    const notice = text("p", "", "text-text-secondary text-body-m");
    notice.hidden = true;
    let shownAt = null;
    let busy = false;
    let attempted = false;
    const momentRow = (moment) => {
      const content = moment.content;
      const body = moment.kind === "media" ? `${content.delivery?.summary || t("已送达回信")} · ${content.delivery?.presentation === "video" ? t("视频") : t("音频")}` : moment.kind === "daily" ? content.note : content.current ? content.current.note : (content.updates || []).map(item => item.detail).join(" · ");
      const el = document.createElement("details");
      el.style.cssText = "padding:10px 0;overflow-wrap:anywhere";
      el.append(text("summary", `${when(moment.occurred_at)} · ${body.slice(0, 54)}${body.length > 54 ? "…" : ""}`, "text-text-body text-body-m"));
      el.append(text("p", body, "text-text-body text-body-m"));
      for (const item of content.progress || content.updates || []) el.append(text("p", t("{label}：{text}", {label: item.title, text: item.detail}), "text-text-secondary text-body-m"));
      topic(el, {note: body, occurred_at: moment.occurred_at});
      return el;
    };
    const historyPanel = () => {
      const archive = document.createElement("details");
      archive.style.cssText = "margin-top:20px;overflow-wrap:anywhere";
      archive.append(text("summary", t("翻看以前的生活片段"), "text-text-title text-label-l"));
      const body = document.createElement("div");
      const feedback = text("p", "", "text-text-secondary text-caption-m");
      feedback.setAttribute("role", "status");
      archive.append(feedback, body);
      let pending = false, loaded = false, page = 0;
      const cursors = [null];
      const show = async (index) => {
        if (pending || !alive() || !archive.isConnected) return;
        pending = true;
        let failureStage = 'request';
        feedback.textContent = t("读取历史片段…");
        try {
          const before = cursors[index];
          const result = await requestJson(DAILY_LIFE_PATH, {history: 1, before});
          if (!alive() || !archive.isConnected) return;
          failureStage = 'response';
          if (result.schema_version !== "olivia.daily-life.history.v1" || !Array.isArray(result.moments)) throw new Error("DAILY_LIFE_INVALID");
          failureStage = 'render';
          const navigation = document.createElement("div");
          navigation.style.cssText = "display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:12px";
          const previous = button(t("上一页"), () => show(page - 1));
          const next = button(t("下一页"), () => show(page + 1));
          previous.disabled = index === 0;
          next.disabled = !result.next_cursor;
          page = index;
          cursors[index + 1] = result.next_cursor;
          navigation.append(previous, text("span", t("第 {page} 页", {page: index + 1}), "text-text-secondary text-caption-m"), next);
          body.replaceChildren(...result.moments.map(momentRow), navigation);
          feedback.textContent = result.moments.length ? t("每页最多 8 条，按时间从新到旧。") : t("还没有历史片段。");
          loaded = true;
        } catch (_error) {
          reportDailyLifeFailure(_error, failureStage, 'daily_life_history');
          feedback.replaceChildren(text("span", t("历史暂时没能读取，已显示的内容仍然保留。 "), "text-text-secondary text-caption-m"), button(t("重试读取历史"), () => show(index)));
        } finally { pending = false; }
      };
      archive.addEventListener("toggle", () => { if (archive.open && !loaded) show(0); });
      return archive;
    };
    const relationshipPanel = () => {
      const area = document.createElement('details');
      area.style.cssText = 'margin-top:24px;overflow-wrap:anywhere';
      area.append(text('summary', t('你们的关系'), 'text-text-title text-label-l'));
      const content = document.createElement('div');
      content.style.cssText = 'display:grid;gap:24px;padding-top:20px;max-width:68ch;line-height:1.75';
      area.append(content);
      let pending = false, loaded = false;
      const section = title => {
        const el = document.createElement('section');
        const heading = text('h3', title, 'text-text-title text-label-l');
        heading.style.cssText = 'margin:0 0 10px;font-size:15px;font-weight:600';
        el.append(heading);
        return el;
      };
      const render = result => {
        const intro = document.createElement('div');
        const number = ['',t('一'),t('二'),t('三'),t('四'),t('五'),t('六'),t('七'),t('八'),t('九'),t('十')][result.volume] || result.volume;
        const heading = text('h2', t("{route} · 第{number}卷「{title}」", {route: result.routes[result.route], number, title: result.title}), 'text-text-title');
        heading.style.cssText = 'font-size:22px;line-height:1.5;margin:0 0 10px;font-weight:600';
        intro.append(heading, text('p', result.description, 'text-text-body text-body-m'));
        const dynamic = text('p', result.dynamic, 'text-text-secondary text-body-m');
        dynamic.style.marginTop = '10px';
        intro.append(dynamic);
        const routes = document.createElement('div');
        routes.setAttribute('role', 'group'); routes.setAttribute('aria-label', t('相处方式'));
        routes.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:16px';
        const feedback = text('p', '', 'text-text-secondary text-caption-m');
        feedback.setAttribute('role','status');
        for (const [key,label] of Object.entries(result.routes)) {
          const choice = button(label, async () => {
            if (pending || key === result.route) return;
            pending = true;
            routes.querySelectorAll('button').forEach(b => b.disabled = true);
            feedback.textContent = t('正在保存相处方式…');
            try {
              const response = await fetch(new URL('/toy/relationship/route', apiBase), {
                method:'POST', credentials:'omit', headers:{'Content-Type':'application/json', [CONFIRM_HEADER]:CONFIRM_VALUE},
                body:JSON.stringify({route:key, version:result.version}), signal:AbortSignal.timeout(10000)});
              const payload = await response.json();
              if (!response.ok || payload.code !== 0) throw new Error('RELATIONSHIP_SAVE_FAILED');
              const updated = payload.data;
              if (alive() && area.isConnected) render(updated);
            } catch (_error) {
              feedback.replaceChildren(text('span',t('这次选择没有保存，请刷新后重试。 ')), button(t('刷新关系'), () => {pending=false;read();}));
            } finally {
              pending = false;
              routes.querySelectorAll('button').forEach(b => b.disabled = false);
            }
          });
          choice.setAttribute('aria-pressed', String(key === result.route));
          choice.style.cssText = 'min-height:36px;padding:6px 14px;border-radius:6px;font:inherit;cursor:pointer';
          if (key === result.route) choice.style.fontWeight = '700';
          routes.append(choice);
        }
        intro.append(routes, feedback);
        const dimensions = section(t('相处的细节'));
        const list = document.createElement('dl');
        list.style.cssText = 'display:grid;grid-template-columns:' + t('3em') + ' minmax(0,1fr);gap:12px 16px;margin:0';
        for (const [key,label] of Object.entries({familiarity:t('熟悉'),trust:t('信任'),comfort:t('安心'),closeness:t('亲近')})) {
          const item = result.dimensions[key];
          const term = text('dt',label,'text-text-secondary text-body-m');
          const description = text('dd',item.text,'text-text-body text-body-m');
          description.style.margin = '0';
          if (item.rising) {
            const change = text('span',t(' 最近在变'),'text-text-secondary text-caption-m');
            change.style.cssText = 'display:inline-block;margin-left:6px;font-size:12px';
            description.append(change);
          }
          list.append(term,description);
        }
        dimensions.append(list);
        const moments = section(t('最近的瞬间'));
        if (!result.moments.length) moments.append(text('p',t('还没有留下新的瞬间。认真聊过的事，会慢慢留在这里。'),'text-text-secondary text-body-m'));
        for (const item of result.moments) {
          const row = document.createElement('div');
          row.style.cssText = 'margin:0 0 14px';
          const date = text('time',item.date,'text-text-secondary text-caption-m');
          date.dateTime = item.date;
          row.append(date, text('p',item.text,'text-text-body text-body-m'));
          if (item.quote) row.append(text('p',`“${item.quote}”`,'text-text-secondary text-body-m'));
          moments.append(row);
        }
        const promises = section(t('未完成的约定'));
        if (!result.plans.length) promises.append(text('p',t('暂时没有未完成的约定。'),'text-text-secondary text-body-m'));
        for (const item of result.plans) {
          const row = document.createElement('div'); row.style.marginBottom = '12px';
          row.append(text('p',item.title,'text-text-body text-body-m'));
          if (item.detail) row.append(text('p',item.detail,'text-text-secondary text-body-m'));
          promises.append(row);
        }
        const names = section(t('彼此的称呼'));
        names.append(text('p',t('她叫你：{name}', {name: result.addressing.linli_calls_user || t('还没有特别的称呼')}),'text-text-body text-body-m'),
                     text('p',t('你叫她：{name}', {name: result.addressing.user_calls_linli || t('还没有特别的称呼')}),'text-text-body text-body-m'));
        const closer = section(t('再靠近一点'));
        closer.append(text('p',result.hint,'text-text-secondary text-body-m'));
        content.replaceChildren(intro,dimensions,moments,promises,names,closer);
      };
      const read = async () => {
        if (pending || !alive() || !area.isConnected) return;
        pending = true;
        if (!loaded) content.replaceChildren(text('p',t('读取你们的关系…'),'text-text-secondary text-body-m'));
        try {
          const result = await requestJson('/toy/relationship');
          if (!alive() || !area.isConnected) return;
          if (!result?.dimensions || !result?.routes) throw new Error('RELATIONSHIP_UNAVAILABLE');
          render(result); loaded = true;
        } catch (_error) {
          content.replaceChildren(text('p',t('关系暂时没能读取，请稍后重试。'),'text-text-secondary text-body-m'),button(t('重试读取关系'),read));
        } finally { pending = false; }
      };
      area.addEventListener('toggle', () => { if (area.open && !loaded) read(); });
      area.refresh = read;
      return area;
    };

    const relationship = relationshipPanel();
    const agendaRows = (world) => {
      const date=world?.schedule?.date;
      const meals=date && Array.isArray(world.meals) ? world.meals.filter(item=>item.date===date) : [];
      const plans=date && Array.isArray(world?.meal_schedule) ? world.meal_schedule.filter(item=>item.date===date) : [];
      const stamp=value=>typeof value==='string' && /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? Date.parse(value) : NaN;
      const clock=value=>Number.isFinite(stamp(value)) ? new Date(value).toLocaleTimeString(t('zh-CN'),{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}) : '';
      const span=(start,end)=>{const a=clock(start),b=clock(end);return a ? a+(b && b!==a ? '–'+b : '') : t('时间待同步');};
      const rows=(world?.schedule?.classes || []).map(item=>({kind:'book',at:stamp(item.start),label:t('{time}　{title} · 课表计划', {time: span(item.start,item.end), title: item.title})}));
      const seenActivities=new Set();
      for(const item of world?.today_activities || []){
        const at=stamp(item.occurred_at);
        if(!Number.isFinite(at) || typeof item.activity!=='string' || item.activity_kind==='meal')continue;
        const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(at));
        if(day!==date || seenActivities.has(item.source_id))continue;
        seenActivities.add(item.source_id);
        rows.push({kind:'clock',at,label:`${span(item.occurred_at,item.last_recorded_at)}${gap()}${item.activity} · ${item.record_count > 1 ? t('同状态记录') : t('生活记录')}`,note:typeof item.note==='string'?item.note:''});
      }
      const names={breakfast:t('早餐'),lunch:t('午餐'),dinner:t('晚餐'),snack:t('加餐')};
      const slots=['breakfast','lunch','dinner'];
      if(meals.some(item=>item.slot==='snack'))slots.push('snack');
      for(const slot of slots){
        const item=meals.find(entry=>entry.slot===slot);
        const plan=plans.find(entry=>entry.slot===slot);
        let at=NaN,label;
        const failure=plan?.status==='error' ? t('用餐更新失败') + (/^[A-Z][A-Z0-9_]{0,95}$/.test(plan.error_code || '') ? t('（{code}）', {code: plan.error_code}) : '') : null;
        if(!date)label=t('{meal} · 当天日期待同步', {meal: names[slot]});
        else if(!item){
          at=stamp(plan?.scheduled_for);
          const state=failure || (plan?.status==='not_due' ? t('未到用餐时间') : plan?.status==='pending' ? t('用餐记录待更新') : t('用餐安排待同步'));
          label=`${Number.isFinite(at) ? t('计划 {time}　', {time: clock(plan.scheduled_for)}) : ''}${names[slot]} · ${state}`;
        }else{
          const planned=item.status==='planned';
          const start=planned ? (item.scheduled_for || plan?.scheduled_for) : (item.started_at || item.occurred_at);
          at=stamp(start);
          const food=typeof item.food==='string' ? item.food : '';
          const states={planned:t('计划吃{food}', {food}),eating:t('正在吃{food}', {food}),eaten:t('已吃{food}', {food}),skipped:t('这餐没吃')};
          const state=states[item.status] || t('用餐记录待更新');
          label=`${planned ? t('计划 ') : ''}${span(start,item.status==='eaten' ? item.finished_at : null)}${gap()}${names[slot]} · ${item.stale ? t('上次记录：{state}；当前状态待更新', {state}) : state}`;
          if(item.stale && failure)label+=` · ${failure}`;
          if(item.recovered)label+=` · ${clock(item.recorded_at) ? t('补记于 {time}', {time: clock(item.recorded_at)}) : t('补记')}`;
        }
        rows.push({kind:'meal',at,label});
      }
      return rows.sort((a,b)=>(Number.isFinite(a.at)?a.at:Infinity)-(Number.isFinite(b.at)?b.at:Infinity));
    };
    const draw = (payload) => {
      if (!payload || payload.schema_version !== "olivia.daily-life.v1" || !Array.isArray(payload.projects)
          || !Array.isArray(payload.shared) || !Array.isArray(payload.moments)) throw new Error("DAILY_LIFE_INVALID");
      const drawnAt = payload.rhythm?.local_time || new Date().toISOString();
      const now = section(t("此刻的林离"), payload.stale ? t("这是她最近留下的近况，不代表此刻仍在做同一件事。") : t("她愿意与你分享的一小段生活。"));
      if (payload.rhythm) {
        now.append(text("p", payload.rhythm.activity, "text-text-title text-title-s"),
          text("p", payload.rhythm.note, "text-text-secondary text-body-m"));
        if (payload.rhythm.wellbeing && payload.rhythm.wellbeing.state !== "well") {
          now.append(text("p", payload.rhythm.wellbeing.summary, "text-text-secondary text-body-m"));
        }
      }
      if (payload.current) {
        const current = payload.current;
        const el = card();
        if (payload.rhythm) el.append(text("small", t("最近一次分享（不是实时活动）"), "text-text-secondary text-caption-m"));
        el.append(text("p", [current.location, current.activity].filter(Boolean).join(" · ") || t("她的近况"), "text-text-title text-title-s"),
          text("p", current.note, "text-text-body text-body-m"),
          text("small", when(current.occurred_at), "text-text-secondary text-caption-m"));
        topic(el, current);
        now.append(el);
      } else now.append(text("p", t("还没有留下近况。连接大模型后，这里会开始记录她的生活。"), "text-text-secondary text-body-m"));
      if (payload.world) {
        const world = payload.world;
        const schedule = world.schedule || {};
        {
          const el = card();
          const phases = {teaching:t('教学期间'), assessment:t('复习与考核期间'), vacation:t('假期'), holiday:t('休息日'), graduated:t('毕业后的生活'), before_enrollment:t('入学前')};
          el.append(text('h5', t('今天的安排'), 'text-text-title text-label-l'),
            text('small', `${schedule.date || t('当天日期待同步')} · ${phases[schedule.phase] || ''}`, 'text-text-secondary text-caption-m'));
          for (const item of agendaRows(world)) {
            el.append(text('p', item.label, 'text-text-body text-body-m'));
            if(item.note)el.append(text('small',item.note,'text-text-secondary text-caption-m'));
          }
          el.append(text('small', t('计划不等于已经发生，临时变化以她留下的近况为准。'), 'text-text-secondary text-caption-m'));
          now.append(el);
        }
        const weather = world.weather;
        if (weather) {
          const el = card();
          el.append(text('h5', t('上海天气'), 'text-text-title text-label-l'));
          el.append(text('p', weather.status === 'fresh' ? t('虹桥站观测 {temp} °C', {temp: weather.temperature_c}) : t('当前天气暂未获取'), 'text-text-body text-body-m'));
          if (weather.observed_at) el.append(text('small', t('{label}：{time} · 虹桥站，不代表全市每一处', {label: weather.status === 'stale' ? t('上次观测（已过期）') : t('观测时间'), time: when(weather.observed_at)}), 'text-text-secondary text-caption-m'));
          now.append(el);
        }
      }
      const feelings = card();
      feelings.append(text('h5', t('她现在的心情'), 'text-text-title text-label-l'));
      const emotion = payload.emotion;
      // Her concerns can quote the user's message, and shared items can be the user's own
      // words; both say whose words they are, so the user's 我 never reads as hers.
      const yours=value=>String(value ?? '').startsWith('用户说：') ? t('你说：{text}', {text: String(value).slice(4)}) : value;
      const concernText=item=>yours(item.summary);
      const said=item=>item.actor==='user' ? t('你说：{text}', {text: item.title}) : item.title;
      const reactions = {pleased:t('开心'), anticipation:t('期待'), relieved:t('松了口气'), moved:t('感动'), affection:t('心动'), shy:t('害羞'),
        missing:t('想你'), angry:t('生气'), frustrated:t('烦躁'), jealous:t('吃醋'), sad:t('难过'), disappointed:t('失落'), hurt:t('委屈'), lonely:t('孤单'),
        concerned:t('担心'), afraid:t('不安'), surprised:t('惊讶'), bored:t('无聊'), calm:t('平静')};
      const graded=(label,intensity)=>{
        const name=reactions[label];
        if(!name || ['calm','relieved'].includes(label))return name;
        return intensity==='low' ? t('有点{name}', {name: String(name).toLowerCase()}) : intensity==='high' ? t('很{name}', {name: String(name).toLowerCase()}) : name;
      };
      const hasCurrentAffect=Boolean(emotion && Object.prototype.hasOwnProperty.call(emotion,'current_affect'));
      const affect=emotion?.current_affect, affectName=graded(affect?.label, affect?.intensity);
      const affectState=affect?.status==='available' && affectName ? affectName
        : ['stale','missing'].includes(affect?.status) ? t('平静') : t('暂时读不到');
      const affectReason=()=>{
        const kind=String(affect?.basis?.kind || '');
        const group=kind==='body' ? t('身体和作息的状态')
          : kind==='progress' || kind.startsWith('projects_') ? t('在意的事情有了进展或结果')
          : kind==='interaction' || kind.startsWith('reactions_') ? t('和你刚才的交流')
          : kind==='concern' || kind.startsWith('concerns_') ? t('还有放不下的事')
          : kind==='life' || kind.startsWith('published_moments_') || kind.startsWith('episode_') ? t('最近生活里的经历') : '';
        const ids=new Set(affect?.basis?.source_ids || []);
        const related=(emotion?.reactions || []).find(item=>ids.has(item.source_id) && typeof item.goal_or_need==='string' && item.goal_or_need.trim());
        if(!group)return '';
        return t('因为{group}{related}', {group, related: related ? t('，她在意的是{need}', {need: related.goal_or_need.trim()}) : ''});
      };
      const appendAffectBasis=target=>{
        if(!affectName || affect?.status!=='available')return;
        const reason=affectReason();
        if(reason)target.append(text('p',reason,'text-text-secondary text-body-m'));
      };
      if(hasCurrentAffect){feelings.append(text('p',t('心情：{state}', {state: affectState}),'text-text-title text-label-l'));appendAffectBasis(feelings);}
      if (!emotion || emotion.status !== 'available') {
        feelings.append(text('p', hasCurrentAffect ? t('情绪变化记录暂时无法读取。') : t('当前情绪暂时无法读取，不能据此判断她心情平静。'), 'text-text-secondary text-body-m'));
      } else {
        const recent = (emotion.reactions || []).filter(item => reactions[item.reaction]);
        if (!recent.length) feelings.append(text('p', t('暂时没有有效的近期情绪记录，不代表没有情绪。'), 'text-text-secondary text-body-m'));
        for (const item of [...recent].reverse()) {
          const entry = document.createElement('div');
          entry.style.cssText = 'display:grid;gap:6px;padding:8px 0';
          entry.append(text('p', reactions[item.reaction], 'text-text-title text-label-l'),
            text('p', t('相关事件或话语：{quote}', {quote: yours(item.quote)}), 'text-text-body text-body-m'),
            text('p', t('她在意的是：{need}', {need: typeof item.goal_or_need === 'string' && item.goal_or_need.trim() ? item.goal_or_need : t('尚未明确')}), 'text-text-secondary text-body-m'),
            text('small', when(item.occurred_at), 'text-text-secondary text-caption-m'));
          feelings.append(entry);
        }
        if ((emotion.concerns || []).length) {
          feelings.append(text('h5', t('挂心的事'), 'text-text-title text-label-l'));
          for (const item of emotion.concerns) feelings.append(text('p', concernText(item), 'text-text-body text-body-m'));
        }
        feelings.append(text('small', t('这些是她对事件的暂时理解；多种感受可能并存，旧反应会随时间淡出。'), 'text-text-secondary text-caption-m'));
      }
      now.prepend(feelings);
      const projects = section(t("最近在忙"), t("有些事会慢慢来，也可以暂时搁下。"));
      const shared = section(t("与你有关"), t("推荐、约定，以及你留下的参与。"));
      for (const [target, items, empty, limit] of [[projects, payload.projects, t("她还没有提起正在忙的事。"), 3], [shared, payload.shared, t("你们的共同事项会从信件中慢慢留下来。"), 2]]) {
        const more = document.createElement("details");
        more.append(text("summary", t("其他事项与已结束的约定"), "text-text-secondary text-caption-m"));
        let shown = 0;
        for (const item of items) {
          const el = document.createElement("details");
          el.style.cssText = "padding:8px 0;overflow-wrap:anywhere";
          el.append(text("summary", `${said(item)} · ${item.time_scope === 'transient' ? t('当时的活动记录') : item.expired_by_age ? t('旧事项，进展未确认') : item.deadline_expired ? (item.time_scope_pending ? t('时限待确认（上次时限已过）') : t('时限已过，进展未确认')) : (labels[item.status] || t("进展未知")) + (item.time_scope_pending ? t(' · 时限待确认') : '')}`, "text-text-title text-label-l"),
            text("p", item.detail, "text-text-body text-body-m"),
            text("small", when(item.updated_at), "text-text-secondary text-caption-m"));
          if(item.deadline_at)el.append(text('small',t('{label}：{time}', {label: item.time_scope_pending?t('上次时限'):t('时限'), time: when(item.deadline_at)}),'text-text-secondary text-caption-m'));
          topic(el, item);
          if (item.time_scope !== 'transient' && !item.deadline_expired && !["completed", "cancelled"].includes(item.status) && shown < limit) { target.append(el); shown++; }
          else more.append(el);
        }
        if (more.children.length > 1) target.append(more);
        if (!items.length) target.append(text("p", empty, "text-text-secondary text-body-m"));
      }
      const episodeHistory=document.createDocumentFragment();
      const episodes=Array.isArray(payload.world?.recent_episodes) ? payload.world.recent_episodes : [];
      if(episodes.length){
        const area=section(t('经历的过程'),t('展开查看经过、她的理解，以及尚未发生的下一步打算。'));
        const kinds={practice:t('练琴'),meal:t('用餐'),rest:t('休息')};
        const results={completed:t('完成'),partial:t('部分进展'),failed:t('未达成'),paused:t('暂停')};
        for(const episode of episodes){
          const entry=document.createElement('details');entry.className='olivia-world-episode';
          entry.style.cssText='padding:10px 0;overflow-wrap:anywhere';
          const result=results[episode.result?.status] || t('结果待同步');
          entry.append(text('summary',`${when(episode.occurred_at)} · ${kinds[episode.activity_kind] || t('生活经历')} · ${result}`,'text-text-body text-body-m'));
          if(episode.trigger?.detail)entry.append(text('p',t('起因：{detail}', {detail: episode.trigger.detail}),'text-text-body text-body-m'));
          if(Array.isArray(episode.process) && episode.process.length){
            entry.append(text('h5',t('已发生的过程'),'text-text-title text-label-l'));
            for(const step of episode.process){
              for(const [field,label] of [['obstacle',t('遇到的情况')],['response',t('她的应对')],['outcome',t('随后发生')]]){
                if(step[field])entry.append(text('p',t('{label}：{text}', {label, text: step[field]}),'text-text-body text-body-m'));
              }
            }
          }
          if(episode.result?.detail)entry.append(text('p',t('结果 · {result}：{detail}', {result, detail: episode.result.detail}),'text-text-body text-body-m'));
          if(episode.interpretation?.subjective===true && episode.interpretation.meaning)entry.append(text('p',t('她的理解（主观）：{meaning}', {meaning: episode.interpretation.meaning}),'text-text-secondary text-body-m'));
          if(episode.effects?.next_action)entry.append(text('p',t('下一步打算（尚未发生）：{action}', {action: episode.effects.next_action}),'text-text-secondary text-body-m'));
          if(episode.effects?.open_loop)entry.append(text('p',t('仍待处理：{loop}', {loop: episode.effects.open_loop}),'text-text-secondary text-body-m'));
          area.append(entry);
        }
        episodeHistory.append(area);
      }
      const moments = section(t("生活片段"), t("最近 3 条，展开可读全文。"));
      const recent = payload.moments.filter(item => !payload.current || item.id !== payload.current.source_id).slice(0, 3);
      for (const moment of recent) moments.append(momentRow(moment));
      if (!recent.length) moments.append(text("p", t("新的生活片段会慢慢留下来。"), "text-text-secondary text-body-m"));
      status.textContent = payload.refreshing ? t("正在整理新的近况，已有内容仍可阅读。")
        : payload.error_code ? t("新近况暂时没能整理好，已有记录已保留。可以稍后重试。") : t("近况已保存。");
      if (panel.dataset?.worldMain !== undefined) {
        // Static, authored line icons; all user/model content uses textContent.
        const paths = {
          home:'m3 10 9-7 9 7v11h-6v-8H9v8H3Z',
          clock:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 6v6l4 2',
          weather:'M9 4h6v3H9ZM10 7v8a4 4 0 1 0 4 0V7M12 11v7',
          emotion:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M8 9h.01M16 9h.01M8 15h8',
          thought:'M7 17a6 6 0 0 1-3-10 6 6 0 0 1 9-3 6 6 0 0 1 8 6 6 6 0 0 1-8 6ZM5 20a1 1 0 1 0 0 2 1 1 0 1 0 0-2',
          book:'M12 5c-3-3-7-2-9-1v16c3-2 6-2 9 0 3-2 6-2 9 0V4c-3-1-6-2-9 1Zm0 0v15',
          meal:'M4 3v5a3 3 0 0 0 6 0V3M7 3v18M18 13v8M18 3a3 5 0 1 0 0 10 3 5 0 1 0 0-10',
          calendar:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M7 3v4M17 3v4M3 11h18',
          link:'m10 8 3-3a5 5 0 0 1 7 7l-3 3M14 16l-3 3a5 5 0 0 1-7-7l3-3M8 16l8-8'
        };
        const line = (kind, label, cls='olivia-world-line') => {
          const row=document.createElement('div');row.className=cls;
          const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
          svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
          const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',paths[kind] || paths.clock);svg.append(path);
          row.append(svg,text('span',label));return row;
        };
        const world=payload.world || {}, schedule=world.schedule || {}, weather=world.weather;
        const top=document.createElement('div');top.className='olivia-world-heading';
        const weatherLabel=weather?.status==='fresh' ? t('上海 · 虹桥站 {temp} °C', {temp: weather.temperature_c}) : t('上海 · 天气暂未更新');
        const weatherInfo=line('weather',weatherLabel+t(' · 北京时间'));
        if(weather?.observed_at)weatherInfo.title=t('{label}：{time}', {label: weather.status==='stale'?t('已过期的观测'):t('观测时间'), time: when(weather.observed_at)});
        const refresh=button(t('更新近况'),()=>load(true));refresh.disabled=Boolean(payload.refreshing);top.append(weatherInfo,refresh);
        const overview=document.createElement('section');overview.className='olivia-world-overview';
        const current=payload.current, fresh=current && !payload.stale;
        const phase=payload.rhythm?.phase, restWindow=payload.rhythm?.planned_rest_window;
        const clock=value=>{const date=new Date(value);return Number.isNaN(date.getTime()) ? '' : date.toLocaleTimeString(t('zh-CN'),{hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'Asia/Shanghai'});};
        const heading=phase==='sleep' ? t('已经睡下了')
          : phase==='interrupted_rest' ? t('还醒着，在和你聊天')
          : phase==='bathing' ? t('在洗澡')
          : fresh ? (current.activity || t('她最近的近况'))
          : current?.activity && current?.occurred_at ? t('{time} 在{activity}，之后还没有新动态', {time: when(current.occurred_at), activity: current.activity})
          : (payload.rhythm?.activity || t('暂时还没有她的近况'));
        overview.append(text('h3',heading));
        const meta=document.createElement('div');meta.className='olivia-world-meta';
        const resting=['sleep','interrupted_rest','bathing'].includes(phase);
        if(resting && restWindow?.start && restWindow?.end && clock(restWindow.start) && clock(restWindow.end))
          meta.append(line('clock',t('她计划 {start}–{end} 休息', {start: clock(restWindow.start), end: clock(restWindow.end)})));
        else if(fresh && current.location)meta.append(line('home',current.location));
        if(!resting && fresh && current?.occurred_at)meta.append(line('clock',t('记录于 {time}', {time: when(current.occurred_at)})));
        overview.append(meta);
        const mood=document.createElement('div');mood.className='olivia-world-mood';
        const valid=emotion?.status==='available';
        const recent=valid ? [...(emotion.reactions || [])].filter(item=>reactions[item.reaction]).reverse() : [];
        const emotionNames=[...new Set(recent.map(item=>reactions[item.reaction]))];
        mood.append(line('emotion',t('心情：{state}', {state: hasCurrentAffect?affectState:!valid?t('暂时读不到'):emotionNames.length?emotionNames.join(t('、')):t('平静')})));
        appendAffectBasis(mood);
        const detail=document.createElement('details');detail.className='olivia-world-emotion-detail';
        detail.open=Boolean(panel._emotionOpen);
        detail.addEventListener('toggle',()=>{if(detail.isConnected)panel._emotionOpen=detail.open});
        detail.append(text('summary',t('查看变化与原因')));
        const changes=[];
        for(const item of recent){
          const key=JSON.stringify([item.reaction,item.quote,item.goal_or_need?.trim() || '',item.action_tendency || '']);
          const last=changes[changes.length-1];
          if(last?.key===key){last.count++;last.first=item.occurred_at;}
          else changes.push({key,item,count:1,first:item.occurred_at});
        }
        for(const {item,count,first} of changes){
          const entry=document.createElement('div');entry.className='olivia-world-emotion-entry';
          entry.append(text('h5',reactions[item.reaction]),text('p',t('相关事件或话语：{quote}', {quote: yours(item.quote)})),text('p',t('她在意的需要：{need}', {need: typeof item.goal_or_need === 'string' && item.goal_or_need.trim() ? item.goal_or_need : t('尚未明确')})),text('small',count>1?t('{from} — {to} · 相同感受 {count} 次', {from: when(first), to: when(item.occurred_at), count}):when(item.occurred_at)));
          if(item.reaction==='relieved')entry.append(text('p',t('变化：对这件事感到释然，不等同于开心。')));
          detail.append(entry);
        }
        if(recent.length)mood.append(detail);
        if(valid && emotion.concerns?.length){
          mood.append(line('thought',t('挂心的事：')));
          const list=text('ul','','olivia-world-concerns');
          const latest=[...emotion.concerns].sort((a,b)=>(Date.parse(b.occurred_at)||0)-(Date.parse(a.occurred_at)||0)).slice(0,3);
          for(const item of latest){
            const chars=Array.from(String(concernText(item) || '').replace(/\s+/g,' ').trim());
            list.append(text('li',chars.length>30?chars.slice(0,29).join('')+'…':chars.join('')));
          }
          mood.append(list);
        }
        overview.append(mood);
        const tabs=document.createElement('div');tabs.className='olivia-world-tabs';tabs.setAttribute('role','tablist');tabs.setAttribute('aria-label',t('世界内容'));
        const today=document.createElement('div');today.className='olivia-world-content';
        const columns=document.createElement('div');columns.className='olivia-world-columns';
        const agenda=section(t('今天的安排'),schedule.date || t('日期暂未获取'));
        for(const item of agendaRows(world)){
          if(!item.note){agenda.append(line(item.kind,item.label,'olivia-world-agenda'));continue;}
          const entry=document.createElement('details');entry.className='olivia-world-agenda-detail';
          entry.append(text('summary',item.label,'olivia-world-agenda'),text('p',item.note,'olivia-world-muted'));
          agenda.append(entry);
        }
        agenda.append(text('small',t('课表和打算不证明已经发生，以后续生活记录为准。'),'olivia-world-muted'));
        const next=section(t('接下来'),'');next.className='olivia-world-aside';
        if(schedule.next_class)next.append(line('calendar',`${when(schedule.next_class.start)}${gap()}${schedule.next_class.title}`,'olivia-world-agenda'));
        else next.append(text('p',t('暂无下一节课的安排。'),'olivia-world-muted'));
        const promise=payload.shared.find(item=>item.time_scope !== 'transient' && !item.deadline_expired && !['completed','cancelled'].includes(item.status));
        if(promise){next.append(line('link',t('与你的约定'),'olivia-world-agenda'),text('p',said(promise)),text('small',labels[promise.status] || t('状态待确认'),'olivia-world-muted'))}
        columns.append(agenda,next);today.append(columns);
        const connections=document.createElement('div');connections.className='olivia-world-content';
        const relationColumns=document.createElement('div');relationColumns.className='olivia-world-columns';
        const related=document.createElement('div');related.className='olivia-world-aside';related.append(shared,relationship);relationColumns.append(projects,related);connections.append(relationColumns);
        const history=document.createElement('div');history.className='olivia-world-content';
        if(current){const last=section(t('最近一次分享'),fresh?t('最近留下的记录'):t('旧记录，不代表当前活动'));last.append(text('p',current.note),text('small',when(current.occurred_at),'olivia-world-muted'));topic(last,current);history.append(last)}
        history.append(episodeHistory,moments,historyPanel());
        const views=[today,connections,history], names=[t('今天'),t('牵挂与关系'),t('生活记录')];
        const choose=index=>{
          panel._worldTab=index;
          [...tabs.children].forEach((tab,i)=>{tab.setAttribute('aria-selected',String(i===index));tab.tabIndex=i===index?0:-1;views[i].hidden=i!==index});
        };
        names.forEach((name,i)=>{
          const tab=button(name,()=>choose(i));tab.setAttribute('role','tab');tab.id=`olivia-world-tab-${i}`;tab.setAttribute('aria-controls',`olivia-world-view-${i}`);
          views[i].id=`olivia-world-view-${i}`;views[i].setAttribute('role','tabpanel');views[i].setAttribute('aria-labelledby',tab.id);
          tab.addEventListener('keydown',event=>{const index=event.key==='ArrowRight'?(i+1)%3:event.key==='ArrowLeft'?(i+2)%3:event.key==='Home'?0:event.key==='End'?2:null;if(index!==null){event.preventDefault();choose(index);tabs.children[index].focus()}});tabs.append(tab);
        });
        choose([0,1,2].includes(panel._worldTab)?panel._worldTab:0);
        const basis=document.createElement('details');basis.className='olivia-world-basis';
        basis.append(text('summary',t('查看回应依据')));
        const frozen=payload.reply_basis;
        if(frozen?.status==='available'){
          basis.append(text('p',t('最近一次已送达 QQ 回复 · 采用状态的时间：{time}', {time: when(frozen.as_of)})));
          basis.append(text('p',t('当时的活动：{activity}', {activity: frozen.activity || (frozen.world_used?t('没有确定的当前活动'):t('这次未采用世界状态'))})));
          const names=[...new Set((frozen.reactions || []).map(item=>reactions[item.reaction]).filter(Boolean))];
          basis.append(text('p',t('当时的情绪：{emotions}', {emotions: names.join(t('、')) || (frozen.emotion_used?t('没有已记录的情绪反应'):t('这次未采用情绪状态'))})));
          for(const item of frozen.reactions || [])if(item.quote)basis.append(text('p',t('相关原因：{quote}', {quote: yours(item.quote)})));
          if(frozen.concerns?.length)basis.append(text('p',t('当时挂心的事：{concerns}', {concerns: frozen.concerns.map(yours).join(t('；'))})));
          basis.append(text('small',t('这是生成回复时保存的状态，不会用当前世界状态替换。')));
        }else basis.append(text('p',frozen?.status==='unavailable'?t('回应依据暂时无法读取。'):t('最近的 QQ 回复尚无可核验的状态快照，不能用当前状态代替。')));
        status.className='olivia-world-status';status.setAttribute('role','status');
        const scroll=panel.scrollTop;
        panel.replaceChildren(top,notice,overview,tabs,...views,basis,status);
        panel.scrollTop=scroll;
      } else panel.replaceChildren(heading, status, button(t("更新近况"), () => load(true)), now, projects, shared, episodeHistory, moments, historyPanel(), relationship);
      shownAt = drawnAt;
      notice.hidden = true;
    };
    const load = async (refresh = false) => {
      if (busy || !alive()) return;
      busy = true;
      let refreshing = false;
      let failureStage = 'request', method = refresh ? 'POST' : 'GET';
      if (refresh && relationship.open) relationship.refresh();
      try {
        let payload = await (refresh ? requestMutation(DAILY_LIFE_PATH, {}) : requestJson(DAILY_LIFE_PATH));
        if (!alive()) return;
        failureStage = 'render';
        draw(payload);
        if (!attempted && payload.stale && !payload.refreshing && !payload.error_code) {
          attempted = true;
          failureStage = 'request'; method = 'POST';
          payload = await requestMutation(DAILY_LIFE_PATH, {});
          if (!alive()) return;
          failureStage = 'render';
          draw(payload);
        }
        refreshing = payload.refreshing;
      } catch (_error) {
        const stage = _error.message === 'DAILY_LIFE_INVALID' ? 'response' : failureStage;
        if (failureStage === 'render') _error.httpStatus = 200;
        reportDailyLifeFailure(_error, stage, 'daily_life', method);
        if (alive()) {
          status.textContent = t("近况暂时无法读取，请稍后重试。");
          if (shownAt) {
            notice.textContent = t("近况暂时读不到，下面是 {time} 时的状态。", {time: when(shownAt)});
            notice.hidden = false;
          }
          if (panel.children.length <= 2) panel.replaceChildren(heading, status, button(t("重试"), () => load()));
        }
      } finally {
        busy = false;
        if (alive()) window.setTimeout(() => load(), refreshing ? 1500 : 60000);
      }
    };
    panel.replaceChildren(heading, status);
    await load();
  };

  const setupInput = (label, type = "text") => {
    const wrapper = document.createElement("label");
    wrapper.style.display = "grid";
    wrapper.style.gap = "6px";
    wrapper.append(text("span", label, "text-text-secondary text-body-m font-regular"));
    const input = document.createElement("input");
    input.type = type;
    input.className = "rounded-3 border border-grey-5 bg-transparent px-4 py-2.5 text-text-body text-body-m";
    input.autocomplete = type === "password" ? "off" : "url";
    input.style.width = "100%";
    wrapper.append(input);
    return { wrapper, input };
  };

  const drawUnifiedStatement = (target, account) => {
    const money=value=>'¥'+new Intl.NumberFormat('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:8}).format(Number(value));
    const status={pending:t('预留中'),review:t('等待结算'),reserved:t('预留中'),settled:t('已结算'),released:t('已释放'),rejected:t('未收费')};
    target.replaceChildren();
    if(Number(account.reserved_yuan)>0)target.append(text('p',t('有 {amount} 正在预留，完成后按实际用量结算。', {amount: money(account.reserved_yuan)}),'text-text-secondary text-caption-m'));
    // The latest few first; older ones only on request, so the page stays short.
    const items=account.items||[];
    const list=document.createElement('div');list.className='olivia-statement-list';
    const row=item=>{
      const el=document.createElement('div');el.className='olivia-statement-row';
      const held=Number(item.reserved_yuan)>0;
      const name=document.createElement('span');name.className='olivia-statement-name';
      const at=new Date(item.created_at||'');
      const when=Number.isNaN(at.getTime())?'':at.toLocaleString(t('zh-CN'),{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
      name.append(text('span',item.label),text('span',[when,status[item.status]||item.status].filter(Boolean).join(' · '),'text-text-secondary text-caption-m'));
      el.append(name,text('span',(held?t('预留 '):'−')+money(held?item.reserved_yuan:item.charged_yuan),'olivia-statement-amount'));
      return el;
    };
    let shown=0;
    const more=button(t('显示更早的记录'),()=>show(10));
    more.className+=' olivia-quiet-action';
    const show=count=>{for(const item of items.slice(shown,shown+count))list.append(row(item));shown=Math.min(items.length,shown+count);more.hidden=shown>=items.length;};
    target.append(list);
    if(items.length){show(10);target.append(more);}else target.append(text('p',t('还没有消费记录。'),'text-text-secondary text-body-m'));
    // Account tiers apply to tokens only; the enabled judgment floor is fixed.
    const judgment=typeof account.jev_minimum_charge_yuan==='string'?(Number(account.jev_minimum_charge_yuan)>0?t('JEV 判断每次最低 {amount}', {amount: money('0.01')}):t('JEV 判断按实际用量计费')):null;
    const minimum=!account.minimum_charge_yuan?'':judgment===null?t('回信中转与 JEV 判断按用量计费，每次最低 {amount}，未产生费用的调用不收费。', {amount: money(account.minimum_charge_yuan)}):t('回信中转与 JEV 判断按用量计费：回信中转每次最低 {amount}，{judgment}，未产生费用的调用不收费。', {amount: money(account.minimum_charge_yuan), judgment});
    target.append(text('p',minimum+t('中转和 GPU 共用同一余额；释放预留不是额外扣款或充值。')+(account.has_more?t('这里显示最近 50 笔。'):''),'text-text-secondary text-caption-m'));
  };

  const mountRelayAccount = (panel, keyExtras = null) => {
    panel.style.cssText = "display:grid;gap:16px;min-width:0";
    const macKeychainBridge = typeof window.olivia?.connectAccount === "function";
    const account = text("p", t("正在读取账户…"), "text-text-secondary text-body-m");
    account.setAttribute("role", "status");
    const controls = actions(); controls.style.cssText = "display:flex;flex-wrap:wrap;gap:12px";
    const billing = document.createElement("section");
    const models = document.createElement("section");
    const records = document.createElement("section");
    const identity = document.createElement("section");
    identity.className = "olivia-account-key";
    const key = setupInput(t("我的 Olivia Key"), "password");
    key.input.readOnly = true;
    key.input.autocomplete = "off";
    const errors = {RELAY_AUTH_FAILED:t("Key 已失效，请检查或联系管理员。"), RELAY_ORDER_LIMIT:t("申请过于频繁，请稍后重试。"), RELAY_NOT_CONFIGURED:t("请先申请 Key，或导入已有 Key。"), LLM_SETUP_KEY_UNAVAILABLE:macKeychainBridge?t("无法读取 macOS 钥匙串，请在系统提示中允许 Olivia 访问后重试。"):t("无法读取已保存的 Key，请重新导入或重试。")};
    Object.assign(errors, {RELAY_TLS_FAILED:t("无法验证回信服务证书，请检查系统时间和网络代理。"), RELAY_TIMEOUT:t("连接回信服务超时，请稍后重试。"), RELAY_CONNECTION_FAILED:t("无法连接回信服务，请检查网络或代理。"), RELAY_RESPONSE_INVALID:t("回信服务返回了无法识别的响应，请稍后重试。")});
    // A connected account is one short page: the balance card, then tabs instead of one long
    // scroll of models, records and key. Before the key exists, only the key part shows.
    const keyPage = document.createElement("section");
    keyPage.style.cssText = "display:grid;gap:16px;min-width:0";
    const tabs = document.createElement("div");
    tabs.className = "olivia-account-tabs";
    tabs.setAttribute("aria-label", t("账户内容"));
    tabs.hidden = true;
    const pages = {};
    let current = "models";
    const show = id => {
      current = id;
      for (const [name, [tab, page]] of Object.entries(pages)) {
        tab.setAttribute("aria-pressed", String(name === id));
        page.hidden = name !== id;
      }
    };
    for (const [id, label, page] of [["models", t("模型"), models], ["records", t("消费记录"), records], ["key", "Key", keyPage]]) {
      const tab = button(label, () => show(id));
      tab.setAttribute("aria-pressed", "false");
      tabs.append(tab);
      pages[id] = [tab, page];
      page.hidden = true;
    }
    let busy = false;
    const refresh = async () => {
      const result = await requestSetup("/toy/relay/action", {action:"account"});
      account.textContent = result.configured ? t("已获取 · 本机加密保存") : result.registration_pending ? t("Key 已在本机准备，但服务端注册尚未完成。请点击重试，仍使用同一个 Key。") : t("获取专属 Key，开启回信服务。");
      claim.textContent = result.registration_pending ? t("重试注册") : t("获取 Key");
      claim.hidden = result.configured;
      reveal.hidden = !result.configured;
      key.wrapper.hidden = !result.configured;
      key.input.value = result.key_prefix ? result.key_prefix + "…" : "";
      copy.hidden = !result.configured;
      billing.replaceChildren();
      models.replaceChildren();
      records.replaceChildren();
      if (result.configured) {
        keyPage.append(identity);
        if (keyExtras) keyPage.append(keyExtras);
        tabs.hidden = false;
        show(current);
        mountRelayModels(models); mountRelayBalance(billing, {records});
      } else {
        tabs.hidden = true;
        for (const [, page] of Object.values(pages)) page.hidden = true;
      }
    };
    const run = async (action, payload = {}) => {
      if (busy) return;
      busy = true; setButtonsBusy([claim,reveal,copy],true);
      account.textContent = t("正在处理…");
      try {
        const result = await requestSetup("/toy/relay/action", {action});
        if (action === "export_key") {
          if (payload.display) { key.input.value=result.key; key.input.type="text"; account.textContent=t("Key 已显示，请妥善保管。"); }
          else { await navigator.clipboard.writeText(result.key); account.textContent = t("Key 已复制，请妥善保存，不要发给他人。"); }
        } else { key.input.value=""; if (action === "claim") current = "key"; await refresh(); }
      } catch (e) {
        const code=e.name==='AbortError'?'RELAY_TIMEOUT':e instanceof TypeError?'RELAY_LOCAL_CONNECTION_FAILED':/^[A-Z][A-Z0-9_]{0,95}$/.test(e.code||'')?e.code:'RELAY_UNAVAILABLE';
        account.textContent=(errors[code] || t("暂时无法完成，请重试。已有账户和余额不会因此丢失。"))+t('（{code}）', {code});
      }
      finally {busy=false;setButtonsBusy([claim,reveal,copy],false);}
    };
    const claim = button(t("获取 Key"), () => run("claim"));
    const reveal = button(t("显示 Key"), () => run("export_key", {display:true}));
    const copy = button(t("复制 Key"), () => run("export_key"));
    claim.hidden=reveal.hidden=copy.hidden=true;
    controls.append(claim,reveal,copy);
    identity.append(key.wrapper,controls,account);
    panel.append(identity);
    if (keyExtras) panel.append(keyExtras);
    panel.append(billing,tabs,models,records,keyPage);
    void refresh().catch(()=>{account.textContent=t("账户读取失败，请关闭后重试。");});
  };

  const mountRelayModels = (panel) => {
    const box = document.createElement("section");
    box.setAttribute("data-olivia-relay-models", "");
    box.style.cssText = "display:grid;gap:12px;margin:24px 0;min-width:0";
    const title = text("h3", t("回信模型"), "text-text-title text-title-m");
    const description = text("p", t("以 Claude Sonnet 5.5 为 1 倍。输入和输出分别计费，实际消费取决于用量；短请求可能受最低计费规则影响。"), "text-text-secondary text-caption-m");
    const about = text("p", "", "text-text-secondary text-body-m");
    about.className += " olivia-model-about";
    const list = document.createElement("fieldset");
    list.style.cssText = "margin:0;padding:0;border:0;min-width:0";
    const legend = text("legend", t("选择回信模型"));
    legend.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)";
    const status = text("p", t("正在读取可用模型…"), "text-text-secondary text-body-m");
    status.setAttribute("role", "status");
    const controls = actions();
    let active = "", selected = "", busy = false;
    const radios = [];
    const apply = button(t("使用所选模型"), async () => {
      if (busy || !selected || selected === active) return;
      busy = true; apply.disabled = true; radios.forEach(input => { input.disabled = true; });
      status.textContent = t("正在切换模型…");
      try {
        const result = await requestSetup("/toy/relay/action", {action:"select_model", model:selected});
        active = result.selected_model;
        status.textContent = t("已保存，下一次发送使用所选模型。");
      } catch (_) {
        status.textContent = t("切换失败，仍使用原来的模型。请稍后重试。");
      } finally {
        busy = false; apply.disabled = selected === active;
        radios.forEach(input => { input.disabled = false; });
      }
    });
    apply.disabled = true;
    controls.append(apply);
    box.append(title, description, list, about, controls, status);
    list.append(legend); panel.append(box);
    void requestSetup("/toy/relay/action", {action:"models"}).then(data => {
      if (!box.isConnected) return;
      active = selected = data.selected_model;
      const rows = Array.isArray(data.models) ? data.models : [];
      for (const item of rows) {
        const row = document.createElement("label");
        row.className = "olivia-model-row";
        row.style.cssText = "display:grid;grid-template-columns:20px minmax(0,1fr) auto;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid #2c2e33;cursor:pointer";
        const radio = document.createElement("input");
        radio.type = "radio"; radio.name = "olivia-reply-model"; radio.value = item.id;
        radio.checked = item.id === active;
        radio.style.cssText = "margin:0;accent-color:#ded3bd;width:16px;height:16px";
        radio.addEventListener("change", () => { selected = radio.value; apply.disabled = busy || selected === active; explain(); });
        radios.push(radio);
        const name = text("span", item.display_name, "text-text-title text-body-m");
        name.style.cssText = "overflow-wrap:anywhere;line-height:1.5";
        const detail = document.createElement("span");
        detail.style.cssText = "display:grid;gap:4px;min-width:0";
        detail.append(name);
        if (item.description) row.title = item.description;
        const ratio = value => Number(value).toLocaleString("zh-CN", {maximumFractionDigits:2});
        const ratios = text("span", t('输入 {input}× · 输出 {output}×', {input: ratio(item.input_multiplier), output: ratio(item.output_multiplier)}), "text-text-secondary text-body-m");
        ratios.className += " olivia-model-multipliers";
        ratios.style.cssText = "font-variant-numeric:tabular-nums;font-size:13px;line-height:1.5";
        row.append(radio, detail, ratios); list.append(row);
      }
      // Only the chosen model's introduction is shown, under the list.
      const explain = () => { about.textContent = rows.find(item => item.id === selected)?.description || ""; about.hidden = !about.textContent; };
      explain();
      status.textContent = rows.length ? t("选择后点击「使用所选模型」，下一次发送生效。") : t("暂无可用模型，请稍后重新打开账户页面。");
      if (rows.length) mountModelRoutes(box, rows, data.routes || {});
    }).catch(() => { status.textContent = t("模型列表读取失败，请稍后重新打开账户页面。"); });
  };

  const mountModelRoutes = (box, rows, saved) => {
    const section = document.createElement("details");
    section.setAttribute("data-olivia-model-routes", "");
    section.className = "olivia-model-routes";
    section.style.cssText = "display:grid;gap:12px;margin-top:4px;min-width:0";
    section.open = ["qq", "letter", "diary"].some(use => typeof saved[use] === "string" && saved[use]);
    const title = text("summary", t("按用途分别选择（QQ 聊天、写信、日记）"));
    const description = text("p", t("QQ 聊天、写信、写日记可以分别用不同的模型，按各自模型的价格计费。选「跟随回信模型」就用上面选中的模型。"), "text-text-secondary text-body-m");
    const status = text("p", "", "text-text-secondary text-body-m");
    status.setAttribute("role", "status");
    const uses = [["qq", t("QQ 聊天")], ["letter", t("写信（回信和主动来信）")], ["diary", t("日记和回忆录")]];
    const selects = {};
    const grid = document.createElement("div");
    grid.style.cssText = "display:grid;grid-template-columns:minmax(0,1fr);gap:10px;min-width:0";
    for (const [use, label] of uses) {
      const row = document.createElement("label");
      row.style.cssText = "display:grid;gap:6px;min-width:0";
      const select = document.createElement("select");
      select.className = "rounded-3 border border-grey-5 bg-transparent px-4 py-2.5 text-text-body text-body-m";
      select.setAttribute("aria-label", label);
      select.append(new Option(t("跟随回信模型"), ""));
      for (const item of rows) select.append(new Option(item.display_name, item.id));
      select.value = typeof saved[use] === "string" && rows.some(item => item.id === saved[use]) ? saved[use] : "";
      selects[use] = select;
      row.append(text("span", label, "text-text-title text-body-m"), select);
      grid.append(row);
    }
    const controls = actions();
    let busy = false;
    const save = button(t("保存用途设置"), async () => {
      if (busy) return;
      busy = true; save.disabled = true; status.textContent = t("正在保存…");
      const routes = {};
      for (const [use] of uses) routes[use] = selects[use].value || null;
      try {
        await requestSetup("/toy/relay/action", {action:"select_routes", routes});
        status.textContent = t("已保存，下一次发送生效。");
      } catch (_) {
        status.textContent = t("保存失败，仍使用原来的设置。请稍后重试。");
      } finally { busy = false; save.disabled = false; }
    });
    controls.append(save);
    section.append(title, description, grid, controls, status);
    box.append(section);
  };

  const mountRelayBalance = (panel, {records = null} = {}) => {
    const box = document.createElement("section"); box.setAttribute("data-olivia-relay-billing", "true");
    const macKeychainBridge = typeof window.olivia?.connectAccount === "function";
    box.style.cssText = "display:grid;grid-template-columns:minmax(0,1fr);min-width:0;max-width:100%;gap:12px";
    const balance = text("p", t("读取已保存的 Olivia 服务账户。"), "text-text-secondary text-body-m");
    const usage = text("p", t("调用量待读取。"), "text-text-secondary text-body-m");
    // The card: what is left (large), what was spent, and the two actions people need here.
    const metrics = document.createElement("div"); metrics.className="olivia-account-summary";
    const figures = document.createElement("div");
    const available = text("p","—","olivia-metric-value olivia-balance-value");
    const spentLine = text("p",t("累计消费 "),"olivia-metric-label");
    const spent = text("span","—");
    spentLine.append(spent);
    figures.append(text("p",t("可用余额"),"olivia-metric-label"),available,spentLine);
    const quick = actions(); quick.className="olivia-summary-actions";
    metrics.append(figures,quick);
    const topup = document.createElement("div"); topup.className="olivia-account-topup"; topup.hidden = true;
    const status = text("p", "", "text-text-secondary text-body-m"); status.setAttribute("role", "status");
    const orderView = document.createElement("div"); orderView.style.cssText="display:grid;grid-template-columns:minmax(0,1fr);min-width:0;gap:12px";
    let busy = false, lastRemaining = null;
    const errors = {RELAY_NOT_CONFIGURED:t("请先申请 Key，或导入已有 Key。"), LLM_SETUP_KEY_UNAVAILABLE:macKeychainBridge?t("无法读取 macOS 钥匙串，请在系统提示中允许 Olivia 访问后重试。"):t("无法读取已保存的 Key，请重新导入或重试。"),
      RELAY_AUTH_FAILED:t("Key 已失效，请联系管理员。")};
    const call = payload => requestSetup("/toy/relay/action", payload);
    const enabled = () => { refresh.disabled=busy; };
    let afdianShown = false;
    // Top-up is paid on 爱发电 (owner 2026-11-14): the account's own 匹配码, then the plan of the amount he wants.
    const drawAfdian = data => {
      const code = String(data.code || "");
      orderView.replaceChildren();
      const codeLine = document.createElement("div");
      codeLine.style.cssText = "display:flex;flex-wrap:wrap;align-items:center;gap:12px";
      const codeText = text("span", code, "text-text-title text-title-m");
      codeText.style.cssText = "font-size:28px;font-weight:600;letter-spacing:.12em;font-variant-numeric:tabular-nums;user-select:all";
      const copyText = (value, done) => async () => {
        try { await navigator.clipboard.writeText(value); status.textContent = done; }
        catch (_) { status.textContent = t("复制失败，请手动选中后复制。"); }
      };
      codeLine.append(text("span", t("你的匹配码"), "text-text-secondary text-body-m"), codeText,
        button(t("复制匹配码"), copyText(code, t("匹配码已复制。"))));
      const steps = document.createElement("ol");
      steps.className = "text-text-secondary text-body-m";
      steps.style.cssText = "margin:0;padding-left:1.4em;display:grid;gap:6px";
      for (const step of [
        t("在下面选想充的金额，点「去爱发电」，在爱发电里选对应的方案。"),
        t('点下面的金额会打开付款页，页面最下面的「匹配码」一栏已填好 {code}，不用自己输。上面「登录账号」填手机号或邮箱，收到的验证码是爱发电的，不是匹配码。', {code}),
        t("付完留在这个页面，通常 1 分钟内自动到账；付多少到账多少。")]) {
        const item = document.createElement("li"); item.textContent = step; steps.append(item);
      }
      const plans = document.createElement("div");
      plans.style.cssText = "display:grid;grid-template-columns:minmax(0,1fr);gap:8px";
      for (const plan of Array.isArray(data.plans) ? data.plans : []) {
        const row = document.createElement("div");
        row.style.cssText = "display:flex;flex-wrap:wrap;align-items:center;gap:12px";
        row.append(text("span", t('充 ¥{value} → 选「{name}」', {value: Math.round(plan.cents/100), name: plan.name}), "text-text-title text-body-m"));
        const go = document.createElement("a");
        go.href = plan.link; go.target = "_blank"; go.rel = "noopener noreferrer";
        go.textContent = t("去爱发电"); go.className = "olivia-primary-action";
        row.append(go, button(t("复制链接"), copyText(plan.link, t("链接已复制，可粘贴到浏览器打开。"))));
        plans.append(row);
      }
      orderView.append(codeLine, steps, plans);
      afdianShown = true;
    };
    const loadAfdian = async () => drawAfdian(await call({action:"afdian"}));
    const unifiedHistory=document.createElement("section");
    const readBalance = async () => {
      const data = await call({action:"balance"});
      if (!box.isConnected) return;
      if (data.billing_mode !== "money") throw {error_code:"RELAY_NOT_CONFIGURED"};
      balance.textContent = t('可用余额 ¥{remaining} · 累计消费 ¥{used}', {remaining: Number(data.remaining_yuan).toFixed(4), used: Number(data.used_yuan).toFixed(4)});
      balance.hidden=true;
      if (lastRemaining !== null && Number(data.remaining_yuan) > lastRemaining) status.textContent=t('充值已到账 ¥{credit}。', {credit:(Number(data.remaining_yuan)-lastRemaining).toFixed(2)});
      lastRemaining = Number(data.remaining_yuan);
      available.textContent=`¥${Number(data.remaining_yuan).toFixed(4)}`;
      spent.textContent=`¥${Number(data.used_yuan).toFixed(4)}`;
      try {drawUnifiedStatement(unifiedHistory,await call({action:'statement'}));} catch(_){unifiedHistory.textContent=t('统一账单暂时无法读取，请稍后刷新。');}
      const counts = data.usage;
      usage.textContent = counts ? t('调用 {calls} 次 · {total} Token（输入 {input} / 输出 {output}）· 仅统计已结算调用', {calls: counts.calls.toLocaleString(), total: counts.total_tokens.toLocaleString(), input: counts.input_tokens.toLocaleString(), output: counts.output_tokens.toLocaleString()}) : t("调用量暂不可用，请稍后刷新。");
    };
    const run = async work => { if(busy)return;busy=true;enabled();status.textContent=t("正在读取…");
      try { await work();if(status.textContent===t("正在读取…"))status.textContent=""; }
      catch(e) {status.textContent=errors[e.code || e.error_code] || t("服务暂时无法连接，请重试；已付款请勿重复支付。");}
      finally {busy=false;enabled();}
    };
    const refresh = button(t("刷新"), () => run(async()=>{await readBalance();}));
    const charge = button(t("充值"), () => { topup.hidden = !topup.hidden; if (!topup.hidden && !afdianShown) void run(loadAfdian); });
    charge.className += " olivia-primary-action";
    quick.append(charge,refresh);
    topup.append(text("h3",t("账户充值"),"text-text-title text-title-m"),orderView);
    balance.hidden = true;
    box.append(metrics,balance,topup,status);
    (records || box).append(usage,unifiedHistory);
    panel.append(box);
    let telemetryPageRecorded = false;
    const recordRechargePage = () => {
      if (!box.isConnected || telemetryPageRecorded) return;
      if (!document.hidden && box.getClientRects?.().length) {
        telemetryPageRecorded = true;
        void requestSetup('/toy/telemetry/action',{action:'recharge_page'}).catch(()=>{});
      } else window.setTimeout(recordRechargePage,1000);
    };
    recordRechargePage();
    void run(async()=>{await readBalance();});
    const refreshVisibleBalance = async () => {
      if (!box.isConnected) return;
      if (!document.hidden && box.getClientRects().length && !busy) {
        busy=true;
        try { await readBalance(); } catch (_) { /* Keep the last confirmed balance on network failure. */ }
        finally { busy=false; }
      }
      if (box.isConnected) window.setTimeout(refreshVisibleBalance,15000);
    };
    window.setTimeout(refreshVisibleBalance,15000);
  };

  // `offerClaim` is false inside the account page itself, which already holds the
  // claim button; everywhere else a missing key gets a shortcut to that page.
  const renderLlmSetupPanel = async (panel, initialMode, {offerClaim = true} = {}) => {
    panel.replaceChildren(
      text("h3", t("连接回信服务"), "text-text-title text-title-m"),
      text("p", t("Olivia 只使用 Olivia 账户 Key。Key 仅加密保存在这台电脑上，不会显示在页面或日志中。"), "text-text-secondary text-body-m font-regular")
    );
    let setup;
    try {
      setup = await requestSetup(SETUP_STATUS_PATH);
    } catch (_error) {
      panel.append(text("p", t("初始设置服务暂不可用。"), "text-text-secondary text-body-m font-regular"));
      return;
    }
    const nativeKeyEntry = typeof window.olivia?.connectAccount === "function";
    const secureEntry = nativeKeyEntry ? text("p", t("点击连接后，在 macOS 安全窗口中输入 Olivia Key，无需在页面里粘贴。"), "text-text-secondary text-body-m font-regular") : null;
    const key = nativeKeyEntry ? null : setupInput(t("导入已有的 Olivia Key（已获取 Key 时留空）"), "password");
    if (key) {
      key.input.maxLength = 128;
      key.input.value = "";
    }
    const claimKey = !setup.llm.key_configured && offerClaim;
    // Only the macOS app has the secure key window; Windows keeps the paste field.
    const state = text("p", setup.llm.key_configured
      ? t("已找到保存的 Key，无需重新填写。")
      : claimKey
        ? (nativeKeyEntry
          ? t("已有 Key 请点击连接并在安全窗口输入，没有的话点「去领取 Key」。")
          : t("已有 Key 请粘贴在上方，没有的话点「去领取 Key」。"))
        : (nativeKeyEntry
          ? t("还没有 Key？请先在「Olivia 账户」获取，再点击连接并在安全窗口输入。")
          : t("还没有 Key？请先在「Olivia 账户」获取，或在上方粘贴已有的 Key。")), "text-text-secondary text-body-m font-regular");
    state.setAttribute("aria-live", "polite");
    let setupBusy = false;
    const errors = {RELAY_NOT_CONFIGURED:nativeKeyEntry ? t("请先在「Olivia 账户」获取 Key。") : t("请先在「Olivia 账户」获取 Key，或粘贴已有的 Key。"), LLM_SETUP_KEY_UNAVAILABLE:nativeKeyEntry?t("无法读取 macOS 钥匙串，请在系统提示中允许 Olivia 访问后重试。"):t("无法读取已保存的 Key，请重新导入或重试。"),
      LLM_SETUP_FIELDS_INVALID:t("Key 格式不正确，应以 olivia- 开头。"),
      RELAY_AUTH_FAILED:t("Key 已失效，请检查或联系管理员。"),
      KEY_PROMPT_FAILED:t("无法打开安全输入窗口，请重试。"),
      KEY_INVALID:t("Key 格式不正确，应以 olivia- 开头。"),
      KEY_PROMPT_CANCELLED:t("已取消连接。")};
    const connect = button(t("连接并保存"), async () => {
      if (setupBusy) return;
      setupBusy = true;
      setButtonsBusy([connect, removeKey], true);
      state.textContent = t("正在连接 Olivia 回信服务…");
      try {
        if (nativeKeyEntry) {
          if (!await window.olivia.connectAccount()) throw new Error("KEY_PROMPT_CANCELLED");
        } else {
          const typed = key.input.value.trim();
          await requestSetup("/toy/relay/action", typed ? {action:"import_key", key:typed} : {action:"connect"});
          key.input.value = "";
        }
        setup.llm.key_configured = true;
        removeKey.hidden = false;
        state.textContent = t("已连接并保存 Olivia 回信服务，下一次发送生效。");
      } catch (e) {
        state.textContent = errors[e.code] || errors[e.message] || t("连接失败，请检查 Key 或稍后重试。");
      } finally {
        setupBusy = false;
        setButtonsBusy([connect, removeKey], false);
      }
    });
    const removeKey = button(t("删除 Key"), async () => {
      if (setupBusy || !await confirmAction(t("确认删除这台电脑上保存的回信服务连接？"))) {
        return;
      }
      setupBusy = true;
      setButtonsBusy([connect, removeKey], true);
      try {
        await requestSetup(LLM_DELETE_PATH, {});
        if (key) key.input.value = "";
        state.textContent = t("连接已删除。下一次发送立即生效。");
      } catch (_error) {
        state.textContent = t("删除失败，请重试。");
      } finally {
        setupBusy = false;
        setButtonsBusy([connect, removeKey], false);
      }
    });
    removeKey.hidden = !setup.llm.key_configured || initialMode;
    const controls = actions();
    if (claimKey) {
      // Opens the account page, where the key is claimed.
      const claim = button(t("去领取 Key"), () => openDialog(false, "relay"));
      claim.setAttribute("data-olivia-claim-key", "");
      controls.append(claim);
    }
    controls.append(connect, removeKey);
    panel.append(nativeKeyEntry ? secureEntry : key.wrapper, controls, state);
  };

  const formatBytes = (value) => {
    if (!Number.isInteger(value) || value < 0) return t("未知");
    if (value < 1024 * 1024) return `${Math.ceil(value / 1024)} KiB`;
    if (value >= 1024 * 1024 * 1024) {
      return `${(value / (1024 * 1024 * 1024)).toFixed(1)} GiB`;
    }
    return `${(value / (1024 * 1024)).toFixed(1)} MiB`;
  };

  const renderMem0CapabilityPanel = async (panel, initialMode = false) => {
    let payload;
    try {
      payload = await requestCapability(MEM0_CAPABILITY_PATH);
    } catch (_error) {
      panel.replaceChildren(
        text("h3", t("长期记忆"), "text-text-title text-title-m"),
        text("p", t("下载管理服务暂不可用。"), "text-text-secondary text-body-m font-regular")
      );
      return;
    }
    const allowedStates = ["missing", "queued", "downloading", "verifying", "ready", "paused", "repair", "incompatible"];
    const stateValue = allowedStates.includes(payload.state) ? payload.state : "repair";
    const offlineImport = ["offline", "offline-package"].includes(payload.source);
    const runtimePreparing = ["queued", "downloading", "verifying"].includes(stateValue)
      && ["python-runtime-preparation", "python-dependencies"].includes(payload.current_file);
    if (runtimePreparing && mem0RuntimeProgressStartedAt === null) {
      mem0RuntimeProgressStartedAt = Date.now();
    } else if (!runtimePreparing) {
      mem0RuntimeProgressStartedAt = null;
    }
    const runtimeElapsedSeconds = runtimePreparing
      ? Math.max(0, Math.floor((Date.now() - mem0RuntimeProgressStartedAt) / 1000))
      : 0;
    let runtimeLoaded = false;
    if (stateValue === "ready") {
      try {
        const companion = await requestJson(STATUS_PATH);
        runtimeLoaded = companion && companion.capabilities
          && companion.capabilities.memory
          && companion.capabilities.memory.state === "available";
      } catch (_error) {
        runtimeLoaded = false;
      }
    }
    const labels = {
      missing: t("未安装"),
      queued: offlineImport ? t("等待导入") : t("等待下载"),
      downloading: offlineImport ? t("正在校验并导入离线包") : t("下载中"),
      verifying: t("校验中"),
      ready: runtimeLoaded ? t("记忆已准备好，可以继续连接回信服务") : t("记忆包已安装，正在准备记忆服务"),
      paused: t("已暂停"),
      repair: t("需修复"),
      incompatible: t("不兼容"),
    };
    const heading = text("h3", t("长期记忆"), "text-text-title text-title-m");
    const summary = text(
      "p",
      t("选择已下载的记忆包 ZIP，无需解压。已有记忆包会自动识别，无需重复导入。"),
      "text-text-secondary text-body-m font-regular"
    );
    const metadata = stack();
    metadata.append(
      field(t("状态"), labels[stateValue]),
      field(offlineImport ? t("离线包内容") : t("下载量"), formatBytes(payload.total_bytes)),
      field(offlineImport ? t("待处理") : t("剩余"), formatBytes(payload.remaining_bytes)),
      field(t("安装后占用"), formatBytes(payload.installed_bytes)),
      field(t("实际来源"), typeof payload.source === "string" ? payload.source : t("尚未选择")),
      field(t("运行设备"), payload.requires_gpu === false ? t("CPU（无需 GPU）") : t("请查看兼容说明"))
    );
    const result = text("p", "", "text-text-secondary text-body-m font-regular");
    result.setAttribute("aria-live", "polite");
    if (["queued", "downloading", "verifying"].includes(stateValue)) {
      const currentFile = runtimePreparing
        ? t("正在准备运行环境，已用时 {seconds} 秒（首次约需 3–8 分钟）", {seconds: runtimeElapsedSeconds})
        : payload.current_file;
      const current = typeof currentFile === "string" ? t("，当前：{file}", {file: currentFile}) : "";
      result.textContent = t("{state}：{downloaded} / {total}，{remaining_label} {remaining}{current}", {state: labels[stateValue], downloaded: formatBytes(payload.downloaded_bytes), total: formatBytes(payload.total_bytes), remaining_label: offlineImport ? t("待处理") : t("剩余"), remaining: formatBytes(payload.remaining_bytes), current});
    } else if (stateValue === "repair") {
      result.textContent = offlineImport
        ? t("上次离线导入未完成，请重新选择完整离线包。")
        : t("上次安装未完成，可保留已下载内容并重试。");
    }
    const controls = actions();
    const refresh = async () => {
      if (panel.isConnected === false) return;
      await renderMem0CapabilityPanel(panel, initialMode);
    };
    if (["queued", "downloading", "verifying"].includes(stateValue)) {
      const pause = button(offlineImport ? t("暂停导入") : t("暂停下载"), async () => {
        try {
          await requestCapability(MEM0_CAPABILITY_ACTION_PATH, { action: "pause" });
          await refresh();
        } catch (_error) {
          result.textContent = t("暂时无法暂停，请稍后重试。");
        }
      });
      controls.append(pause);
      window.setTimeout(refresh, 1000);
    } else if (stateValue === "ready" && !initialMode) {
      const uninstall = button(t("卸载运行依赖"), async () => {
        if (!await confirmAction(t("确认卸载长期记忆运行依赖？已下载模型和个人记忆会保留。"))) return;
        await requestCapability(MEM0_CAPABILITY_ACTION_PATH, {
          action: "uninstall",
          remove_model: false,
        });
        await refresh();
      });
      const removeAll = button(t("卸载并删除模型"), async () => {
        if (!await confirmAction(t("确认卸载长期记忆并删除已下载模型？个人记忆仍会保留。"))) return;
        if (!await confirmAction(t("模型删除后重新启用需要再次导入离线包，仍要继续吗？"))) return;
        await requestCapability(MEM0_CAPABILITY_ACTION_PATH, {
          action: "uninstall",
          remove_model: true,
        });
        await refresh();
      });
      controls.append(uninstall, removeAll);
    }
    if (stateValue === "ready" && !runtimeLoaded) {
      const retry = button(t("重新准备记忆服务"), async () => {
        setButtonsBusy([retry], true);
        try {
          await requestMutation(MEMORY_RETRY_PATH, {});
          await refresh();
        } catch (_error) {
          result.textContent = t("记忆服务还未准备完成，已安装的记忆包会保留。请稍候重试。");
        } finally {
          setButtonsBusy([retry], false);
        }
      });
      controls.append(retry);
      window.setTimeout(refresh, 2000);
    }
    if (["missing", "repair", "paused"].includes(stateValue)) {
      const importOffline = button(t("导入记忆离线包（ZIP）"), async () => {
        setButtonsBusy([importOffline], true);
        result.textContent = t("请选择 Olivia 记忆离线包（ZIP），无需解压。");
        try {
          const response = await requestCapability(
            MEM0_CAPABILITY_ACTION_PATH,
            { action: "import_offline" }
          );
          if (response.status === "CANCELLED") {
            result.textContent = t("已取消导入。");
            return;
          }
          await refresh();
        } catch (_error) {
          result.textContent = t("离线包导入未能启动，请重新选择完整 ZIP。");
        } finally {
          setButtonsBusy([importOffline], false);
        }
      });
      controls.append(importOffline);
    }
    if (initialMode) {
      const details = document.createElement("details");
      details.append(text("summary", t("安装详情")), metadata);
      panel.replaceChildren(heading, summary, text("p", labels[stateValue]), controls, result, details);
    } else {
      panel.replaceChildren(heading, summary, metadata, controls, result);
    }
    if (payload.reason_code) setDiagnosticDetails(result, payload.reason_code);
  };

  const renderLocalUpdatePanel = (panel) => {
    const heading = text("h3", t("本地补丁"), "text-text-title text-title-m");
    const summary = text(
      "p",
      t("下载我们发布的更新 ZIP，直接选择即可校验并安装，无需解压、联网获取校验码或手动填写。也支持原来的 .oliviapatch 文件。安装后会自动重启 Olivia，也可选择稍后手动重启。"),
      "text-text-secondary text-body-m font-regular"
    );
    let packagePath = "";
    const selectedPatch = text(
      "p",
      t("尚未选择补丁文件。"),
      "text-text-secondary text-body-m font-regular"
    );
    const digest = setupInput(t("发布说明提供的 Manifest SHA-256"));
    digest.input.maxLength = 64;
    digest.input.autocomplete = "off";
    const result = text("p", "", "text-text-secondary text-body-m font-regular");
    result.setAttribute("aria-live", "polite");
    let restartCancelled = false;
    let later;
    const restartAfterUpdate = async (payload, rolledBack = false) => {
      const installed = rolledBack ? t("已回滚到 {version}", {version: payload.version}) : t("版本 {version} 已安装", {version: payload.version});
      const manual = t("{installed}，关闭并重新打开 Olivia 后生效。", {installed});
      restartCancelled = false;
      later.hidden = false;
      for (let seconds = 5; seconds > 0; seconds -= 1) {
        result.textContent = t("{installed}，正在自动重启 Olivia…（{seconds} 秒）", {installed, seconds});
        await new Promise((resolve) => window.setTimeout(resolve, 1000));
        if (restartCancelled) {
          later.hidden = true;
          result.textContent = manual;
          return;
        }
      }
      later.hidden = true;
      try {
        await requestUpdate({}, "/toy/update/restart");
        result.textContent = t("{installed}，正在自动重启 Olivia…", {installed});
      } catch (error) {
        result.textContent = manual;
        setDiagnosticDetails(result, error?.code || "UPDATE_RESTART_UNAVAILABLE");
      }
    };
    const choose = button(t("选择补丁并更新"), async () => {
      setDiagnosticDetails(result, []);
      setButtonsBusy([choose, install, rollback], true);
      result.textContent = t("请选择已下载的补丁；选中后将自动校验并安装。");
      try {
        const payload = await requestUpdate({ action: "select" });
        if (payload.status === "SELECTED" && typeof payload.package_path === "string") {
          packagePath = payload.package_path;
          selectedPatch.textContent = t("已选择：{file}", {file: packagePath.split(/[\\/]/).pop()});
          result.textContent = /\.zip$/i.test(packagePath) ? t("正在校验更新 ZIP 并安装……") : t("正在获取官方校验值并安装补丁……");
          const applied = await requestUpdate({ action: "apply_verified", package_path: packagePath });
          await restartAfterUpdate(applied);
        } else if (payload.status === "CANCELLED") {
          result.textContent = t("已取消，本次未安装补丁。");
        }
      } catch (error) {
        const code = error && error.code ? error.code : "UPDATE_ACTION_UNAVAILABLE";
        result.textContent = code === "UPDATE_CHECKSUM_UNAVAILABLE"
          ? t("无法获取官方校验值，尚未安装。请检查网络后重试，或展开手动校验，填入发布说明中的校验值。")
          : code === "UPDATE_BUNDLE_INVALID" || code === "UPDATE_BUNDLE_CHECKSUM_MISMATCH"
          ? t("更新 ZIP 不完整、结构不正确或校验不匹配，尚未安装。请重新下载我们发布的更新 ZIP。")
          : t("本次更新未完成。请关闭其他 Olivia 窗口后重试，或重新选择完整的更新包。");
        setDiagnosticDetails(result, code);
      } finally {
        setButtonsBusy([choose, install, rollback], false);
      }
    });
    const install = button(t("手动校验并安装"), async () => {
      setDiagnosticDetails(result, []);
      const manifestSha256 = digest.input.value.trim().toLowerCase();
      if (!packagePath) {
        result.textContent = t("请选择已下载的 .oliviapatch 文件。");
        return;
      }
      if (!/^[0-9a-f]{64}$/.test(manifestSha256)) {
        result.textContent = t("请输入发布说明提供的 64 位 Manifest SHA-256。");
        return;
      }
      if (!await confirmAction(t("确认校验并安装这个本地补丁？"))) return;
      setButtonsBusy([choose, install, rollback], true);
      result.textContent = t("正在校验并安装补丁……");
      try {
        const payload = await requestUpdate({
          action: "apply",
          package_path: packagePath,
          manifest_sha256: manifestSha256,
        });
        await restartAfterUpdate(payload);
      } catch (error) {
        result.textContent = t("补丁未能安装。请确认更新包已下载完整、校验值填写正确，然后重试。");
        setDiagnosticDetails(result, error?.code || "UPDATE_ACTION_UNAVAILABLE");
      } finally {
        setButtonsBusy([choose, install, rollback], false);
      }
    });
    const rollback = button(t("回滚上一版本"), async () => {
      setDiagnosticDetails(result, []);
      if (!await confirmAction(t("确认回滚到上一版本？完成后将自动重启 Olivia。"))) return;
      setButtonsBusy([choose, install, rollback], true);
      result.textContent = t("正在切换到上一版本……");
      try {
        const payload = await requestUpdate({ action: "rollback" });
        await restartAfterUpdate(payload, true);
      } catch (error) {
        result.textContent = t("暂时无法恢复上一版本。请关闭其他 Olivia 窗口后重试；如果没有上一版本，可导入新的修复补丁。");
        setDiagnosticDetails(result, error?.code || "UPDATE_ACTION_UNAVAILABLE");
      } finally {
        setButtonsBusy([choose, install, rollback], false);
      }
    });
    later = button(t("稍后手动重启"), () => { restartCancelled = true; });
    later.hidden = true;
    const controls = actions();
    controls.append(choose);
    const manual = document.createElement("details");
    manual.className = "olivia-group-advanced";
    const rollbackRow = actions();
    rollbackRow.append(rollback);
    manual.append(text("summary", t("高级：手动校验补丁或回滚上一版本"), "text-text-secondary text-body-m"),
      digest.wrapper, install, rollbackRow);
    panel.replaceChildren(
      heading,
      summary,
      selectedPatch,
      controls,
      manual,
      later,
      result
    );
  };

  const loadDialogData = async (statusNode, panels, initialMode) => {
    if (panels.memory) panels.memory.__oliviaCompanionStatusNode = statusNode;
    const tasks = [
      ...(panels.llm ? [renderLlmSetupPanel(panels.llm, initialMode)] : []),
      ...(initialMode ? [renderMem0CapabilityPanel(panels.capability, true)] : []),
    ];
    if (initialMode) {
      statusNode.textContent = t("先导入记忆包，再连接回信服务，即可开始写信。已有配置会自动沿用；语音、图片和视频无需在这里安装。");
      await Promise.allSettled(tasks);
      return;
    }
    if (panels.update) tasks.push(Promise.resolve(renderLocalUpdatePanel(panels.update)));
    statusNode.textContent = t("正在连接本机陪伴服务……");
    try {
      const payload = await requestJson(STATUS_PATH);
      const capabilities = payload.capabilities && typeof payload.capabilities === "object"
        ? payload.capabilities
        : {};
      renderCompanionStatus(statusNode, capabilities);
      await Promise.allSettled(tasks.concat([
        renderMemoryPanel(panels.memory, capabilities.memory, {launcher: true}),
        renderPrivateWorldPanel(panels.privateWorld, capabilities.private_world),
      ]));
    } catch (error) {
      statusNode.textContent = error && error.name === "AbortError"
        ? t("陪伴状态查询超时，其他功能将独立检查；可重新打开此窗口重试。")
        : t("陪伴状态读取失败，其他功能将独立检查；可导出诊断包排查。");
      statusNode.dataset.state = "unavailable";
      await Promise.allSettled(tasks.concat([
        renderMemoryPanel(panels.memory, {state: "available"}, {launcher: true}),
        renderPrivateWorldPanel(panels.privateWorld, {state: "available"}),
      ]));
    }
  };

  // Local performance import/catalog design: 芙桃, used with permission.
  const localSongRequest = async (action = "", body = null) => {
    const response = await fetch(new URL("/toy/local-songs" + action, apiBase), {
      method: body ? "POST" : "GET", cache: "no-store", credentials: "omit",
      headers: {"Content-Type": "application/json", [CONFIRM_HEADER]: CONFIRM_VALUE},
      ...(body ? {body: JSON.stringify(body)} : {}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || "LOCAL_SONG_UNAVAILABLE");
    return result.data;
  };
  const refreshLocalSongCatalog = async () => {
    const catalog = window.__oliviaLocalSongCatalog;
    if (!catalog) return;
    const result = await localSongRequest();
    const imported = result.songs.map((song) => {
      const isAudio=song.media_type === "audio";
      const url = new URL(`/toy/local-songs/media/${song.id}.${isAudio ? "wav" : "mp4"}`, apiBase).href;
      return {
        id: String(song.native_id),
        itemId: String(song.native_id), itemType: 3, name: song.name,
        eventId: String(song.native_id),
        nameKey: "local_" + song.id, styleType: "Local Performance",
        styleTypeDisplayName: t("本地演奏"), performanceType: "Solo", source: "songlist",
        videoUrl: isAudio ? "" : url, mediaUrl: url, coverUrl: "", iconUrl: "", audioUrl: isAudio ? url : "",
        duration: song.duration, videoDuration: song.duration, audioDuration: song.duration,
        videoByTodView: isAudio ? [] : [{url, tod: "TOD12", view: "NI", coverUrl: "", duration: Math.round(song.duration)}], oliviaLocal: true,
      };
    });
    if (window.cefViewQuery && imported.length) {
      const native = (action, data) => new Promise((resolve, fail) => {
        const timer = setTimeout(() => fail(new Error("LOCAL_SONG_NATIVE_TIMEOUT")), 15000);
        window.cefViewQuery({request: JSON.stringify({action, data}),
          onSuccess: (raw) => {
            clearTimeout(timer);
            try { resolve(typeof raw === "string" && raw ? JSON.parse(raw) : raw); }
            catch (error) { fail(error); }
          },
          onFailure: () => { clearTimeout(timer); fail(new Error("LOCAL_SONG_NATIVE_FAILED")); },
        });
      });
      const check = () => native("checkLocalSongs", {songs: imported});
      const status = await check();
      const missing = imported.filter((song) => !status.songs?.some((item) => String(item.songId) === song.id && item.exist));
      if (missing.length) {
        await native("startSongDownload", {songs: missing});
        let ready = false;
        for (let attempt = 0; attempt < 120; attempt++) {
          await new Promise((resolve) => setTimeout(resolve, 500));
          const current = await check();
          if (imported.every((song) => current.songs?.some((item) => String(item.songId) === song.id && item.exist))) { ready = true; break; }
        }
        if (!ready) throw new Error("LOCAL_SONG_NATIVE_CACHE_NOT_READY");
      }
    }
    catalog.songs.value = [...catalog.songs.value.filter((song) => !song.oliviaLocal), ...imported];
    catalog.musicStyles.value = [...catalog.musicStyles.value.filter((style) => style.type !== "Local Performance"),
      {type: "Local Performance", displayName: t("本地演奏")}];
  };
  window.addEventListener("olivia-local-catalog-ready", () => {
    refreshLocalSongCatalog().catch(() => {});
  });
  let localSongImportPending = null;
  const renderLocalSongs = async (panel) => {
    panel.replaceChildren();
    panel.append(text("h3", t("本地演奏"), "text-text-title text-title-m"),
      text("p", t("恢复以前的 MIDI 演奏视频，或导入本地视频到曲库。"), "text-text-secondary"));
    const path = document.createElement("input");
    path.type = "text";
    path.placeholder = t("粘贴视频文件或演奏文件夹的完整路径");
    path.setAttribute("aria-label", t("本地演奏路径"));
    Object.assign(path.style, {width: "100%", padding: "10px", background: "#202123", color: "inherit", border: "1px solid #606164", borderRadius: "8px"});
    const state = text("p", t("支持 MP4、MOV、MKV 等视频；每个原版 midi_* 文件夹恢复主视频。"), "text-text-secondary");
    state.setAttribute("aria-live", "polite");
    const list = stack();
    const reload = async () => {
      const result = await localSongRequest();
      list.replaceChildren();
      for (const song of result.songs) {
        const row = card();
        row.style.background = "#202123";
        const name = document.createElement("input");
        name.value = song.name; name.maxLength = 120;
        name.setAttribute("aria-label", t("曲名"));
        Object.assign(name.style, {background: "transparent", color: "inherit", padding: "8px", border: "1px solid #606164", borderRadius: "8px"});
        const controls = actions();
        controls.append(button(t("播放"), () => {
          let video = row.querySelector("video, audio");
          if (!video) {
            video = document.createElement(song.media_type === "audio" ? "audio" : "video"); video.controls = true;
            video.src = new URL(`/toy/local-songs/media/${song.id}.${song.media_type === "audio" ? "wav" : "mp4"}`, apiBase).href;
            video.style.width = "100%"; row.append(video);
          }
          video.play().catch(() => {});
        }), button(t("保存曲名"), async () => {
          try {
            await localSongRequest("/rename", {id: song.id, name: name.value});
            await refreshLocalSongCatalog(); state.textContent = t("曲名已保存。");
          } catch (_error) { state.textContent = t("曲名保存失败，请重试。"); }
        }), button(t("删除"), async () => {
          if (!await confirmAction(t("从本地曲库删除这段演奏？原始文件会保留。"))) return;
          const video = row.querySelector("video, audio");
          if (video) { video.pause(); video.removeAttribute("src"); video.load(); }
          try {
            await localSongRequest("/delete", {id: song.id});
            await reload(); await refreshLocalSongCatalog(); state.textContent = t("已删除。");
          } catch (_error) { state.textContent = t("删除失败；若正在播放，请停止播放后重试。"); }
        }));
        controls.append(button(t("打开文件位置"), async () => {
          try {
            await localSongRequest("/reveal", {id: song.id});
            state.textContent = t("已在资源管理器中定位文件。");
          } catch (_error) { state.textContent = t("无法打开文件位置，请确认文件仍在本地后重试。"); }
        }));
        row.append(name, text("span", t("{seconds} 秒", {seconds: Math.round(song.duration)})), controls); list.append(row);
      }
      if (!result.songs.length) list.append(text("p", t("还没有导入演奏。")));
    };
    const importButton = button(t("导入到曲库"), async () => {
      if (localSongImportPending) return;
      const value = path.value.trim().replace(/^"|"$/g, "");
      if (!value) { state.textContent = t("请填写文件或文件夹路径。"); return; }
      localSongImportPending = localSongRequest("/import", {path: value});
      await waitForImport();
    });
    const waitForImport = async () => {
      importButton.disabled = true; state.textContent = t("正在导入，必要时会转换视频格式，请稍候……");
      const pending = localSongImportPending;
      try {
        const result = await pending;
        state.textContent = t("已导入 {added} 段，跳过重复 {skipped} 段，失败 {failed} 段。", {added: result.added, skipped: result.skipped, failed: result.failed});
        if (result.errors.length) {
          state.textContent += result.errors.slice(0, 3).map((error) => t("{name}：{code}", {name: error.name, code: error.code})).join(t("；"));
          if (result.errors.length > 3) state.textContent += t("；另有 {count} 项失败。", {count: result.errors.length - 3});
          state.textContent += t(" 请导出诊断包以查看具体原因。");
        }
        await reload(); await refreshLocalSongCatalog();
      } catch (_error) {
        state.textContent = _error.message === "LOCAL_SONG_FFMPEG_UNAVAILABLE"
          ? t("导入已停止：未找到 FFmpeg。请在本地组件中导入新版媒体工具组件，重启后重试。原视频已保留。")
          : t("导入失败（{code}），请检查路径、媒体工具和磁盘空间后重试。", {code: /^[A-Z][A-Z0-9_]{0,95}$/.test(_error.message) ? _error.message : "LOCAL_SONG_UNAVAILABLE"});
      }
      finally { if (localSongImportPending === pending) localSongImportPending = null; importButton.disabled = false; }
    };
    const pickButton = button(t("选择文件夹"), async () => {
      if (!window.cefViewQuery) {
        state.textContent = t("请在上方粘贴文件夹的完整路径。"); return;
      }
      pickButton.disabled = true;
      try {
        const picked = await new Promise((resolve, fail) => window.cefViewQuery({
          request: JSON.stringify({action: "showFileDirectoryPicker", data: {type: "directory", needAvailableSpace: false}}),
          onSuccess: (raw) => {
            try { resolve(typeof raw === "string" ? JSON.parse(raw) : raw); }
            catch (error) { fail(error); }
          },
          onFailure: fail,
        }));
        const selected = picked && (picked.path || picked.dir || picked.folder);
        if (typeof selected === "string" && selected) {
          path.value = selected; state.textContent = t("已选择文件夹，点击导入到曲库开始导入。");
        } else { state.textContent = t("已取消选择。"); }
      } catch (_error) { state.textContent = t("无法打开文件夹选择窗口，请粘贴完整路径。"); }
      finally { pickButton.disabled = false; }
    });
    const importActions = actions(); importActions.append(pickButton, importButton);
    panel.append(path, importActions, state, list,
      text("p", t("本地演奏导入功能参考：芙桃（已授权）。"), "text-text-secondary"));
    try { await reload(); } catch (_error) { state.textContent = t("曲库读取失败，请稍后重试。"); }
    if (localSongImportPending) await waitForImport();
  };

  const openLocalSongs = () => {
    if (document.querySelector('[data-olivia-local-songs-dialog]')) return;
    const backdrop = document.createElement("div");
    backdrop.dataset.oliviaLocalSongsDialog = "";
    Object.assign(backdrop.style, {position: "fixed", inset: "0", zIndex: "2147483000",
      display: "grid", placeItems: "center", background: "rgba(0,0,0,.62)", WebkitAppRegion: "no-drag"});
    const dialog = document.createElement("section");
    dialog.setAttribute("role", "dialog"); dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", t("本地演奏"));
    Object.assign(dialog.style, {width: "min(720px,calc(100vw - 80px))", maxHeight: "85vh",
      overflow: "auto", padding: "28px", borderRadius: "16px", background: "#18191b", color: "#dcd7cf"});
    const close = button(t("关闭"), () => backdrop.remove());
    const header = actions(); header.style.justifyContent = "flex-end"; header.append(close);
    const panel = stack(); dialog.append(header, panel); backdrop.append(dialog);
    backdrop.addEventListener("click", (event) => { if (event.target === backdrop) backdrop.remove(); });
    backdrop.addEventListener("keydown", (event) => { if (event.key === "Escape") backdrop.remove(); });
    document.body.append(backdrop); close.focus(); renderLocalSongs(panel);
  };
  const mountLocalSongEntry = () => {
    if (window.location.hash.split("?")[0] !== "#/studio") {
      document.querySelector('[data-olivia-local-songs-entry]')?.remove(); return;
    }
    if (document.querySelector('[data-olivia-local-songs-entry]')) return;
    const navigation = document.querySelector('[data-olivia-main-navigation]');
    if (!navigation) return;
    const entry = button(t("导入本地演奏"), openLocalSongs);
    entry.dataset.oliviaLocalSongsEntry = "";
    Object.assign(entry.style, {whiteSpace: "nowrap", flexShrink: "0", minHeight: "36px"});
    navigation.append(entry);
  };

  const isSettingsRoute = () => {
    const route = `${window.location.pathname} ${window.location.hash}`;
    return /(?:^|[\/#])settings(?:[\/?#]|$)/i.test(route);
  };

  const removeShell = () => {
    document.querySelector(`[${ROOT_ATTR}]`)?.remove();
  };

  // The lite client's mailbox is the original /collection view. Keep both
  // destinations inside the main window: desktop widgets can be off-screen.
  const WORLD_ROUTE = '#/world';
  const WARDROBE_ROUTE = '#/world/wardrobe';
  const ITEMS_ROUTE = '#/world/items';
  const DIARY_ROUTE = '#/world/diary';
  const CAMERAS_ROUTE = '#/world/cameras';
  const PETS_ROUTE = '#/world/pets';
  const diaryState = {checkedAt: 0, unseen: 0};
  const refreshDiaryBadge = async (force=false) => {
    if(!force&&Date.now()-diaryState.checkedAt<300000)return;
    diaryState.checkedAt=Date.now();
    try{
      const page=await routeRequest('/toy/diary?limit=1');diaryState.unseen=Number(page?.unseen)||0;
      for(const target of document.querySelectorAll?.('[data-diary-badge]')||[]){
        let dot=target.querySelector('[data-diary-unseen]');
        if(diaryState.unseen>0&&!dot){dot=document.createElement('span');dot.setAttribute('data-diary-unseen','');dot.setAttribute('aria-label',t('有新日记'));
          Object.assign(dot.style,{width:'7px',height:'7px',borderRadius:'50%',background:'#e58a7a',marginLeft:'6px',display:'inline-block'});target.append(dot);}
        if(diaryState.unseen===0)dot?.remove();
      }
    }catch(_){/* The badge is optional; navigation must never depend on it. */}
  };
  const mountWorldPage = (page) => {
    page.dataset.oliviaWorldPage='';page.setAttribute('aria-label',t('世界'));
    const style=document.createElement('style');style.textContent=`
      [data-olivia-world-page]{width:100%;height:100%;min-height:0;color:#ded9d1;display:flex;flex-direction:column;gap:24px;-webkit-app-region:no-drag}
      .olivia-world-header{height:40px;display:flex;align-items:center;justify-content:space-between;flex-shrink:0}
      .olivia-world-header h1{font-size:30px;margin:0;font-weight:700}
      [data-world-main]{overflow-y:auto;overflow-x:hidden;background:#191a1c;border-radius:12px;padding:28px 32px;min-height:0;flex:1;display:block;box-sizing:border-box;scrollbar-width:thin}
      [data-world-main] p{line-height:1.7;margin:8px 0}
      [data-world-main] h3{font-size:26px;margin:0}[data-world-main] h4{font-size:21px;margin:0}
      [data-world-main] button{border:1px solid #686a70;border-radius:999px;background:transparent;color:#ded9d1;padding:9px 18px;font:inherit;cursor:pointer}
      [data-world-main] summary{cursor:pointer;line-height:1.7}
      [data-world-main] article{background:transparent!important;padding:12px 0!important}
      .olivia-world-heading{display:flex;justify-content:space-between;align-items:center;gap:16px}
      .olivia-world-columns{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:32px}
      .olivia-world-columns>*{min-width:0;margin-top:0!important}
      .olivia-world-columns>section{align-content:start}
      .olivia-world-aside{border-left:1px solid #383a3e;padding-left:28px;min-width:0}
      .olivia-world-aside>section{margin-top:0!important}
      .olivia-world-heading{font-size:14px;color:#acb0b4}
      .olivia-world-heading button{flex-shrink:0;font-size:13px}
      .olivia-world-overview{padding:22px 0 0}
      .olivia-world-meta{display:flex;align-items:center;flex-wrap:wrap;gap:16px;font-size:13px;color:#acb0b4;margin-top:10px}
      .olivia-world-line,.olivia-world-agenda{display:flex;gap:12px;align-items:center;overflow-wrap:anywhere}
      [data-world-main] svg{width:20px;height:20px;flex-shrink:0;fill:none;stroke:currentColor;stroke-width:1.65;stroke-linecap:round;stroke-linejoin:round}
      .olivia-world-meta svg{width:16px;height:16px}
      .olivia-world-mood{margin-top:22px;display:grid;gap:8px;font-size:15px}
      .olivia-world-concerns{margin:0;padding-left:48px;display:grid;gap:6px;overflow-wrap:anywhere}
      .olivia-world-mood>.olivia-world-line svg{color:#b6c8b0}
      [data-world-main] .olivia-world-muted{color:#acb0b4;font-size:14px}
      [data-world-main] .olivia-world-mood>p{margin:0 0 0 32px}
      .olivia-world-emotion-detail{margin:0 0 8px 32px;font-size:14px}
      .olivia-world-emotion-detail>summary{color:#acb0b4;padding:4px 0}
      .olivia-world-emotion-entry{border-bottom:1px solid #383a3e;padding:14px 0}
      .olivia-world-emotion-entry h5{font-size:15px;margin:0}
      .olivia-world-emotion-entry p,.olivia-world-emotion-entry small{color:#acb0b4}
      .olivia-world-tabs{display:flex;gap:30px;border-bottom:1px solid #383a3e;margin-top:26px}
      [data-world-main] .olivia-world-tabs button{border:0;border-radius:0;padding:12px 0;font-size:15px;color:#acb0b4;border-bottom:2px solid transparent}
      [data-world-main] .olivia-world-tabs button[aria-selected=true]{border-bottom-color:#ded3bf;color:#eee6d9}
      .olivia-world-content{padding:26px 0;overflow-wrap:anywhere}
      [data-world-main] [hidden]{display:none!important}
      .olivia-world-agenda{padding:17px 0;border-bottom:1px solid #383a3e;font-size:15px}
      .olivia-world-agenda-detail>summary{display:list-item;list-style-position:inside;cursor:pointer}
      .olivia-world-agenda-detail>p{padding:0 12px 12px}
      [data-world-main] .olivia-world-status{font-size:12px;color:#acb0b4;border-top:1px solid #383a3e;padding-top:14px;margin-top:0}
      .olivia-world-basis{border-top:1px solid #383a3e;padding:14px 0;font-size:13px;color:#acb0b4}
      [data-world-main] .olivia-world-basis+.olivia-world-status{border:0;padding-top:0}
      [data-world-main] button:disabled{opacity:.5;cursor:wait}
      [data-world-main] button:hover:not(:disabled){background:#ffffff08}
      [data-world-main] button:focus-visible,[data-world-main] summary:focus-visible{outline:2px solid #ded3bf;outline-offset:4px}
      @media(max-width:800px){.olivia-world-columns{gap:20px;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr)}.olivia-world-aside{padding-left:20px}[data-world-main]{padding:20px}[data-world-main] h3{font-size:23px}[data-world-main] h4{font-size:18px}}
      @media(max-width:580px){.olivia-world-columns{grid-template-columns:1fr}.olivia-world-aside{padding:20px 0 0;border-left:0;border-top:1px solid #383a3e}.olivia-world-tabs{gap:20px}.olivia-world-heading{align-items:flex-start}.olivia-world-heading .olivia-world-line{align-items:flex-start}[data-world-main]{padding:18px}.olivia-world-meta{gap:8px}}
    `;
    const header=document.createElement('header');header.className='olivia-world-header';header.append(text('h1',t('世界')));
    // 物品栏 is a main navigation tab (which carries the diary badge); the page adds no second entry.
    setTimeout(()=>void refreshDiaryBadge(true),0);
    const panel=document.createElement('section');panel.dataset.worldMain='';
    page.replaceChildren(style,header,panel);
    panel.append(text('p',t('正在读取林离的生活……')));
    void requestJson(STATUS_PATH).then(payload=>{if(page.isConnected)return renderPrivateWorldPanel(panel,payload.capabilities?.private_world)}).catch(error=>{
      reportDailyLifeFailure(error, 'request', 'companion_status');
      if(page.isConnected)panel.replaceChildren(text('p',t('近况暂时无法读取。')),button(t('重试'),()=>mountWorldPage(page)));
    });
  };
  const installNativeWorldRoute = () => {
    const native=window.__oliviaNativeView;
    if(!native?.router || !native.h)return;
    if(!native.router.hasRoute('olivia-world'))native.router.addRoute({
      path:'/world',name:'olivia-world',component:{
        name:'OliviaWorldView',
        render(){return native.h('main',{class:'mx-full h-full'})},
        mounted(){mountWorldPage(this.$el)},
        beforeUnmount(){this.$el.querySelector('[data-world-main]')?._lifeRequest && (this.$el.querySelector('[data-world-main]')._lifeRequest=null)},
      },
    });
    if(window.location.hash==='#/collection?view=world')native.router.replace('/world');
  };
  // The memory tab of the letters-and-memories window: reads the capability, then draws the panel with the browser
  // (the settings page shows only a launcher for it). `openOriginal(source_id)` leads to the letter tab.
  const mountMemoryTab = async (host, openOriginal) => {
    host.replaceChildren(text('p', t('正在读取……'), 'lm-empty'));
    let capability = {state: 'available'};
    try {
      const payload = await requestJson(STATUS_PATH);
      const capabilities = payload.capabilities && typeof payload.capabilities === 'object' ? payload.capabilities : {};
      capability = capabilities.memory;
    } catch (_error) { /* the browser reports its own read failure */ }
    await renderMemoryPanel(host, capability, {openOriginal});
  };
  // One window for the mailbox's letters and the long-term memories: letters (list, deletion, search of the original
  // text), memories (browser and its management) and recently deleted letters.
  const openLettersAndMemories = async ({tab = 'letters'} = {}) => {
    if (document.querySelector('[data-letter-deletion]')) return;
    const dialog = document.createElement('dialog');
    dialog.setAttribute('data-letter-deletion', '');
    dialog.setAttribute('aria-label', t('信件与记忆'));
    const style = text('style', `
      [data-letter-deletion], [data-letter-confirm] {position:fixed;inset:0;margin:auto;box-sizing:border-box;color:#ede9e1;background:#202124;border:1px solid #48494c;border-radius:16px;padding:0;font:14px/1.6 system-ui,"Microsoft YaHei",sans-serif;color-scheme:dark;max-width:none;max-height:none}
      [data-letter-deletion] {width:min(1000px,calc(100vw - 48px));height:min(740px,calc(100dvh - 64px))}
      [data-letter-deletion]::backdrop, [data-letter-confirm]::backdrop {background:rgb(0 0 0 / 65%)}
      [data-letter-deletion] * {box-sizing:border-box}
      [data-letter-deletion] p, [data-letter-deletion] h2, [data-letter-deletion] h3 {margin:0}
      [data-letter-deletion] h2 {font-size:22px;font-weight:600}
      [data-letter-deletion] button, [data-letter-confirm] button {font:inherit;color:inherit;background:transparent;border:1px solid #66625c;border-radius:999px;padding:7px 16px;cursor:pointer}
      [data-letter-deletion] button:hover, [data-letter-confirm] button:hover {background:#363638}
      [data-letter-deletion] :focus-visible, [data-letter-confirm] :focus-visible {outline:2px solid #e5d6b8;outline-offset:3px}
      [data-letter-deletion] button:disabled {opacity:.45;cursor:default}
      [data-letter-deletion] [hidden] {display:none!important}
      [data-letter-deletion] .text-text-title, [data-letter-deletion] .text-text-body {color:#ede9e1!important}
      [data-letter-deletion] .text-text-secondary {color:#bcb7ad!important}
      [data-letter-deletion] .lm-shell {height:100%;display:flex;flex-direction:column;overflow:hidden;border-radius:inherit}
      [data-letter-deletion] .lm-header {padding:24px 28px 8px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
      [data-letter-deletion] .lm-tabs {display:flex;gap:26px;padding:0 28px;border-bottom:1px solid #414143;flex-shrink:0}
      [data-letter-deletion] button.lm-tab {padding:10px 0 8px;border:0;border-bottom:2px solid transparent;border-radius:0;color:#bcb7ad}
      [data-letter-deletion] button.lm-tab:hover {background:transparent;color:#ede9e1}
      [data-letter-deletion] button.lm-tab[aria-selected="true"] {border-bottom-color:#d8c9ab;color:#ede9e1}
      [data-letter-deletion] .lm-panel {flex:1;min-height:0;display:flex;flex-direction:column}
      [data-letter-deletion] .lm-search {padding:14px 28px 0}
      [data-letter-deletion] .lm-search input {width:100%;height:auto;min-width:0;font:inherit;color:inherit;background:#17181a;border:1px solid #66625c;border-radius:999px;padding:7px 16px}
      [data-letter-deletion] .lm-search input::placeholder {color:#bcb7ad}
      [data-letter-deletion] .lm-source {display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:10px 28px 0;font-size:12px;color:#c5c0b7}
      [data-letter-deletion] .lm-source button {padding:3px 12px;font-size:12px}
      [data-letter-deletion] .lm-notice {padding:8px 28px 14px;color:#c5c0b7;font-size:13px;min-height:40px}
      [data-letter-deletion] .lm-memory {padding:16px 28px 22px;gap:12px;overflow:auto}
      [data-letter-deletion] .lm-memory > [data-olivia-memory-browser] {flex:1}
      [data-letter-deletion] .lm-memory > button {align-self:flex-start}
      [data-letter-deletion] .lm-workspace {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);flex:1;min-height:0;border-top:1px solid #414143}
      [data-letter-deletion] .lm-list, [data-letter-deletion] .lm-preview {overflow:auto;scrollbar-width:thin;scrollbar-color:#68645c transparent;min-height:0}
      [data-letter-deletion] ::-webkit-scrollbar {width:6px}
      [data-letter-deletion] ::-webkit-scrollbar-thumb {background:#68645c;border-radius:6px}
      [data-letter-deletion] .lm-preview {padding:28px;border-left:1px solid #414143;background:#242527;white-space:pre-wrap;overflow-wrap:anywhere}
      [data-letter-deletion] .lm-preview h3 {font-size:17px;margin-bottom:16px}
      [data-letter-deletion] .lm-preview p {line-height:1.9}
      [data-letter-deletion] .lm-preview .lm-note {color:#c5c0b7;font-size:13px;margin-top:20px}
      [data-letter-deletion] .lm-preview button {margin-top:8px}
      [data-letter-deletion] .lm-row {display:flex;gap:12px;align-items:center;padding:12px 20px;border-bottom:1px solid #363739;min-height:78px}
      [data-letter-deletion] .lm-row:has(input:checked), [data-letter-deletion] .lm-row:has([aria-current="true"]) {background:#393931}
      [data-letter-deletion] input[type="checkbox"] {width:18px;height:18px;flex-shrink:0;accent-color:#d8c9ab;cursor:pointer}
      [data-letter-deletion] button.lm-title {padding:0;border:0;border-radius:3px;text-align:left;flex:1;min-width:0}
      [data-letter-deletion] .lm-title strong {display:block;font-weight:500;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}
      [data-letter-deletion] .lm-meta {display:block;color:#bcb7ad;font-size:12px;margin-top:4px}
      [data-letter-deletion] .lm-footer {padding:16px 28px;display:flex;align-items:center;gap:10px;border-top:1px solid #414143;flex-wrap:wrap}
      [data-letter-deletion] .lm-count {flex:1}
      [data-letter-deletion] .lm-danger {color:#ffc5bc;border-color:#9b6f68}
      [data-letter-deletion] .lm-empty {padding:48px 24px;text-align:center;color:#c5c0b7}
      [data-letter-confirm] {width:min(460px,calc(100vw - 32px));padding:28px}
      [data-letter-confirm] h3 {margin:0 0 12px;font-size:20px}
      [data-letter-confirm] p {margin:0 0 24px;color:#d1cbc0}
      [data-letter-confirm] label.lm-diary {display:flex;gap:10px;align-items:center;margin:0 0 6px;color:#ede9e1;cursor:pointer}
      [data-letter-confirm] label.lm-diary input {width:18px;height:18px;margin:0;flex-shrink:0;accent-color:#d8c9ab;cursor:pointer}
      [data-letter-confirm] p.lm-diary-note {margin:0 0 24px;font-size:13px;color:#bcb7ad}
      @media(max-width:640px) {
        [data-letter-deletion] {width:calc(100vw - 24px);height:calc(100dvh - 32px)}
        [data-letter-deletion] .lm-header {padding:16px 16px 6px}
        [data-letter-deletion] .lm-tabs {padding:0 16px;gap:20px}
        [data-letter-deletion] .lm-search {padding:10px 16px 0}
        [data-letter-deletion] .lm-source {padding:8px 16px 0}
        [data-letter-deletion] .lm-notice {padding:6px 16px 10px;min-height:0}
        [data-letter-deletion] .lm-memory {padding:12px 16px 16px}
        [data-letter-deletion] .lm-workspace {grid-template-columns:1fr;grid-template-rows:minmax(120px,1fr) minmax(100px,.65fr)}
        [data-letter-deletion] .lm-preview {border-left:0;border-top:1px solid #414143;padding:16px}
        [data-letter-deletion] .lm-row {padding:10px 16px}
        [data-letter-deletion] .lm-footer {padding:12px 16px}
      }
    `);
    const shell = text('div', ''), header = actions(), tabBar = text('div', ''), lettersPanel = text('div', ''), memoryPanel = text('div', '');
    const searchRow = text('div', ''), sourceBar = text('div', ''), body = text('div', ''), found = text('div', ''), preview = text('section', ''), workspace = text('div', ''), footer = actions();
    shell.className = 'lm-shell'; header.className = 'lm-header'; tabBar.className = 'lm-tabs'; lettersPanel.className = 'lm-panel'; memoryPanel.className = 'lm-panel lm-memory';
    searchRow.className = 'lm-search'; sourceBar.className = 'lm-source'; body.className = 'lm-list'; found.className = 'lm-list'; found.hidden = true;
    preview.className = 'lm-preview'; workspace.className = 'lm-workspace'; footer.className = 'lm-footer';
    tabBar.setAttribute('role', 'tablist'); tabBar.setAttribute('aria-label', t('浏览内容'));
    memoryPanel.hidden = true; sourceBar.hidden = true;
    preview.setAttribute('aria-label', t('信件预览'));
    const notice = text('p', ''), count = text('span', t('已选 0 封'));
    notice.className = 'lm-notice'; count.className = 'lm-count'; notice.setAttribute('role', 'status'); count.setAttribute('aria-live', 'polite');
    // view: the visible tab; recent: the data the letter panel shows (the letter list or the recently deleted ones)
    let view = 'letters', recent = false, loadedRecent = false, memoryMounted = false, busy = false, changed = false, closed = false, generation = 0;
    // The original-text search of the letter tab: `query` and `sourceId` (the letter a memory came from) are its two filters.
    let query = '', sourceId = null, page = 1, pages = 1, foundSummary = '', shown = null, searchGeneration = 0, searchTimer;
    const selected = new Map();
    const entry = document.activeElement;
    const dismiss = () => { if (busy) return; closed = true; confirmHost = null; dialog.close(); dialog.remove(); entry?.focus(); if (changed) window.location.reload(); };
    const close = button(t('关闭'), dismiss), cancel = button(t('取消'), dismiss);
    const previous = button(t('上一页'), () => { page--; void runSearch(); }), next = button(t('下一页'), () => { page++; void runSearch(); }), pageLabel = text('span', '');
    const searching = () => Boolean(query || sourceId);
    const refresh = () => {
      count.textContent = !recent && searching() ? foundSummary : t('已选 {count} 封', {count: selected.size});
      remove.disabled = busy || !selected.size || recent;
      previous.disabled = busy || page <= 1; next.disabled = busy || page >= pages;
    };
    // A nested native dialog stays above the parent's top layer and traps keyboard focus.
    // `diary` ({label}) adds the choice to delete the diary of the letters' day too; its `checked` is read after the answer.
    const confirmDeletion = (message, diary = null) => new Promise(resolve => {
      const prompt = document.createElement('dialog'); prompt.setAttribute('data-letter-confirm', ''); prompt.setAttribute('aria-label', t('确认操作'));
      const previous = document.activeElement;
      const finish = value => { prompt.close(); prompt.remove(); previous?.focus(); resolve(value); };
      const controls = actions(), no = button(t('取消'), () => finish(false)), yes = button(t('确定'), () => finish(true));
      controls.style.justifyContent = 'flex-end'; controls.append(no, yes);
      const body = text('p', message), choice = [];
      if (diary) {
        const row = document.createElement('label'), box = document.createElement('input');
        row.className = 'lm-diary'; box.type = 'checkbox'; box.checked = false; diary.checked = false;
        const kept = t('日记是她自己写的，不会因删信自动改动。'), rewritten = t('当天的日记会删除，并按删信后剩下的内容重新写一篇。');
        const note = text('p', kept, 'lm-diary-note');
        box.addEventListener('change', () => { diary.checked = box.checked; note.textContent = box.checked ? rewritten : kept; });
        row.append(box, text('span', diary.label));
        body.style.marginBottom = '16px';
        choice.push(row, note);
      }
      prompt.append(text('h3', t('确认操作')), body, ...choice, controls); dialog.append(prompt);
      prompt.addEventListener('cancel', event => { event.preventDefault(); event.stopPropagation(); finish(false); });
      prompt.showModal(); no.focus();
    });
    confirmHost = confirmDeletion;
    // The diary she wrote for the day of these letters stays as written unless the user also chooses to have that day
    // deleted and written again. Only when such an entry exists is the choice offered.
    const diaryChoice = async batch => {
      try {
        const found = await routeRequest('/toy/letter/deletion/diary', {letter_ids: [...new Set(batch.map(item => item.letter_id))]}, {confirmed:true});
        if (!(found.days || []).length) return null;
        return {checked: false, label: t('删除当天日记并重新生成')};
      } catch (_) { return null; }
    };
    let asking = false;
    const remove = button(t('删除所选'), async () => {
      if (busy || asking || !selected.size) return;
      const batch = [...selected.values()];
      asking = true; let diary = null, confirmed = false;
      try {
        diary = await diaryChoice(batch);
        confirmed = await confirmDeletion(t('删除所选 {count} 封信后，她关于这封信的记忆也会一并清理。删除你的信会保留未选中的回信；尚未回信的任务会取消。30 天内可在“最近删除”恢复。确定删除吗？', {count: batch.length}), diary);
      } finally { asking = false; }
      if (!confirmed) return;
      await mutate('delete', batch, {withDiary: diary?.checked === true});
    });
    remove.className += ' lm-danger';
    const tabs = {};
    for (const [name, label] of [['letters', t('信件')], ['memory', t('记忆')], ['recent', t('最近删除')]]) {
      const tab = button(label, () => void showTab(name));
      tab.className = 'lm-tab'; tab.setAttribute('role', 'tab'); tab.setAttribute('aria-selected', String(name === 'letters'));
      tabs[name] = tab; tabBar.append(tab);
    }
    const search = document.createElement('input'); search.type = 'search'; search.maxLength = 500;
    search.placeholder = t('搜索全部信件原文'); search.setAttribute('aria-label', search.placeholder);
    searchRow.append(search);
    sourceBar.append(text('span', t('正在查看关联原文')), button(t('显示全部信件'), () => { sourceId = null; page = 1; void applySearch(); }));
    header.append(text('h2', t('信件与记忆')), close);
    footer.append(count, previous, pageLabel, next, cancel, remove); workspace.append(body, found, preview);
    lettersPanel.append(searchRow, sourceBar, notice, workspace, footer);
    shell.append(header, tabBar, lettersPanel, memoryPanel); dialog.append(style, shell);
    document.body.append(dialog); dialog.showModal(); close.focus();
    dialog.addEventListener('cancel', event => { event.preventDefault(); if (!busy) dismiss(); });
    // A deletion locks the header, the tabs and the letter panel; the memory tab keeps its own controls.
    const lock = value => { busy = value; for (const area of [header, tabBar, lettersPanel]) for (const control of area.querySelectorAll('button,input')) control.disabled = value; refresh(); };
    const failure = error => ({
      LETTER_DELETE_LEGACY_RELATIONSHIP_UNSUPPORTED: t('这封旧信的关系记录缺少可重放来源，暂不能安全清理。信件未删除。'),
      LETTER_DELETE_RELATIONSHIP_REPLAY_UNSUPPORTED: t('相关关系记录无法精确重放，暂不能安全重算。信件未删除。'),
      LETTER_DELETE_RESTORE_CONFLICT: t('关联记录在删除后发生了变化，已停止恢复以保护新记录。请保留最近删除中的备份。'),
      LETTER_DELETE_MEMORY_BUSY: t('记忆正在写入，请稍后重试。'),
      LETTER_DELETE_MEMORY_UNAVAILABLE: t('记忆存储暂不可用，请恢复连接后重试。'),
    }[error.message] || t('操作未完成。请查看“最近删除”，重试清理或恢复；备份会保留。'));
    const mutate = async (action, batch, {withDiary = false} = {}) => {
      if (busy) return;
      lock(true); let completed = 0, problem = '';
      try {
        for (const payload of batch) {
          notice.textContent = t('正在处理 {current} / {total}…', {current: completed + 1, total: batch.length});
          // A lost response may still have changed storage; refresh the inbox on exit. The memory tab shows memories
          // that came from these letters, so it reads its list again the next time it is shown.
          changed = true; memoryMounted = false;
          await routeRequest('/toy/letter/deletion/' + action, withDiary ? {...payload, with_diary: true} : payload, {confirmed:true});
          completed++;
        }
      } catch (error) { problem = failure(error); }
      lock(false);
      await load();
      notice.textContent = problem ? t('已完成 {done} / {total}，后续操作已停止。{problem}', {done: completed, total: batch.length, problem}) : action === 'restore' ? t('信件和关联记忆已恢复。') : t('已删除 {count} 封。30 天内可在“最近删除”恢复。', {count: completed});
    };
    const date = value => {
      if (value == null || value === '') return t('日期未知');
      const parsed = new Date(typeof value === 'number' ? value * 1000 : value);
      return Number.isNaN(parsed.getTime()) ? t('日期未知') : parsed.toLocaleDateString(t('zh-CN'));
    };
    async function load() {
      const current = ++generation;
      loadedRecent = recent;
      selected.clear(); refresh(); body.replaceChildren(); preview.replaceChildren(text('p', t('选择一封信，在这里阅读。')));
      notice.textContent = t('正在读取信件…');
      try {
        const payload = recent ? await routeRequest('/toy/letter/deletion/list', {}, {confirmed:true}) : await routeRequest('/toy/letter/list');
        if (closed || current !== generation) return;
        for (const row of (recent ? payload.items : payload.list) || []) {
          if (closed) return;
          const id = row.letter_id || row.letterId;
          const appendParts = (detail, target) => {
          const parts = recent ? [[row.part, row.summary || t('（空）')]] : [['user', detail.origin === 'proactive' ? '' : detail.content], ['reply', detail.reply_text || detail.replyText]];
          for (const [part, value] of parts) {
            if (!value) continue;
            const label = part === 'user' ? t('我的信') : t('她的回信');
            const card = text('div', ''); card.className = 'lm-row';
            const title = button('', () => { preview.replaceChildren(text('h3', label), text('p', value)); }); title.className = 'lm-title';
            title.append(text('strong', recent ? value : value.split('\n')[0] || row.summary || t('（空）')), text('span', recent ? t('{label} · {date} 到期', {label, date: date(row.expires_at)}) : `${label} · ${date(part === 'reply' ? detail.replied_at || detail.repliedAt || row.created_at || row.createdAt : row.created_at || row.createdAt)}`, 'lm-meta'));
            if (!recent) {
              const checkbox = document.createElement('input'); checkbox.type = 'checkbox'; checkbox.disabled = busy;
              checkbox.setAttribute('aria-label', t('选择{label}：{preview}', {label, preview: value.slice(0, 50)}));
              const key = JSON.stringify([id, part]);
              checkbox.addEventListener('change', () => { if (busy) return; if (checkbox.checked) selected.set(key, {letter_id:id, part}); else selected.delete(key); refresh(); });
              card.append(checkbox, title);
            } else {
              const restore = button(t('恢复'), async () => {
                if (busy || !await confirmDeletion(t('将恢复这轮往来中仍在保留期内的已删除信件和关联记忆。如果你的信和她的信都已删除，会一起恢复。确定恢复吗？'))) return;
                await mutate('restore', [{id:row.id}]);
              });
              card.append(title, restore);
              if (row.status === 'prepared') card.append(button(t('继续清理'), async () => {
                if (busy || !await confirmDeletion(t('继续清理这封信和关联记忆？30 天内可在“最近删除”恢复。'))) return;
                await mutate('delete', [{letter_id:id, part:row.part}]);
              }));
            }
            target.append(card);
          }
          };
          if (recent) { appendParts(row, body); continue; }
          const group = text('div', ''), card = text('div', ''); card.className = 'lm-row';
          const open = button('', async () => {
            if (busy || open.disabled) return;
            open.disabled = true;
            try {
              // Detail marks a reply read; fetch only after an explicit preview action.
              const detail = await routeRequest('/toy/letter/detail?' + new URLSearchParams({letter_id:id}));
              if (closed || current !== generation) return;
              group.replaceChildren(); appendParts(detail, group);
              const visible = detail.origin === 'proactive' ? detail.reply_text || detail.replyText : detail.content || detail.reply_text || detail.replyText;
              preview.replaceChildren(text('h3', t('信件预览')), text('p', visible || t('这轮已没有可管理的信件。')));
              if (!group.children.length) group.append(text('p', t('这轮已没有可管理的信件。'), 'lm-empty'));
              group.querySelector('button')?.focus();
            } catch (_) { if (!closed && current === generation) notice.textContent = t('这轮信件读取失败，请点击标题重试。'); }
            finally { open.disabled = false; }
          });
          open.className = 'lm-title';
          open.append(text('strong', row.summary || t('（空）')), text('span', t('{kind} · {date} · 查看并选择', {kind: row.origin === 'proactive' ? t('她的来信') : t('我的信 / 她的回信'), date: date(row.created_at || row.createdAt)}), 'lm-meta'));
          card.append(open); group.append(card); body.append(group);
        }
        if (!body.children.length) body.append(text('p', recent ? t('最近没有删除的信件。') : t('信箱里还没有信件。'), 'lm-empty'));
        notice.textContent = listHint();
      } catch (_) { if (!closed && current === generation) { body.replaceChildren(text('p', t('信箱读取失败，请关闭后重试。'), 'lm-empty')); notice.textContent = t('暂时无法读取完整列表。'); } }
      finally { if (!closed && current === generation) lock(false); }
    }
    const listHint = () => recent ? t('保留 30 天。恢复时，同一轮已删除的信件和关联记忆会一起还原。') : t('点击标题展开，分别勾选我的信或她的回信。删除我的信会保留未选中的回信。');
    // Letter list or search results: the footer shows the selection and its deletion, or the paging of the results.
    const syncMode = () => {
      const searchMode = !recent && searching();
      body.hidden = searchMode; found.hidden = !searchMode; searchRow.hidden = recent; sourceBar.hidden = !(searchMode && sourceId);
      for (const control of [previous, pageLabel, next]) control.hidden = !searchMode;
      cancel.hidden = searchMode; remove.hidden = searchMode;
      refresh();
    };
    const readOriginal = row => {
      const key = row.source_id + ':' + row.speaker;
      shown = key;
      for (const item of found.querySelectorAll('button')) item.setAttribute('aria-current', String(item.getAttribute('data-key') === key));
      preview.replaceChildren(text('h3', row.speaker === 'user' ? t('我的信') : t('她的回信')), text('p', row.text));
      if (!row.excerpt) return;
      preview.append(text('p', t('当前为原文节选。'), 'lm-note'), button(t('读取完整原文'), async () => {
        const current = searchGeneration;
        try {
          const payload = await requestJson(MEMORY_PATH, {browse: 1, collection: 'originals', source_id: row.source_id, full: 1, limit: 20});
          if (closed || current !== searchGeneration || shown !== key) return;
          const full = payload.originals?.find(item => item.source_id === row.source_id && item.speaker === row.speaker);
          if (full) readOriginal(full); else notice.textContent = t('这段原文已不可用，可刷新列表。');
        } catch (_) { if (!closed && current === searchGeneration) notice.textContent = t('完整原文读取失败，可稍后重试。'); }
      }));
    };
    async function runSearch() {
      const current = ++searchGeneration;
      syncMode();
      found.replaceChildren(); shown = null; pageLabel.textContent = '';
      preview.replaceChildren(text('p', t('选择一封信，在这里阅读。')));
      notice.textContent = t('搜索结果仅供阅读。回到完整的信件列表后，可勾选并删除。');
      foundSummary = t('正在读取信件…'); refresh();
      try {
        const payload = await requestJson(MEMORY_PATH, {browse: 1, collection: 'originals', query, source_id: sourceId, page, limit: 20});
        if (closed || current !== searchGeneration) return;
        const rows = payload.originals || [];
        const total = Number.isInteger(payload.total) ? payload.total : rows.length;
        pages = Math.max(1, Math.ceil(total / 20)); page = payload.page || 1;
        foundSummary = query ? t('找到 {total} 条匹配结果', {total}) : t('共 {total} 条原文', {total});
        pageLabel.textContent = t('第 {page} / {pages} 页', {page, pages});
        for (const row of rows) {
          const label = row.speaker === 'user' ? t('我的信') : t('她的回信');
          const card = text('div', ''); card.className = 'lm-row';
          const title = button('', () => readOriginal(row)); title.className = 'lm-title'; title.setAttribute('data-key', row.source_id + ':' + row.speaker);
          title.append(text('strong', row.text.split('\n')[0] || t('（空）')), text('span', `${label} · ${date(row.created_at)}`, 'lm-meta'));
          card.append(title); found.append(card);
        }
        if (rows.length) readOriginal(rows[0]);
        else found.append(text('p', query ? t('没有匹配的信件，请尝试其他关键词。') : t('没有找到关联原文。这条记忆可能来自手动添加或更正。'), 'lm-empty'));
      } catch (_) {
        if (closed || current !== searchGeneration) return;
        found.replaceChildren(text('p', t('搜索暂时不可用，请稍后重试。'), 'lm-empty'));
        foundSummary = ''; pages = 1;
      }
      refresh();
    }
    const applySearch = async () => {
      if (searching()) { await runSearch(); return; }
      searchGeneration++; syncMode();
      notice.textContent = listHint(); preview.replaceChildren(text('p', t('选择一封信，在这里阅读。')));
    };
    search.addEventListener('input', () => {
      window.clearTimeout(searchTimer); searchGeneration++;
      query = search.value.trim(); sourceId = null; page = 1;
      searchTimer = window.setTimeout(applySearch, 250);
    });
    search.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); window.clearTimeout(searchTimer); void applySearch(); } });
    async function showTab(name) {
      if (busy || name === view) return;
      view = name; recent = name === 'recent';
      for (const [key, tab] of Object.entries(tabs)) tab.setAttribute('aria-selected', String(key === name));
      lettersPanel.hidden = name === 'memory'; memoryPanel.hidden = name !== 'memory';
      if (name === 'memory') {
        if (!memoryMounted) { memoryMounted = true; void mountMemoryTab(memoryPanel, openLetter); }
        return;
      }
      const reload = recent !== loadedRecent;
      if (reload) await load();
      syncMode();
      if (reload && !recent && searching()) await runSearch();
    }
    // A memory's 'view linked original': the letter tab, showing the letter the memory came from.
    const openLetter = async source => {
      window.clearTimeout(searchTimer);
      search.value = ''; query = ''; sourceId = source; page = 1;
      await showTab('letters');
      await runSearch();
    };
    syncMode();
    if (tab === 'memory') void showTab('memory');
    await load();
  };
  const mountMainNavigation = () => {
    const route = window.location.hash.split("?")[0];
    const world=route===WORLD_ROUTE||route.startsWith(WORLD_ROUTE+'/');
    let nav = document.querySelector("[data-olivia-main-navigation]");
    if (route !== "#/studio" && route !== "#/collection" && !world) {
      nav?.remove();
      return;
    }
    if (!nav) {
      nav = document.createElement("nav");
      nav.setAttribute("data-olivia-main-navigation", "");
      nav.setAttribute("aria-label", t("主导航"));
      Object.assign(nav.style, {
        position: "fixed", top: "60px", left: "120px", zIndex: "20",
        display: "flex", gap: "8px", WebkitAppRegion: "no-drag",
      });
      for (const [label, href] of [[t("信箱"), "#/collection"], [t("世界"), WORLD_ROUTE], [t("物品栏"), ITEMS_ROUTE], [t("曲库"), "#/studio"]]) {
        const link = text("a", label, "text-body-m");
        link.href = href;
        if (href === ITEMS_ROUTE) link.setAttribute("data-diary-badge", "");
        link.addEventListener('click',event=>{
          if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
          const router=window.__oliviaNativeView?.router;if(!router)return;
          event.preventDefault();void router.push(href.slice(1));
        });
        Object.assign(link.style, {
          display: "inline-flex", alignItems: "center", minHeight: "36px",
          padding: "0 16px", borderRadius: "18px", border: "1px solid #6b7280",
          textDecoration: "none", whiteSpace: "nowrap", pointerEvents: "auto",
          WebkitAppRegion: "no-drag",
        });
        nav.append(link);
      }
      document.body.append(nav);
    }
    let deletion = nav.querySelector('[data-letter-deletion-entry]');
    if (route === '#/collection' && !deletion) {
      deletion = button(t('信件与记忆'), () => openLettersAndMemories()); deletion.setAttribute('data-letter-deletion-entry', ''); nav.append(deletion);
    } else if (route !== '#/collection') deletion?.remove();
    // A longer sub-page title (拍摄设备) would sit under the fixed navigation. The native mailbox and music pages
    // have a title in the same place; in English it is wider ("Mailbox"), so it is measured as well.
    const nativeTitle=()=>{
      if(world||typeof document.elementsFromPoint!=='function'||typeof document.createRange!=='function')return null;
      try{
        return document.elementsFromPoint(24,78).find(node=>!node.closest('[data-olivia-main-navigation]')
          &&node.textContent.trim().length>0&&node.textContent.trim().length<=40&&node.getBoundingClientRect().height<=80)||null;
      }catch(_){return null}
    };
    const title=world&&route!==WORLD_ROUTE?document.querySelector('main header h1'):nativeTitle();
    const titleText=title&&document.createRange();titleText?.selectNodeContents(title);
    const measured=titleText?Math.ceil(titleText.getBoundingClientRect().right)+16:0;
    const titleEnd=measured<=480?measured:0;
    nav.style.left=Math.max(120,titleEnd)+'px';
    if(world)void refreshDiaryBadge();
    for (const link of nav.querySelectorAll("a")) {
      const current = route===WORLD_ROUTE ? WORLD_ROUTE : world ? ITEMS_ROUTE : route;
      const active = link.getAttribute("href") === current;
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
      link.style.color = active ? "#111827" : "#d1d5db";
      link.style.background = active ? "#d9d2c8" : "#17181a";
    }
  };

  const finishInitialSetup = async (skipped) => {
    if (!skipped) {
      const memory = await requestCapability(MEM0_CAPABILITY_PATH);
      if (memory.state !== "ready") {
        throw Object.assign(new Error(t("请先导入记忆包，等待准备完成。")), {code: "SETUP_MEMORY_REQUIRED"});
      }
      const current = await requestJson(STATUS_PATH);
      if (capabilityState(current.capabilities?.memory) !== "available") {
        throw Object.assign(new Error(t("记忆包已安装，正在准备记忆服务。请稍候再点开始使用。")), {code: "LLM_SETUP_MEMORY_PREPARING"});
      }
    }
    await requestSetup(SETUP_COMPLETE_PATH, { skipped });
    window.location.hash = "#/collection";
  };

  // `memoryReady` (initial wizard only): the bundled memory pack is already
  // installed, so the wizard starts on the connection tab instead of the import.
  const openDialog = (initialMode = false, initialPanel = "llm", memoryReady = false) => {
    document.querySelector(`[${DIALOG_ATTR}]`)?.remove();

    const backdrop = document.createElement("div");
    backdrop.setAttribute(DIALOG_ATTR, "");
    backdrop.style.position = "fixed";
    backdrop.style.inset = "0";
    backdrop.style.zIndex = "2147483000";
    backdrop.style.display = "grid";
    backdrop.style.placeItems = "center";
    backdrop.style.padding = "40px";
    backdrop.style.background = "rgba(0, 0, 0, 0.62)";
    backdrop.style.pointerEvents = "auto";
    backdrop.style.webkitAppRegion = "no-drag";

    const dialog = document.createElement("section");
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "olivia-companion-dialog-title");
    dialog.style.width = "min(820px, calc(100vw - 80px))";
    dialog.style.maxHeight = "calc(100vh - 80px)";
    dialog.style.overflow = "auto";
    dialog.style.borderRadius = "16px";
    dialog.style.padding = "28px";
    dialog.style.backgroundColor = "#18191c";
    dialog.style.boxShadow = "0 24px 80px rgba(0, 0, 0, 0.45)";
    dialog.style.color = "#f9fafb";
    dialog.style.colorScheme = "dark";
    dialog.style.pointerEvents = "auto";
    dialog.style.webkitAppRegion = "no-drag";

    const theme = document.createElement("style");
    theme.textContent = `
      [${DIALOG_ATTR}] [role="dialog"] .text-text-title,
      [${DIALOG_ATTR}] [role="dialog"] .text-text-body {
        color: #f9fafb !important;
      }
      [${DIALOG_ATTR}] [role="dialog"] .text-text-secondary {
        color: #cbd5e1 !important;
      }
      [${DIALOG_ATTR}] [role="dialog"] button,
      [${DIALOG_ATTR}] [role="dialog"] select,
      [${DIALOG_ATTR}] [role="dialog"] input,
      [${DIALOG_ATTR}] [role="dialog"] textarea {
        color: #f9fafb !important;
        background-color: #111827 !important;
        border-color: #6b7280 !important;
        color-scheme: dark !important;
      }
      [${DIALOG_ATTR}] [role="dialog"] button,
      [${DIALOG_ATTR}] [role="dialog"] select,
      [${DIALOG_ATTR}] [role="dialog"] input,
      [${DIALOG_ATTR}] [role="dialog"] textarea {
        -webkit-app-region: no-drag !important;
        pointer-events: auto !important;
      }
      [${DIALOG_ATTR}] [role="dialog"] option {
        color: #f9fafb !important;
        background-color: #111827 !important;
      }
      [${DIALOG_ATTR}] [role="tab"][aria-selected="true"] {
        color: #ffffff !important;
        background-color: #374151 !important;
        border-color: #93c5fd !important;
      }
      [${DIALOG_ATTR}] [role="tab"][aria-selected="false"] {
        color: #cbd5e1 !important;
        background-color: #111827 !important;
        border-color: #6b7280 !important;
      }
    `;

    const header = document.createElement("div");
    header.style.display = "flex";
    header.style.alignItems = "center";
    header.style.justifyContent = "space-between";
    header.style.gap = "24px";

    const serviceMode = initialPanel === "relay";
    const heading = text("h2", serviceMode ? t("账户") : initialMode ? t("欢迎使用 Olivia") : t("长期记忆"), "text-text-title text-headline-m");
    heading.id = "olivia-companion-dialog-title";
    heading.style.margin = "0";
    const dismiss = () => {
      backdrop.remove();
      void refreshVideoReplySetting();
    };
    const close = button(initialMode ? t("稍后设置") : t("关闭"), async () => {
      if (initialMode) {
        try {
          await finishInitialSetup(true);
        } catch (_error) {
          return;
        }
      }
      dismiss();
    });
    header.append(heading, close);

    if (serviceMode) {
      const content = document.createElement("div");
      content.style.marginTop = "24px";
      {
        dialog.setAttribute("data-olivia-relay-dialog", "");
        theme.textContent += `
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] p { margin:0; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] [hidden] { display:none !important; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] h3 { margin:0; font-size:16px;line-height:24px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] button { border-radius:10px !important; min-height:40px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] input,[data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] select { border-radius:10px !important; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] button:focus-visible { outline:2px solid #ddd2bd;outline-offset:3px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] button:hover:not(:disabled) { filter:brightness(1.2); }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-primary-action { background:#ded3bd !important;color:#202126 !important;border-color:#ded3bd !important; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-key { display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px 16px;align-items:end;padding:20px;background:#23252a;border-radius:12px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-key > p { grid-column:1/-1;font-size:12px;color:#b9bcc4; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-summary { display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:end;gap:12px 16px;padding:20px;background:#23252a;border-radius:12px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-balance-value { font-size:32px;line-height:40px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-summary-actions { display:flex;gap:10px;flex-wrap:wrap; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-topup { display:grid;gap:12px;padding:16px 20px;border:1px solid #383b42;border-radius:12px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-tabs { display:flex;gap:24px;border-bottom:1px solid #383b42;margin-top:4px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-statement-row { display:flex;justify-content:space-between;align-items:center;gap:16px;padding:10px 0;border-bottom:1px solid #2c2e33; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-statement-name { display:grid;gap:2px;min-width:0;overflow-wrap:anywhere; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-statement-amount { font-variant-numeric:tabular-nums;white-space:nowrap; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-quiet-action { background:transparent !important;border:0 !important;color:#b9bcc4 !important;padding:6px 0 !important;min-height:0 !important;justify-self:start; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-model-routes > summary { cursor:pointer;color:#cfd2d8;padding:8px 0; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-model-about { font-size:13px;line-height:1.65;padding:4px 0 0; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-metric-label { font-size:12px;color:#b9bcc4;margin-bottom:8px; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-metric-value { font-size:24px;line-height:32px;font-weight:600;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;color:#f1ece2; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] [aria-pressed] { background:transparent !important;border:0 !important;border-radius:0 !important;border-bottom:2px solid transparent !important;padding:10px 4px !important; }
          [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] [aria-pressed="true"] { border-bottom-color:#ded3bd !important;color:#f1ece2 !important; }
          @media(max-width:700px) {
            [data-olivia-relay-models] .olivia-model-row { grid-template-columns:20px minmax(0,1fr) !important;gap:4px 12px !important; }
            [data-olivia-relay-models] .olivia-model-multipliers { grid-column:2; }
            [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-key { grid-template-columns:minmax(0,1fr); }
            [data-olivia-companion-settings-dialog] [data-olivia-relay-dialog] .olivia-account-summary { grid-template-columns:minmax(0,1fr); }
          }
        `;
        dialog.style.height = "min(800px, calc(100vh - 80px))";
        dialog.style.boxSizing = "border-box";
        dialog.style.display = "flex";
        dialog.style.flexDirection = "column";
        dialog.style.overflow = "hidden";
        header.style.flexShrink = "0";
        content.style.cssText = "display:grid;grid-template-rows:minmax(0,1fr);min-height:0;flex:1;margin-top:24px";
        const viewport = document.createElement("div");
        viewport.style.cssText = "min-height:0;overflow-y:auto;overflow-x:hidden;scrollbar-gutter:stable;padding-right:12px";
        // One account page: key, balance and the unified statement for replies and
        // media. Connecting or replacing a key is folded underneath.
        const account = document.createElement("section");
        const connection = document.createElement("details");
        connection.className = "olivia-account-connection";
        connection.style.cssText = "padding-top:4px";
        const connectionBody = document.createElement("section");
        connectionBody.style.cssText = "display:grid;gap:14px;min-width:0;margin-top:16px";
        const connectionTitle = text("summary", t("已有 Key？在这里导入或更换"));
        connectionTitle.style.cssText = "cursor:pointer;color:#b9bcc4";
        connection.append(connectionTitle, connectionBody);
        viewport.append(account);
        content.append(viewport);
        void renderLlmSetupPanel(connectionBody, false, {offerClaim: false});
        mountRelayAccount(account, connection);
      }
      dialog.append(header, content);
      backdrop.append(theme, dialog);
      const opener = document.activeElement;
      close.addEventListener("click", () => { opener?.focus(); void refreshAccountEntry(); });
      backdrop.addEventListener("keydown", event => {
        if (event.key === "Escape") { dismiss(); opener?.focus(); void refreshAccountEntry(); }
        if (event.key === "Tab") {
          const items = Array.from(dialog.querySelectorAll('button,input,select,textarea,a[href]')).filter(item => !item.disabled && !item.hidden && item.getClientRects().length);
          const first = items[0], last = items[items.length - 1];
          if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
          else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
        }
      });
      document.body.append(backdrop);
      close.focus();
      return;
    }

    const status = text(
      "p",
      t("正在连接本机陪伴服务……"),
      "text-text-secondary text-body-m font-regular"
    );
    status.setAttribute("aria-live", "polite");
    status.style.margin = "20px 0";

    const tabs = document.createElement("div");
    tabs.setAttribute("role", "tablist");
    tabs.style.display = "flex";
    tabs.style.gap = "12px";
    tabs.style.marginBottom = "18px";

    const panels = document.createElement("div");
    const panelNodes = {};
    const definitions = initialMode
      ? [
          { id: "capability", label: t("1 · 导入记忆包"), key: "capability" },
          { id: "llm", label: t("2 · 连接回信服务"), key: "llm" },
        ]
      : [
          { id: "memory", label: t("长期记忆"), key: "memory" },
        ];

    // A single panel needs no tab row.
    if (definitions.length === 1) tabs.hidden = true;
    const showPanel = (id) => {
      for (const tab of tabs.querySelectorAll('[role="tab"]')) {
        const active = tab.dataset.panelId === id;
        tab.setAttribute("aria-selected", active ? "true" : "false");
      }
      for (const panel of panels.querySelectorAll('[role="tabpanel"]')) {
        const active = panel.dataset.panelId === id;
        panel.hidden = !active;
        panel.style.display = active ? "grid" : "none";
      }
    };

    for (const definition of definitions) {
      const tab = button(definition.label, () => showPanel(definition.id));
      tab.setAttribute("role", "tab");
      tab.dataset.panelId = definition.id;
      tab.setAttribute("aria-controls", `olivia-companion-panel-${definition.id}`);
      tabs.append(tab);

      const panel = document.createElement("section");
      panel.id = `olivia-companion-panel-${definition.id}`;
      panel.dataset.panelId = definition.id;
      panel.dataset.oliviaCompanionPanel = definition.id;
      panel.setAttribute("role", "tabpanel");
      panel.style.padding = "18px";
      panel.style.borderRadius = "12px";
      panel.style.background = "#202228";
      panel.style.display = "grid";
      panel.style.gap = "14px";
      panel.append(
        text("h3", definition.label, "text-text-title text-title-m"),
        text("p", t("正在读取……"), "text-text-secondary text-body-m font-regular")
      );
      panelNodes[definition.key] = panel;
      panels.append(panel);
    }

    const localVersion = text("p", t("本地补丁版本：正在读取……"), "text-text-secondary text-body-m font-regular");
    requestJson("/toy/updates/local/status").then((value) => {
      localVersion.textContent = typeof value.version === "string"
        ? t("本地补丁版本：{version}（当前运行）", {version: value.version})
        : t("本地补丁版本：基础安装版");
    }).catch(() => { localVersion.textContent = t("本地补丁版本：暂时无法读取"); });
    dialog.append(header, localVersion, status, tabs, panels);
    if (!initialMode) {
      // This page is a status page with one button; the browser itself is in the letters-and-memories window.
      dialog.setAttribute("data-olivia-memory-dialog", "");
      localVersion.style.cssText = "font-size:12px;color:#b3b5b8;margin:8px 0 12px";
      status.style.cssText = "font-size:12px;margin:0 0 12px";
      status.setAttribute("data-memory-dialog-status", "");
      theme.textContent += `
        [data-olivia-memory-dialog] [data-memory-dialog-status][data-state="available"]{display:none!important}
        [data-olivia-memory-dialog] [hidden]{display:none!important}
      `;
    }
    if (initialMode) {
      const finishActions = actions();
      finishActions.style.marginTop = "18px";
      const finish = button(t("开始使用"), async () => {
        setButtonsBusy([finish], true);
        setDiagnosticDetails(status, []);
        try {
          await finishInitialSetup(false);
          backdrop.remove();
        } catch (_error) {
          const code = _error && _error.code;
          setDiagnosticDetails(status, code || "SETUP_CONNECTION_UNAVAILABLE");
          if (["SETUP_MEMORY_REQUIRED", "LLM_SETUP_MEMORY_PREPARING"].includes(code)) {
            status.textContent = _error.message;
            showPanel("capability");
          } else if (code === "LLM_SETUP_KEY_REQUIRED") {
            status.textContent = t("请填写回信服务 Key，测试连接并保存，然后开始使用。");
            showPanel("llm");
          } else {
            status.textContent = t("还未确认准备完成。请检查服务连接后重试，你已保存的设置会保留。");
          }
          setButtonsBusy([finish], false);
        }
      });
      finishActions.append(finish);
      dialog.append(finishActions);
    }
    backdrop.append(theme, dialog);
    backdrop.addEventListener("click", (event) => {
      // Import progress must not disappear because of an accidental outside click.
      if (event.target === backdrop) event.preventDefault();
    });
    backdrop.addEventListener("keydown", (event) => {
      if (!initialMode && event.key === "Escape") {
        dismiss();
      }
    });
    document.body.append(backdrop);
    showPanel(initialMode ? (memoryReady ? "llm" : "capability") : definitions.some(item => item.id === initialPanel) ? initialPanel : definitions[0].id);
    close.focus();
    loadDialogData(status, panelNodes, initialMode);
  };

  const findSettingsContainer = () => {
    for (const main of document.querySelectorAll("main")) {
      const sections = main.querySelectorAll(".tp-settings-item");
      if (sections.length) {
        return sections[sections.length - 1].parentElement;
      }
    }
    return null;
  };

  const REPLY_ROUTE_LABELS = {
    voice_reply: t("说话"),
    singing_video: t("唱歌"),
    voice_song_video: t("说话＋唱歌"),
  };
  // Writes the user starts from a button carry the companion confirmation the local server requires.
  const routeRequest = async (path, body, {confirmed = false} = {}) => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 330000);
    try {
      const response = await fetch(new URL(path, apiBase), {
        method: body ? "POST" : "GET", cache: "no-store", credentials: "omit",
        headers: { "Content-Type": "application/json", "Accept": "application/json", ...(confirmed ? {[CONFIRM_HEADER]: CONFIRM_VALUE} : {}) },
        ...(body ? { body: JSON.stringify(body) } : {}), signal: controller.signal,
      });
      const payload = await response.json();
      if (!response.ok || payload.code !== 0) throw new Error(payload.data?.error_code || t("设置读取失败，请重试"));
      return payload.data;
    } finally { window.clearTimeout(timeout); }
  };
  const confirmReplyRoute = (route, ready, video = false, readiness = {}) => new Promise((resolve) => {
    const cloudUnavailable = !ready && readiness.backend === 'remote';
    const cloudMessages = {
      GPU_NOT_CONFIGURED: t('请先连接 Olivia 账户。'),
      GPU_TLS_FAILED: t('无法验证云端证书，请检查系统时间和网络。'),
      GPU_CONNECTION_TIMEOUT: t('云端检查超时，请稍后重试。'),
      GPU_CONNECT_FAILED: t('无法连接云端服务，请检查网络后重试。'),
      GPU_CONNECTION_FAILED: t('云端连接中断，请重试。'),
      GPU_AUTH_FAILED: t('云端认证失败，请检查 Olivia 账户。'),
      GPU_RESPONSE_INVALID: t('云端返回异常，请重试。'),
      GPU_QUEUE_FULL: t('云端繁忙，请稍后重试。'),
      GPU_CAPABILITY_UNAVAILABLE: t('云端当前未提供所需生成能力，请稍后重试。'),
    };
    const dialog = document.createElement("dialog");
    dialog.setAttribute("aria-label", t("确认回信形式"));
    dialog.setAttribute("data-olivia-route-confirm", "");
    dialog.style.cssText = "position:fixed;inset:0;margin:auto;background:#191a1c;color:#ded9d1;border:1px solid #66696f;border-radius:16px;padding:28px;max-width:480px;max-height:calc(100% - 48px);overflow:auto;width:calc(100% - 48px);box-sizing:border-box;font-family:inherit;";
    const title = text("h3", ready ? t("本次开启回信形式？") : cloudUnavailable ? t("云端生成暂不可用") : t("需要准备回信组件"), "text-title-m");
    title.style.marginBottom = "12px";
    const explanation = text("p", ready
      ? t("这封信请求了{route}，但你已关闭该形式。可以仅为这封信开启，长期设置保持不变。", {route: video ? t("{route}视频", {route: REPLY_ROUTE_LABELS[route]}) : REPLY_ROUTE_LABELS[route]})
      : cloudUnavailable
        ? t("{message}（{code}）信件尚未寄出，草稿已保留。", {message: cloudMessages[readiness.error_code] || t('云端能力检查失败，请稍后重试。'), code: Object.hasOwn(cloudMessages, readiness.error_code) ? readiness.error_code : 'GPU_REQUEST_FAILED'})
        : t("这封信请求了{route}，当前缺少所需组件。请先在本地组件中准备好，再发送。", {route: REPLY_ROUTE_LABELS[route]}), "text-body-m font-regular");
    explanation.style.cssText = "margin-bottom:20px;line-height:1.7;";
    const shade = document.createElement("style");
    shade.textContent = "dialog[data-olivia-route-confirm]::backdrop{background:rgba(0,0,0,.6)}";
    dialog.append(shade, title, explanation);
    const previous = document.activeElement;
    const finish = (accepted) => { dialog.close(); dialog.remove(); previous?.focus(); resolve(accepted); };
    const controls = actions();
    controls.append(button(t("返回修改"), () => finish(false)));
    if (cloudUnavailable) controls.append(button(t("重新检查"), () => finish('retry')));
    if (ready) controls.append(button(t("仅本次开启并发送"), () => finish(true)));
    dialog.append(controls);
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); finish(false); });
    document.body.append(dialog); dialog.showModal();
  });
  const composerCovers = new WeakMap();
  let coverComposer = null;
  let activeComposerView = null;
  const composerStore = {
    initialized: false,
    mode: 'letter',
    musicMode: 'original',
    draft: '',
    material: null,
    busy: false,
    output: 'audio',
    originalOutput: 'audio',
    originalIntent: '',
    originalMusicDraft: null,
    coverLyrics: '',
    coverArrangement: '',
    lyricsOnServer: false,
    coverStatus: '',
    coverFile: null,
    objectUrl: null,
    images: [],
    imagesBusy: 0,
    uploadSeq: 0,
    sendSeq: 0,
  };
  const revokeCoverObjectUrl = () => {
    if (composerStore.objectUrl) {
      try { URL.revokeObjectURL(composerStore.objectUrl); } catch (_) {}
      composerStore.objectUrl = null;
    }
  };
  const hasUnsentCoverDraft = () => Boolean(
    composerStore.material
    || composerStore.busy
    || composerStore.coverLyrics.trim()
    || composerStore.coverArrangement.trim()
    || composerStore.output !== 'audio'
  );
  const hasUnsentOriginalDraft = () => Boolean(
    composerStore.originalIntent.trim()
    || (composerStore.originalOutput || 'audio') !== 'audio'
    || composerStore.originalMusicDraft !== null
  );
  const captureSendSnapshot = (sentMode, content, material) => {
    activeComposerView?.capture();
    return {
      id: ++composerStore.sendSeq,
      mode: sentMode,
      content,
      uploadSeq: composerStore.uploadSeq,
      coverSourceId: sentMode === 'cover' ? (material.cover_source_id || null) : null,
      coverLyrics: sentMode === 'cover' ? (material.cover_lyrics ?? '') : '',
      coverArrangement: sentMode === 'cover' ? composerStore.coverArrangement : '',
      coverOutput: sentMode === 'cover' ? (material.cover_output || 'audio') : 'audio',
      originalIntent: sentMode === 'original' ? composerStore.originalIntent : '',
      originalOutput: sentMode === 'original' ? (material.original_output || 'audio') : 'audio',
      originalMusicDraft: sentMode === 'original' ? JSON.stringify(composerStore.originalMusicDraft ?? null) : null,
      imageIds: sentMode === 'letter' && Array.isArray(material.image_ids) ? material.image_ids.slice() : [],
      priorDraft: composerStore.draft,
      priorImageIds: sentMode !== 'letter' ? composerStore.images.map(item => item.image_id) : [],
    };
  };
  const clearSentBySnapshot = (snapshot) => {
    if (!snapshot) return;
    activeComposerView?.capture();
    let coverCleared = false;
    let originalCleared = false;
    let picturesCleared = false;
    let returnToLetter = false;
    if (snapshot.mode === 'cover') {
      const sameSong = Boolean(snapshot.coverSourceId)
        && composerStore.material?.cover_source_id === snapshot.coverSourceId
        && composerStore.uploadSeq === snapshot.uploadSeq;
      if (sameSong) {
        composerStore.uploadSeq++;
        composerStore.busy = false;
        composerStore.material = null;
        composerStore.lyricsOnServer = false;
        composerStore.coverStatus = '';
        composerStore.coverFile = null;
        revokeCoverObjectUrl();
        if (composerStore.coverLyrics === snapshot.coverLyrics) composerStore.coverLyrics = '';
        if (composerStore.coverArrangement === snapshot.coverArrangement) composerStore.coverArrangement = '';
        if (composerStore.output === snapshot.coverOutput) composerStore.output = 'audio';
        coverCleared = true;
      }
      if (composerStore.mode !== 'letter') {
        if (composerStore.draft === snapshot.priorDraft) composerStore.draft = '';
        if (snapshot.priorImageIds.length) {
          const abandoned = new Set(snapshot.priorImageIds);
          const before = composerStore.images.length;
          composerStore.images = composerStore.images.filter(item => !abandoned.has(item.image_id));
          if (composerStore.images.length !== before) picturesCleared = true;
        }
        if (
          (composerStore.mode === 'cover' && !hasUnsentCoverDraft())
          || (composerStore.mode === 'original' && !hasUnsentOriginalDraft())
        ) {
          composerStore.mode = 'letter';
          returnToLetter = true;
        }
      }
    } else if (snapshot.mode === 'original') {
      const sameIntent = composerStore.originalIntent === snapshot.originalIntent;
      const sameOutput = (composerStore.originalOutput || 'audio') === snapshot.originalOutput;
      const sameMusicDraft = JSON.stringify(composerStore.originalMusicDraft ?? null) === snapshot.originalMusicDraft;
      if (sameIntent) composerStore.originalIntent = '';
      if (sameOutput) composerStore.originalOutput = 'audio';
      if (sameMusicDraft) composerStore.originalMusicDraft = null;
      originalCleared = sameIntent || sameOutput || sameMusicDraft;
      if (composerStore.mode !== 'letter') {
        if (composerStore.draft === snapshot.priorDraft) composerStore.draft = '';
        if (snapshot.priorImageIds.length) {
          const abandoned = new Set(snapshot.priorImageIds);
          const before = composerStore.images.length;
          composerStore.images = composerStore.images.filter(item => !abandoned.has(item.image_id));
          if (composerStore.images.length !== before) picturesCleared = true;
        }
        if (
          (composerStore.mode === 'original' && !hasUnsentOriginalDraft())
          || (composerStore.mode === 'cover' && !hasUnsentCoverDraft())
        ) {
          composerStore.mode = 'letter';
          returnToLetter = true;
        }
      }
    } else if (snapshot.mode === 'letter') {
      if (composerStore.draft === snapshot.content) composerStore.draft = '';
      if (snapshot.imageIds.length) {
        const sentIds = new Set(snapshot.imageIds);
        const before = composerStore.images.length;
        composerStore.images = composerStore.images.filter(item => !sentIds.has(item.image_id));
        if (composerStore.images.length !== before) picturesCleared = true;
      }
    }
    activeComposerView?.applyCleared({snapshot, coverCleared, originalCleared, picturesCleared, returnToLetter});
  };
  composerStore.createSendSnapshot = captureSendSnapshot;
  composerStore.confirmSent = clearSentBySnapshot;
  const syncCoverView = (options) => { activeComposerView?.syncCover(options); };
  const runCoverTranscribe = async (seq) => {
    if (composerStore.busy || !composerStore.material) return;
    activeComposerView?.capture();
    const runSeq = seq ?? composerStore.uploadSeq;
    composerStore.busy = true;
    composerStore.coverStatus = t('正在本地识别歌词，可以切回普通信件继续写信。');
    syncCoverView();
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 660000);
    try {
      const response = await fetch(new URL('/toy/cover/lyrics', apiBase), {
        method: 'POST', credentials: 'omit', signal: controller.signal,
        headers: {'Content-Type': 'application/json', [CONFIRM_HEADER]: CONFIRM_VALUE},
        body: JSON.stringify({source_id: composerStore.material.cover_source_id}),
      });
      const result = await response.json();
      if (!response.ok || result.code !== 0) throw Error('asr');
      if (runSeq !== composerStore.uploadSeq || !composerStore.material) return;
      if (result.data.deferred) {
        composerStore.lyricsOnServer = true;
        composerStore.coverStatus = t('云端将在生成时识别歌词，也可手动填写。');
        return;
      }
      composerStore.coverLyrics = result.data.lyrics;
      composerStore.material.cover_language = result.data.language || 'unknown';
      composerStore.coverStatus = t('歌词已自动识别，请核对并修正。');
    } catch {
      if (runSeq === composerStore.uploadSeq) {
        composerStore.coverStatus = t('未能识别歌词。原曲已保留，可手动填写或重新识别。');
      }
    } finally {
      clearTimeout(timer);
      if (runSeq === composerStore.uploadSeq) {
        composerStore.busy = false;
        syncCoverView();
      }
    }
  };
  const runCoverUpload = async (selected) => {
    if (!selected) return;
    activeComposerView?.capture();
    if (selected.size > 256 * 1024 * 1024) {
      composerStore.coverStatus = t('请选择不超过 256 MiB 的音频。');
      syncCoverView();
      return;
    }
    const seq = ++composerStore.uploadSeq;
    composerStore.busy = true;
    composerStore.coverStatus = t('正在上传并检查原曲…');
    syncCoverView();
    try {
      const response = await fetch(new URL('/toy/cover/upload', apiBase), {
        method: 'POST', credentials: 'omit',
        headers: {'Content-Type': 'application/octet-stream', [CONFIRM_HEADER]: CONFIRM_VALUE},
        body: selected,
      });
      const result = await response.json();
      if (!response.ok || result.code !== 0) throw Error('upload');
      if (seq !== composerStore.uploadSeq) return;
      activeComposerView?.pauseAudio();
      revokeCoverObjectUrl();
      composerStore.coverFile = selected;
      composerStore.objectUrl = URL.createObjectURL(selected);
      composerStore.material = {
        cover_source_id: result.data.source_id,
        filename: selected.name,
        cover_language: 'unknown',
      };
      composerStore.coverLyrics = '';
      composerStore.lyricsOnServer = result.data.lyrics_on_server === true;
      composerStore.busy = false;
      if (composerStore.lyricsOnServer) {
        composerStore.coverStatus = t('原曲已准备好。歌词可留空，由云端生成时识别。');
      } else if (!result.data.asr_available) {
        composerStore.coverStatus = t('原曲已上传。请导入歌词识别组件，或手动填写歌词。');
      }
      syncCoverView({bindAudio: true, syncText: true});
      if (!composerStore.lyricsOnServer && result.data.asr_available) {
        await runCoverTranscribe(seq);
      }
    } catch {
      if (seq === composerStore.uploadSeq) {
        composerStore.coverStatus = t('上传失败，请检查音频文件后重新选择。之前的草稿和原曲仍保留。');
      }
    } finally {
      if (seq === composerStore.uploadSeq) {
        composerStore.busy = false;
        syncCoverView();
      }
    }
  };
  const mountCoverComposer = (input) => {
    // The native content element is the anchor, never the full-screen overlay.
    const paper=input.closest('.mail-box-write-dialog-content');
    const owner=paper?.closest('.mail-box-write-dialog');
    if(!paper||!owner)return;
    coverComposer=input;
    if(composerCovers.has(input))return;
    if(activeComposerView&&activeComposerView.input!==input){
      activeComposerView.capture();
      activeComposerView.cleanup();
    }
    if(!composerStore.initialized){
      composerStore.initialized=true;
      composerStore.draft=input.value;
    }
    if(composerStore.mode==='letter')composerStore.draft=input.value;
    if(!document.getElementById('olivia-composer-style')){
      const style=document.createElement('style');style.id='olivia-composer-style';
      style.textContent=`
        .olivia-compose-grid{--rail:108px;--gap:16px;display:grid;grid-template-columns:calc(100% - var(--rail) - var(--gap)) var(--rail);gap:var(--gap);width:100%;min-width:0;transition:grid-template-columns .32s cubic-bezier(.16,1,.3,1)}
        .olivia-compose-grid[data-mode=cover]{grid-template-columns:var(--rail) calc(100% - var(--rail) - var(--gap))}
        .olivia-compose-pane{min-width:0;overflow:hidden}
        .olivia-compose-body{width:var(--body-width)!important;opacity:1;visibility:visible;transition:opacity .18s ease-out,visibility 0s}
        .olivia-compose-grid .olivia-compose-body[hidden]{display:block!important;opacity:0;visibility:hidden;pointer-events:none;transition:opacity .12s ease-out,visibility 0s .12s}
        .olivia-compose-grid .olivia-compose-cover[hidden]{display:flex!important}
        .olivia-compose-pane>button{margin:0 0 16px;max-width:100%;padding:10px 20px;white-space:nowrap}
        .olivia-compose-grid button{border:1px solid #686a70;border-radius:999px;color:#ded9d1;background:transparent;min-height:40px;font:inherit;cursor:pointer}
        .olivia-compose-grid button[aria-expanded=true],.olivia-compose-grid button[aria-pressed=true]{background:#ded9d1;color:#202124;border-color:#ded9d1}
        .olivia-compose-grid button:focus-visible,.olivia-compose-grid textarea:focus-visible{outline:2px solid #ded9d1;outline-offset:3px}
        .olivia-compose-grid button:disabled{opacity:.5;cursor:default}
        .olivia-compose-grid [hidden]{display:none!important}
        .olivia-compose-cover{display:flex;flex-direction:column;gap:16px;color:#ded9d1;min-height:360px}
        .olivia-compose-cover p{margin:0;line-height:1.6;color:#b8b9bf}
        .olivia-compose-cover .olivia-cover-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
        .olivia-compose-cover .olivia-cover-name{flex:1;min-width:80px;overflow-wrap:anywhere}
        .olivia-compose-cover textarea{width:100%;min-height:170px;resize:vertical;box-sizing:border-box;padding:16px;background:#191a1c;color:#ded9d1;border:1px solid #686a70;border-radius:12px;font:inherit;line-height:1.7}
        .olivia-compose-cover textarea::placeholder{color:#b8b9bf}
        .olivia-compose-cover .olivia-cover-wave{position:relative;flex:1;min-width:100px;height:60px}
        .olivia-cover-wave canvas{width:100%;height:60px;filter:brightness(3)}
        .olivia-cover-wave input{position:absolute;inset:0;width:100%;height:60px;opacity:0;cursor:pointer}
        .olivia-cover-wave:focus-within{outline:2px solid #ded9d1;outline-offset:2px}
        .olivia-cover-play{width:44px;padding:0!important;font-size:18px!important}
        .olivia-cover-time{font-size:12px;font-variant-numeric:tabular-nums;color:#b8b9bf}
        .olivia-cover-options{display:flex;gap:8px;flex-wrap:wrap}
        .olivia-compose-hint{margin:16px 0 0;color:#b8b9bf;font-size:13px}
        .olivia-compose-grid,.olivia-compose-grid[data-mode=cover]{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);height:clamp(340px,56vh,560px);gap:20px;transition:none;color-scheme:dark}
        .olivia-compose-navigation{display:flex;gap:12px;grid-row:1}
        .olivia-compose-navigation button{padding:10px 22px}
        .olivia-compose-pictures{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:10px;margin-left:auto;min-width:0}
        .olivia-compose-picture{position:relative;flex:none;width:40px;height:40px}
        .olivia-compose-picture img{display:block;width:40px;height:40px;object-fit:cover;border-radius:6px;box-shadow:0 2px 6px #0006}
        .olivia-compose-navigation .olivia-compose-picture button{position:absolute;top:-7px;right:-7px;width:20px;height:20px;min-height:20px;padding:0;background:#202124;font-size:12px;line-height:18px}
        .olivia-compose-picture-note{color:#b8b9bf;font-size:13px;line-height:1.4}
        .olivia-compose-picture-note:empty{display:none}
        .olivia-compose-grid>.olivia-compose-body,.olivia-compose-music{grid-row:2;grid-column:1;min-height:0;overflow:auto;width:100%!important;box-sizing:border-box}
        .olivia-compose-grid>.olivia-compose-body{overflow:hidden}
        .olivia-compose-grid .mail-box-write-dialog-content{width:100%;height:100%;min-width:0;min-height:0;margin:0;aspect-ratio:auto;box-sizing:border-box;padding:16px 142px 16px 16px;overflow:hidden}
        .olivia-compose-grid .mail-box-write-dialog-content-textarea{display:block;width:100%;height:100%;min-width:0;min-height:0;margin:0;box-sizing:border-box;overflow-x:hidden;overflow-y:auto;overflow-wrap:anywhere}
        .olivia-compose-music{display:grid;grid-template-rows:auto minmax(0,1fr);gap:20px;overflow:hidden}
        .olivia-music-tabs{display:flex;gap:24px;border-bottom:1px solid #45464b}
        .olivia-music-tabs button{padding:0 0 12px;border:0!important;border-radius:0;background:transparent!important;color:#b8b9bf;min-height:38px}
        .olivia-music-tabs button[aria-pressed=true]{color:#f0eade;box-shadow:inset 0 -2px #ded9d1}
        .olivia-compose-original,.olivia-compose-music>.olivia-compose-cover{grid-row:2;grid-column:1;overflow:auto;min-height:0;padding:0 12px 12px 0;box-sizing:border-box;width:100%!important;scrollbar-gutter:stable}
        .olivia-compose-original{display:flex;flex-direction:column;gap:24px}
        .olivia-original-intent{display:flex;flex-direction:column;gap:10px}
        .olivia-original-intent textarea{width:100%;min-height:100px;resize:vertical;padding:14px 16px;border:1px solid #686a70;border-radius:12px;background:#191a1c;color:#ded9d1;box-sizing:border-box;font:inherit;line-height:1.6}
        .olivia-original-intent small{color:#b8b9bf;font-size:13px}
        .olivia-compose-original [data-olivia-music-settings]{border:0!important;padding:0!important}
        .olivia-compose-original [data-olivia-music-settings] input:not([type=checkbox]),.olivia-compose-original [data-olivia-music-settings] textarea,.olivia-compose-original [data-olivia-music-settings] select{background:#191a1c!important;border-color:#686a70!important;color:#ded9d1!important}
        .olivia-compose-original [data-olivia-music-settings] textarea{min-height:82px}
        .olivia-compose-original [data-olivia-music-settings] summary{padding:12px 0;cursor:pointer;border-top:1px solid #45464b}
        .olivia-compose-original [data-olivia-music-settings] button{padding:8px 16px}
        .olivia-compose-original .olivia-cover-options{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
        .olivia-compose-original .olivia-cover-options button{padding:8px 16px}
        .olivia-compose-grid button:hover:not(:disabled){border-color:#ded9d1}
        .olivia-compose-grid .olivia-compose-body{transition:none!important}
        .olivia-compose-grid .olivia-compose-body[hidden]{visibility:hidden!important;opacity:0!important;transition:none!important}
        .olivia-compose-original [data-olivia-music-settings] label>span>span{display:block;color:#b8b9bf;font-size:13px;line-height:1.6;margin-top:3px}
        .olivia-compose-original [data-olivia-music-settings] label>small{color:#b8b9bf;font-size:13px}
        .olivia-compose-original [data-olivia-music-settings] form{gap:18px!important}
        .olivia-compose-navigation button,.olivia-music-tabs button{transition:background-color .2s ease,color .2s ease,border-color .2s ease,box-shadow .2s ease}
        @keyframes olivia-compose-enter{from{opacity:.35;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
        .olivia-compose-grid>.olivia-compose-body:not([hidden]),.olivia-compose-music:not([hidden]),.olivia-compose-original:not([hidden]),.olivia-compose-music>.olivia-compose-cover:not([hidden]){animation:olivia-compose-enter .24s cubic-bezier(.16,1,.3,1) both}
        @media(prefers-reduced-motion:reduce){.olivia-compose-grid *{animation:none!important;transition:none!important}}
        @media(max-width:700px){.olivia-compose-grid{--rail:84px;--gap:8px}.olivia-compose-pane>button{font-size:12px;padding:8px 4px}.olivia-compose-cover{gap:12px}.olivia-compose-cover textarea{padding:12px}}
        @media(prefers-reduced-motion:reduce){.olivia-compose-grid,.olivia-compose-grid .olivia-compose-body{transition:none!important}}
      `;document.head.append(style);
    }
    const state=composerStore;
    composerCovers.set(input,state);
    const frame=paper.parentElement;
    const grid=document.createElement('div');grid.className='olivia-compose-grid';grid.dataset.mode=state.mode;
    const left=document.createElement('section'),right=document.createElement('section');
    left.className=right.className='olivia-compose-pane';
    const cover=document.createElement('div');cover.className='olivia-compose-cover olivia-compose-body';cover.dataset.oliviaCoverPanel='';frame.classList.add('olivia-compose-body');
    const setValue=value=>{input.value=value;input.dispatchEvent(new Event('input',{bubbles:true}))};
    const syncCoverText=()=>{if(state.mode==='cover')setValue(state.material ? t('请翻唱《{name}》。', {name: state.material.filename.replace(/\.[^.]+$/,'')}) : '')};
    const applyMode=(mode,initial=false)=>{
      if(!initial&&mode===state.mode)return;
      if(!initial){
        capture();
        if(state.mode==='letter')state.draft=input.value;
      }
      state.mode=mode;if(mode!=='letter')state.musicMode=mode;grid.dataset.mode=mode;
      frame.hidden=mode!=='letter';frame.inert=mode!=='letter';music.hidden=mode==='letter';music.inert=mode==='letter';pictures.hidden=mode!=='letter';
      cover.hidden=mode!=='cover';cover.inert=mode!=='cover';original.hidden=mode!=='original';original.inert=mode!=='original';
      normal.setAttribute('aria-expanded',String(mode==='letter'));sing.setAttribute('aria-expanded',String(mode!=='letter'));
      originalTab.setAttribute('aria-pressed',String(mode==='original'));coverTab.setAttribute('aria-pressed',String(mode==='cover'));
      if(mode==='letter'){audio.pause();if(!initial)setValue(state.draft)}else if(mode==='original'){audio.pause();syncOriginalText()}else{syncCover();syncCoverText()}
    };
    const select=mode=>applyMode(mode,false);
    state.select=select;
    const normal=button(t('普通信件'),()=>select('letter')),sing=button(t('演唱与翻唱'),()=>select(state.musicMode));
    normal.setAttribute('aria-expanded','true');sing.setAttribute('aria-expanded','false');
    const music=document.createElement('div');music.className='olivia-compose-music';music.hidden=true;music.inert=true;
    const tabs=document.createElement('div');tabs.className='olivia-music-tabs';tabs.setAttribute('aria-label',t('歌曲类型'));
    const originalTab=button(t('原创演唱'),()=>select('original')),coverTab=button(t('歌曲翻唱'),()=>select('cover'));tabs.append(originalTab,coverTab);
    const original=document.createElement('div');original.className='olivia-compose-original';original.hidden=true;
    const intentLabel=document.createElement('label');intentLabel.className='olivia-original-intent';
    const intent=document.createElement('textarea');intent.maxLength=8000;intent.rows=3;intent.placeholder=t('想听什么主题？写下故事、心情，或想对林离说的话…');
    intent.value=state.originalIntent;
    intentLabel.append(text('strong',t('这次想听她唱什么？')),intent,text('small',t('林离会根据你的想法写词并演唱，完成后送到信箱。')));
    const syncOriginalText=()=>{if(state.mode==='original')setValue(t('请为我原创演唱一首歌曲。')+intent.value.trim())};
    intent.addEventListener('input',()=>{state.originalIntent=intent.value;syncOriginalText()});
    original.append(intentLabel);
    const musicDraft={read:()=>state.originalMusicDraft,write:value=>{state.originalMusicDraft=value}};
    const musicControls=mountMusicSettings(original,true,musicDraft);
    const navigation=document.createElement('div');navigation.className='olivia-compose-navigation';navigation.append(normal,sing);
    // Pictures for her to see go with an ordinary letter. Each is uploaded when chosen and leaves the composer once the letter is sent.
    const pictures=document.createElement('div');pictures.className='olivia-compose-pictures';
    const pictureFile=document.createElement('input');pictureFile.type='file';pictureFile.accept='.png,.jpg,.jpeg,.webp';pictureFile.multiple=true;pictureFile.hidden=true;
    pictureFile.addEventListener('cancel',event=>event.stopPropagation());
    pictureFile.addEventListener('click',event=>event.stopPropagation());
    const pictureNote=text('span','');pictureNote.className='olivia-compose-picture-note';pictureNote.setAttribute('role','status');
    const addPicture=button(t('添加图片'),()=>pictureFile.click());
    const showPictures=()=>{
      pictures.querySelectorAll('.olivia-compose-picture').forEach(node=>node.remove());
      for(const item of state.images){
        const tile=document.createElement('span');tile.className='olivia-compose-picture';
        const preview=document.createElement('img');preview.src=item.url;preview.alt=t('随信图片');
        const drop=button('×',()=>{state.images=state.images.filter(other=>other!==item);pictureNote.textContent='';showPictures()});drop.setAttribute('aria-label',t('移除这张图片'));
        tile.append(preview,drop);addPicture.before(tile);
      }
      addPicture.hidden=state.images.length>=4;addPicture.disabled=state.imagesBusy>0;
    };
    state.clearPictures=()=>{state.images=[];pictureNote.textContent='';showPictures()};
    const addPictures=async chosen=>{
      for(const selected of chosen){
        if(state.images.length>=4){pictureNote.textContent=t('一封信最多附 4 张图片。');break}
        if(!/\.(png|jpe?g|webp)$/i.test(selected.name)){pictureNote.textContent=t('请选择 PNG、JPG 或 WebP 图片。');continue}
        if(selected.size>20*1024*1024){pictureNote.textContent=t('请选择不超过 20 MB 的图片。');continue}
        state.imagesBusy++;showPictures();pictureNote.textContent=t('正在添加图片…');
        try{
          const response=await fetch(new URL('/toy/letter/image/upload',apiBase),{method:'POST',credentials:'omit',headers:{'Content-Type':'application/octet-stream',[CONFIRM_HEADER]:CONFIRM_VALUE},body:selected});
          const result=await response.json();if(!response.ok||result.code!==0)throw Error('upload');
          state.images.push({image_id:result.data.image_id,url:result.data.url});pictureNote.textContent='';
        }catch{pictureNote.textContent=t('这张图片没能添加，请换一张或重新选择。')}
        finally{state.imagesBusy--;showPictures()}
      }
    };
    pictureFile.onchange=()=>{const chosen=Array.from(pictureFile.files||[]);pictureFile.value='';return addPictures(chosen)};
    // A picture copied anywhere (QQ, a browser, a screenshot) and pasted into an ordinary letter is added as if chosen.
    // Copied pictures often come without a file name; their type names them.
    const pictureName=(file,index)=>/\.(png|jpe?g|webp)$/i.test(file.name)||!/^image\/(png|jpeg|webp)$/.test(file.type)?file:
      new File([file],'picture-'+(index+1)+'.'+file.type.slice(6).replace('jpeg','jpg'),{type:file.type});
    grid.addEventListener('paste',event=>{
      const pasted=Array.from(event.clipboardData?.items||[]).filter(item=>item.kind==='file').map(item=>item.getAsFile()).filter(Boolean);
      if(state.mode!=='letter'||!pasted.length)return;
      if(!Array.from(event.clipboardData.types||[]).includes('text/plain'))event.preventDefault();
      addPictures(pasted.map(pictureName));
    });
    pictures.append(addPicture,pictureNote);navigation.append(pictures);showPictures();
    // The song pages carry their own material; an ordinary letter carries its pictures.
    state.attachmentForSend=()=>{
      capture();
      if(state.mode!=='letter')return state.materialForSend();
      if(state.imagesBusy)throw Error(t('图片还在添加，请稍候再寄出。'));
      return state.images.length?{image_ids:state.images.map(item=>item.image_id)}:null;
    };
    frame.before(grid);music.append(tabs,original,cover);grid.append(navigation,frame,music,pictureFile);cover.hidden=true;cover.inert=true;
    // Keep full-width content mounted so switching cannot reflow the paper or resize the dialog.
    const sizeBodies=()=>{grid.style.setProperty('--body-width',grid.clientWidth+'px')};
    sizeBodies();const bodyResize=new ResizeObserver(sizeBodies);bodyResize.observe(grid);
    const defaultCoverStatus=()=>t('选择原曲后自动识别歌词，你可以修改后再寄出。');
    const status=text('p',state.coverStatus||defaultCoverStatus());status.setAttribute('role','status');
    state.showCoverNotice=message=>{state.coverStatus=message;status.textContent=message};
    const file=document.createElement('input');file.type='file';file.accept='.wav,.flac,.mp3,.m4a,.ogg';file.hidden=true;
    // File-picker cancellation bubbles as "cancel"; it must not close the letter dialog.
    file.addEventListener('cancel',event=>event.stopPropagation());
    file.addEventListener('click',event=>event.stopPropagation());
    const filename=text('span',t('未选择原曲'));filename.className='olivia-cover-name';
    const choose=button(t('选择原曲'),()=>file.click());
    const audio=new Audio();audio.preload='metadata';let audioTier=-1,cleaned=false;
    const coverSourceUrl=id=>new URL('/toy/cover/source/'+id+'.wav',apiBase).href;
    const clearAudioElement=()=>{audio.pause();audio.removeAttribute('src');audio.load();audioTier=-1;player.hidden=true};
    const bindAudio=()=>{
      if(!state.material){clearAudioElement();return false}
      player.hidden=false;
      if(state.objectUrl){audio.src=state.objectUrl;audioTier=0;return true}
      if(state.coverFile){state.objectUrl=URL.createObjectURL(state.coverFile);audio.src=state.objectUrl;audioTier=1;return true}
      audio.removeAttribute('src');audioTier=1;return Boolean(state.material.cover_source_id);
    };
    const reloadAudio=async(allowRemote=true)=>{
      if(!state.material)return false;
      if(audioTier<1&&state.coverFile){
        revokeCoverObjectUrl();
        state.objectUrl=URL.createObjectURL(state.coverFile);
        audio.src=state.objectUrl;audio.load();audioTier=1;return true;
      }
      if(allowRemote&&audioTier<2&&state.material.cover_source_id){
        const sourceId=state.material.cover_source_id;
        audioTier=2;
        try{
          const response=await fetch(coverSourceUrl(sourceId),{credentials:'omit',headers:{[CONFIRM_HEADER]:CONFIRM_VALUE}});
          if(!response.ok)return false;
          const blob=await response.blob();
          if(!state.material||state.material.cover_source_id!==sourceId)return false;
          revokeCoverObjectUrl();
          state.objectUrl=URL.createObjectURL(blob);
          audio.src=state.objectUrl;audio.load();
          return true;
        }catch{return false}
      }
      return false;
    };
    audio.addEventListener('error',()=>{if(cleaned||!state.material||!audio.getAttribute('src'))return;void reloadAudio(false)});
    const remove=button(t('移除'),()=>{
      if(state.busy)return;
      state.uploadSeq++;
      state.material=null;state.coverLyrics='';state.lyricsOnServer=false;state.coverFile=null;state.coverStatus='';
      revokeCoverObjectUrl();clearAudioElement();
      lyrics.value='';file.value='';filename.textContent=t('未选择原曲');choose.textContent=t('选择原曲');
      status.textContent=defaultCoverStatus();
      syncCoverText();update();
    });
    const sourceRow=document.createElement('div');sourceRow.className='olivia-cover-row';sourceRow.append(choose,filename,remove,file);
    const player=document.createElement('div');player.className='olivia-cover-row';player.hidden=true;
    const play=button('▶',async()=>{
      if(audio.paused){
        waveCleanup?.start();
        if(!audio.getAttribute('src'))bindAudio();
        if(!audio.getAttribute('src')){
          if(!await reloadAudio(true)){
            state.coverStatus=t('原曲暂时无法播放，请重新选择文件。');
            status.textContent=state.coverStatus;
            return;
          }
        }
        while(true){
          try{await audio.play();return}
          catch{
            if(await reloadAudio(true))continue;
            state.coverStatus=t('原曲暂时无法播放，请重新选择文件。');
            status.textContent=state.coverStatus;
            return;
          }
        }
      }else audio.pause();
    });play.className+=' olivia-cover-play';play.setAttribute('aria-label',t('播放原曲'));
    const wave=document.createElement('div');wave.className='olivia-cover-wave';
    const seek=document.createElement('input');seek.type='range';seek.min=0;seek.max=0;seek.step='.1';seek.value=0;seek.setAttribute('aria-label',t('原曲播放进度'));seek.oninput=()=>{audio.currentTime=Number(seek.value)};
    const time=text('span','0:00 / 0:00');time.className='olivia-cover-time';
    const clock=n=>Number.isFinite(n)?`${Math.floor(n/60)}:${String(Math.floor(n%60)).padStart(2,'0')}`:'0:00';
    const playback=()=>{play.textContent=audio.paused?'▶':'Ⅱ';play.setAttribute('aria-label',audio.paused?t('播放原曲'):t('暂停原曲'));seek.max=Number.isFinite(audio.duration)?audio.duration:0;seek.value=audio.currentTime;time.textContent=`${clock(audio.currentTime)} / ${clock(audio.duration)}`};
    ['play','pause','ended','loadedmetadata','timeupdate'].forEach(name=>audio.addEventListener(name,playback));
    player.append(play,wave,time);const waveCleanup=window.__oliviaLetterWave?.(wave,seek,audio,'');
    const lyrics=document.createElement('textarea');lyrics.maxLength=30000;lyrics.setAttribute('aria-label',t('翻唱歌词'));lyrics.placeholder=t('选择原曲后自动识别，也可手动填写歌词。');
    lyrics.value=state.coverLyrics;
    lyrics.addEventListener('input',()=>{state.coverLyrics=lyrics.value});
    // She sings the song over a new arrangement; the user may describe that arrangement in their own words.
    const arrangementLabel=document.createElement('label');arrangementLabel.className='olivia-cover-arrangement';arrangementLabel.style.cssText='display:grid;gap:6px;margin:12px 0';
    const arrangement=document.createElement('input');arrangement.type='text';arrangement.maxLength=200;arrangement.setAttribute('aria-label',t('编曲风格'));
    arrangement.placeholder=t('可不填。例如：古风，二胡和竹笛；或：钢琴抒情，弦乐铺底');
    arrangement.style.cssText='width:100%;padding:8px;border:1px solid #8886;border-radius:8px;background:transparent;color:inherit';
    arrangement.value=state.coverArrangement;
    arrangement.addEventListener('input',()=>{state.coverArrangement=arrangement.value});
    arrangementLabel.append(text('span',t('编曲风格（可选）')),arrangement);
    const recognize=button(t('重新识别'),()=>void runCoverTranscribe());
    const labelRow=document.createElement('div');labelRow.className='olivia-cover-row';labelRow.append(text('span',t('歌词')),recognize);
    const options=document.createElement('div');options.className='olivia-cover-options';
    const syncOutputButtons=(container,current)=>{for(const node of container.querySelectorAll('button'))node.setAttribute('aria-pressed',String(node.dataset.output===current))};
    for(const [mode,label] of [['audio',t('音频回信')],['video',t('视频回信')]]){
      const item=button(label,()=>{state.output=mode;syncOutputButtons(options,state.output)});
      item.dataset.output=mode;item.setAttribute('aria-pressed',String(mode===state.output));options.append(item);
    }
    const update=()=>{
      choose.disabled=remove.disabled=lyrics.disabled=state.busy;
      remove.hidden=!state.material;
      recognize.hidden=state.lyricsOnServer===true;
      recognize.disabled=state.busy||!state.material;
    };
    const syncCover=({bindAudio:rebind=false,syncText=false}={})=>{
      filename.textContent=state.material?state.material.filename:t('未选择原曲');
      choose.textContent=state.material?t('更换原曲'):t('选择原曲');
      lyrics.placeholder=state.lyricsOnServer?t('可留空，由云端生成时识别；也可手动填写歌词。'):t('选择原曲后自动识别，也可手动填写歌词。');
      if(lyrics.value!==state.coverLyrics)lyrics.value=state.coverLyrics;
      if(arrangement.value!==state.coverArrangement)arrangement.value=state.coverArrangement;
      status.textContent=state.coverStatus||defaultCoverStatus();
      syncOutputButtons(options,state.output);
      if(rebind||!state.material)bindAudio();
      if(syncText)syncCoverText();
      update();
    };
    const capture=()=>{
      state.coverLyrics=lyrics.value;
      state.coverArrangement=arrangement.value;
      state.originalIntent=intent.value;
      musicControls.snapshot?.();
    };
    state.materialForSend=()=>{
      capture();
      if(state.mode==='original')return {original_output:state.originalOutput||'audio',music_options:musicControls.read()};
      if(state.mode!=='cover')return null;
      if(state.busy)throw Error(t('原曲还在准备中，请稍候再寄出。'));
      if(!state.material)throw Error(t('请先选择原曲。'));
      if(!lyrics.value.trim()&&!state.lyricsOnServer){lyrics.focus();throw Error(t('请填写或识别歌词后再寄出。'))}
      // She sings it herself (YuE2): only the arrangement words are the user's; the old re-generation knobs are gone.
      const cover_options={engine:'yue2'};const style=arrangement.value.trim();if(style)cover_options.arrangement=style;
      return {...state.material,cover_lyrics:lyrics.value,cover_output:state.output,cover_options};
    };
    file.onchange=async()=>{
      const selected=file.files[0];file.value='';
      if(!selected)return;
      await runCoverUpload(selected);
    };
    cover.append(status,sourceRow,player,labelRow,lyrics,arrangementLabel,options,text('p',t('翻唱完成后会出现在信箱中，也可收藏到曲库。')));
    const originalOutput=document.createElement('div');originalOutput.className='olivia-cover-options';
    originalOutput.append(text('span',t('回信形式')));
    for(const [value,label] of [['audio',t('音频回信')],['video',t('视频回信')]]){
      const item=button(label,()=>{state.originalOutput=value;syncOutputButtons(originalOutput,state.originalOutput||'audio')});
      item.dataset.output=value;item.setAttribute('aria-pressed',String(value===(state.originalOutput||'audio')));originalOutput.append(item);
    }
    original.append(originalOutput);
    const hint=text('p',t('切换保留内容 · 寄出当前展开的内容'));hint.className='olivia-compose-hint';grid.after(hint);
    syncCover({bindAudio:Boolean(state.material)});
    applyMode(state.mode,true);
    const shell=owner.closest('[role="dialog"],.el-dialog')||owner.parentElement;
    const clear=Array.from(shell.querySelectorAll('button')).find(node=>node.textContent.trim()===t('清空'));
    clear?.addEventListener('click',event=>{
      if(state.mode==='letter'){state.clearPictures();return}
      event.preventDefault();event.stopImmediatePropagation();
      if(state.mode==='original'){intent.value='';state.originalIntent='';syncOriginalText();return}
      if(state.busy){state.coverStatus=t('原曲仍在准备中，请完成后再清空。');status.textContent=state.coverStatus;return}
      arrangement.value='';state.coverArrangement='';
      remove.click();state.coverStatus=t('翻唱内容已清空，普通信件草稿保留。');status.textContent=state.coverStatus;
    },true);
    const cleanup=()=>{
      if(cleaned)return;
      cleaned=true;
      audio.pause();audio.removeAttribute('src');audio.load();waveCleanup?.();bodyResize.disconnect();dispose.disconnect();
      if(activeComposerView===view)activeComposerView=null;
    };
    const applyCleared=({snapshot,coverCleared,originalCleared,picturesCleared,returnToLetter})=>{
      if(coverCleared)syncCover({bindAudio:true,syncText:!returnToLetter&&state.mode==='cover'});
      if(originalCleared){
        if(intent.value!==state.originalIntent)intent.value=state.originalIntent;
        syncOutputButtons(originalOutput,state.originalOutput||'audio');
        if(state.originalMusicDraft===null)musicControls.reset?.();
      }
      if(picturesCleared){
        pictureNote.textContent='';
        showPictures();
      }
      if(returnToLetter){
        applyMode('letter',true);
        if(input.value===snapshot.content||input.value===t('请为我原创演唱一首歌曲。'))setValue(state.draft);
      }
    };
    const view={input,capture,cleanup,syncCover,applyCleared,pauseAudio:()=>audio.pause()};
    activeComposerView=view;
    // Release only this editor's DOM/media bindings when the native composer is removed; keep draft data for rebuild.
    const dispose=new MutationObserver(()=>{if(grid.isConnected)return;capture();cleanup()});dispose.observe(document.body,{childList:true,subtree:true});
  };
  window.__oliviaPrepareLetterRoute = async (config) => {
    const endpoint = new URL(config.url, config.baseURL || apiBase);
    if (endpoint.origin !== new URL(apiBase).origin || !/^\/(?:toy\/)?letter\/(?:send|resend)$/.test(endpoint.pathname)) return config;
    const resending = endpoint.pathname.endsWith('/resend');
    if (proactiveState.busy && resending) {
      const error = new Error(t("林离正在写信，完成后就可以寄出。草稿会保留。"));
      error.code = "PROACTIVE_LETTER_BUSY";
      error.config = config;
      throw error;
    }
    const body = typeof config.data === "string" ? JSON.parse(config.data) : config.data;
    if (!body || (!resending && (typeof body.content !== "string" || !body.content.trim()))) return config;
    let preview;
    const composerInput=coverComposer;
    const editor=!resending && composerInput?.isConnected && composerInput.value===body.content ? composerCovers.get(composerInput) : null;
    const composerMode=editor?.mode;
    let attachment=null;
    try{if(editor)attachment=editor.attachmentForSend()}
    catch(error){error.config=config;throw error}
    const isCoverPlaceholder=(value)=>{
      if(typeof value!=='string')return false;
      const trimmed=value.trim();
      const marker='\0';
      const templates=window.oliviaI18n?.coverTemplates
        ? window.oliviaI18n.coverTemplates().map(tpl=>tpl.replace('{name}',marker))
        : [t('请翻唱《{name}》。',{name:marker}),__COVER_EN_TEMPLATE__];
      for(const tpl of templates){
        const idx=tpl.indexOf(marker);
        if(idx<0)continue;
        const prefix=tpl.slice(0,idx),suffix=tpl.slice(idx+marker.length);
        if(trimmed.startsWith(prefix)&&trimmed.endsWith(suffix)&&trimmed.length>=prefix.length+suffix.length){
          const name=trimmed.slice(prefix.length,suffix.length?trimmed.length-suffix.length:trimmed.length);
          const opener=prefix.slice(-1),closer=suffix.slice(0,1);
          if(name.trim()&&!/[\r\n]/.test(name)&&!name.includes(opener)&&!name.includes(closer))return true;
        }
      }
      return false;
    };
    const rejectMissingCover=()=>{
      const message=t('请先选好要翻唱的歌，再寄出');
      editor?.select('cover');
      editor?.showCoverNotice?.(message);
      throw Object.assign(new Error(message),{config,code:'ERR_CANCELED',__CANCEL__:true});
    };
    if(!resending && isCoverPlaceholder(body.content) && !attachment?.cover_source_id && !body.material?.cover_source_id){
      rejectMissingCover();
    }
    const requireUnchangedComposer=()=>{
      if(!attachment)return;
      let current;
      try{if(editor.mode===composerMode)current=editor.attachmentForSend()}catch{}
      if(!composerInput.isConnected || composerInput.value!==body.content || JSON.stringify(current)!==JSON.stringify(attachment)){
        throw Object.assign(new Error(t('回信形式或歌曲内容已变更，请确认后重新寄出。草稿已保留。')),{config,code:'ERR_CANCELED',__CANCEL__:true});
      }
    };
    try { do { preview = await routeRequest("/toy/letter/route-preview", {...(resending ? {letter_id:body.letter_id || body.letterId} : {content: body.content}),
      ...(attachment?.original_output ? {original_output:attachment.original_output,music_options:attachment.music_options} :
        attachment?.cover_source_id ? {cover_source_id:attachment.cover_source_id,cover_output:attachment.cover_output} : {})});
      if (!preview.requested_route || preview.ready || preview.readiness?.backend !== 'remote') break;
      if (await confirmReplyRoute(preview.requested_route, false, preview.needs_video_confirmation, preview.readiness) !== 'retry') {
        throw Object.assign(new Error(t('已取消发送，信件内容保留')), {name:'CanceledError',code:'ERR_CANCELED',__CANCEL__:true});
      }
    } while (true); }
    catch (error) {
      error.config = config;
      if (error.__CANCEL__) throw error;
      if (!/^[A-Z][A-Z0-9_]{0,95}$/.test(error.message || "")) {
        const clientCode = error.name === "AbortError" ? "REPLY_ROUTE_CLIENT_TIMEOUT"
          : error instanceof TypeError ? "REPLY_ROUTE_CLIENT_CONNECTION"
          : error instanceof SyntaxError ? "REPLY_ROUTE_CLIENT_RESPONSE_INVALID" : "REPLY_ROUTE_CLIENT_UNKNOWN";
        // Best effort only: a disconnected backend cannot accept diagnostics.
        void fetch(new URL("/toy/letter/route-preview-diagnostic", apiBase), {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({error_code: clientCode}),
        }).catch(() => {});
        error.message = clientCode;
      }
      const messages = {OLIVIA_KEY_REQUIRED:t("还没有连接 Olivia 账户 Key，请先在设置的“回信服务 → Olivia 账户”获取或导入 Key，再寄信。"),REPLY_SERVICE_NOT_CONNECTED:t("回信服务还没有连上你的 Olivia 账户 Key，请在设置的“回信服务 → Olivia 账户”点“连接并保存”，再寄信。"),
        LLM_QUOTA_EXHAUSTED:t("Olivia 余额不足，请在“回信服务 → Olivia 账户”充值后再寄信。"),
        REPLY_ROUTE_CLIENT_TIMEOUT:t("回信形式检测超时，请稍后重试。"),
        REPLY_ROUTE_CLIENT_CONNECTION:t("无法连接回信形式检测服务，请检查本地服务是否运行。"),
        REPLY_ROUTE_CLIENT_RESPONSE_INVALID:t("本地回信形式检测接口返回格式异常，请导出诊断包。"),
        REPLY_ROUTE_CLIENT_UNKNOWN:t("前端回信形式检测失败，请导出诊断包。"),
        LLM_AUTH_FAILED:t("大模型服务认证失败，请检查 API Key 和访问权限。"),
        LLM_RATE_LIMITED:t("大模型服务请求过于频繁，请稍后重试。"),
        LLM_TIMEOUT:t("大模型服务响应超时，请稍后重试。"),
        LLM_TLS_FAILED:t("无法验证大模型服务的 HTTPS 证书。请先同步 Windows 日期、时间和时区；确认使用最新版 Olivia。若使用代理或 HTTPS 检查软件，请检查其证书配置，或换一个可信网络重试。仍失败请导出诊断包；不要关闭证书校验。"),
        LLM_DNS_FAILED:t("无法解析大模型服务地址。请检查服务地址拼写、网络和 DNS 设置，恢复后重试；无需重新导入模型。"),
        LLM_CONNECTION_FAILED:t("与大模型服务的连接失败或中断。请检查网络、代理及防火墙是否允许 Olivia 访问服务地址，稍后重试；持续失败请导出诊断包。"),
        LLM_SERVICE_UNAVAILABLE:t("大模型服务暂时不可用，请稍后重试。持续失败请将诊断包交给服务提供方排查；无需重装本地组件。"),
        LLM_USAGE_PENDING:t("这次模型请求中断，用量等待核对，请暂勿反复寄信并保留诊断包。"),
        LLM_REQUEST_DUPLICATE:t("这次请求已经提交，请先查看原信件状态。"),
        LETTER_IN_PROGRESS:t("这封信正在生成回信，请先等待完成，不要重复寄出。"),
        LETTER_SUPERSEDED:t("这封信已经重新寄出，请回到信箱查看最新一封信的状态。"),
        LETTER_RESEND_NOT_ALLOWED:t("这封信当前不能重寄，请回到信箱刷新状态。"),
        REPLY_ROUTE_INVALID_RESULT:t("大模型返回的回信形式无法识别，请重试；若持续出现，请导出诊断包。"),
        MEM0_EMBEDDING_CACHE_UNAVAILABLE:t("长期记忆模型尚未安装或校验未通过。请打开本地陪伴的长期记忆页面，安装或修复模型后重试。"),
        MEM0_IMPORT_FAILED:t("长期记忆运行组件缺失或无法加载。请在本地陪伴中修复长期记忆组件后重试。"),
        REPLY_ROUTE_INVALID_CONTENT:t("信件内容无法用于检测回信形式，请检查后重试。"),
        VIDEO_TRIAGE_UNAVAILABLE:t("回信形式检测服务暂不可用，请重试；若持续出现，请导出诊断包。"),
        REPLY_ROUTE_PREVIEW_EXPIRED:t("检测期间回信设置发生变化，请重新寄出。"),
        COVER_SOURCE_REQUIRED:t("请先选好要翻唱的歌，再寄出")};
      const code = /^[A-Z][A-Z0-9_]{0,95}$/.test(error.message || "") ? error.message : null;
      if (!resending && code === "COVER_SOURCE_REQUIRED") {
        editor?.select('cover');
        editor?.showCoverNotice?.(messages.COVER_SOURCE_REQUIRED);
      }
      const fallback = error.name === "AbortError" ? t("回信形式检测超时，请稍后重试。")
        : error instanceof TypeError ? t("无法连接回信形式检测服务，请检查本地服务是否运行。")
        : t("回信形式检测失败，请导出诊断包。");
      const memoryImportFailure = /^MEM0_INIT_IMPORT_[A-Z_]+_(?:IMPORT|MODULE_MISSING)$/.test(code || "");
      error.message = (messages[code] || (memoryImportFailure
        ? t("长期记忆运行组件加载失败，当前无法生成回信。请修复长期记忆组件后重试，信件草稿已保留。")
        : fallback)) + (code ? t('（{code}）', {code}) : "") + (resending ? t("本次没有重复寄出。") : t("信件尚未寄出。"));
      throw error;
    }
    requireUnchangedComposer();
    let once;
    let videoOnce;
    if (preview.requested_route && (!preview.ready || preview.needs_confirmation || preview.needs_video_confirmation)) {
      if (!await confirmReplyRoute(preview.requested_route, preview.ready, preview.needs_video_confirmation)) {
        const error = new Error(t("已取消发送，信件内容保留")); error.name = "CanceledError"; error.code = "ERR_CANCELED"; error.__CANCEL__ = true; throw error;
      }
      if (preview.needs_confirmation) once = preview.requested_route;
      if (preview.needs_video_confirmation) videoOnce = preview.requested_route;
    }
    const material = {...(body.material || {}), ...(attachment || {}), route_preview_token: preview.token};
    delete material.filename;
    if (!resending && preview.requires_cover_audio && !material.cover_source_id) {
      rejectMissingCover();
    }
    delete material.route_allow_once;
    delete material.route_video_once;
    const originalCharge=!preview.requires_cover_audio&&['singing_video','voice_song_video','musical_video'].includes(preview.reply_mode);
    try{if(preview.reply_mode!=='text_letter')await requestSetup('/toy/generation/action',{action:'billing_quote',video:preview.video_enabled===true,original:originalCharge});}
    catch(error){error.config=config;error.message=error.code==='GPU_CLIENT_UPDATE_REQUIRED'?t('请重启客户端以更新原创收费确认。草稿已保留。'):error.code==='GPU_INSUFFICIENT_BALANCE'?t('Olivia 可用余额不足，无法预留本次生成费用，请先充值。草稿已保留。'):t('无法核对云端生成费用，请检查云端连接后重试。草稿已保留。');throw error;}
    requireUnchangedComposer();
    if (once) material.route_allow_once = once;
    if (videoOnce) material.route_video_once = videoOnce;
    config.data = {...body, material};
    if (editor && typeof editor.createSendSnapshot === 'function') {
      const snapshot = editor.createSendSnapshot(composerMode, body.content, material);
      const prior = config.transformResponse;
      const transforms = Array.isArray(prior) ? prior.slice() : typeof prior === 'function' ? [prior] : [];
      let settled = false;
      transforms.push((data, _headers, status) => {
        if (!settled) {
          settled = true;
          let parsed = data;
          if (typeof parsed === 'string') {
            try { parsed = JSON.parse(parsed); } catch (_) { parsed = null; }
          }
          const httpOk = typeof status !== 'number' || (status >= 200 && status < 300);
          if (httpOk && parsed && typeof parsed === 'object' && parsed.code === 0) {
            try { editor.confirmSent(snapshot); } catch (_) {}
          }
        }
        return data;
      });
      config.transformResponse = transforms;
    }
    return config;
  };
  const mountProactiveSetting = (section) => {
    if (!document.createElement) return;
    let dirty = false;
    const container = document.createElement("div");
    container.setAttribute("data-olivia-proactive-settings", "true");
    container.className = "flex flex-col gap-3";
    const heading = text("div", t("主动写信"), "text-text-body text-title-m");
    const description = text(
      "p",
      t("林离会在允许的时间主动写一封信。信件完成后才会进入信箱，写信期间普通寄信会暂时锁定。"),
      "text-text-secondary text-body-m font-regular"
    );
    const optionStyle = document.createElement("style");
    optionStyle.textContent = `
      [data-olivia-proactive-settings] .olivia-proactive-option {
        display:flex; align-items:center; justify-content:space-between; gap:24px;
        min-height:72px; padding:16px 0; border-bottom:1px solid #343536;
        cursor:pointer; box-sizing:border-box;
      }
      [data-olivia-proactive-settings] .olivia-proactive-copy {min-width:0; display:flex; flex-direction:column; gap:6px;}
      [data-olivia-proactive-settings] .olivia-proactive-switch {
        appearance:none; -webkit-appearance:none; position:relative; flex:0 0 44px;
        width:44px; height:26px; margin:0; padding:0; border:1px solid #777772;
        border-radius:99px; background:#28292b; cursor:pointer;
      }
      [data-olivia-proactive-settings] .olivia-proactive-switch::before {
        content:''; position:absolute; top:3px; left:3px; width:18px; height:18px;
        border-radius:50%; background:#b8b6ae; transition:transform 160ms ease-out;
      }
      [data-olivia-proactive-settings] .olivia-proactive-switch:checked {background:#d9d5c9; border-color:#d9d5c9;}
      [data-olivia-proactive-settings] .olivia-proactive-switch:checked::before {transform:translateX(18px); background:#28292b;}
      [data-olivia-proactive-settings] .olivia-proactive-switch:focus-visible {outline:2px solid #eee9dd; outline-offset:4px;}
      [data-olivia-proactive-settings] .olivia-proactive-option:hover .olivia-proactive-switch {border-color:#eee9dd;}
      [data-olivia-proactive-settings] .olivia-proactive-switch:disabled {opacity:.45; cursor:default;}
      @media(prefers-reduced-motion:reduce) {[data-olivia-proactive-settings] .olivia-proactive-switch::before {transition:none;}}
    `;
    const makeOption = (label, checked, detail) => {
      const row = document.createElement("label");
      row.className = "olivia-proactive-option text-text-body text-body-m";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.className = "olivia-proactive-switch";
      input.setAttribute("role", "switch");
      input.setAttribute("aria-label", label);
      input.checked = checked;
      input.addEventListener("change", () => { void persist(input); });
      const copy = document.createElement("span");
      copy.className = "olivia-proactive-copy";
      copy.append(text("span", label, "text-text-body text-body-m"),
        text("span", detail, "text-text-secondary text-caption-m font-regular"));
      row.append(copy, input);
      return { row, input };
    };
    const voiceNote = text("p", t("主动信语音始终开启。"), "text-text-secondary text-body-m");
    const loginCheck = makeOption(t("登录后检查来信"), proactiveState.login_check_enabled, t("登录 Windows 后，在后台检查是否有适合寄出的主动来信。"));
    const status = text("p", t("正在读取主动写信设置…"), "text-text-secondary text-caption-m");
    status.setAttribute("role", "status");
    // Each switch saves on change. A failed save puts that switch back.
    const persist = async (changed) => {
      const inputs = [loginCheck.input];
      dirty = true;
      inputs.forEach((input) => { input.disabled = true; });
      status.textContent = t("正在保存主动写信设置…");
      try {
        await saveProactiveSettings({
          enabled: true,
          allow_voice: true,
          login_check_enabled: loginCheck.input.checked,
        });
        status.textContent = t("主动写信设置已保存。");
      } catch (error) {
        changed.checked = !changed.checked;
        const failures = {PROACTIVE_LOGIN_UNAVAILABLE:t("登录启动暂时不可用，已恢复原设置；可以先关闭登录检查。"),
          PROACTIVE_STORAGE_UNAVAILABLE:t("设置没有保存，已恢复原设置。请检查磁盘空间后重试。")};
        status.textContent = failures[error?.code] || t("主动写信设置没有保存，已恢复原设置，请稍后重试。");
      } finally {
        dirty = false;
        inputs.forEach((input) => { input.disabled = false; });
        reportGroupStatus(container, "proactive", t("主动联系已开启"));
      }
    };
    const render = (payload) => {
      if (dirty) return;

      loginCheck.input.checked = payload.login_check_enabled === true;
      reportGroupStatus(container, "proactive", t("主动联系已开启"));
      if (payload.busy) {
        status.textContent = t("林离正在写信。普通寄信暂时锁定。");
      } else if (payload.reason && payload.reason !== "PROACTIVE_STATUS_UNAVAILABLE") {
        const reasons = {disabled:t("主动联系已开启，等待服务就绪。"), waiting:t("主动写信已开启，等待合适的时间和话题。"), considering:t("林离在考虑要不要写信。"),
          no_opportunity:t("暂时没有新的话题。"), deferred:t("这次先不写，晚些再看看。"), retry_later:t("暂时未能完成检查，稍后会重试。")};
        status.textContent = reasons[payload.reason] || t("主动写信已开启。");
      }
    };
    proactiveStateListeners.add(render);
    container.append(optionStyle, heading, description, voiceNote, loginCheck.row, status);
    section.append(container);
    status.textContent = proactiveState.busy ? t("林离正在写信。普通寄信暂时锁定。") : t("主动写信设置尚未读取。");
  };

  const mountVideoReplySetting = (section) => {
    const container = document.createElement("div");
    container.setAttribute("data-olivia-reply-routes", "true");
    container.className = "flex flex-col gap-4";
    container.append(text("div", t("回信能力"), "text-text-body text-title-m"),
      text("p", t("林离会在允许的范围内决定怎样回信，也会听取你的明确要求。语音始终开启；可选择是否允许视频。"), "text-text-secondary text-body-m font-regular"));
    const choices = document.createElement("div"); choices.setAttribute("role", "radiogroup"); choices.setAttribute("aria-label", t("回信能力档位"));
    const labels = {audio:t("文字＋声音"),video:t("文字＋声音＋视频")};
    const descriptions = {text:t("通过文字回信。"),audio:t("可回复文字，也可用说话、唱歌或两者组合的音频。"),video:t("文字、声音和视频都可使用，由本次内容决定。")};
    let selected = null, busy = false, imageEnabled = false, imageResolution = '1K', imageModel = '', imageCapability = null;
    const imageControls = document.createElement('div'); imageControls.style.cssText='display:flex;gap:8px;align-items:center;flex-wrap:wrap';
    const imageToggle = button(t('图片'),()=>{if(busy)return;imageEnabled=!imageEnabled;void persist();});
    imageToggle.setAttribute('aria-label',t('允许林离回复图片'));
    const imageSizes = document.createElement('select'); imageSizes.setAttribute('aria-label',t('图片分辨率'));
    imageSizes.addEventListener('change',()=>{imageResolution=imageSizes.value;void persist();});
    const imageModelLabel=document.createElement('label');imageModelLabel.append(text('span',t('图片模型')));
    const imageModels=document.createElement('select');imageModels.setAttribute('aria-label',t('图片模型'));imageModelLabel.append(imageModels);
    const selectedImageModel=()=>imageCapability?.models?.find(item=>item.id===(imageModel||imageCapability.default_model));
    const modelResolutions=()=>selectedImageModel()?.resolutions||['1K','2K','4K'];
    const imagePriceLabel=range=>range[0]===range[1]?`¥${(range[0]/100).toFixed(2)}`:`¥${(range[0]/100).toFixed(2)}–¥${(range[1]/100).toFixed(2)}`;
    const fillOptions=(select,items,value)=>{
      select.textContent='';
      for(const item of items){const option=document.createElement('option');option.value=item.id;option.textContent=item.label;option.disabled=item.disabled===true;select.append(option);}
      select.value=value;
    };
    imageModels.addEventListener('change',()=>{
      imageModel=imageModels.value;
      const resolutions=modelResolutions();if(!resolutions.includes(imageResolution))imageResolution=resolutions[0];
      void persist();
    });
    imageControls.append(imageToggle,imageModelLabel,imageSizes);
    const imageHelp=text('p','','text-text-secondary text-caption-m');
    const imageCatalogStatus=text('p','','text-text-secondary text-caption-m');imageCatalogStatus.setAttribute('role','status');
    let catalogRetry=0, catalogTimer=null;
    const retryCatalog=()=>{
      if(imageCapability){clearTimeout(catalogTimer);catalogTimer=null;imageCatalogStatus.textContent='';return;}
      if(catalogRetry>=3&&catalogTimer===null){imageCatalogStatus.textContent='';return;}
      imageCatalogStatus.textContent=t('正在读取可用的图片模型…');
      if(catalogTimer!==null||!container.isConnected)return;
      catalogTimer=setTimeout(async()=>{
        catalogTimer=null;
        if(!container.isConnected)return;
        catalogRetry++;
        await hydrate(true);
      },[2000,5000,10000][catalogRetry]);
    };
    const nodes = {};
    const detail = text("p", "", "text-text-secondary text-body-m font-regular");
    const status = text("p", t("正在读取设置…"), "text-text-secondary text-caption-m font-regular"); status.setAttribute("role", "status");
    const render = () => {
      imageToggle.disabled=busy || selected===null;imageToggle.setAttribute('aria-pressed',String(imageEnabled));
      const models=imageCapability?.models||[];
      imageModelLabel.hidden=!imageEnabled||models.length===0;imageModels.disabled=busy||selected===null;
      const options=[{id:'',label:t('服务默认')},...models.map(item=>({id:item.id,label:item.display_name}))];
      if(imageModel&&!models.some(item=>item.id===imageModel))options.push({id:imageModel,label:t('当前模型暂不可用'),disabled:true});
      fillOptions(imageModels,options,imageModel);
      const prices=selectedImageModel()?.price_ranges_cents;
      const resolutions=modelResolutions(),sizes=resolutions.map(id=>({id,label:prices?.[id]?`${id} · ${imagePriceLabel(prices[id])}${prices[id][0]===prices[id][1]?t('（固定）'):''}`:id}));
      if(!resolutions.includes(imageResolution))sizes.push({id:imageResolution,label:t('{resolution}（当前模型不可用）', {resolution: imageResolution}),disabled:true});
      fillOptions(imageSizes,sizes,imageResolution);
      const range=prices?.[imageResolution];
      const imagePriceHelp=range?(range[0]===range[1]?t('当前分辨率固定价 {price} / 张，无随机浮动。', {price: imagePriceLabel(range)}):t('当前分辨率每张 {price}，每单小幅随机浮动。', {price: imagePriceLabel(range)})):t('费用按模型和分辨率确定，每单小幅随机浮动。');
      imageHelp.textContent=t('图片仅云端生成，可随文字或语音回信，也适用于 QQ，每次最多 1 张。')+imagePriceHelp+t('提交时锁定并预留本单报价，重试不变价，失败释放预留。用于记忆的图片识别另按中转用量计费。实际像素随构图变化。');
      imageSizes.hidden=!imageEnabled;imageSizes.disabled=busy||selected===null;imageHelp.hidden=!imageEnabled;
      Object.entries(nodes).forEach(([key,node])=>{
        node.disabled=busy || selected===null; node.setAttribute("aria-checked",String(selected===key));
      });
      detail.textContent=descriptions[selected] || "";
      reportGroupStatus(container, "reply-tier", labels[selected] ? labels[selected] + (imageEnabled ? t(" · 允许图片") : "") : "");
    };
    Object.entries(labels).forEach(([key,label])=>{
      const choice=button(label,()=>{if(busy||selected===key)return;selected=key;void persist();});
      choice.setAttribute("role","radio"); nodes[key]=choice; choices.append(choice);
    });
    // Every choice saves immediately; a failed save restores what is stored.
    const persist=async()=>{
      busy=true;render();
      try { await routeRequest("/toy/settings/reply-routes",{request_id:videoReplyRequestId(),tier:selected,image:{enabled:imageEnabled,resolution:imageResolution,...(imageModel?{model:imageModel}:{})}});
        status.textContent=t("已保存。已接收的信件继续按原设置处理。");busy=false;render(); }
      catch (_) { busy=false;await hydrate();status.textContent=t("没有保存成功，已恢复为原来的设置，请重试。"); }
    };
    const hydrate=async(catalogOnly=false)=>{
      try {
        const result=await routeRequest("/toy/settings/reply-routes");
        imageCapability=result.image_capability||imageCapability;
        if(catalogOnly&&selected!==null)return;
        if(busy)return;
        selected=result.tier === 'video' ? 'video' : 'audio';
        imageEnabled=result.image?.enabled===true;imageResolution=result.image?.resolution||'1K';
        imageModel=result.image?.model||'';imageCapability=result.image_capability||null;
        if(!labels[selected]) throw Error("invalid tier");
        status.textContent=result.tier_configured===false ? t("当前沿用旧设置，点选一个档位即统一生效。") : "";
      } catch (_) { if(selected===null)status.textContent=t("设置读取失败，请稍后重新打开设置页。"); }
      finally { render();retryCatalog(); }
    };
    container.append(choices,detail,imageControls,imageHelp,imageCatalogStatus,status);section.append(container);
    refreshVideoReplySetting=()=>container.isConnected ? hydrate() : Promise.resolve(); void hydrate();
  };

  const wardrobeStyle = () => {
    const style=document.createElement('style');style.textContent=`
      [data-olivia-wardrobe-page]{width:100%;height:100%;min-height:0;display:flex;flex-direction:column;gap:20px;color:#e9e3d8;-webkit-app-region:no-drag}
      .ow-page-header{height:40px;display:flex;align-items:center;flex-shrink:0}
.ow-page-header h1{font-size:30px;margin:0;font-weight:700}
.ow-breadcrumb{display:flex;gap:14px;align-items:center;min-height:40px;flex-shrink:0;font-size:14px;color:#bcb5aa}
      .ow-breadcrumb a{display:inline-flex;gap:8px;align-items:center;color:#e9e3d8;text-decoration:none;padding:8px 0}
      .ow-breadcrumb svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.6}
      [data-olivia-wardrobe]{--ow-paper:#e4d8c3;--ow-muted:#b9b1a5;box-sizing:border-box;background:#1b1c1e;color:#e9e3d8;padding:28px 36px;min-height:0;overflow-y:auto;overflow-x:hidden;flex:1;border-radius:12px}
      [data-olivia-wardrobe] *{box-sizing:border-box}
      [data-olivia-wardrobe] h1,[data-olivia-wardrobe] h2,[data-olivia-wardrobe] p{margin:0}
      .ow-heading{display:flex;justify-content:space-between;gap:24px;align-items:flex-start;padding-bottom:22px;border-bottom:1px solid #49443c}
      .ow-heading h1{font-size:32px;font-weight:500;line-height:1.4;letter-spacing:.02em}
      .ow-heading p{font-size:14px;line-height:1.8;color:var(--ow-muted);margin-top:10px;max-width:52ch}
      .ow-current{font-size:13px;line-height:1.7;color:var(--ow-muted);text-align:right;min-width:120px;padding-top:5px}
      .ow-current strong{display:block;font-size:16px;font-weight:500;color:var(--ow-paper);margin-top:4px}
      .ow-interior{display:grid;grid-template-columns:220px minmax(0,1fr);gap:40px;margin-top:24px}
      .ow-rail{display:flex;flex-direction:column;gap:0;position:relative;align-self:start}
      [data-olivia-wardrobe] button{font:inherit;cursor:pointer;-webkit-app-region:no-drag}
      [data-olivia-wardrobe] .ow-style{display:flex;align-items:center;gap:14px;width:100%;min-height:64px;padding:10px 12px;background:transparent;color:#c4bcae;text-align:left;border:0;border-bottom:1px solid #3c3b37;border-radius:0}
      .ow-style svg{width:26px;height:26px;flex-shrink:0;fill:none;stroke:currentColor;stroke-width:1.35;stroke-linecap:round;stroke-linejoin:round}
      .ow-style strong{display:block;font-size:16px;font-weight:500;line-height:1.6}
      .ow-style small{display:block;font-size:11px;color:#a9a297;line-height:1.5;min-height:16px}
      [data-olivia-wardrobe] .ow-style[aria-selected=true]{background:var(--ow-paper);color:#29251e}
      .ow-style[aria-selected=true] small{color:#5c5447}
      [data-olivia-wardrobe] .ow-style:hover:not(:disabled):not([aria-selected=true]){background:#272725;color:#eee7dc}
      .ow-look{min-width:0;padding-top:8px}
      .ow-look-header{display:flex;justify-content:space-between;gap:20px;align-items:center}
      .ow-look h2{font-size:30px;line-height:1.4;font-weight:500;letter-spacing:.02em;color:var(--ow-paper)}
      .ow-swatches{display:flex;gap:7px;flex-shrink:0}
      .ow-swatches span{width:22px;height:22px;border-radius:50%;outline:1px solid #fff2;outline-offset:2px}
      .ow-description{font-size:14px;color:var(--ow-muted);line-height:1.8;margin-top:14px!important;max-width:55ch;min-height:44px}
      .ow-pieces{margin:26px 0 0;padding:0}
      .ow-piece{display:grid;grid-template-columns:80px minmax(0,1fr);gap:18px;padding:18px 0;border-top:1px solid #3c3b37}
      .ow-piece dt{font-size:12px;line-height:1.9;color:var(--ow-muted)}
      .ow-piece dd{margin:0;font-size:16px;line-height:1.6;color:#e9e3d8;overflow-wrap:anywhere}
      .ow-today{margin-top:18px!important;font-size:13px;line-height:1.8;color:var(--ow-paper)}
      .ow-gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin-top:22px}
      .ow-gallery:has(.ow-garment:only-child){grid-template-columns:minmax(0,320px)}
      .ow-garment{margin:0;min-width:0}.ow-garment img{display:block;width:100%;aspect-ratio:3/4;object-fit:contain;background:#f7f6f2;border-radius:8px}
      .ow-garment figcaption{padding-top:9px;color:var(--ow-muted);font-size:12px;line-height:1.6;overflow-wrap:anywhere}
      .ow-purchase{margin-top:10px;border:1px solid #7e7465;border-radius:6px;background:transparent;color:inherit;padding:8px 12px;font:inherit;cursor:pointer}.ow-purchase:disabled{opacity:.6;cursor:default}
      .ow-image-error{aspect-ratio:3/4;display:flex;align-items:center;justify-content:center;background:#292927;color:var(--ow-muted);font-size:13px;border-radius:8px;padding:12px}
      @media(max-width:900px){.ow-gallery{grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}
      .ow-footer{margin-top:20px;padding-top:20px;border-top:1px solid #49443c;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
      [data-olivia-wardrobe] .ow-apply{background:var(--ow-paper);color:#28241f;border:0;border-radius:8px;padding:12px 26px;min-height:46px;font-size:15px;font-weight:600}
      [data-olivia-wardrobe] .ow-apply:hover:not(:disabled){background:#f0e4cf}
      [data-olivia-wardrobe] .ow-apply:disabled{background:#33312c;color:#ccc2b0;cursor:default}
      .ow-footer p{font-size:12px;line-height:1.8;color:var(--ow-muted);max-width:42ch}
      .ow-feedback{display:flex;align-items:center;gap:18px;margin-top:20px;min-height:24px}
      .ow-feedback p{font-size:13px;line-height:1.8;color:#d4c8b5}
      [data-olivia-wardrobe] .ow-retry{padding:8px 12px;color:var(--ow-paper);background:transparent;border:1px solid #6d6558;border-radius:8px;flex-shrink:0}
      [data-olivia-wardrobe] button:focus-visible,.ow-breadcrumb a:focus-visible{outline:2px solid #e4d8c3;outline-offset:4px}
      [data-olivia-wardrobe] .ow-style:disabled{opacity:.55;cursor:wait}
      [data-olivia-wardrobe] [hidden]{display:none!important}
      @media(max-width:900px){[data-olivia-wardrobe]{padding:26px}.ow-interior{grid-template-columns:180px minmax(0,1fr);gap:26px}.ow-heading h1{font-size:28px}.ow-look h2{font-size:26px}}
      @media(max-width:650px){[data-olivia-wardrobe]{padding:24px 20px}.ow-heading{gap:12px;flex-direction:column;padding-bottom:20px}.ow-current{text-align:left;padding:0;display:flex;gap:12px;align-items:center}.ow-current strong{margin:0;font-size:14px}.ow-interior{grid-template-columns:1fr;gap:24px;margin-top:20px}.ow-rail{flex-direction:row;overflow-x:auto;padding:0 0 8px;scrollbar-width:thin}.ow-rail .ow-style{width:auto;flex-shrink:0;padding:10px 14px;min-height:60px;border-bottom:0}.ow-style svg{width:20px;height:20px}.ow-style strong{font-size:14px}.ow-look{padding:0}.ow-pieces{margin-top:18px}.ow-piece{padding:18px 0;grid-template-columns:64px minmax(0,1fr);gap:12px}.ow-look h2{font-size:25px}.ow-feedback{align-items:flex-start}}
    `;return style;
  };

  const STICKER_PACK_PAGE = "bside-moon.cn/stickers.html";
  const mountStickerPacks = (section) => {
    const row = document.createElement("div");
    row.className = "olivia-group-row";
    const copy = document.createElement("div");
    copy.className = "flex flex-col gap-1";
    const state = text("span", t("表情包：正在读取……"), "text-text-body text-body-m");
    const detail = text("span", "", "text-text-secondary text-body-m");
    copy.append(state, detail);
    const stickerPackRequest = async (action) => {
      const response = await fetch(new URL("/toy/sticker-packs" + action, apiBase), {
        method: action ? "POST" : "GET", cache: "no-store", credentials: "omit",
        headers: { "Accept": "application/json", "Content-Type": "application/json", [CONFIRM_HEADER]: CONFIRM_VALUE },
        ...(action ? { body: "{}" } : {}),
      });
      const result = await response.json();
      const data = result && result.data;
      if (!response.ok || !data || !Array.isArray(data.packs)) throw new Error("STICKER_PACK_FOLDER_UNAVAILABLE");
      return data;
    };
    const render = (data) => {
      const ready = data.packs.filter((pack) => pack.installed === pack.total).map((pack) => pack.name);
      state.textContent = ready.length
        ? t("表情包：线稿（自带）、{packs}", {packs: ready.join(t("、"))})
        : t("表情包：线稿（自带）");
      detail.textContent = t("更多风格可在 {page} 下载，解压到表情包文件夹后，林离在 QQ 里就会使用。文件夹：{folder}", {page: STICKER_PACK_PAGE, folder: data.folder});
    };
    const open = button(t("打开表情包文件夹"), async () => {
      try { render(await stickerPackRequest("/open")); }
      catch (_error) { detail.textContent = t("无法打开表情包文件夹，请稍后重试。"); }
    });
    row.append(copy, open);
    section.append(row);
    stickerPackRequest("").then(render).catch(() => { state.textContent = t("表情包：线稿（自带）"); });
  };

  const mountWardrobeSetting = (section) => {
    const panel=document.createElement('section');panel.setAttribute('data-olivia-wardrobe','');
    const heading=document.createElement('header');heading.className='ow-heading';
    const intro=document.createElement('div');intro.append(text('h1',t('林离的衣橱')),text('p',t('你指定喜欢的风格，具体搭配交给林离。')));
    const current=document.createElement('div');current.className='ow-current';current.append(text('span',t('当前风格')));
    const currentLabel=text('strong',t('读取中'));current.append(currentLabel);heading.append(intro,current);
    const interior=document.createElement('div');interior.className='ow-interior';
    const rail=document.createElement('div');rail.className='ow-rail';rail.setAttribute('role','tablist');rail.setAttribute('aria-label',t('穿衣风格'));rail.setAttribute('aria-orientation','vertical');
    const compact=window.matchMedia('(max-width:650px)');
    const syncOrientation=()=>rail.setAttribute('aria-orientation',compact.matches?'horizontal':'vertical');
    compact.addEventListener('change',syncOrientation);syncOrientation();
    panel._wardrobeCleanup=()=>compact.removeEventListener('change',syncOrientation);
    const look=document.createElement('section');look.className='ow-look';look.id='olivia-wardrobe-look';look.setAttribute('role','tabpanel');look.setAttribute('aria-label',t('搭配详情'));
    const lookHeader=document.createElement('div');lookHeader.className='ow-look-header';
    const title=text('h2',t('正在打开衣橱'));const swatches=document.createElement('div');swatches.className='ow-swatches';swatches.setAttribute('aria-hidden','true');lookHeader.append(title,swatches);
    const description=text('p','','ow-description');const pieces=document.createElement('dl');pieces.className='ow-pieces';
    const today=text('p','','ow-today');const gallery=document.createElement('div');gallery.className='ow-gallery';gallery.setAttribute('aria-label',t('风格参考搭配'));
    const footer=document.createElement('div');footer.className='ow-footer';
    const apply=button(t('正在读取'),()=>{void persist();});apply.className='ow-apply';
    footer.append(apply,text('p',t('选定风格后立即生效。已经提交的生成任务保留原穿搭。')));
    look.append(lookHeader,description,today,footer,gallery,pieces);interior.append(rail,look);
    const feedback=document.createElement('div');feedback.className='ow-feedback';
    const status=text('p',t('正在读取衣橱…'));status.setAttribute('role','status');
    const retry=button(t('重新读取'),()=>{void load();});retry.className='ow-retry';retry.hidden=true;feedback.append(status,retry);
    let selected=null,preview=null,busy=false,styles=[],daily=null,purchases=null,pinned=null,pinnable=false;const tabs=[];
    const purchaseNote=text('p','');intro.append(purchaseNote);
    const render=()=>{
      const saved=styles.find(style=>style.style_id===selected),outfit=styles.find(style=>style.style_id===preview);
      currentLabel.textContent=saved?.label||t('尚未读取');
      purchaseNote.textContent=purchases?t('服装每件 ¥5，一次解锁长期使用；还可自选免费领取 {remaining} / 3 件。原版日常免费。', {remaining: purchases.free_remaining}):'';
      for(const tab of tabs){tab.disabled=busy;tab.setAttribute('aria-selected',String(tab.dataset.style===preview));tab.tabIndex=tab.dataset.style===preview?0:-1;tab.querySelector('small').textContent=tab.dataset.style===selected?t('已选择'):tab.dataset.style===preview?t('正在查看'):'';}
      if(outfit){
        look.setAttribute('aria-labelledby','ow-style-'+outfit.style_id);
        title.textContent=outfit.label;description.textContent=outfit.description;pieces.replaceChildren();swatches.replaceChildren();
        gallery.replaceChildren();
        const chosen=styles.flatMap(style=>style.looks||[]).find(item=>item.look_id===daily?.look_id);
        today.textContent=daily?t('今天的穿搭：{look}', {look: chosen?.label||daily.look_id}):selected==='original'?t('今天沿用原版日常。'):t('林离会在下一张人物照片中挑选今天的搭配。');
        for(const item of outfit.looks||[]){
          const figure=document.createElement('figure');figure.className='ow-garment';
          const image=document.createElement('img');image.alt=item.label;image.loading='lazy';image.src=item.image_url;
          image.addEventListener('error',()=>{image.replaceWith(text('span',t('参考图暂未加载，请重新读取。'),'ow-image-error'));},{once:true});
          const caption=text('figcaption',item.label+(daily?.look_id===item.look_id?t(' · 今日穿搭'):''));figure.append(image,caption);gallery.append(figure);
          if(purchases){
            const owned=purchases.owned.includes(item.look_id),wearing=pinned===item.look_id;
            let armed=false;const cap=purchases.free_remaining>0?0:500;
            const claim=owned&&pinnable?button(wearing?t('正在穿'):t('穿这件'),()=>{void wear(item);}):button(owned?t('已拥有'):cap===0?t('免费领取'):t('¥5 解锁'),()=>{
              if(!armed){armed=true;claim.textContent=cap===0?t('确认免费领取'):t('确认购买 · ¥5');status.textContent=cap===0?t('领取「{name}」会占用一个免费自选名额。', {name: item.label}):t('购买「{name}」将从余额扣除 ¥5，解锁后长期可用。', {name: item.label});return;}
              void acquire(item,cap);
            });
            claim.disabled=busy||owned&&(!pinnable||wearing);claim.className='ow-purchase';figure.append(claim);
          }
        }
        gallery.hidden=!(outfit.looks||[]).length;
        for(const [i,value] of (outfit.pieces||[]).entries()){const row=document.createElement('div');row.className='ow-piece';row.append(text('dt',[t('上装'),t('下装'),t('鞋履与配饰')][i]||t('搭配')),text('dd',value));pieces.append(row);}
        for(const color of outfit.colors||[]){if(!/^#[0-9a-f]{6}$/i.test(color))continue;const swatch=document.createElement('span');swatch.style.backgroundColor=color;swatches.append(swatch);}
      }
      apply.disabled=busy||selected===null||preview===selected||Boolean(purchases&&preview!=='original'&&!(outfit?.looks||[]).some(item=>purchases.owned.includes(item.look_id)));
      apply.textContent=busy?t('正在保存…'):preview===selected&&selected!==null?t('已指定此风格'):t('指定这个风格');retry.disabled=busy;
    };
    const browse=value=>{preview=value;render();};
    const acquire=async(item,cap)=>{
      if(busy||!purchases||purchases.owned.includes(item.look_id))return;
      busy=true;render();status.textContent=t('正在解锁…');
      try{
        const result=await routeRequest('/toy/world/wardrobe',{request_id:videoReplyRequestId(),look_id:item.look_id,max_charge_cents:cap},{confirmed:true});
        purchases=result.purchases;daily=result.daily_outfit||null;selected=result.wardrobe.style_id;pinned=result.pinned_look||null;
        status.textContent=t('已解锁「{name}」，可以指定此风格供林离搭配。', {name: item.label});
      }catch(_){status.textContent=t('未确认解锁成功，请重新读取衣橱。余额不足请先充值；免费名额若已用完，需要另行确认 ¥5 购买。');retry.hidden=false;}
      finally{busy=false;render();}
    };
    const wear=async item=>{
      if(busy||!pinnable||pinned===item.look_id)return;
      busy=true;render();status.textContent=t('正在换上…');
      try{
        const result=await routeRequest('/toy/world/wardrobe',{request_id:videoReplyRequestId(),look_id:item.look_id},{confirmed:true});
        if(result.pinned_look!==item.look_id)throw Error('not worn');
        pinned=result.pinned_look;daily=result.daily_outfit||null;selected=result.wardrobe.style_id;purchases=result.purchases||purchases;
        status.textContent=t('林离今天穿「{name}」。重新指定风格后，搭配交还给林离。', {name: item.label});
      }catch(_){status.textContent=t('没有换成功，请重新读取衣橱后再试。');retry.hidden=false;}
      finally{busy=false;render();}
    };
    rail.addEventListener('keydown',event=>{
      if(!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp','Home','End'].includes(event.key)||busy||!tabs.length)return;
      event.preventDefault();const index=tabs.findIndex(tab=>tab.dataset.style===preview);
      const next=event.key==='Home'?0:event.key==='End'?tabs.length-1:(index+(['ArrowRight','ArrowDown'].includes(event.key)?1:-1)+tabs.length)%tabs.length;
      browse(tabs[next].dataset.style);tabs[next].focus();
    });
    const persist=async()=>{
      if(busy||selected===null||preview===selected)return;
      const value=preview;busy=true;render();status.textContent=t('正在保存风格…');
      try{
        const result=await routeRequest('/toy/world/wardrobe',{request_id:videoReplyRequestId(),style_id:value},{confirmed:true});
        if(!styles.some(style=>style.style_id===result.wardrobe?.style_id))throw Error('invalid wardrobe');
        selected=result.wardrobe.style_id;daily=result.daily_outfit||null;pinned=result.pinned_look||null;
        status.textContent=selected===value?t('风格已生效，林离会按新风格挑选搭配。'):t('当前风格已由其他客户端更新，请重新读取。');
      }catch(_){status.textContent=t('没有保存成功，当前风格仍是{style}。可以重新尝试。', {style: styles.find(style=>style.style_id===selected)?.label||t('原来的风格')});}
      finally{busy=false;render();}
    };
    const load=async()=>{
      if(busy)return;busy=true;render();status.textContent=t('正在读取衣橱…');
      try{
        const result=await routeRequest('/toy/world/wardrobe');
        if(!Array.isArray(result.wardrobe_styles)||!result.wardrobe_styles.some(style=>style.style_id===result.wardrobe?.style_id))throw Error('invalid wardrobe');
        styles=result.wardrobe_styles;selected=preview=result.wardrobe.style_id;daily=result.daily_outfit||null;purchases=result.purchases||null;tabs.length=0;rail.replaceChildren();
        pinnable='pinned_look' in result;pinned=result.pinned_look||null;  // older servers cannot dress her in one exact look
        for(const style of styles){
          const tab=button('',()=>browse(style.style_id));tab.className='ow-style';tab.dataset.style=style.style_id;tab.id='ow-style-'+style.style_id;
          tab.setAttribute('role','tab');tab.setAttribute('aria-controls',look.id);tab.setAttribute('aria-label',style.label);
          const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');icon.setAttribute('viewBox','0 0 28 28');icon.setAttribute('aria-hidden','true');
          const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d','M11 7a3 3 0 1 1 5 2l-2 2v3L3 21q-1 2 2 2h18q3 0 2-2l-11-7');icon.append(path);
          const copy=document.createElement('span');copy.append(text('strong',style.label),text('small',''));tab.append(icon,copy);tabs.push(tab);rail.append(tab);
        }
        status.textContent='';retry.hidden=true;
      }catch(_){selected=null;status.textContent=t('云端衣橱暂时无法读取。请确认已连接 Olivia 账户，再重新读取。');retry.hidden=false;}
      finally{busy=false;render();}
    };
    panel.append(heading,interior,feedback);section.append(wardrobeStyle(),panel);render();void load();
    return panel;
  };

  // Her QQ life around the chat (2.5.0): each part has its own switch, saved as it changes.
  const mountQqExtras = (section) => {
    if (!document.createElement) return;
    const container = document.createElement("div");
    container.setAttribute("data-olivia-qq-extras", "true");
    container.className = "flex flex-col gap-3";
    const style = document.createElement("style");
    style.textContent = `
      [data-olivia-qq-extras] .olivia-qq-option{display:flex;align-items:center;justify-content:space-between;gap:24px;
        min-height:64px;padding:12px 0;border-bottom:1px solid #343536;cursor:pointer;box-sizing:border-box}
      [data-olivia-qq-extras] .olivia-qq-copy{min-width:0;display:flex;flex-direction:column;gap:6px}
      [data-olivia-qq-extras] .olivia-qq-switch{appearance:none;-webkit-appearance:none;position:relative;flex:0 0 44px;
        width:44px;height:26px;margin:0;padding:0;border:1px solid #777772;border-radius:99px;background:#28292b;cursor:pointer}
      [data-olivia-qq-extras] .olivia-qq-switch::before{content:'';position:absolute;top:3px;left:3px;width:18px;height:18px;
        border-radius:50%;background:#b8b6ae;transition:transform 160ms ease-out}
      [data-olivia-qq-extras] .olivia-qq-switch:checked{background:#d9d5c9;border-color:#d9d5c9}
      [data-olivia-qq-extras] .olivia-qq-switch:checked::before{transform:translateX(18px);background:#28292b}
      [data-olivia-qq-extras] .olivia-qq-switch:focus-visible{outline:2px solid #eee9dd;outline-offset:4px}
      [data-olivia-qq-extras] .olivia-qq-switch:disabled{opacity:.45;cursor:default}
      @media(prefers-reduced-motion:reduce){[data-olivia-qq-extras] .olivia-qq-switch::before{transition:none}}
    `;
    const options = [
      ["qzone", t("QQ 空间"), t("她偶尔发说说，配当天发给你的照片；也会给你的说说点赞、评论，回复你的评论。")],
      ["status", t("QQ 状态"), t("她的 QQ 状态跟着她正在做的事变化，比如练琴中、睡觉中。")],
      ["like", t("名片点赞"), t("她每天给你的 QQ 名片点赞。")],
      ["gestures", t("戳一戳"), t("她偶尔在 QQ 里戳你一下。")],
    ];
    const status = text("p", t("正在读取…"), "text-text-secondary text-caption-m");
    status.setAttribute("role", "status");
    const inputs = {};
    let busy = false;
    const persist = async (changed) => {
      if (busy) return;
      busy = true;
      Object.values(inputs).forEach((input) => { input.disabled = true; });
      status.textContent = t("正在保存…");
      try {
        const body = Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.checked]));
        await routeRequest("/toy/qq/extras", body, {confirmed: true});
        status.textContent = t("已保存。");
      } catch (_error) {
        changed.checked = !changed.checked;
        status.textContent = t("没有保存成功，已恢复原设置，请稍后重试。");
      } finally {
        busy = false;
        Object.values(inputs).forEach((input) => { input.disabled = false; });
      }
    };
    const rows = options.map(([key, label, detail]) => {
      const row = document.createElement("label");
      row.className = "olivia-qq-option text-text-body text-body-m";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.className = "olivia-qq-switch";
      input.setAttribute("role", "switch");
      input.setAttribute("aria-label", label);
      input.disabled = true;
      input.addEventListener("change", () => { void persist(input); });
      inputs[key] = input;
      const copy = document.createElement("span");
      copy.className = "olivia-qq-copy";
      copy.append(text("span", label, "text-text-body text-body-m"),
        text("span", detail, "text-text-secondary text-caption-m font-regular"));
      row.append(copy, input);
      return row;
    });
    container.append(style, text("div", t("QQ 里的小动作"), "text-text-body text-title-m"), ...rows, status);
    section.append(container);
    routeRequest("/toy/qq/extras").then((value) => {
      for (const [key, input] of Object.entries(inputs)) { input.checked = value[key] !== false; input.disabled = false; }
      status.textContent = "";
    }).catch(() => { status.textContent = t("暂时读取不到这些设置，请稍后再打开。"); });
  };

  const goWorld = path => {
    const router=window.__oliviaNativeView?.router;
    if(router)void router.push(path);else window.location.hash='#'+path;
  };
  const itemsBreadcrumb = current => {
    const breadcrumb=document.createElement('nav');breadcrumb.className='ow-breadcrumb';breadcrumb.setAttribute('aria-label',t('所在位置'));
    const link=(label,path)=>{const a=text('a',label);a.href='#'+path;
      a.addEventListener('click',event=>{if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;event.preventDefault();goWorld(path);});return a;};
    breadcrumb.append(link(t('返回世界'),'/world'),text('span','/'));
    if(current)breadcrumb.append(link(t('物品栏'),'/world/items'),text('span','/'),text('span',current));
    else breadcrumb.append(text('span',t('物品栏')));
    return breadcrumb;
  };
  const mountItemsPage = page => {
    page.setAttribute('data-olivia-items-page','');page.setAttribute('aria-label',t('林离的物品栏'));
    const style=document.createElement('style');style.textContent=`
      [data-olivia-items-page]{width:100%;height:100%;color:#ded9d1;display:flex;flex-direction:column;gap:16px;-webkit-app-region:no-drag}
      [data-olivia-items-page] h1{font-size:30px;margin:0;font-weight:700}
      .oi-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;background:#191a1c;border-radius:12px;padding:24px}
      .oi-card{display:flex;flex-direction:column;gap:8px;text-align:left;border:1px solid #383a3e;border-radius:12px;background:#1f2023;color:#ded9d1;padding:20px;font:inherit;cursor:pointer;min-height:120px}
      .oi-card:hover{background:#25262a}.oi-card strong{font-size:20px;display:flex;align-items:center}
      .oi-card span{color:#acb0b4;font-size:14px;line-height:1.6}
      .ow-breadcrumb{display:flex;gap:10px;align-items:center;color:#acb0b4;font-size:14px}.ow-breadcrumb a{color:#ded9d1;text-decoration:none}
    `;
    const header=document.createElement('header');header.append(text('h1',t('物品栏')));
    const grid=document.createElement('section');grid.className='oi-grid';
    for(const [title,copy,path,label] of [[t('衣橱'),t('给她挑每天的穿搭风格。'),'/world/wardrobe',t('打开林离的衣橱')],
        [t('拍摄设备'),t('你送她的相机，她拍照时会自己挑着用。'),'/world/cameras',t('打开林离的拍摄设备')],
        [t('宠物'),t('领养一只猫陪她，会慢慢长大，也会出现在她的照片里。'),'/world/pets',t('打开林离的宠物')],
        [t('日记本'),t('她每天写给你看的日记和以前的回忆。'),'/world/diary',t('打开林离的日记本')]]){
      const card=document.createElement('button');card.type='button';card.className='oi-card';card.setAttribute('aria-label',label);
      const heading=text('strong',title);if(path==='/world/diary')heading.setAttribute('data-diary-badge','');
      card.append(heading,text('span',copy));card.addEventListener('click',()=>goWorld(path));grid.append(card);
    }
    page.replaceChildren(style,header,itemsBreadcrumb(),grid);
    void refreshDiaryBadge(true);
  };
  const openWardrobe = () => {
    const router=window.__oliviaNativeView?.router;
    if(router)void router.push('/world/wardrobe');else window.location.hash=WARDROBE_ROUTE;
  };
  const mountWardrobePage = page => {
    page.setAttribute('data-olivia-wardrobe-page','');page.setAttribute('aria-label',t('林离的衣橱'));
    const breadcrumb=itemsBreadcrumb(t('衣橱'));breadcrumb.setAttribute('aria-label',t('衣橱位置'));
    const header=document.createElement('header');header.className='ow-page-header';header.append(text('h1',t('衣橱')));
    page.replaceChildren(header,breadcrumb);mountWardrobeSetting(page);
  };
  const diaryStyle = () => {
    const style=document.createElement('style');style.textContent=`
      [data-olivia-diary-page]{width:100%;height:100%;min-height:0;color:#ded9d1;display:flex;flex-direction:column;gap:20px;-webkit-app-region:no-drag}
      .od-header{height:40px;display:flex;align-items:center;justify-content:space-between;flex-shrink:0}
      .od-header h1{font-size:30px;margin:0;font-weight:700}
      .od-main{overflow-y:auto;background:#191a1c;border-radius:12px;padding:24px 32px;min-height:0;flex:1;box-sizing:border-box;scrollbar-width:thin}
      .od-main button{border:1px solid #686a70;border-radius:999px;background:transparent;color:#ded9d1;padding:8px 18px;font:inherit;cursor:pointer;white-space:nowrap}
      .od-main button:hover:not(:disabled){background:#ffffff08}.od-main button:disabled{opacity:.5;cursor:wait}
      .od-tools{display:flex;justify-content:space-between;align-items:center;gap:16px;color:#acb0b4;font-size:13px;margin-bottom:12px}
      .od-card{display:block;width:100%;text-align:left;border:0!important;border-bottom:1px solid #383a3e!important;border-radius:0!important;padding:18px 4px!important}
      .od-card-top{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
      .od-card time{color:#acb0b4;font-size:13px}.od-card strong{font-size:18px}
      .od-mood{font-size:12px;color:#b6c8b0;border:1px solid #4b5a48;border-radius:999px;padding:1px 8px}
      .od-new{width:8px;height:8px;border-radius:50%;background:#e58a7a;display:inline-block}
      .od-card p{color:#acb0b4;margin:8px 0 0;line-height:1.6}
      .od-entry h2{font-size:24px;margin:6px 0 4px}.od-entry .od-body p{line-height:1.9;margin:0 0 12px;font-size:16px}
      .od-photo{display:block;max-width:100%;max-height:360px;object-fit:contain;border-radius:10px;margin:16px 0 20px}
      .od-comments{border-top:1px solid #383a3e;margin-top:24px;padding-top:16px;display:grid;gap:10px}
      .od-comment{background:#222327;border-radius:10px;padding:10px 14px;line-height:1.6}
      .od-comment small{display:block;color:#8f9398;font-size:12px}
      .od-main textarea{width:100%;box-sizing:border-box;min-height:72px;background:#111214;color:#ded9d1;border:1px solid #4a4c51;border-radius:10px;padding:10px;font:inherit;resize:vertical}
      .od-actions{display:flex;gap:12px;justify-content:space-between;align-items:center;margin-top:10px}.od-actions>:last-child{margin-left:auto}
      .od-empty{color:#acb0b4;line-height:1.8;padding:40px 0;text-align:center}
      .od-status{color:#acb0b4;font-size:13px;min-height:20px}
    `;return style;
  };
  const diaryDate = day => {
    const [y,m,d]=day.split('-').map(Number);
    const monthNames=[t('1月'),t('2月'),t('3月'),t('4月'),t('5月'),t('6月'),t('7月'),t('8月'),t('9月'),t('10月'),t('11月'),t('12月')];
    const month=monthNames[m-1] ?? t('{m}月', {m});
    if(!d)return t('{y}年{month} 回忆', {y, month});
    const week=[t('星期日'),t('星期一'),t('星期二'),t('星期三'),t('星期四'),t('星期五'),t('星期六')][new Date(y,m-1,d).getDay()];
    return t('{month}{d}日 {week}', {month, d, week});
  };
  const mountDiaryPage = page => {
    page.setAttribute('data-olivia-diary-page','');page.setAttribute('aria-label',t('她的日记'));
    const header=document.createElement('header');header.className='od-header';header.append(text('h1',t('日记本')));
    const main=document.createElement('section');main.className='od-main';
    page.replaceChildren(diaryStyle(),header,itemsBreadcrumb(t('日记本')),main);
    let pageNo=1,entries=[],total=0,enabled=true;
    const status=document.createElement('p');status.className='od-status';status.setAttribute('role','status');
    const showList=async(append=false)=>{
      if(!append){main.replaceChildren(text('p',t('正在翻开日记本……'),'od-empty'));pageNo=1;entries=[];}
      try{
        const data=await routeRequest('/toy/diary?page='+pageNo+'&limit=20');
        entries=[...entries,...data.entries];total=data.total;enabled=data.enabled!==false;
      }catch(_){main.replaceChildren(text('p',t('日记暂时打不开。'),'od-empty'),button(t('重试'),()=>showList()));return;}
      if(!page.isConnected)return;
      const tools=document.createElement('div');tools.className='od-tools';
      const note=text('span',enabled?t('她每天凌晨会把前一天和你的事写下来；电脑没开的话，下次打开时补上。'):t('写日记已暂停。'));
      const toggle=button(enabled?t('暂停写日记'):t('继续写日记'),async()=>{
        toggle.disabled=true;
        try{const result=await routeRequest('/toy/diary/settings',{enabled:!enabled},{confirmed:true});enabled=result.enabled;showList();}
        catch(_){toggle.disabled=false;status.textContent=t('没有保存成功，可以重新尝试。');}
      });
      const memoir=button(t('整理以前的回忆'),()=>showMemoir());
      const buttons=document.createElement('span');buttons.style.cssText='display:flex;gap:10px';buttons.append(memoir,toggle);
      tools.append(note,buttons);
      const list=document.createElement('div');
      if(!entries.length)list.append(text('p',t('她还没写日记。和她聊过天之后，第二天凌晨或你下次打开时，她会把那天写下来。'),'od-empty'));
      for(const entry of entries){
        const card=document.createElement('button');card.type='button';card.className='od-card';
        const top=document.createElement('div');top.className='od-card-top';
        if(!entry.seen){const dot=document.createElement('span');dot.className='od-new';dot.setAttribute('aria-label',t('未读'));top.append(dot);}
        const time=text('time',diaryDate(entry.day));time.setAttribute('datetime',entry.day);
        top.append(time,text('strong',entry.title));
        if(entry.mood)top.append(text('span',entry.mood,'od-mood'));
        if(entry.commented)top.append(text('span',t('已留言'),'od-mood'));
        card.append(top,text('p',entry.excerpt+(entry.short?'':'…')));
        card.addEventListener('click',()=>showEntry(entry.day));
        list.append(card);
      }
      main.replaceChildren(tools,list,status);
      if(entries.length<total)main.append(button(t('更早的日记'),()=>{pageNo+=1;showList(true);}));
    };
    const showMemoir=async()=>{
      main.replaceChildren(text('p',t('正在清点以前的信……'),'od-empty'));
      let info;
      try{info=await routeRequest('/toy/diary/memoir');}
      catch(_){main.replaceChildren(text('p',t('暂时清点不了以前的信。'),'od-empty'),button(t('返回'),()=>showList()));return;}
      if(!page.isConnected)return;
      const box=document.createElement('section');box.className='od-entry';
      box.append(button(t('返回日记本'),()=>showList()),text('h2',t('整理以前的回忆')));
      if(info.running){
        box.append(text('p',t('她正在翻以前的信，已经写好 {done} / {total} 个月。可以先离开这里，写好的会出现在日记本里。', {done: info.done, total: info.total})));
        main.replaceChildren(box);setTimeout(()=>{if(page.isConnected&&main.contains(box))showMemoir();},5000);return;
      }
      if(!info.months.length){box.append(text('p',t('以前的信都已经整理好了。')));main.replaceChildren(box);return;}
      const words=Math.max(1,Math.round(info.chars/10000));
      box.append(text('p',t('她会把以前每个月和你的信、聊天各写成一篇回忆，一共 {months} 个月，约 {words} 万字的旧信。', {months: info.months.length, words})),
        text('p',t('按你选的日记模型完成初稿和改稿，两次调用正常计费。记下的约定、纪念日和称呼，以后聊天时她都会记得。')));
      if(info.failed)box.append(text('p',t('上次有 {count} 个月没写成，可以再试一次。', {count: info.failed})));
      const start=button(t('开始整理'),async()=>{
        start.disabled=true;
        try{await routeRequest('/toy/diary/memoir/start',{months:info.months.map(m=>m.month)},{confirmed:true});showMemoir();}
        catch(_){start.disabled=false;status.textContent=t('没有开始成功，可以重新尝试。');box.append(status);}
      });
      box.append(start);main.replaceChildren(box);
    };
    const showEntry=async day=>{
      main.replaceChildren(text('p',t('正在翻到这一页……'),'od-empty'));
      let entry;
      if(!/^\d{4}-\d{2}(-\d{2})?$/.test(day))return showList();
      try{entry=await routeRequest('/toy/diary/entry?day='+day);}
      catch(_){main.replaceChildren(text('p',t('这一页暂时打不开。'),'od-empty'),button(t('返回'),()=>showList()));return;}
      if(!page.isConnected)return;
      void refreshDiaryBadge(true);
      const article=document.createElement('article');article.className='od-entry';
      const back=button(t('返回日记本'),()=>showList());
      const time=text('time',diaryDate(entry.day));time.style.color='#acb0b4';
      const body=document.createElement('div');body.className='od-body';
      for(const paragraph of entry.body.split(/\n[ \t]*\n+/).map(part=>part.trim()).filter(Boolean))body.append(text('p',paragraph));
      article.append(back,document.createElement('br'),time,text('h2',entry.title));
      if(typeof entry.photo==='string'&&/^\/toy\/media\/photo-[a-f0-9]{32}\.png$/.test(entry.photo)){
        const photo=document.createElement('img');photo.className='od-photo';photo.alt=t('她当天发来的照片');
        photo.addEventListener('error',()=>photo.remove());photo.src=new URL(entry.photo,apiBase).href;article.append(photo);
      }
      article.append(body);
      const comments=document.createElement('section');comments.className='od-comments';
      comments.append(text('strong',t('你的留言')));
      for(const comment of entry.comments){const item=document.createElement('div');item.className='od-comment';
        item.append(text('span',comment.text),text('small',new Date(comment.written_at).toLocaleString(t('zh-CN'))));comments.append(item);}
      const input=document.createElement('textarea');input.maxLength=500;input.placeholder=t('给她留句话，她下次和你说话时会看到');
      const actions=document.createElement('div');actions.className='od-actions';
      const send=button(t('留言'),async()=>{
        if(!input.value.trim())return;send.disabled=true;
        try{await routeRequest('/toy/diary/comment',{day:entry.day,text:input.value},{confirmed:true});showEntry(entry.day);}
        catch(_){send.disabled=false;status.textContent=t('留言没有保存成功，可以重新尝试。');}
      });
      let armed=false;
      const remove=button(t('删除这篇'),async()=>{
        // Two clicks: the first explains what deleting forgets.
        if(!armed){armed=true;remove.textContent=t('确认删除');status.textContent=t('删除后她也会忘掉这天记下的约定和小事。再点一次确认删除。');return;}
        remove.disabled=true;
        try{await routeRequest('/toy/diary/delete',{day:entry.day},{confirmed:true});showList();}
        catch(_){remove.disabled=false;status.textContent=t('没有删除成功，可以重新尝试。');}
      });
      let rewriteArmed=false;
      const rewrite=button(t('重写这篇'),async()=>{
        // Two clicks: the first says what a rewrite replaces and what it uses.
        if(!rewriteArmed){rewriteArmed=true;rewrite.textContent=t('确认重写');status.textContent=t('她会照着这天的信和聊天重新写一篇，和平时写日记一样用你选的日记模型写初稿和改稿。这篇和它记下的事会换成新写的，你的留言会留着。再点一次确认重写。');return;}
        rewrite.disabled=true;
        try{await routeRequest('/toy/diary/rewrite',{day:entry.day},{confirmed:true});
          main.replaceChildren(text('p',t('已经交给她重写了，写好后会出现在日记本里。'),'od-empty'),button(t('返回日记本'),()=>showList()));}
        catch(_){rewrite.disabled=false;status.textContent=t('没有开始重写，可以重新尝试。');}
      });
      // Only a day's entry is written again; a month's memoir keeps its own flow.
      actions.append(remove,...(/^\d{4}-\d{2}-\d{2}$/.test(entry.day)?[rewrite]:[]),send);comments.append(input,actions,status);
      main.replaceChildren(article,comments);
      main.scrollTop=0;
    };
    void showList();
  };
  const mountCamerasPage = page => {
    page.setAttribute('data-olivia-cameras-page','');page.setAttribute('aria-label',t('林离的拍摄设备'));
    const style=document.createElement('style');style.textContent=`
      [data-olivia-cameras-page]{width:100%;height:100%;min-height:0;color:#ded9d1;display:flex;flex-direction:column;gap:16px;-webkit-app-region:no-drag}
      [data-olivia-cameras-page] h1{font-size:30px;margin:0;font-weight:700}
      .oc-main{overflow-y:auto;background:#191a1c;border-radius:12px;padding:24px;min-height:0;flex:1;box-sizing:border-box;scrollbar-width:thin}
      .oc-note{color:#acb0b4;font-size:13px;margin:0 0 16px;line-height:1.7}
      .oc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
      .oc-card{border:1px solid #383a3e;border-radius:12px;background:#1f2023;padding:18px;display:flex;flex-direction:column;gap:8px}
      .oc-card img{width:100%;aspect-ratio:4/3;object-fit:contain;background:#f4f1ec;border-radius:8px}
      .oc-card strong{font-size:18px}.oc-card small{color:#acb0b4}
      .oc-card ul{margin:0;padding-left:18px;color:#c9c5be;font-size:13px;line-height:1.7}
      .oc-card p{margin:0;color:#acb0b4;font-size:14px;line-height:1.6}
      .oc-card button{align-self:flex-start;border:1px solid #686a70;border-radius:999px;background:transparent;color:#ded9d1;padding:8px 18px;font:inherit;cursor:pointer}
      .oc-card button:disabled{opacity:.6;cursor:default}.oc-owned{color:#b6c8b0;font-size:13px}
      .oc-status{color:#acb0b4;font-size:13px;min-height:20px}
      .ow-breadcrumb{display:flex;gap:10px;align-items:center;color:#acb0b4;font-size:14px}.ow-breadcrumb a{color:#ded9d1;text-decoration:none}
    `;
    const header=document.createElement('header');header.append(text('h1',t('拍摄设备')));
    const main=document.createElement('section');main.className='oc-main';
    const status=document.createElement('p');status.className='oc-status';status.setAttribute('role','status');
    page.replaceChildren(style,header,itemsBreadcrumb(t('拍摄设备')),main);
    const render=data=>{
      const grid=document.createElement('div');grid.className='oc-grid';
      for(const camera of data.cameras){
        const card=document.createElement('article');card.className='oc-card';
        const image=document.createElement('img');image.alt=camera.name;image.src=new URL('/toy/images/ui/camera-'+camera.id,apiBase).href;
        image.addEventListener('error',()=>image.remove());
        card.append(image,text('strong',camera.name),text('small',t('{year} 年 · {summary}', {year: camera.year, summary: camera.summary})));
        const specs=document.createElement('ul');for(const spec of camera.specs)specs.append(text('li',spec));
        card.append(specs,text('p',t('她会在这时候用：{use}', {use: camera.use})));
        if(camera.owned){card.append(text('span',t('已送给她'),'oc-owned'));}
        else{
          let armed=false;
          const give=button(t('送给她 · ¥{price}', {price: (camera.price_cents/100).toFixed(2)}),async()=>{
            if(!armed){armed=true;give.textContent=t('确认送出（¥{price}）', {price: (camera.price_cents/100).toFixed(2)});status.textContent=t('会从账户余额扣除，送出后一直归她。');return;}
            give.disabled=true;
            try{const result=await routeRequest('/toy/world/gifts',{item:camera.id},{confirmed:true});
              status.textContent=result.already_owned?t('她已经有这台了，没有重复扣费。'):t('送出了！她下次拍照时就可能用上它。');render(result);}
            catch(error){give.disabled=false;armed=false;give.textContent=t('送给她 · ¥{price}', {price: (camera.price_cents/100).toFixed(2)});
              status.textContent=String(error?.message||'').includes('BALANCE')?t('余额不足，请先在右上角「账户」充值。'):t('没有送出成功，没有扣费，可以重新尝试。');}
          });
          card.append(give);
        }
        grid.append(card);
      }
      const note=text('p',t('送她一台相机，它就一直是她的。她拍照时会按场合挑：在家随手多用手机，出门、纪念日或想拍好看的照片时会拿出你送的相机。')
        +(typeof data.balance_cents==='number'?t(' 账户余额 ¥{balance}。', {balance: (data.balance_cents/100).toFixed(2)}):''),'oc-note');
      main.replaceChildren(note,grid,status);
    };
    main.append(text('p',t('正在打开她的设备柜……'),'oc-note'));
    void routeRequest('/toy/world/gifts').then(data=>{if(page.isConnected)render(data);})
      .catch(()=>{if(page.isConnected)main.replaceChildren(text('p',t('拍摄设备暂时打不开。'),'oc-note'),button(t('重试'),()=>mountCamerasPage(page)));});
  };
  const mountPetsPage = page => {
    page.setAttribute('data-olivia-pets-page','');page.setAttribute('aria-label',t('林离的猫'));
    const style=document.createElement('style');style.textContent=`
      [data-olivia-pets-page]{width:100%;height:100%;min-height:0;color:#ded9d1;display:flex;flex-direction:column;gap:16px;-webkit-app-region:no-drag}
      [data-olivia-pets-page] h1{font-size:30px;margin:0;font-weight:700}
      [data-olivia-pets-page] h2{font-size:18px;margin:8px 0 12px;font-weight:700}
      .op-main{overflow-y:auto;background:#191a1c;border-radius:12px;padding:24px;min-height:0;flex:1;box-sizing:border-box;scrollbar-width:thin}
      .op-note{color:#acb0b4;font-size:13px;margin:0 0 16px;line-height:1.7}
      .op-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px;margin-bottom:20px}
      .op-card{border:1px solid #383a3e;border-radius:12px;background:#1f2023;padding:18px;display:flex;flex-direction:column;gap:8px}
      .op-card img{width:100%;aspect-ratio:3/4;object-fit:cover;background:#f4f1ec;border-radius:8px}
      .op-card.op-item img{aspect-ratio:1/1;object-fit:contain}
      .op-card strong{font-size:18px}.op-card small{color:#acb0b4}
      .op-card p{margin:0;color:#acb0b4;font-size:14px;line-height:1.6}
      .op-card input{border:1px solid #4a4c52;border-radius:8px;background:#151618;color:#ded9d1;padding:8px 10px;font:inherit}
      .op-card button{align-self:flex-start;border:1px solid #686a70;border-radius:999px;background:transparent;color:#ded9d1;padding:8px 18px;font:inherit;cursor:pointer}
      .op-card button:disabled{opacity:.6;cursor:default}.op-owned{color:#b6c8b0;font-size:13px}
      .op-status{color:#acb0b4;font-size:13px;min-height:20px}
      .ow-breadcrumb{display:flex;gap:10px;align-items:center;color:#acb0b4;font-size:14px}.ow-breadcrumb a{color:#ded9d1;text-decoration:none}
    `;
    const header=document.createElement('header');header.append(text('h1',t('宠物')));
    const main=document.createElement('section');main.className='op-main';
    const status=document.createElement('p');status.className='op-status';status.setAttribute('role','status');
    page.replaceChildren(style,header,itemsBreadcrumb(t('宠物')),main);
    const yuan=cents=>'¥'+(cents/100).toFixed(2);
    const picture=(path,alt)=>{
      const image=document.createElement('img');image.alt=alt;image.loading='lazy';
      image.src=new URL('/toy/images/ui/'+path,apiBase).href;
      image.addEventListener('error',()=>image.remove());return image;
    };
    const failure=error=>String(error?.message||'').includes('BALANCE')?t('余额不足，请先在右上角「账户」充值。'):t('没有成功，没有扣费，可以重新尝试。');
    const confirmed=(label,confirmText,hint,action)=>{
      let armed=false;
      const control=button(label,async()=>{
        if(!armed){armed=true;control.textContent=confirmText;status.textContent=hint;return;}
        control.disabled=true;
        try{await action();}
        catch(error){control.disabled=false;armed=false;control.textContent=label;status.textContent=failure(error);}
      });
      return control;
    };
    const render=data=>{
      const nodes=[text('p',t('领养一只猫陪她：{price}，最多 {max} 只。猫粮不用买，她每天都会喂；你也可以让她多喂几次（每天最多 {feeds} 次），常常多喂会把它养得圆滚滚。猫会慢慢长大，正好在她身边时会出现在她的照片里。', {price: yuan(data.adopt_cents), max: data.max_pets, feeds: data.feeds_per_day})
        +(typeof data.balance_cents==='number'?t(' 账户余额 {balance}。', {balance: yuan(data.balance_cents)}):''),'op-note')];
      if(data.pets.length){
        nodes.push(text('h2',t('她的猫')));
        const grid=document.createElement('div');grid.className='op-grid';
        for(const pet of data.pets){
          const card=document.createElement('article');card.className='op-card';
          const growth=pet.next_stage_in===null?t('已经长大了。'):t('再过 {days} 天就长大一点。', {days: pet.next_stage_in});
          card.append(picture('pet-'+(pet.image||pet.breed+'-'+pet.stage),pet.name),text('strong',pet.name),
            text('small',pet.breed_name+' · '+pet.stage_name+' · '+pet.personality_name+' · '+pet.build_name),
            text('p',growth+t(' 这会儿在{room}。', {room: pet.room})));
          const left=pet.feeds_left_today;
          const feed=button(left?t('让她喂一下（今天还能喂 {left} 次）', {left}):t('今天已经喂饱了'),async()=>{
            feed.disabled=true;
            try{const result=await routeRequest('/toy/world/pets',{action:'feed',breed:pet.breed},{confirmed:true});
              status.textContent=result.fed?t('她给「{name}」加了一顿。', {name: pet.name}):t('今天已经喂饱了，明天再来。');render(result);}
            catch(error){feed.disabled=false;status.textContent=t('没喂上，可以再试一次。');}
          });
          feed.disabled=!left;
          card.append(feed);grid.append(card);
        }
        nodes.push(grid);
        nodes.push(text('h2',t('猫用品')));
        const shop=document.createElement('div');shop.className='op-grid';
        for(const item of data.items){
          const card=document.createElement('article');card.className='op-card op-item';
          card.append(picture('pet-item-'+item.id,item.name),text('strong',item.name),
            text('small',item.kind==='wear'?t('穿戴在猫身上'):t('摆在她家里')),text('p',item.summary));
          if(item.owned){card.append(text('span',t('已经买了，会出现在她的照片里'),'op-owned'));}
          else{
            card.append(confirmed(t('买给它 · {price}', {price: yuan(item.price_cents)}),t('确认购买（{price}）', {price: yuan(item.price_cents)}),
              t('会从账户余额扣除，买一次一直都在。'),async()=>{
                const result=await routeRequest('/toy/world/pets',{action:'item',item:item.id},{confirmed:true});
                status.textContent=t('买好了！{name}会出现在她的照片里。', {name: item.name});render(result);
              }));
          }
          shop.append(card);
        }
        nodes.push(shop);
      }
      const owned=new Set(data.pets.map(pet=>pet.breed));
      const available=data.breeds.filter(breed=>!owned.has(breed.id));
      if(available.length&&data.pets.length<data.max_pets){
        nodes.push(text('h2',t('领养')));
        const grid=document.createElement('div');grid.className='op-grid';
        for(const breed of available){
          const card=document.createElement('article');card.className='op-card';
          const name=document.createElement('input');name.maxLength=8;name.placeholder=t('给它起个名字（8 字以内）');name.setAttribute('aria-label',t('给{name}起名字', {name: breed.name}));
          card.append(picture('pet-'+(breed.image||breed.id+'-1'),breed.name),text('strong',breed.name),text('small',breed.stages.join(' → ')),text('p',breed.summary),name);
          let armed=false;
          const label=t('领养 · {price}', {price: yuan(data.adopt_cents)});
          const adopt=button(label,async()=>{
            const chosen=name.value.trim();
            if(!chosen){status.textContent=t('先给它起个名字吧。');name.focus();return;}
            if(!armed){armed=true;adopt.textContent=t('确认领养「{name}」（{price}）', {name: chosen, price: yuan(data.adopt_cents)});status.textContent=t('会从账户余额扣除。');return;}
            adopt.disabled=true;
            try{const result=await routeRequest('/toy/world/pets',{action:'adopt',breed:breed.id,name:chosen},{confirmed:true});
              status.textContent=t('「{name}」到家了！', {name: chosen});render(result);}
            catch(error){adopt.disabled=false;armed=false;adopt.textContent=label;
              status.textContent=String(error?.message||'').includes('GPU_REQUEST_INVALID')?t('名字里不能有特殊符号，换一个试试。'):failure(error);}
          });
          name.addEventListener('input',()=>{if(armed){armed=false;adopt.textContent=label;}});
          card.append(adopt);grid.append(card);
        }
        nodes.push(grid);
      }
      main.replaceChildren(...nodes,status);
    };
    main.append(text('p',t('正在看看她的猫……'),'op-note'));
    void routeRequest('/toy/world/pets').then(data=>{if(page.isConnected)render(data);})
      .catch(()=>{if(page.isConnected)main.replaceChildren(text('p',t('宠物暂时打不开。'),'op-note'),button(t('重试'),()=>mountPetsPage(page)));});
  };
  const installNativeDiaryRoute = () => {
    const native=window.__oliviaNativeView;
    if(!native?.router||!native.h||native.router.hasRoute('olivia-diary'))return;
    native.router.addRoute({path:'/world/diary',name:'olivia-diary',component:{
      name:'OliviaDiaryView',render(){return native.h('main',{class:'mx-full h-full'})},mounted(){mountDiaryPage(this.$el)},
    }});
    if(!native.router.hasRoute('olivia-items'))native.router.addRoute({path:'/world/items',name:'olivia-items',component:{
      name:'OliviaItemsView',render(){return native.h('main',{class:'mx-full h-full'})},mounted(){mountItemsPage(this.$el)},
    }});
    if(!native.router.hasRoute('olivia-cameras'))native.router.addRoute({path:'/world/cameras',name:'olivia-cameras',component:{
      name:'OliviaCamerasView',render(){return native.h('main',{class:'mx-full h-full'})},mounted(){mountCamerasPage(this.$el)},
    }});
    if(window.location.hash===DIARY_ROUTE)void native.router.replace('/world/diary');
    if(window.location.hash===ITEMS_ROUTE)void native.router.replace('/world/items');
    if(!native.router.hasRoute('olivia-pets'))native.router.addRoute({path:'/world/pets',name:'olivia-pets',component:{
      name:'OliviaPetsView',render(){return native.h('main',{class:'mx-full h-full'})},mounted(){mountPetsPage(this.$el)},
    }});
    if(window.location.hash===CAMERAS_ROUTE)void native.router.replace('/world/cameras');
    if(window.location.hash===PETS_ROUTE)void native.router.replace('/world/pets');
  };
  const installNativeWardrobeRoute = () => {
    const native=window.__oliviaNativeView;
    if(!native?.router||!native.h||native.router.hasRoute('olivia-wardrobe'))return;
    native.router.addRoute({path:'/world/wardrobe',name:'olivia-wardrobe',component:{
      name:'OliviaWardrobeView',render(){return native.h('main',{class:'mx-full h-full'})},mounted(){mountWardrobePage(this.$el)},
      beforeUnmount(){this.$el.querySelector('[data-olivia-wardrobe]')?._wardrobeCleanup?.()},
    }});
    if(window.location.hash===WARDROBE_ROUTE)void native.router.replace('/world/wardrobe');
  };

  const mountMusicSettings = (section, composer=false, draft=null) => {
    const panel=document.createElement("section");
    panel.setAttribute("data-olivia-music-settings","true");
    panel.style.cssText="border-top:1px solid #8884;padding-top:24px;display:flex;flex-direction:column;gap:16px";
    if(!composer)panel.append(text("h3",t("原创音乐"),"text-title-m"),text("p",t("调整下一首原创歌曲。保留演唱风格和参考音色，不影响翻唱。"),"text-text-secondary text-body-m"));
    const form=document.createElement("form");form.style.cssText="display:flex;flex-direction:column;gap:16px";
    const fields={};let defaults=null,savedOptions=null,busy=false,limits=null,baseline=null,dirty=false;
    const rawValues=()=>{const out={};for(const [name,input] of Object.entries(fields))out[name]=input.type==='checkbox'?input.checked:input.value;return out;};
    const saveDraft=()=>{if(!draft)return;dirty=true;draft.write(rawValues());};
    const snapshot=()=>{
      if(!draft)return;
      const current=rawValues();
      if(dirty||(baseline&&Object.keys(current).some(key=>current[key]!==baseline[key]))){
        dirty=true;draft.write(current);
      }
    };
    const field=(parent,name,label,type,help)=>{
      const row=document.createElement("label");row.style.cssText="display:flex;flex-direction:column;gap:8px";
      const input=document.createElement(type==="textarea"?"textarea":type==="select"?"select":"input");
      if(type!=="textarea" && type!=="select")input.type=type;
      input.name=name;fields[name]=input;
      if(type==="checkbox") {
        row.style.flexDirection="row";row.style.alignItems="flex-start";input.style.cssText="width:18px;height:18px;margin-top:4px;accent-color:#dcd3bf;flex-shrink:0";
        const copy=document.createElement("span");copy.append(text("strong",label),text("span",help,"block text-text-secondary text-caption-m"));row.append(input,copy);
      } else {
        input.style.cssText="width:100%;box-sizing:border-box;padding:12px;border-radius:12px;border:1px solid #8886;background:#111827;color:inherit;font:inherit";
        row.append(text("span",label),input);if(help)row.append(text("small",help,"text-text-secondary"));
      }
      parent.append(row);return input;
    };
    const caption=field(form,"caption",t("音乐描述"),"textarea",t("描述曲风、乐器、氛围和唱法；留空由林离根据回信安排曲风和唱法；填写后优先使用你的描述，歌词仍由信件生成。"));
    caption.rows=3;caption.maxLength=1000;caption.placeholder=t("例如：舒缓的钢琴民谣，自然轻声演唱，副歌温暖舒展");
    const advanced=document.createElement('details');advanced.append(text('summary',t('进阶音乐参数')));form.append(advanced);
    const title=field(advanced,'title',t('歌曲标题'),'text',t('留空使用默认标题'));title.maxLength=80;
    const duration=field(advanced,'duration',t('目标时长（秒）'),'number',t('留空随机 180–270 秒；填写 180–270，实际时长以生成结果为准。'));duration.min=180;duration.max=270;duration.step=1;
    const automatic=button(t('改为服务自动时长'),()=>{if(!busy){duration.value='';applyLimits();saveDraft();status.textContent=t('已改为服务自动时长，保存后生效。');}});automatic.hidden=true;duration.parentElement.after(automatic);
    const negative=field(advanced,'negative_tags',t('避免的风格或元素'),'textarea',t('例如：重金属、尖锐高音；多个项目用逗号分隔。'));negative.maxLength=1000;
    for(const [name,label,help] of [['style_weight',t('风格遵循度'),t('0–1，越高越贴近音乐描述；留空使用服务默认值。')],['weirdness_constraint',t('创意偏离度'),t('0–1，越高越允许偏离常规；留空使用服务默认值。')]]){const input=field(advanced,name,label,'number',help);input.min=0;input.max=1;input.step=0.01;}
    const status=text("p",t("正在读取音乐设置…"),"text-text-secondary text-body-m");status.setAttribute("role","status");
    const controls=actions();
    const applyLimits=()=>{
      caption.maxLength=limits?.style||1000;
      caption.parentElement.firstElementChild.textContent=limits?t('音乐描述（最多 {max} 个字符）', {max: limits.style}):t('音乐描述');
      duration.disabled=busy||limits?.duration_control===false;
      duration.style.opacity=limits?.duration_control===false?'0.55':'';
      duration.parentElement.querySelector('small').textContent=limits?.duration_control===false?t('当前服务自动决定时长，不支持目标秒数。已保存的数值会保留，请明确改为服务自动时长。'):t('留空随机 180–270 秒；填写 180–270，实际时长以生成结果为准。');
      automatic.hidden=limits?.duration_control!==false||duration.value==='';automatic.disabled=busy;
    };
    const conflicts=()=>{
      const errors=[];
      if(limits&&caption.value.length>limits.style)errors.push(t('已保存的音乐描述超过 {max} 个字符，内容已保留，请自行缩短后保存。', {max: limits.style}));
      if(limits?.duration_control===false&&duration.value!=='')errors.push(t('当前服务不支持已保存的目标时长，请点击“改为服务自动时长”后保存。'));
      return errors;
    };
    const fill=(options,recordBaseline=true)=>{for(const [name,input] of Object.entries(fields)){if(input.type==="checkbox")input.checked=Boolean(options[name]);else input.value=options[name]??"";}applyLimits();if(recordBaseline)baseline=rawValues();};
    const setBusy=value=>{busy=value;for(const el of form.querySelectorAll("input,textarea,select,button"))el.disabled=value;applyLimits();};
    const readOptions=()=>{
      if(busy||!defaults)throw Error(t('音乐参数尚未读取，请稍候或重新打开写信窗口。'));
      const errors=conflicts();if(errors.length)throw Error(errors.join(' '));
      if(!form.reportValidity())throw Error(t('请检查音乐参数。'));
      const options={};for(const [name,input] of Object.entries(fields))options[name]=input.type==='checkbox'?input.checked:input.type==='number'?(input.value.trim()===''?null:Number(input.value)):input.value;
      return options;
    };
    const load=async()=>{
      if(busy)return;setBusy(true);
      try{if(!setupSessionToken)await requestSetup(SETUP_STATUS_PATH);
        const result=await requestSetup("/toy/generation/action",{action:"music_settings_status"});defaults=result.defaults;savedOptions=result.options||defaults;limits=result.original_music_input_limits||null;
        const musicPrice=result.original_music_retail_price;
        const durationHint=limits?.duration_control===false?t('当前服务自动决定原创歌曲时长，实际时长以生成结果为准。')+(musicPrice?t('原创单曲每首 ¥{min}–{max}，提交时锁定随机报价。', {min: (musicPrice.min_cents/100).toFixed(2), max: (musicPrice.max_cents/100).toFixed(2)}):''):result.original_music_provider==='suno_v6'?t("默认目标时长随机为3–4分半，可在进阶设置指定，实际时长以生成结果为准。原创单曲按时长收费 ¥2–3，含小幅随机浮动，最高 ¥3。"):result.original_music_provider==='unavailable'?t("暂时无法确认服务时长，请连接后重新读取。"):t("当前服务沿用约 110 秒原创方案。");
        const saved=draft?.read();
        fill(saved||result.options||defaults);
        if(saved)dirty=true;
        status.textContent=result.error_code?t("原设置无法读取，请检查参数。"):conflicts().join(' ')||durationHint+t("音乐描述随{target}生效。", {target: composer?t("这封信"):t("下一首原创歌曲")});
      }catch(_){status.textContent=t("音乐设置读取失败，请重新读取。");}finally{setBusy(false);save.disabled=!defaults;}
    };
    const save=button(t("保存音乐设置"),async()=>{
      if(busy||!defaults)return;
      let options;try{options=readOptions();}catch(error){status.textContent=error.message;return;}
      setBusy(true);
      try{await requestSetup("/toy/generation/action",{action:"music_settings_save",options});status.textContent=t("已保存，对下一首原创歌曲生效。");}
      catch(_){status.textContent=t("保存失败，请检查参数后重试；原设置未改动。");}finally{setBusy(false);}
    });save.disabled=true;
    if(!composer)controls.append(save);
    controls.append(button(t("恢复推荐参数"),()=>{if(!busy&&defaults){fill(defaults);saveDraft();status.textContent=composer?t("已恢复推荐参数。"):t("已填入推荐参数，保存后生效。");}}));
    if(!composer)controls.append(button(t("重新读取"),load));
    if(draft){
      const existing=draft.read();
      if(existing){fill(existing,false);dirty=true;}
      form.addEventListener("input",saveDraft);
      form.addEventListener("change",saveDraft);
    }
    form.addEventListener("submit",event=>event.preventDefault());form.append(controls,status);panel.append(form);section.append(panel);void load();
    return {read:readOptions,snapshot,reset:()=>{dirty=false;draft?.write(null);const base=savedOptions||defaults;if(base)fill(base);}};
  };

  const mountDiagnosticExport = (section) => {
    const row = document.createElement("div");
    row.className = "flex items-center justify-between px-0 py-3 rounded-3";
    const copy = document.createElement("div");
    copy.className = "flex flex-col gap-0 flex-1 min-w-0";
    const state = text("div", t("导出本机脱敏诊断包，文件仅保存到本地。"), "text-text-secondary text-caption-m font-regular");
    copy.append(state);
    const exportButton = button(t("导出诊断包"), async () => {
      setDiagnosticDetails(state, []);
      setButtonsBusy([exportButton], true);
      state.textContent = t("正在生成诊断包…");
      try {
        // Always the Downloads folder. The system save dialog could open behind the app
        // window and leave the export waiting on a dialog the user never saw.
        const saved = await requestDiagnosticSave();
        state.textContent = t("诊断包已保存到「下载」文件夹：{file}，已为你打开所在位置。", {file: saved.file_name});
      } catch (error) {
        const code = error && typeof error.code === "string"
          ? error.code
          : "DIAGNOSTIC_EXPORT_UNAVAILABLE";
        state.textContent = t("诊断包未能生成。请稍后再次点击导出。");
        setDiagnosticDetails(state, code);
      } finally {
        setButtonsBusy([exportButton], false);
      }
    });
    row.append(copy, exportButton);
    section.append(text("div", t("诊断与反馈"), "text-text-body text-title-m"), row, mountImproveSetting());
  };

  const mountImproveSetting = () => {
    const box=document.createElement("div");box.setAttribute("data-olivia-improve","");
    box.className="flex flex-col gap-2 px-0 py-3 rounded-3";
    const title=text("div",t("帮助改进 Olivia"),"text-text-body text-body-m font-medium");
    const explain=text("div",t("开启后，从开启那一刻起，你和她的信件与聊天（你的话和她的回复，语音以文字形式）会匿名上传，只用来分析整体回复风格、改进她的表现，不对外提供，也不用来识别你。上传前会在本机去掉号码、链接、邮箱和账号；你自己写进信里的人名、地名可能保留。上传不带你的账户 Key，只带一个随机编号；数据加密保存 180 天。图片和其他非文字内容不上传。随时可以关闭，或删除已上传的内容。"),"text-text-secondary text-caption-m font-regular");
    const state=text("div","","text-text-secondary text-caption-m font-regular");
    const actions=document.createElement("div");actions.style.cssText="display:flex;gap:10px;flex-wrap:wrap";
    let current={enabled:false,uploaded:0};
    const toggle=button(t("开启"),async()=>{
      toggle.disabled=true;
      try{current=await routeRequest("/toy/improve/settings",{enabled:!current.enabled},{confirmed:true});render();}
      catch(_){state.textContent=t("没有保存成功，可以重新尝试。");}finally{toggle.disabled=false;}
    });
    let armed=false;
    const forget=button(t("删除已上传的内容"),async()=>{
      if(!armed){armed=true;forget.textContent=t("确认删除");state.textContent=t("会请服务器删除这台电脑上传过的全部内容，并关闭帮助改进。再点一次确认。");return;}
      forget.disabled=true;
      try{current=await routeRequest("/toy/improve/forget",{},{confirmed:true});armed=false;forget.textContent=t("删除已上传的内容");render();state.textContent=t("已删除，并已关闭帮助改进。");}
      catch(_){state.textContent=t("暂时连不上服务器，删除没有完成，请稍后再试。");}finally{forget.disabled=false;}
    });
    const render=()=>{
      toggle.textContent=current.enabled?t("关闭帮助改进"):t("开启帮助改进");
      state.textContent=current.enabled?t("已开启，已匿名上传 {count} 段对话。", {count: current.uploaded||0}):t("未开启，不会上传任何内容。");
      forget.hidden=!current.enabled&&!current.uploaded;
    };
    actions.append(toggle,forget);box.append(title,explain,state,actions);
    void routeRequest("/toy/improve").then(value=>{current=value;render();}).catch(()=>{state.textContent=t("暂时读不到这项设置。");});
    render();
    return box;
  };

  const showLocalImportProgress = (state, home) => {
    document.querySelector('[data-olivia-local-import-progress]')?.remove();
    const backdrop = document.createElement("div");
    backdrop.setAttribute("data-olivia-local-import-progress", "");
    Object.assign(backdrop.style, {position:"fixed", inset:"0", zIndex:"2147483001",
      display:"grid", placeItems:"center", padding:"24px", background:"rgba(0,0,0,.62)",
      pointerEvents:"auto", webkitAppRegion:"no-drag"});
    const dialog = document.createElement("section");
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", t("本地备份导入进度"));
    Object.assign(dialog.style, {width:"min(560px, calc(100vw - 48px))", padding:"24px",
      borderRadius:"12px", background:"#18191c", color:"#f9fafb", display:"grid", gap:"16px"});
    const dismiss = () => { home.append(state); backdrop.remove(); };
    const close = button(t("关闭进度窗口"), dismiss);
    dialog.append(text("h3", t("本地备份导入进度")), state,
      text("p", t("关闭窗口不会停止后台导入，可再次点击“查看导入进度”。")), close);
    backdrop.append(dialog);
    backdrop.addEventListener("click", event => {
      if (event.target === backdrop) event.preventDefault();
    });
    backdrop.addEventListener("keydown", event => {
      if (event.key === "Escape") { event.preventDefault(); dismiss(); }
    });
    document.body.append(backdrop);
    close.focus();
  };

  const mountHistoryRelationship = (section) => {
    const state = text("div", t("正在读取历史关系评估进度……"), "text-text-secondary text-body-m");
    const refresh = async () => {
      try {
        const result = await requestJson(LOCAL_LETTER_IMPORT_PATH, {relationship:"1"});
        const count = t("{processed} / {total} 组", {processed: result.processed || 0, total: result.total || 0});
        state.textContent = result.status === "RUNNING" ? t("历史关系评估中：{count}，按顺序每五组往返记录评估一次。", {count})
          : result.status === "FAILED" ? t("历史关系评估暂停：{count}。已保存的原文不受影响，可重试剩余批次。", {count})
          : result.status === "PENDING" ? t("历史关系等待评估：{count}。请配置可用的大模型后点击重试。", {count})
          : result.status === "APPLIED" ? t("历史关系已评估：{count}。重复记录不重复评估。", {count})
          : t("历史关系评估暂不可用。");
        setDiagnosticDetails(state, result.status === "FAILED" ? result.error_code : null);
        // The evaluation runs by itself; the button is only for a paused or waiting run.
        retry.hidden = !["FAILED", "PENDING"].includes(result.status);
        reportGroupStatus(state, "relationship", result.status === "RUNNING" ? t("正在评估历史关系 {count}", {count}) : "");
        reportGroupStatus(state, "relationship:problem", result.status === "FAILED" ? t("历史关系评估暂停，需要重试") : "");
        if (result.status === "RUNNING" && state.isConnected) window.setTimeout(refresh, 2000);
      } catch (_) { state.textContent = t("暂时无法读取历史关系进度，可点击重试。"); retry.hidden = false; }
    };
    const retry = button(t("评估历史关系 / 重试"), async () => {
      retry.disabled = true;
      try {
        await requestMutation("/toy/letter/backup/import", {relationship_retry:true});
        await refresh();
      } catch (_) { state.textContent = t("暂时无法启动历史关系评估，请重试。"); }
      finally { retry.disabled = false; }
    });
    retry.hidden = true;
    section.append(text("div", t("历史关系"), "text-text-body text-title-m"),
      text("p", t("原文保存后会按顺序每五组完整往返信件或聊天评估关系，调用已配置的大模型并消耗额度。只有单方文字的记录不评估关系；失败后暂停，重试会接着未完成的批次。"), "text-text-secondary text-body-m font-regular"), state, retry);
    void refresh();
  };

  const readLetterBackupFile = async (selected) => {
    let backup;
    if (/\.soul$/i.test(selected.name || "")) {
      const head = await selected.slice(0, 16).arrayBuffer();
      if (head.byteLength !== 16 || new TextDecoder().decode(head.slice(0, 8)) !== "SOUL0001") throw Error("invalid soul");
      const view = new DataView(head), length = view.getUint32(8, true);
      if (view.getUint32(12, true) !== 0 || !length || length > 16 * 1024 * 1024 || length + 16 > selected.size) throw Error("invalid soul size");
      const manifest = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await selected.slice(16, 16 + length).arrayBuffer()));
      if (!Array.isArray(manifest?.memory?.exchanges)) throw Error("invalid soul exchanges");
      backup = {format:"soul", manifest:{memory:{exchanges:manifest.memory.exchanges.map(row => {
        if (!row || typeof row !== "object" || Array.isArray(row)) throw Error("invalid soul exchange");
        const {incoming, reply, date, time} = row;
        return {incoming, reply, date, time};
      })}}};
    } else {
      if (selected.size > 64 * 1024 * 1024) throw Error("backup too large");
      backup = (await selected.text()).replace(/^\uFEFF/, "");
    }
    if (new TextEncoder().encode(JSON.stringify({backup})).length > 64 * 1024 * 1024 + 1024) throw Error("backup too large");
    return backup;
  };

  const mountLetterBackup = (section) => {
    const state = text("div", t("备份包含信件、QQ 聊天和语音通话的文字与时间，她的日记（连同你的留言）和长期记忆。聊天只保存已确认发出的回复；不含图片或音视频附件。请自行保管内容。"), "text-text-secondary text-body-m font-regular");
    state.setAttribute("aria-live", "polite");
    const controls = actions();
    const file = document.createElement("input");
    file.type = "file"; file.accept = ".json,.soul,application/json"; file.hidden = true;
    file.addEventListener("cancel", event => event.stopPropagation());
    const save = button(t("导出备份"), async () => {
      setButtonsBusy([save, restore], true);
      state.textContent = t("正在导出信件、聊天、日记和记忆……");
      try {
        const result = await requestMutation("/toy/letter/backup/export", {});
        const backup = result.backup;
        if (result.status !== "READY" || backup?.schema_version !== "olivia.letters.v1" || !Array.isArray(backup.letters)) throw Error("invalid backup");
        const blob = new Blob([JSON.stringify(backup, null, 2)], {type:"application/json;charset=utf-8"});
        const url = URL.createObjectURL(blob), link = document.createElement("a");
        link.href = url; link.download = `Olivia-letters-${new Date().toISOString().slice(0,10)}.json`;
        document.body.append(link); link.click(); link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        const chats = backup.letters.filter(row => row.channel === "qq" || row.channel === "wechat").length;
        const calls = backup.letters.filter(row => !row.channel && String(row.source_id || "").startsWith("call-")).length;
        const diary = Array.isArray(backup.diary?.entries) ? backup.diary.entries.length : 0;
        const memories = Array.isArray(backup.memories) ? backup.memories.length : 0;
        state.textContent = t("已导出 {letters} 封信件、{chats} 条聊天、{calls} 段通话、{diary} 篇日记和 {memories} 条记忆，请在下载位置查看。", {letters: backup.letters.length - chats - calls, chats, calls, diary, memories})
          + (backup.memories_unavailable ? t(" 长期记忆这次没读到，未包含在文件里，稍后可再导出一次。") : "");
      } catch (_) { state.textContent = t("备份导出失败，请重试。原记录未改变。"); }
      finally { setButtonsBusy([save, restore], false); }
    });
    const restore = button(t("选择文件导入"), () => file.click());
    file.addEventListener("change", async () => {
      const selected = file.files?.[0]; if (!selected) return;
      setButtonsBusy([save, restore], true);
      try {
        const backup = await readLetterBackupFile(selected);
        if (!await confirmAction(t("导入所选文件中的信件、聊天、日记和记忆？支持灵离 .soul、原版 letter_pairs.json 和 Olivia 备份；聊天、日记和记忆需来自 Olivia 备份。只读保存文字，不回发旧消息，不导入图片或音视频；重复记录跳过，已有记录和已写好的日记不覆盖。随后每五组完整往返记录调用模型评估关系并消耗额度，已有进度保留。"))) return;
        state.textContent = t("正在保存信件、聊天和日记，无需等待大模型……");
        const result = await requestMutation("/toy/letter/backup/import", {backup});
        if (result.status !== "APPLIED") throw Error("import failed");
        const memories = result.memories || {};
        state.textContent = t("已导入 {inserted} 条记录和 {diary} 篇日记，重复 {duplicates} 条。正在刷新历史记录。", {inserted: result.inserted, diary: result.diary_entries || 0, duplicates: result.duplicates})
          + (memories.status === "RESTORING" ? t(" {memories} 条记忆正在后台恢复。", {memories: memories.count})
            : memories.status === "UNAVAILABLE" ? t(" 长期记忆暂不可用，{memories} 条记忆未恢复，可稍后再导入一次。", {memories: memories.count}) : "");
        window.setTimeout(() => window.location.reload(), 800);
      } catch (_) { state.textContent = t("导入未完成。请选择完整的 .soul、letter_pairs.json 或 Olivia 备份（最大 64 MB）；可再次导入，重复记录会跳过。"); }
      finally { file.value = ""; setButtonsBusy([save, restore], false); }
    });
    controls.append(save, restore, file);
    section.append(text("div", t("导入与导出备份"), "text-text-body text-title-m"),
      text("p", t("Olivia 备份可恢复信件、QQ 文字聊天、语音通话的文字、她的日记和长期记忆；.soul 和 letter_pairs.json 只恢复文件内的信件文字。换电脑请先导出备份，再点“选择文件导入”。没有单独保存文件时，可在下方从原版目录读取信件。"), "text-text-secondary text-body-m font-regular"), state, controls);
  };

  const mountLetterMaintenance = (section) => {
    const box = document.createElement("details");
    box.className = "olivia-letter-maintenance";
    const summaryNode = text("summary", t("信件对比与整理"));
    summaryNode.style.cssText = "cursor:pointer;padding:8px 0;color:var(--tp-text-body);font-size:18px;font-weight:var(--tp-font-weight-medium)";
    box.append(summaryNode);
    const style = text("style", `
      .olivia-letter-maintenance{margin:24px 0;border-top:1px solid #424242;padding-top:20px;color:inherit}
      .olivia-letter-maintenance summary{cursor:pointer;font-weight:600;padding:8px 0;font-size:18px}
      .olivia-letter-maintenance p{line-height:1.65;margin:12px 0;max-width:72ch}
      .olivia-letter-maintenance .lm-controls{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}
      .olivia-letter-maintenance .lm-row{padding:18px 0;border-top:1px solid #424242}
      .olivia-letter-maintenance .lm-pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px;margin:12px 0}
      .olivia-letter-maintenance .lm-copy{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7;max-height:260px;overflow:auto;margin:8px 0;color:var(--tp-text-body)}
      .olivia-letter-maintenance .lm-column{min-width:0}
      .olivia-letter-maintenance label{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
      .olivia-letter-maintenance select{background:#242424;color:#eee;border:1px solid #777;border-radius:6px;padding:8px;max-width:100%}
      .olivia-letter-maintenance :focus-visible{outline:2px solid currentColor;outline-offset:3px}
      .olivia-letter-maintenance [hidden]{display:none!important}
      .olivia-letter-maintenance button:disabled,.olivia-letter-maintenance select:disabled{opacity:.5;cursor:default}
    `);
    const help = text("p", t("先检查，再选择要整理的信件。可以对比 .soul 或 JSON 备份、修复时间和顺序、收起重复信与失败信。整理只影响信箱显示，不改原文或长期记忆，也不调用模型；可在这里恢复。"), "text-text-secondary text-body-m font-regular");
    const status = text("p", t("尚未检查。检查当前信箱无需选择文件。"), "text-text-secondary text-body-m font-regular");
    status.setAttribute("aria-live", "polite");
    const controls = actions(); controls.className = "lm-controls";
    const results = document.createElement("div"), pager = actions(); pager.className = "lm-controls";
    const file = document.createElement("input"); file.type = "file"; file.accept = ".json,.soul,application/json"; file.hidden = true;
    file.addEventListener("cancel", event => event.stopPropagation());
    let backup = null, filename = "", plan = null, page = 0, busy = false, selectors = [];
    const labels = {duplicate:t("完全重复"), near:t("近似重复 · 请核对两侧正文"), time:t("可修复时间与顺序"), failed:t("失败或已取消的信件"),
      imported:t("旧工具导入信"), restore:t("已整理 · 可恢复"), same:t("内容一致"), missing:t("仅备份中存在 · 可用上方入口导入"),
      source_near:t("正文有差异 · 仅对比，不自动覆盖或修复时间"), ambiguous:t("备份存在多个日期 · 暂不修复"), library_only:t("仅信箱中存在")};
    const selected = () => selectors.map(el => el.value).filter(Boolean);
    const sync = () => {
      setButtonsBusy([scan, compare, previous, next], busy);
      selectors.forEach(el => el.disabled = busy);
      apply.disabled = busy || !plan || !selected().length;
      apply.textContent = t("应用所选（{count}）", {count: selected().length});
      previous.disabled = busy || page === 0;
      next.disabled = busy || !plan || (page + 1) * 30 >= plan.total;
    };
    const failure = error => {
      const messages = {LETTER_MAINTENANCE_STALE:t("信箱已变化，请重新检查后选择。"), MEMORY_ADMIN_BUSY:t("正在导入或整理记忆，请稍后重新检查。"),
        LETTER_BACKUP_STORAGE_UNAVAILABLE:t("无法保存信箱整理结果，请检查磁盘后重试。"), LETTER_MAINTENANCE_INVALID:t("所选操作有冲突或备份格式无效，请重新检查；不要同时收起需要保留的信件。")};
      status.textContent = messages[error?.code] || t("检查或整理未完成，请重试。可重新打开此入口检查实际状态。");
    };
    const column = (row, title) => {
      const col = document.createElement("div"); col.className = "lm-column";
      let date = t("时间未知");
      if (row.created_at != null) {
        const parsed = new Date(typeof row.created_at === "number" ? row.created_at * 1000 : row.created_at);
        if (!Number.isNaN(parsed.getTime())) date = parsed.toLocaleString(t("zh-CN"), {timeZone:"Asia/Shanghai"}) + t("（北京时间）");
      }
      const content = text("div", t("你的信：\n{letter}\n\n回信：\n{reply}", {letter: row.content || t("（空）"), reply: row.reply_text || t("（空）")}), "lm-copy");
      col.append(text("strong", title, "text-text-body text-label-l"), text("p", date, "text-text-secondary text-body-m font-regular"), content);
      if (row.truncated) {
        const full = button(t("查看完整正文"), async () => {
          full.disabled = true;
          try {
            const data = await requestMutation("/toy/letter/maintenance/detail", {backup, key:row.key});
            content.textContent = t("你的信：\n{letter}\n\n回信：\n{reply}", {letter: data.content || t("（空）"), reply: data.reply_text || t("（空）")});
            full.hidden = true;
          } catch (error) { failure(error); full.disabled = false; }
        });
        col.append(full);
      }
      return col;
    };
    const render = () => {
      results.replaceChildren(); selectors = [];
      for (const item of plan.items) {
        const row = document.createElement("div"); row.className = "lm-row";
        row.append(text("strong", labels[item.kind] || item.kind, "text-text-body text-label-l"));
        const pair = document.createElement("div"); pair.className = "lm-pair";
        const sourceLeft = ["missing", "source_near", "ambiguous"].includes(item.kind);
        pair.append(column(item.left, sourceLeft ? t("备份中的信件") : t("信箱中的信件")));
        if (item.right) pair.append(column(item.right, ["same", "time"].includes(item.kind) ? t("备份中的信件") : t("信箱中的另一封")));
        row.append(pair);
        if (item.options.length) {
          const label = text("label", t("处理方式"), "text-text-secondary text-body-m"), select = document.createElement("select");
          const skip = text("option", t("保持原样")); skip.value = ""; select.append(skip);
          item.options.forEach(option => { const el = text("option", option.label); el.value = option.id; select.append(el); });
          select.addEventListener("change", sync); selectors.push(select); label.append(select); row.append(label);
        }
        results.append(row);
      }
      pager.hidden = plan.total <= 30;
      pageLabel.textContent = t("第 {page} / {pages} 页", {page: page + 1, pages: Math.max(1, Math.ceil(plan.total / 30))});
    };
    const inspect = async (targetPage = 0) => {
      if (busy) return;
      busy = true; plan = null; selectors = []; results.replaceChildren(); sync();
      status.textContent = t("正在检查信件，只读取本地内容……");
      try {
        plan = await requestMutation("/toy/letter/maintenance/preview", {backup, page:targetPage});
        page = targetPage; render();
        const counts = plan.counts;
        status.textContent = t("{source}共 {total} 项；完全重复 {duplicate}，近似重复 {near}，可修复时间 {time}，失败信 {failed}，可恢复 {restore}。{hint}{limited}", {source: filename ? t("对比文件：{file}。", {file: filename}) : t("当前信箱："), total: plan.total, duplicate: counts.duplicate || 0, near: counts.near || 0, time: counts.time || 0, failed: counts.failed || 0, restore: counts.restore || 0, hint: plan.total ? t("选择处理方式后点击应用。翻页会清空本页选择，请先应用。") : t("没有需要整理的信件。"), limited: plan.near_limited ? t("信件较多，本次仅完成部分近似对比；完全重复检查已覆盖全部。") : ""});
      } catch (error) { failure(error); }
      finally { busy = false; sync(); }
    };
    const scan = button(t("检查当前信箱"), () => { backup = null; filename = ""; return inspect(); });
    const compare = button(t("选择备份对比 / 修复时间"), () => file.click());
    const apply = button(t("应用所选（{count}）", {count: 0}), async () => {
      const ids = selected(); if (busy || !plan || !ids.length) return;
      if (!await confirmAction(t("应用所选的 {count} 项整理？收起的信件会从信箱移除显示，原文仍保留，可在此恢复。时间修复按所选备份执行，不会改写正文。", {count: ids.length}))) return;
      busy = true; sync(); status.textContent = t("正在保存整理结果……");
      try {
        await requestMutation("/toy/letter/maintenance/apply", {backup, token:plan.token, selected:ids});
        busy = false; await inspect();
        status.textContent = t("已应用 {count} 项。重新进入信箱即可查看。", {count: ids.length}) + status.textContent;
      } catch (error) { failure(error); plan = null; }
      finally { busy = false; sync(); }
    });
    const previous = button(t("上一页"), () => inspect(page - 1)), next = button(t("下一页"), () => inspect(page + 1));
    const pageLabel = text("span", "");
    file.addEventListener("change", async () => {
      const chosen = file.files?.[0]; if (!chosen || busy) return;
      busy = true; sync();
      try { backup = await readLetterBackupFile(chosen); filename = chosen.name; busy = false; await inspect(); }
      catch (_) { plan = null; results.replaceChildren(); selectors = []; status.textContent = t("备份无法读取。请选择完整的 .soul 或 JSON 文件（最大 64 MB）。"); }
      finally { file.value = ""; busy = false; sync(); }
    });
    controls.append(scan, compare, apply, file); pager.append(previous, pageLabel, next); pager.hidden = true;
    box.append(style, help, controls, status, results, pager); section.append(box); sync();
  };

  const mountLocalLetterImport = (section) => {
    mountLetterBackup(section);
    mountLetterMaintenance(section);
    const importRow = document.createElement("div");
    importRow.className = "flex items-center justify-between px-0 py-3 rounded-3";
    const importCopy = document.createElement("div");
    importCopy.className = "flex flex-col gap-0 flex-1 min-w-0";
    const importState = text("div", "", "text-text-secondary text-caption-m font-regular");
    importState.setAttribute("aria-live", "polite");
    importCopy.append(
      text("div", t("从原版目录读取（另一种导入方式）"), "text-text-body text-label-l"),
      text("div", t("读取安装时选择的原版游戏目录中的 letter_pairs.json。双方原文作为只读历史进入信箱并可供检索，保存原文不联网、不导入视频。随后每五封按顺序调用模型评估关系并消耗额度；重复信件和已完成批次跳过。"), "text-text-secondary text-body-m font-regular"),
      importState
    );
    let importPending = false;
    const missingBackupText = t("未在原版游戏目录找到 letter_pairs.json。官方服务器已关闭，请先准备本地备份并放回该目录。");
    const refreshLocalBackup = async () => {
      setDiagnosticDetails(importState, []);
      try {
        const payload = await requestJson(LOCAL_LETTER_IMPORT_PATH);
        importState.textContent = t("已找到本地备份，共 {seen} 封；可新增 {insert} 封，需修复 {update} 封，清理旧乱码重复 {remove} 封，重复 {duplicates} 封。", {seen: payload.seen, insert: payload.would_insert, update: payload.would_update, remove: payload.would_remove, duplicates: payload.duplicates});
        return payload;
      } catch (error) {
        setDiagnosticDetails(importState, error?.code);
        importState.textContent = error && error.code === "OFFLINE_LETTER_BACKUP_REQUIRED"
          ? missingBackupText
          : error && error.code === "OFFLINE_LETTER_BACKUP_INVALID"
            ? t("本地 letter_pairs.json 格式无效，请更换完整备份后重试。")
            : t("暂时无法检查本地备份，请重启 Olivia 后重试。");
        return null;
      }
    };
    const importButton = button(t("从原版目录读取"), async () => {
      if (importPending) {
        showLocalImportProgress(importState, importCopy);
        return;
      }
      const preflight = await refreshLocalBackup();
      if (!preflight) return;
      const changeCount = preflight.would_insert + preflight.would_update + preflight.would_remove;
      if (!await confirmAction(t("确认从本地 letter_pairs.json 写入或修复 {count} 封只读历史信件？保留双方原文，随后每五封调用模型评估关系并消耗额度，已完成批次跳过。", {count: changeCount}))) {
        return;
      }
      importButton.textContent = t("查看导入进度");
      importPending = true;
      importState.textContent = t("正在读取本地备份并写入信箱……");
      showLocalImportProgress(importState, importCopy);
      try {
        let payload = await requestJson(LOCAL_LETTER_IMPORT_PATH, {progress: "1"});
        if (payload.status !== "RUNNING") {
          payload = await requestMutation(LOCAL_LETTER_IMPORT_PATH, {background: true, originals_only: true});
        }
        while (payload.status === "RUNNING") {
          const stages = {preflight: t("检查备份"), memory: t("整理长期记忆"), relationship: t("整理关系状态")};
          importState.textContent = payload.stage === "memory_wait"
            ? t("正在准备长期记忆，就绪后会自动继续导入。无需重复提交；关闭此面板不会停止任务。")
            : t("{stage}：{processed} / {total}。请勿重复提交；关闭此面板不会停止任务。", {stage: stages[payload.stage] || t("后台导入中"), processed: payload.processed || 0, total: payload.total || 0});
          await new Promise(resolve => window.setTimeout(resolve, 2000));
          payload = await requestJson(LOCAL_LETTER_IMPORT_PATH, {progress: "1"});
        }
        if (payload.status !== "APPLIED") {
          const failure = new Error("import-failed");
          failure.code = payload.error_code || "OFFLINE_HISTORY_IMPORT_FAILED";
          throw failure;
        }
        const inserted = Number.isInteger(payload.inserted) ? payload.inserted : 0;
        const updated = Number.isInteger(payload.updated) ? payload.updated : 0;
        const removed = Number.isInteger(payload.removed) ? payload.removed : 0;
        const duplicates = Number.isInteger(payload.duplicates) ? payload.duplicates : 0;
        const migration = payload.memory_migration || {};
        const memoryWritten = Number.isInteger(migration.written) ? migration.written : 0;
        const memoryDuplicates = Number.isInteger(migration.duplicates) ? migration.duplicates : 0;
        const memorySkipped = Number.isInteger(migration.skipped) ? migration.skipped : 0;
        importState.textContent = payload.memory_mode === "originals"
          ? t("已导入 {inserted} 封、修复 {updated} 封、清理重复 {removed} 封、跳过重复 {duplicates} 封。双方原文已保存；关系评估在后台按五封一批继续。正在刷新信箱。", {inserted, updated, removed, duplicates})
          : t("已导入 {inserted} 封、修复 {updated} 封；记忆提取 {written} 封，已有记忆 {existing} 封，未提取 {skipped} 封。正在刷新信箱。", {inserted, updated, written: memoryWritten, existing: memoryDuplicates, skipped: memorySkipped});
        importButton.textContent = t("已完成");
        window.setTimeout(() => {
          try { window.location.reload(); } catch (_error) { /* native shell may own navigation */ }
        }, 800);
      } catch (error) {
        setDiagnosticDetails(importState, error?.code);
        importState.textContent = error && error.code === "OFFLINE_LETTER_BACKUP_REQUIRED"
          ? missingBackupText
          : error && error.code === "OFFLINE_LETTER_BACKUP_INVALID"
            ? t("本地 letter_pairs.json 格式无效，请更换完整备份后重试。")
            : error && error.code === "OFFICIAL_HISTORY_MEMORY_WAIT_TIMEOUT"
              ? t("长期记忆准备时间较长，本次尚未开始导入。请等待长期记忆显示可用后，再点击导入。")
            : error && error.code === "OFFICIAL_HISTORY_MEMORY_UNAVAILABLE"
              ? t("长期记忆尚不可用，本次尚未开始导入。请到长期记忆页面查看状态；恢复可用后再点击导入。")
            : error && error.code && /^[A-Z][A-Z0-9_]{0,95}$/.test(error.code)
              ? t("本地信件导入未完成。请检查备份文件和回信服务连接，然后点击重试。")
              : t("暂时无法读取导入结果，后台任务可能仍在继续。点击可查询进度，请勿重启或重复导入。");
        importButton.textContent = t("查看进度 / 导入");
      } finally {
        importPending = false;
        setButtonsBusy([importButton], false);
      }
    });
    importRow.append(importCopy, importButton);
    section.append(importRow);
    mountHistoryRelationship(section);
  };

  // The interface language. Each name is written in its own language, so it reads the same in both.
  const currentLanguageName = () => (window.oliviaI18n && window.oliviaI18n.lang() === "en" ? "English" : "中文");
  const mountLanguageSetting = (body) => {
    const current = window.oliviaI18n ? window.oliviaI18n.lang() : "zh-cn";
    const choices = document.createElement("div");
    choices.setAttribute("role", "radiogroup");
    choices.setAttribute("aria-label", "语言 / Language");
    for (const [value, label] of [["zh-cn", "中文"], ["en", "English"]]) {
      const choice = button(label, () => {
        if (value !== current && window.oliviaI18n) window.oliviaI18n.set(value);
      });
      choice.setAttribute("role", "radio");
      choice.setAttribute("aria-checked", String(value === current));
      choices.append(choice);
    }
    body.append(choices);
  };

  // Compatibility display mode. Auto lets the launcher keep the client's two drawing programs on one graphics
  // adapter when needed; the launcher reads the choice before the next start. Loaded when the group opens.
  const DISPLAY_COMPAT_PATH = "/api/display-compat";
  const mountDisplayCompatSetting = (section) => {
    const row = document.createElement("div");
    row.className = "flex flex-col gap-2 px-0 py-3 rounded-3";
    row.setAttribute("data-olivia-display-compat", "");
    const state = text("div", t("窗口一直黑屏或启动画面不消失时可以选“开”。默认“自动”会在需要时自己处理。下次启动 Olivia 时生效。"),
      "text-text-secondary text-caption-m font-regular");
    const choices = document.createElement("div");
    choices.setAttribute("role", "radiogroup");
    choices.setAttribute("aria-label", t("兼容显示模式"));
    const buttons = new Map();
    const show = (mode) => {
      for (const [value, item] of buttons) item.setAttribute("aria-checked", String(value === mode));
    };
    for (const [value, label] of [["auto", t("自动")], ["on", t("开")], ["off", t("关")]]) {
      const choice = button(label, async () => {
        setButtonsBusy([...buttons.values()], true);
        try {
          const saved = await requestSetup(DISPLAY_COMPAT_PATH, { mode: value });
          show(saved.mode);
          state.textContent = t("已保存，下次启动 Olivia 时生效。");
        } catch (_error) {
          state.textContent = t("未能保存，请稍后重试。");
        } finally {
          setButtonsBusy([...buttons.values()], false);
        }
      });
      choice.setAttribute("role", "radio");
      choice.setAttribute("aria-checked", "false");
      choice.setAttribute("data-mode", value);
      buttons.set(value, choice);
      choices.append(choice);
    }
    let loaded = false;
    const load = () => {
      if (loaded) return;
      loaded = true;
      requestSetup(DISPLAY_COMPAT_PATH).then((value) => show(value.mode)).catch(() => { loaded = false; });
    };
    const group = section.oliviaGroup;
    if (group && !group.open) group.addEventListener("toggle", () => { if (group.open) load(); });
    else load();
    row.append(text("div", t("兼容显示模式"), "text-text-body text-title-m"), choices, state);
    section.append(row);
  };

  const mountShell = () => {
    if (!isSettingsRoute()) {
      removeShell();
      return;
    }
    if (document.querySelector(`[${ROOT_ATTR}]`)) {
      return;
    }
    const container = findSettingsContainer();
    if (!container) {
      return;
    }

    const section = document.createElement("div");
    section.setAttribute(ROOT_ATTR, "");
    section.className = "tp-settings-item";
    section.append(groupStyle(), text("div", "Olivia", "text-text-body text-title-m"));

    const reply = settingsGroup("reply", t("林离怎么回复"), t("回信方式、图片和主动写信"));
    mountVideoReplySetting(reply);
    if (window.__oliviaNativeView) mountProactiveSetting(reply);
    mountStickerPacks(reply);
    const chat = settingsGroup("chat", "QQ", t("绑定后可以在 QQ 里和林离聊天"));
    mountQqExtras(chat);
    // Memories live in the top bar's letters-and-memories window; settings keeps only import and backup.
    const letters = settingsGroup("letters", t("信件与记忆"), t("备份信件与聊天"));
    mountLocalLetterImport(letters);
    const help = settingsGroup("help", t("更新与帮助"), t("补丁更新和诊断包"));
    const update = document.createElement("div");
    update.className = "flex flex-col gap-3";
    renderLocalUpdatePanel(update);
    help.append(update);
    mountDiagnosticExport(help);
    mountDisplayCompatSetting(help);
    requestJson("/toy/updates/local/status").then((value) => {
      reportGroupStatus(help, "version", typeof value.version === "string" ? t("当前 {version}", {version: value.version}) : t("基础安装版"));
    }).catch(() => {});

    const language = settingsGroup("language", "语言 / Language", currentLanguageName());
    mountLanguageSetting(language);

    section.append(...[language, reply, chat, letters, help].map((body) => body.oliviaGroup));
    container.append(section);
  };

  // One collapsible block per topic. The summary line shows what the contents
  // report through "olivia-group-status" events, so blocks stay independent.
  const settingsGroup = (id, title, fallback) => {
    const group = document.createElement("details");
    group.name = "olivia-settings-group";
    group.className = "olivia-group";
    group.setAttribute("data-olivia-group", id);
    const summary = document.createElement("summary");
    const copy = document.createElement("span");
    copy.className = "olivia-group-copy";
    const line = text("span", fallback, "text-text-secondary text-body-m font-regular");
    line.setAttribute("data-olivia-group-status", "");
    copy.append(text("span", title, "text-text-body text-label-l"), line);
    summary.append(copy, text("span", "›", "olivia-group-chevron"));
    const body = document.createElement("div");
    body.className = "olivia-group-body";
    body.setAttribute("data-olivia-group-body", id);
    const parts = new Map();
    group.addEventListener("olivia-group-status", (event) => {
      const {part, value} = event.detail || {};
      if (!part) return;
      if (value) parts.set(part, value); else parts.delete(part);
      line.textContent = parts.size ? Array.from(parts.values()).join(" · ") : fallback;
      line.setAttribute("data-state", Array.from(parts.keys()).some((key) => key.endsWith(":problem")) ? "problem" : "");
    });
    group.append(summary, body);
    body.oliviaGroup = group;
    return body;
  };

  const groupStyle = () => {
    const style = document.createElement("style");
    style.textContent = `
      [${ROOT_ATTR}] .olivia-group{border-top:1px solid #343536}
      [${ROOT_ATTR}] .olivia-group > summary{list-style:none;display:flex;align-items:center;gap:16px;padding:16px 0;cursor:pointer}
      [${ROOT_ATTR}] .olivia-group > summary::-webkit-details-marker{display:none}
      [${ROOT_ATTR}] .olivia-group-copy{display:flex;flex-direction:column;gap:4px;flex:1;min-width:0}
      [${ROOT_ATTR}] .olivia-group-chevron{font-size:20px;color:#8b8d92;transition:transform 160ms ease-out}
      [${ROOT_ATTR}] .olivia-group[open] .olivia-group-chevron{transform:rotate(90deg)}
      [${ROOT_ATTR}] .olivia-group > summary:focus-visible{outline:2px solid #eee9dd;outline-offset:4px;border-radius:8px}
      [${ROOT_ATTR}] [data-olivia-group-status][data-state="problem"]{color:#f0a19a}
      [${ROOT_ATTR}] .olivia-group-body{display:flex;flex-direction:column;gap:24px;padding:4px 0 24px}
      [${ROOT_ATTR}] .olivia-group-row{display:flex;align-items:center;justify-content:space-between;gap:16px}
      [${ROOT_ATTR}] .olivia-group-advanced > summary{cursor:pointer;color:#acb0b4;font-size:13px}
      [${ROOT_ATTR}] .olivia-group-advanced[open] > summary{margin-bottom:12px}
      [${ROOT_ATTR}] .olivia-group-body button{appearance:none;display:inline-flex;align-items:center;justify-content:center;gap:6px;
        width:auto;align-self:flex-start;min-height:36px;padding:0 18px;border:1px solid #4a4c51;border-radius:999px;background:#232427;color:#ece9e2;
        font:inherit;font-size:14px;line-height:20px;cursor:pointer;transition:background-color 120ms ease-out,border-color 120ms ease-out}
      [${ROOT_ATTR}] .olivia-group-body button:hover:not(:disabled){background:#2e2f33;border-color:#6b6d72}
      [${ROOT_ATTR}] .olivia-group-body button:focus-visible{outline:2px solid #eee9dd;outline-offset:2px}
      [${ROOT_ATTR}] .olivia-group-body button:disabled{opacity:.45;cursor:default}
      [${ROOT_ATTR}] .olivia-group-body [role="radiogroup"]{display:flex;gap:0 !important;padding:3px;border:1px solid #4a4c51;border-radius:12px;background:#1d1e21}
      [${ROOT_ATTR}] .olivia-group-body [role="radiogroup"] button{flex:1 1 0 !important;border:0;border-radius:9px;background:transparent;color:#c9c7c1}
      [${ROOT_ATTR}] .olivia-group-body [role="radiogroup"] button[aria-checked="true"]{background:#ded7cb !important;color:#18191b !important}
      [${ROOT_ATTR}] .olivia-group-body button[aria-pressed="true"]{background:#ded7cb !important;border-color:#ded7cb;color:#18191b !important}
      [${ROOT_ATTR}] .olivia-group-body select{appearance:none;min-height:36px;padding:0 32px 0 14px;border:1px solid #4a4c51;border-radius:999px;
        background:#232427 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23acb0b4' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") no-repeat right 12px center;
        color:#ece9e2;font:inherit;font-size:14px;cursor:pointer}
      [${ROOT_ATTR}] .olivia-group-body details > summary{list-style:none;cursor:pointer;color:#acb0b4;font-size:13px}
      [${ROOT_ATTR}] .olivia-group-body details > summary::-webkit-details-marker{display:none}
      [${ROOT_ATTR}] .olivia-group-body details > summary::before{content:"›";display:inline-block;width:14px;transition:transform 160ms ease-out}
      [${ROOT_ATTR}] .olivia-group-body details[open] > summary::before{transform:rotate(90deg)}
      @media(prefers-reduced-motion:reduce){[${ROOT_ATTR}] .olivia-group-chevron,[${ROOT_ATTR}] .olivia-group-body button{transition:none}}
    `;
    return style;
  };

  const reportGroupStatus = (node, part, value) => {
    if (typeof CustomEvent !== "function" || typeof node?.dispatchEvent !== "function") return;
    node.dispatchEvent(new CustomEvent("olivia-group-status", {bubbles: true, detail: {part, value}}));
  };

  let setupCheckPending = false;
  let setupPoll = null;
  // Set by the first successful setup-status answer of this page load, so the
  // account page is offered at most once per session: closing it, or deleting a
  // key later, never brings it back.
  let accountFirstHandled = false;
  const bundledMemoryReady = async () => {
    try {
      return (await requestCapability(MEM0_CAPABILITY_PATH)).state === "ready";
    } catch (_error) {
      return false;
    }
  };
  const maybeOpenInitialSetup = async () => {
    if (
      setupCheckPending
      || document.querySelector(`[${DIALOG_ATTR}]`)
    ) {
      return;
    }
    setupCheckPending = true;
    try {
      const payload = await requestSetup(SETUP_STATUS_PATH);
      if (!accountFirstHandled) {
        accountFirstHandled = true;
        // A user without a key starts on the account page, where the key is
        // claimed, before the initial-setup wizard (and even after it was
        // completed or skipped). The poll resumes once that dialog is closed.
        if (payload.llm?.key_configured === false && !document.querySelector(`[${DIALOG_ATTR}]`)) {
          openDialog(false, "relay");
          return;
        }
      }
      if (payload.setup_completed && setupPoll !== null) {
        window.clearInterval(setupPoll);
        setupPoll = null;
      } else if (payload.show_initial_setup) {
        // The memory pack ships with the installer. With a key and a ready pack
        // there is nothing left to ask, so finish the setup quietly; any
        // failure falls back to the wizard.
        const memoryReady = await bundledMemoryReady();
        if (memoryReady && payload.llm?.key_configured === true) {
          try {
            await finishInitialSetup(false);
            return;
          } catch (_error) {
            // Right after a fresh install the memory service may still be
            // starting: the poll tries again shortly instead of showing the wizard.
            if (_error && _error.code === "LLM_SETUP_MEMORY_PREPARING") return;
            // Otherwise open the wizard below so the user can see what is missing.
          }
        }
        if (!document.querySelector(`[${DIALOG_ATTR}]`)) openDialog(true, "llm", memoryReady);
      }
    } catch (_error) {
      // The local service may still be starting; the bounded poll retries later.
    } finally {
      setupCheckPending = false;
    }
  };

  // Balance on the title-bar account button, once a key is connected. It is
  // refreshed when the account dialog closes.
  const refreshAccountEntry = async () => {
    const entry = document.querySelector('[data-olivia-account-entry]');
    if (!entry) return;
    try {
      if (!setupSessionToken) await requestSetup(SETUP_STATUS_PATH);
      const data = await requestSetup("/toy/generation/action", {action: "settings_status"});
      if (!data.has_key) { entry.textContent = t('账户'); return; }
      const account = await requestSetup("/toy/generation/action", {action: "billing_statement"});
      const value = Number(account.remaining_yuan);
      entry.textContent = Number.isFinite(value) ? t('账户 ¥{amount}', {amount: value.toFixed(2)}) : t('账户');
    } catch (_error) {
      entry.textContent = t('账户');
    }
  };

  let scheduled = false;
  const mountServiceButtons = () => {
    if (document.querySelector('[data-olivia-service-buttons]')) return;
    const badge = Array.from(document.querySelectorAll('span,div,button')).find(node =>
      node.children.length === 0 && node.textContent.trim() === 'Resonance Edition');
    if (!badge) return;
    const group = document.createElement('div');
    group.setAttribute('data-olivia-service-buttons', '');
    group.setAttribute('aria-label', t('账户与云服务'));
    group.style.cssText = 'display:inline-flex;align-items:center;gap:8px;margin-right:8px;flex-shrink:0;-webkit-app-region:no-drag';
    // Cloud sync is not connected yet; the icon only marks where it will live.
    const cloud = document.createElement('span');
    cloud.setAttribute('data-olivia-cloud-soon', '');
    cloud.setAttribute('role', 'img');
    cloud.setAttribute('aria-label', t('云同步即将推出'));
    cloud.title = t('云同步即将推出');
    cloud.style.cssText = 'display:inline-flex;align-items:center;color:#8b8d92;-webkit-app-region:no-drag';
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    for (const [name, value] of Object.entries({width: '20', height: '20', viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
      'stroke-width': '1.6', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'})) svg.setAttribute(name, value);
    const outline = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    outline.setAttribute('d', 'M7 18a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 9.5a4 4 0 0 1-.5 7.97z');
    svg.append(outline);
    cloud.append(svg);
    const entry = button(t('账户'), () => openDialog(false, 'relay'));
    entry.setAttribute('data-olivia-account-entry', '');
    entry.style.cssText = 'font:inherit;font-size:14px;line-height:20px;padding:5px 12px;white-space:nowrap;border:1px solid #686a70;border-radius:8px;background:#242426;color:#f9fafb;cursor:pointer;-webkit-app-region:no-drag';
    entry.setAttribute('aria-haspopup', 'dialog');
    group.append(cloud, entry);
    badge.parentElement.style.display = 'flex';
    badge.parentElement.style.flexDirection = 'row';
    badge.parentElement.style.alignItems = 'center';
    badge.parentElement.style.flexWrap = 'nowrap';
    badge.style.flexShrink = '0';
    badge.before(group);
    void refreshAccountEntry();
  };
  const composingInputs = new WeakSet();
  let composingLastSent = -Infinity;
  let composingActive = false;
  let composingRequest = Promise.resolve();
  const letterComposing = (active) => {
    const now = Date.now();
    if (active && composingActive && now - composingLastSent < 30000) return;
    if (!active && !composingActive) return;
    composingActive = active;
    composingLastSent = now;
    // Serialize presence transitions so a late heartbeat cannot undo clear.
    // Never send draft text, and do not renew an idle open draft on a timer.
    composingRequest = composingRequest.catch(() => {}).then(() =>
      requestMutation('/toy/letter/composing', {active})).catch(() => {});
  };
  const constrainLetterInputs = () => {
    const matches = new Set(
      Array.from(
        document.querySelectorAll('[role="dialog"], .el-dialog')
      ).filter((dialog) => {
        if (dialog.closest(`[${DIALOG_ATTR}]`)) {
          return false;
        }
        const textareas = Array.from(dialog.querySelectorAll("textarea")).filter(node=>!node.closest("[data-olivia-cover-panel]"));
        const titles = Array.from(
          dialog.querySelectorAll('h1,h2,h3,[class*="title"]')
        ).filter((item) => isComposerTitle(item.textContent.trim()));
        const submitButtons = Array.from(
          dialog.querySelectorAll("button")
        ).filter((item) => isSubmitLabel(item.textContent.trim()));
        return textareas.length === 1 && titles.length === 1 && submitButtons.length === 1;
      }).map((dialog) => Array.from(dialog.querySelectorAll("textarea")).find(node=>!node.closest("[data-olivia-cover-panel]")))
    );
    if (matches.size !== 1) {
      letterComposing(false);
      return;
    }
    const input=matches.values().next().value;
    input.maxLength = LETTER_CHARACTER_LIMIT;
    mountCoverComposer(input);
    if (!composingInputs.has(input)) {
      composingInputs.add(input);
      input.addEventListener('input', () => letterComposing(Boolean(input.value.trim())));
    }
    if (!input.value.trim()) letterComposing(false);
  };

  const proactiveSendButton = (node) => {
    const label = (node.textContent || "").trim();
    return node.tagName === "BUTTON"
      && (isSubmitLabel(label) || /寄出|发送|写信/.test(label));
  };

  const applyProactiveSendGate = () => {
    // A user may compose/send while her proactive draft is being generated.
    // The backend rechecks user activity before publishing that draft.
    const busy = false;
    const candidates = Array.from(document.querySelectorAll("button"))
      .filter(proactiveSendButton);
    for (const node of candidates) {
      if (!node.dataset.oliviaProactiveOriginalDisabled) {
        node.dataset.oliviaProactiveOriginalDisabled = String(node.disabled);
      }
      if (busy) {
        node.disabled = true;
        node.setAttribute("aria-disabled", "true");
      } else {
        node.disabled = node.dataset.oliviaProactiveOriginalDisabled === "true";
        node.removeAttribute("aria-disabled");
        delete node.dataset.oliviaProactiveOriginalDisabled;
      }
    }
    for (const dialog of document.querySelectorAll('[role="dialog"], .el-dialog')) {
      if (!busy) {
        dialog.querySelector('[data-olivia-proactive-writing]')?.remove();
        continue;
      }
      if (!dialog.querySelector('[data-olivia-proactive-writing]')) {
        const status = text("p", t("林离正在写信"), "text-text-secondary text-body-m");
        status.setAttribute("data-olivia-proactive-writing", "true");
        status.setAttribute("role", "status");
        dialog.append(status);
      }
    }
  };

  proactiveStateListeners.add(applyProactiveSendGate);

  const schedule = () => {
    if (scheduled) {
      return;
    }
    scheduled = true;
    window.requestAnimationFrame(() => {
      scheduled = false;
      installNativeWorldRoute();
      installNativeWardrobeRoute();
      installNativeDiaryRoute();
      constrainLetterInputs();
      applyProactiveSendGate();
      mountMainNavigation();
      mountLocalSongEntry();
      mountShell();
      mountServiceButtons();
      maybeOpenInitialSetup();
    });
  };

  const observer = new MutationObserver(schedule);
  observer.observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("hashchange", schedule);
  window.addEventListener("olivia-native-router-ready", schedule);
  window.addEventListener("popstate", schedule);
  if (typeof window.setInterval === "function") {
    setupPoll = window.setInterval(maybeOpenInitialSetup, 1500);
    proactiveStatusTimer = window.setInterval(refreshProactiveStatus, 2500);
  }
  schedule();
})();
'''


BOOTSTRAP_JAVASCRIPT = r'''
(() => {
  if (!window.customElements || customElements.get('olivia-letter-audio')) return;
  const t = (zh, vars) => window.oliviaI18n ? window.oliviaI18n.t(zh, vars) : String(zh).replace(/\{(\w+)\}/g, (m, k) => vars && k in vars ? vars[k] : m);
  const style = document.createElement('style');
  style.textContent = `
    .mail-content-body-inner>.mail-responsive-card{width:min(100%,650px);min-width:0;height:auto;min-height:0;flex:0 0 auto;aspect-ratio:auto}
    .mail-content-body-inner>.mail-responsive-card>.mail-card-content{width:100%;min-width:0;min-height:0;height:auto;aspect-ratio:16/9;box-sizing:border-box}
    olivia-letter-audio{display:block;margin:8px var(--tp-spacing-6,16px) 0;color:var(--tp-grey-0,#333);font-family:inherit}
    .mail-box-reply-content-text:has(olivia-letter-audio){height:auto;min-height:290px}
    .mail-box-reply-content-text:has(olivia-letter-audio) .mail-box-reply-content-textarea{height:180px;margin-top:10px}
    .mail-responsive-card:has(olivia-photo){height:auto!important;aspect-ratio:auto;flex:0 0 auto!important}
    .olivia-photo-stack:has(olivia-photo .olivia-letter-photo-print){position:relative;isolation:isolate;padding-bottom:44px}
    .olivia-photo-stack:has(olivia-photo .olivia-letter-photo-print)>:is(.mail-box-reply-content,.mail-box-write-content){position:relative;z-index:1}
    .olivia-photo-stack:has(olivia-photo[data-open]){z-index:5}
    olivia-photo[data-moving]{z-index:3!important}
    olivia-photo{display:block;flex:none;margin:8px 20px 16px;max-width:100%;color:#bbb6ad;overflow-wrap:anywhere;font-family:system-ui,sans-serif;font-size:13px;line-height:1.6}
    olivia-photo:has(.olivia-letter-photo-print){position:absolute;right:calc(56px + var(--print-shift,0px));bottom:44px;z-index:0;display:block;max-width:calc(100% - 80px);margin:0;transform-origin:bottom right;transform:rotate(var(--print-turn,-12deg))}
    olivia-photo[data-index="1"]{--print-shift:64px;--print-turn:-5deg}
    olivia-photo[data-index="2"]{--print-shift:128px;--print-turn:-16deg}
    olivia-photo[data-index="3"]{--print-shift:192px;--print-turn:-8deg}
    olivia-photo[data-open]{top:16px;bottom:auto;z-index:3;transform:none;--print-shift:0px}
    .olivia-letter-photo-print{display:block;box-sizing:border-box;width:160px;max-width:100%;padding:6px;border:0;border-radius:0;background:#f3eee4;color:#514638;text-decoration:none;box-shadow:0 4px 12px #0003;cursor:zoom-in}
    .olivia-letter-photo-print img{display:block;max-width:100%;width:100%;height:176px;object-fit:cover}
    .olivia-letter-photo-print span{display:block;padding:4px 0;text-align:center;font:16px/1.5 SentyTEA,serif}
    olivia-photo:not([data-open]) .olivia-letter-photo-print span{display:none}
    olivia-photo[data-open] .olivia-letter-photo-print{width:auto;cursor:zoom-out;box-shadow:0 12px 32px #0006}
    olivia-photo[data-open] img{width:auto;height:auto;object-fit:contain;max-height:min(360px,60vh,var(--photo-open-height,360px))}
    .olivia-letter-photo-print:focus-visible{outline:2px solid #d6c3a4;outline-offset:4px}
    olivia-photo:empty{display:none}
    .tp-el-overlay:has(.video-preview-dialog){z-index:10000!important}
    olivia-letter-audio .voice-controls{position:relative;display:flex;flex-direction:column;align-items:center;gap:5px;padding:8px 0 12px;color:#514638}
    olivia-letter-audio .voice-controls>button{position:absolute;top:21px;left:calc(50% - 105px)}
    olivia-letter-audio .voice-controls[data-wave-style="ripple"]>button{left:calc(50% - 15px);top:21px;z-index:1}
    .olivia-audio-toolbar{display:flex;justify-content:flex-end;align-items:center;flex-wrap:wrap;gap:8px;padding:8px 0 12px;font:13px/1.5 "Microsoft YaHei",Arial,sans-serif;color:#eee9df}
    .olivia-wave-style{position:static;border:1px solid #64676e;border-radius:14px;background:#202124;color:#eee9df;font:13px/1.5 "Microsoft YaHei",Arial,sans-serif;padding:6px 10px;cursor:pointer;color-scheme:dark}
    .olivia-wave-style option{background:#202124;color:#eee9df;font:13px "Microsoft YaHei",Arial,sans-serif}
    olivia-letter-audio button{appearance:none;border:0;background:none;color:inherit;padding:6px;cursor:pointer;flex-shrink:0;line-height:1}
    olivia-letter-audio button:focus-visible,olivia-letter-audio input:focus-visible{outline:2px solid currentColor;outline-offset:3px}
    olivia-letter-audio svg{width:18px;height:18px;fill:currentColor;display:block}
    olivia-letter-audio input{min-width:20px;flex:1;height:3px;accent-color:var(--tp-grey-0,#333);cursor:pointer}
    olivia-letter-audio .voice-wave{position:relative;width:160px;max-width:65%;height:60px;color:#514638}
    olivia-letter-audio .voice-wave canvas{display:block;width:100%;height:60px;pointer-events:none}
    olivia-letter-audio .voice-wave input{position:absolute;left:0;bottom:-5px;width:100%;height:20px;margin:0;opacity:0;touch-action:pan-y}
    olivia-letter-audio .voice-wave:focus-within{outline:1px solid currentColor;outline-offset:3px}
    olivia-letter-audio .voice-volume-control{position:absolute;left:calc(50% + 88px);top:21px;font:12px Arial,sans-serif}
    olivia-letter-audio .voice-volume-control summary{display:flex;align-items:center;gap:4px;cursor:pointer;list-style:none;padding:6px}
    olivia-letter-audio .voice-volume-control summary::-webkit-details-marker{display:none}
    olivia-letter-audio .voice-volume-popup{position:absolute;right:0;top:100%;padding:12px;background:#f3eee4;border:1px solid #b7aa95;border-radius:8px;z-index:2}
    olivia-letter-audio .voice-volume{width:100px;flex:none;margin:0}
    olivia-letter-audio time{font-family:Arial,sans-serif;font-size:11px;font-variant-numeric:tabular-nums;white-space:nowrap}
    olivia-letter-audio .voice-status{font-size:13px;line-height:1.7}
    olivia-letter-audio .song-controls{display:flex;align-items:center;gap:12px;margin:14px 0;padding:12px 16px;border:1px solid #a48c5c66;border-radius:12px;background:#a48c5c14;color:#78613b}
    olivia-letter-audio .song-controls .song-title{font-size:13px;white-space:nowrap}
    olivia-letter-audio .song-controls input{accent-color:#a48c5c}
    olivia-letter-audio video{width:100%;max-height:260px;margin-top:12px;display:block}
  `;
  document.head.append(style);
  const icon=(button,paused)=>{const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',paused?'M7 4v16l13-8z':'M6 4h4v16H6zm8 0h4v16h-4z');svg.append(path);button.replaceChildren(svg)};
  const safe=value=>{try{const u=new URL(value);return u.protocol==='http:'&&['localhost','127.0.0.1'].includes(u.hostname)&&!u.username&&!u.password&&!u.search&&!u.hash&&/^\/toy\/media\/[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.(wav|mp4)$/.test(u.pathname)?u.href:''}catch{return ''}};
  let current=null;
  function letterWave(wrap,seek,audio,url){
    const canvas=document.createElement('canvas');canvas.setAttribute('aria-hidden','true');wrap.append(canvas,seek);
    const reduced=matchMedia('(prefers-reduced-motion: reduce)');
    let frame=0,disposed=false,context=null,analyser=null,source=null,samples=null,kind='bars';
    const levels=new Float32Array(11);
    const start=()=>{
      if(disposed)return;
      try{
        const AudioContext=window.AudioContext||window.webkitAudioContext;
        if(!context&&AudioContext){
          context=new AudioContext();analyser=context.createAnalyser();analyser.fftSize=2048;
          samples=new Uint8Array(analyser.fftSize);samples.fill(128);source=context.createMediaElementSource(audio);
          source.connect(analyser);analyser.connect(context.destination);
        }
        context?.resume().catch(()=>{});
      }catch(_){source?.connect(context.destination)}
    };
    const draw=()=>{
      cancelAnimationFrame(frame);frame=0;if(disposed)return;
      const width=Math.max(1,wrap.clientWidth),ratio=window.devicePixelRatio||1;
      if(canvas.width!==Math.round(width*ratio)||canvas.height!==Math.round(60*ratio)){canvas.width=Math.round(width*ratio);canvas.height=Math.round(60*ratio)}
      const ctx=canvas.getContext('2d');if(!ctx)return;ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,width,60);
      const progress=audio.duration?Math.min(1,audio.currentTime/audio.duration):0;
      const moving=!audio.paused&&!audio.ended&&!document.hidden&&!reduced.matches;
      ctx.lineWidth=1.5;ctx.lineCap='round';
      if(analyser&&moving)analyser.getByteTimeDomainData(samples);
      for(let i=0;i<levels.length;i++){
        let sum=0,n=0;if(samples)for(let j=Math.floor(i*samples.length/11);j<Math.floor((i+1)*samples.length/11);j++){sum+=((samples[j]-128)/128)**2;n++}
        const target=audio.ended||reduced.matches?0:Math.min(1,Math.sqrt(sum/Math.max(1,n))*5);
        if(moving)levels[i]+=(target-levels[i])*(target>levels[i]?.65:.18);else if(audio.ended||reduced.matches)levels[i]=0;
      }
      const energy=levels.reduce((a,b)=>a+b,0)/11,center=width/2;
      if(kind==='bars'||kind==='dots'){
        for(let i=0;i<11;i++){
          const edge=1-Math.abs(i-5)/8,x=center+(i-5)*7,h=1.5+levels[i]*16*edge;
          ctx.strokeStyle=`rgba(81,70,56,${.35+edge*.55})`;ctx.lineWidth=kind==='dots'?3+levels[i]*2:2.5;
          const y=kind==='dots'?26-levels[i]*10*edge:26;
          ctx.beginPath();ctx.moveTo(x,y-(kind==='dots'?.5:h));ctx.lineTo(x,y+(kind==='dots'?.5:h));ctx.stroke();
        }
      }else{
        for(let layer=0;layer<3;layer++){
          ctx.lineWidth=1.2;ctx.strokeStyle=`rgba(81,70,56,${.75-layer*.23})`;ctx.beginPath();
          for(let i=0;i<=80;i++){
            const t=i/80;let x,y;
            if(kind==='ripple'){
              const angle=t*Math.PI*2,r=15+layer*4+energy*3+Math.sin(angle*3+audio.currentTime*2+layer)*energy*2;
              x=center+Math.cos(angle)*r;y=26+Math.sin(angle)*r;
            }else{
              x=center+(t-.5)*100;y=26+Math.sin(t*Math.PI*4+audio.currentTime*5+layer*.6)*Math.sin(t*Math.PI)*(2+energy*12)*(1-layer*.18);
            }
            if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);
          }ctx.stroke();
        }
      }
      ctx.lineWidth=1;ctx.strokeStyle='rgba(81,70,56,.25)';ctx.beginPath();ctx.moveTo(0,59);ctx.lineTo(width,59);ctx.stroke();
      ctx.strokeStyle='#514638';ctx.beginPath();ctx.moveTo(0,59);ctx.lineTo(width*progress,59);ctx.stroke();
      if(moving)frame=requestAnimationFrame(draw);
    };
    const events=['play','pause','ended','timeupdate','seeked','loadedmetadata'];events.forEach(name=>audio.addEventListener(name,draw));
    document.addEventListener('visibilitychange',draw);const resize=new ResizeObserver(draw);resize.observe(wrap);
    draw();const cleanup=()=>{disposed=true;cancelAnimationFrame(frame);resize.disconnect();events.forEach(name=>audio.removeEventListener(name,draw));document.removeEventListener('visibilitychange',draw);source?.disconnect();analyser?.disconnect();if(context&&context.state!=='closed')context.close().catch(()=>{})};
    cleanup.start=start;cleanup.setStyle=value=>{kind=['bars','dots','ribbon','ripple'].includes(value)?value:'bars';draw()};return cleanup;
  }
  window.__oliviaLetterWave=letterWave;
  const coverApi=document.currentScript?.dataset?.apiBase;
  class LetterAudio extends HTMLElement {
    static get observedAttributes(){return ['audio-url','audio-status','song-url','cover-id']}
    connectedCallback(){this.render();this.coverTimer=setInterval(()=>this.coverProgress(),4000);this.coverProgress()}
    disconnectedCallback(){clearInterval(this.coverTimer);this.styleCleanup?.();this.waveCleanup?.();this.key=null;this.audio?.pause();this.video?.pause();if(current===this.audio||current===this.video)current=null}
    attributeChangedCallback(){if(this.isConnected)this.render()}
    async coverProgress(){
      const id=this.getAttribute('cover-id');if(!id||!coverApi||this.coverBusy)return;
      this.coverBusy=true;
      try{
        const endpoint=new URL('/toy/media/progress',coverApi);endpoint.searchParams.set('letter_id',id);
        const response=await fetch(endpoint,{cache:'no-store',credentials:'omit'});if(!response.ok)return;
        const data=(await response.json()).data;const status=this.querySelector('.voice-status');if(!status||!data)return;
        const labels={loading:t('正在准备翻唱…'),transcribing:t('正在识别原曲歌词…'),loading_model:t('正在加载翻唱模型…'),generating:t('林离正在翻唱…'),decoding:t('正在保存歌曲音频…'),completed:t('歌曲已完成，正在准备回信…'),night_queued:t('已排进今晚的制作队列，做好会自动送来。')};
        const errors={COVER_LYRICS_REQUIRED:t('未能识别歌词，请补充原曲歌词后重新寄信。'),COVER_RUNTIME_UNAVAILABLE:t('翻唱组件尚未准备完整，请检查本地组件。'),COVER_GENERATION_TIMEOUT:t('这次翻唱等待超时，可以手动重试。'),COVER_SOURCE_REQUIRED:t('这封信缺少原曲音频，请重新选择后寄信。')};
        const cloudErrors={GPU_TLS_FAILED:t('云端证书校验失败，请更新补丁并检查电脑时间。'),GPU_CONNECTION_TIMEOUT:t('云端连接超时，本次生成已停止等待。'),GPU_CONNECT_FAILED:t('无法连接云端，本次生成未完成。'),GPU_CONNECTION_FAILED:t('云端连接中断，本次生成未完成。'),GPU_AUTH_FAILED:t('云端 Key 验证失败，请检查 Olivia 账户。'),GPU_QUEUE_FULL:t('云端队列已满，本次任务未进入队列。'),GPU_TASK_TIMEOUT:t('云端任务等待超时，已停止等待。'),GPU_TASK_FAILED:t('云端生成失败。'),GPU_DOWNLOAD_FAILED:t('生成结果下载失败。'),GPU_SHARED_SCENE_MISSING:t('视频素材与云端不匹配，请联系管理员。'),MEDIA_JOB_INTERRUPTED:t('上次生成已中断，未自动重复提交。')};
        cloudErrors.GPU_INSUFFICIENT_BALANCE=t('Olivia 可用余额不足，请充值后重试。');
        cloudErrors.GPU_BILLING_CONSENT_REQUIRED=t('请更新收费版客户端，确认费用上限后再生成。');
        cloudErrors.GPU_RECOVERY_REQUIRED=t('上次视频订单需要恢复核对，未重新提交或重复扣费，请导出诊断包。');
        if(['FAILED','UNAVAILABLE'].includes(data.status)) {
          const code=typeof data.error_code==='string'&&/^[A-Z][A-Z0-9_]{0,95}$/.test(data.error_code)?data.error_code:'';
          status.textContent=(cloudErrors[code]||errors[code]||t('本次媒体生成未完成。'))+t(' 文字回信已保留。')+(code?t('（{code}）', {code}):'');
          clearInterval(this.coverTimer);
        }
        else if(data.status!=='COMPLETED'&&labels[data.stage])status.textContent=labels[data.stage];
      }catch(_){}finally{this.coverBusy=false}
    }
    render(){
      const url=safe(this.getAttribute('audio-url')||''), song=safe(this.getAttribute('song-url')||''), state=this.getAttribute('audio-status')||'';
      const key=JSON.stringify([url,song,state]);if(this.key===key)return;
      this.key=key;const sameAudio=this.audio?.src===url,oldTime=sameAudio?this.audio.currentTime:0,wasPlaying=sameAudio&&!this.audio.paused;
      this.styleCleanup?.();this.waveCleanup?.();this.audio?.pause();this.video?.pause();this.replaceChildren();this.audio=null;this.video=null;
      const status=document.createElement('div');status.className='voice-status';status.setAttribute('role','status');
      if(url){
        const audio=new Audio();audio.crossOrigin='anonymous';audio.src=url;this.audio=audio;audio.preload='metadata';
        let savedVolume=100;try{savedVolume=Number(localStorage.getItem('olivia.letter.voice-volume')??100)}catch(_){};
        audio.volume=Number.isFinite(savedVolume)?Math.max(0,Math.min(100,savedVolume))/100:1;
        const row=document.createElement('div');row.className='voice-controls';
        const button=document.createElement('button');button.type='button';icon(button,true);button.setAttribute('aria-label',t('播放语音'));
        const seek=document.createElement('input');seek.type='range';seek.min='0';seek.max='0';seek.step='0.1';seek.value='0';seek.setAttribute('aria-label',t('语音播放进度'));
        const stamp=document.createElement('time');stamp.textContent='0:00';
        const fmt=x=>Math.floor(x/60)+':'+String(Math.floor(x%60)).padStart(2,'0');
        const sync=()=>{icon(button,audio.paused);button.setAttribute('aria-label',audio.paused?t('播放语音'):t('暂停语音'));seek.max=String(audio.duration||0);seek.value=String(audio.currentTime);stamp.textContent=fmt(audio.currentTime)+' / '+fmt(audio.duration||0)};
        button.onclick=()=>{this.waveCleanup?.start();if(audio.paused)audio.play().catch(()=>{status.textContent=t('语音暂时无法播放，请稍后重新打开信件。')});else audio.pause()};
        seek.oninput=()=>{audio.currentTime=Number(seek.value)};
        audio.onplay=()=>{if(current&&current!==audio)current.pause();document.querySelectorAll('video').forEach(v=>v.pause());current=audio;sync()};audio.onpause=sync;audio.ontimeupdate=sync;
        audio.onloadedmetadata=()=>{audio.currentTime=Math.min(oldTime,audio.duration||0);if(state==='COMPLETED')status.textContent='';sync();if(wasPlaying)audio.play().catch(()=>{})};
        audio.onerror=()=>{status.textContent=t('语音暂时无法播放，请稍后重新打开信件。')};
        audio.onended=sync;
        const wave=document.createElement('div');wave.className='voice-wave';
        const volume=document.createElement('input');volume.type='range';volume.className='voice-volume';volume.min='0';volume.max='100';volume.step='1';volume.value=String(Math.round(audio.volume*100));volume.setAttribute('aria-label',t('语音音量'));
        volume.oninput=()=>{audio.volume=Number(volume.value)/100;try{localStorage.setItem('olivia.letter.voice-volume',volume.value)}catch(_){}};
        const volumeControl=document.createElement('details');volumeControl.className='voice-volume-control';
        const volumeToggle=document.createElement('summary');volumeToggle.setAttribute('aria-label',t('调节语音音量'));const speaker=document.createElementNS('http://www.w3.org/2000/svg','svg');speaker.setAttribute('viewBox','0 0 24 24');speaker.setAttribute('aria-hidden','true');speaker.style.fill='none';speaker.style.stroke='currentColor';speaker.style.strokeWidth='1.6';const speakerPath=document.createElementNS('http://www.w3.org/2000/svg','path');speakerPath.setAttribute('d','M11 5 6 9H3v6l5 4zM15 8a6 6 0 0 1 0 8M18 5a10 10 0 0 1 0 14');speaker.append(speakerPath);const volumeLabel=document.createElement('span');volumeLabel.textContent=t('音量');volumeToggle.append(speaker,volumeLabel);
        const volumePopup=document.createElement('div');volumePopup.className='voice-volume-popup';volumePopup.append(volume);volumeControl.append(volumeToggle,volumePopup);
        volumeControl.addEventListener('keydown',event=>{if(event.key==='Escape'){volumeControl.open=false;volumeToggle.focus()}});
        row.append(button,wave,stamp,volumeControl);this.append(row);this.waveCleanup=letterWave(wave,seek,audio,url);
        const styles=document.createElement('select');styles.className='olivia-wave-style';styles.setAttribute('aria-label',t('波形样式'));styles.title=t('选择波形样式');
        for(const [value,label] of [['bars',t('淡墨呼吸')],['dots',t('浮动墨点')],['ribbon',t('轻柔声带')],['ripple',t('声音涟漪')]]){const option=document.createElement('option');option.value=value;option.textContent=label;styles.append(option)}
        try{styles.value=localStorage.getItem('olivia.letter.wave-style')||'bars'}catch(_){}if(!styles.value)styles.value='bars';
        const choose=()=>{row.dataset.waveStyle=styles.value;this.waveCleanup.setStyle(styles.value)};
        styles.onchange=()=>{choose();try{localStorage.setItem('olivia.letter.wave-style',styles.value)}catch(_){}};choose();
        const collect=document.createElement('button');collect.type='button';collect.className='olivia-wave-style';collect.textContent=t('添加到曲库');
        collect.onclick=async()=>{if(collect.disabled)return;collect.disabled=true;
          try {const response=await fetch(new URL('/toy/local-songs/from-letter',coverApi),{method:'POST',credentials:'omit',
            headers:{'Content-Type':'application/json','X-Olivia-Companion-Action':'confirmed'},body:JSON.stringify({letter_id:this.getAttribute('cover-id')})});
            const result=await response.json();if(!response.ok||result.code!==0)throw Error();collect.textContent=t('已添加到曲库');window.dispatchEvent(new Event('olivia-local-catalog-ready'));
          }catch(_){collect.textContent=t('添加失败，点击重试');collect.disabled=false;}};
        const toolbar=document.createElement('div');toolbar.className='olivia-audio-toolbar';toolbar.setAttribute('aria-label',t('信件语音工具'));toolbar.append(styles);
        if(this.getAttribute('cover-id')&&state==='COMPLETED')toolbar.append(collect);
        toolbar.setAttribute('data-html2canvas-ignore','true');
        const placeToolbar=()=>{
          if(!this.isConnected)return;
          const paper=this.closest('.mail-box-reply-content');
          if(paper)paper.before(toolbar);else this.before(toolbar);
        };
        placeToolbar();
        // Vue applies the text-paper class after child custom elements mount.
        // Re-anchor after that render instead of leaving controls inside paper.
        const placementFrame=requestAnimationFrame(placeToolbar);
        this.styleCleanup=()=>{cancelAnimationFrame(placementFrame);toolbar.remove()};
      }
      if(!url)status.textContent=['FAILED','UNAVAILABLE'].includes(state)?t('这次声音或视频未能生成，文字回信已保留。'):t('林离正在准备回信音频…');
      else if(['FAILED','UNAVAILABLE'].includes(state))status.textContent=t('歌曲暂时未完成，语音可以先听。');
      else if(state!=='COMPLETED')status.textContent=t('语音已录好，歌曲制作中…');
      this.append(status);
      if(song){
        const music=new Audio(song);music.preload='metadata';this.video=music;
        const row=document.createElement('div');row.className='song-controls';
        const title=document.createElement('span');title.className='song-title';title.textContent=t('♫ 为你写的歌');
        const button=document.createElement('button');button.type='button';icon(button,true);
        const seek=document.createElement('input');seek.type='range';seek.min='0';seek.max='0';seek.step='0.1';seek.value='0';seek.setAttribute('aria-label',t('歌曲播放进度'));
        const stamp=document.createElement('time');
        const fmt=x=>Math.floor(x/60)+':'+String(Math.floor(x%60)).padStart(2,'0');
        const sync=()=>{icon(button,music.paused);button.setAttribute('aria-label',music.paused?t('播放歌曲'):t('暂停歌曲'));seek.max=String(music.duration||0);seek.value=String(music.currentTime);stamp.textContent=fmt(music.currentTime)+' / '+fmt(music.duration||0)};
        button.onclick=()=>{if(music.paused)music.play().catch(()=>{status.textContent=t('歌曲暂时无法播放，请重新打开信件。')});else music.pause()};
        seek.oninput=()=>{music.currentTime=Number(seek.value)};
        music.onplay=()=>{if(current&&current!==music)current.pause();document.querySelectorAll('video').forEach(v=>v.pause());current=music;sync()};
        music.onpause=sync;music.ontimeupdate=sync;music.onloadedmetadata=sync;music.onended=sync;sync();
        row.append(button,title,seek,stamp);this.append(row);
      }
    }
  }
  customElements.define('olivia-letter-audio',LetterAudio);
})();
''' + BOOTSTRAP_JAVASCRIPT

import json as _json
from runtime.ui_i18n import (
    COVER_CONTENT_TEMPLATE as _COVER_CONTENT_TEMPLATE,
    EN as _UI_EN,
    I18N_JAVASCRIPT as _I18N_JAVASCRIPT,
)
from runtime.native_piano_ui import JAVASCRIPT as _PIANO_JAVASCRIPT
from runtime.call_ui import JAVASCRIPT as _CALL_JAVASCRIPT
from runtime.update_ui import JAVASCRIPT as _UPDATE_JAVASCRIPT


def _isolated(script: str) -> str:
    """All page features share one script file: an error in one must not stop the ones after it."""

    return 'try {' + script + '} catch (error) { console.error(error); }\n'


BOOTSTRAP_JAVASCRIPT = BOOTSTRAP_JAVASCRIPT.replace(
    "__COVER_EN_TEMPLATE__",
    _json.dumps(_UI_EN[_COVER_CONTENT_TEMPLATE].replace("{name}", "\0"), ensure_ascii=False),
)
BOOTSTRAP_JAVASCRIPT = (_isolated(_I18N_JAVASCRIPT) + _isolated(_CALL_JAVASCRIPT) + _isolated(_PIANO_JAVASCRIPT) + _isolated(_UPDATE_JAVASCRIPT)
                        + BOOTSTRAP_JAVASCRIPT)

__all__ = ["BOOTSTRAP_JAVASCRIPT", "SETTINGS_UI_VERSION"]
