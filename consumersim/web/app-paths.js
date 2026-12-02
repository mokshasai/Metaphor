/* Resolve assets and API calls at the standalone root or a Metaphor subpath. */
(() => {
  'use strict';
  function resolvePaths(scriptUrl,pageUrl,portalHome){
    const base=new URL('../',scriptUrl),page=new URL(pageUrl);
    const local=['localhost','127.0.0.1'].includes(page.hostname);
    const portal=base.pathname!=='/'?new URL('/',page).href:local?`${page.protocol}//${page.hostname}:8700/`:new URL(portalHome||'/',page).href;
    return {basePath:base.pathname,url:path=>new URL(String(path).replace(/^\/+/,''),base).href,portalUrl:portal,reactionLabUrl:new URL('reaction-lab/',portal).href};
  }
  if(typeof module!=='undefined'&&module.exports){module.exports=resolvePaths;return;}
  const script=document.currentScript;
  window.ConsumerSimPaths=resolvePaths(script.src,location.href,script.dataset.metaphorHome);
})();
