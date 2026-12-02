(() => {
  'use strict';
  const read=k=>{try{const v=JSON.parse(localStorage.getItem(k)||'[]');return Array.isArray(v)?v:[];}catch{return [];}};
  const write=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));}catch{throw Error('Browser storage is full or unavailable. Export your population and results before leaving this page.');}};
  window.PopulationStorage={
    populations:()=>read('consumersim-ai-populations'),
    runs:()=>read('consumersim-ai-runs'),
    savePopulation(p){write('consumersim-ai-populations',[p,...read('consumersim-ai-populations').filter(x=>x.population_id!==p.population_id)].slice(0,5));},
    saveRun(r){write('consumersim-ai-runs',[r,...read('consumersim-ai-runs').filter(x=>x.run_id!==r.run_id)].slice(0,12));},
  };
})();
