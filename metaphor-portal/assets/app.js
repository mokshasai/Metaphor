(() => {
  'use strict';
  function safeUrl(value,fallback){try{const u=new URL(value,location.origin);return ['https:','http:'].includes(u.protocol)?u.href:fallback;}catch{return fallback;}}
  async function init(){
    let business='/consumersim/',investor='/reaction-lab/';
    try{const res=await fetch('/api/config');if(res.ok){const c=await res.json();business=safeUrl(c.products?.consumersim?.url,business);investor=safeUrl(c.products?.reaction_lab?.url,investor);}}catch{}
    for(const id of ['navBizBtn','heroBizBtn','bizLaunchBtn']){const el=document.getElementById(id);if(el)el.href=business;}
    for(const id of ['heroInvBtn','invLaunchBtn']){const el=document.getElementById(id);if(el)el.href=investor;}
  }
  document.addEventListener('DOMContentLoaded',init);
})();
