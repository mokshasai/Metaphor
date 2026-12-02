const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
function browser(){
  const data=new Map();
  const ctx=vm.createContext({window:{},localStorage:{getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)}});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/study-storage.js'),'utf8'),ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/evidence.js'),'utf8'),ctx);
  return {storage:ctx.window.ConsumerSimStorage,evidence:ctx.window.ConsumerSimEvidence,data};
}
test('fresh browsers do not share study histories',()=>{
 const a=browser(),b=browser();a.storage.saveStudy({study_id:'one',brief:{idea:'Offer A'}});
 assert.equal(a.storage.studies().length,1);assert.equal(b.storage.studies().length,0);
});
test('saved studies retain their original inputs and are bounded',()=>{
 const {storage:s}=browser();for(let i=0;i<35;i++)s.saveStudy({study_id:String(i),brief:{idea:'Offer '+i}});
 assert.equal(s.studies().length,30);assert.equal(s.study('34').brief.idea,'Offer 34');assert.equal(s.study('0'),undefined);
 s.saveStudy({study_id:'34',brief:{idea:'Reopened offer'}});assert.equal(s.studies().length,30);
});
test('malformed local records do not crash startup',()=>{
 const {storage:s,data}=browser();data.set('consumersim-studies','{broken');assert.equal(s.studies().length,0);
 data.set('consumersim-studies','{}');assert.equal(s.studies().length,0);
});
test('AI studies are not counted as human observations',()=>{
 const {storage:s,evidence:e}=browser();s.saveStudy({study_id:'study',reactions:[{stance:'interested'}]});
 assert.equal(e.count('study').notes,0);assert.equal(e.count('study').participants,0);
 s.saveNote({study_id:'study',participant:'P01',response:'TEST ONLY',kind:'user_entered_observation'});
 s.saveNote({study_id:'study',participant:' p01 ',response:'Follow-up TEST ONLY',kind:'user_entered_observation'});
 assert.equal(e.count('study').notes,2);assert.equal(e.count('study').participants,1);assert.equal(e.count('other').notes,0);
});
test('interview exports identify unverified human provenance',()=>{
 const {storage:s,evidence:e}=browser();s.saveNote({study_id:'study',participant:'QA-ONLY',date:'2026-12-01',behavior:'Test record',response:'Not a real interview',choice:'Not asked',commitment:''});
 assert.match(e.markdown('study').join('\n'),/unverified/);assert.match(e.markdown('study').join('\n'),/Not a real interview/);
});
test('tester feedback is separated from concept evidence',()=>{
 const {storage:s,evidence:e}=browser();s.saveFeedback({role:'QA only',clarity:3,usefulness:3});
 assert.equal(s.feedback().length,1);assert.equal(s.studies().length,0);assert.equal(e.count('study').notes,0);
});
