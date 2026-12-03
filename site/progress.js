/* Lyceum reader progress: streak, daily goal, reads, kept cards (saved or H) and their 7/30-day review, behind one interface.
   No DOM in here. The page passes where the state is stored and what time it is; tests pass a memory store and a clock they
   control (tests/progress.test.js). scripts/build.py pastes this file into the page, so the page stays one file. */
function createProgress(storage,clock,defaults){
 const LEGACY_FILTER={valley:"v",ancients:"a",masters:"m"}; /* filters saved before wings.json existed */
 const DEF={onb:false,int:[],skin:"night",lang:null,goal:5,streak:0,last:null,td:{d:null,c:0},read:[],h:[],saved:{},marks:{},rv:{},rvDone:0,stashes:[{id:"s1",n:""}],total:0,tab:"today",filter:"foryou"};
 const STAGES=[["d7",7],["d30",30]]; /* a kept card comes back after 7 days and again after 30 */
 const NOT={counted:false,goalReached:false};
 const fresh=()=>JSON.parse(JSON.stringify(DEF));
 const ymd=d=>d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
 /* "today" is asked of the clock every time: a page left open past midnight moves to the new day */
 const today=()=>ymd(clock());
 const yesterday=()=>ymd(new Date(clock().getTime()-864e5));
 function load(){try{const r=storage.get();if(r){const o=JSON.parse(r);if(o.likes&&!o.h)o.h=o.likes;if(LEGACY_FILTER[o.filter])o.filter=LEGACY_FILTER[o.filter];return Object.assign(fresh(),o);}}catch(e){}return fresh();}
 function save(){try{storage.set(JSON.stringify(S));}catch(e){}}
 function daysSince(day){const [y,m,d]=day.split("-").map(Number);const t0=clock();t0.setHours(0,0,0,0);return Math.round((t0.getTime()-new Date(y,m-1,d).getTime())/864e5);}
 /* the first keep (save or H) starts the review clock; later keeps do not restart it */
 const keep=id=>{if(!S.marks[id])S.marks[id]=today();};
 /* one read or one review counts toward the day; the first of a day moves the streak */
 function count(){
  const T=today();
  if(S.td.d!==T){S.streak=(S.last===yesterday())?S.streak+1:1;S.td={d:T,c:0};S.last=T;}
  S.td.c++;save();
  return {counted:true,goalReached:S.td.c===S.goal};
 }
 let S=load();
 if(!S.lang)S.lang=(defaults&&defaults.lang)||"en";
 [...Object.keys(S.saved),...S.h].forEach(keep);
 return {
  get state(){return S;}, /* for the views to read; every change goes through the methods below */
  today,
  countToday:()=>S.td.d===today()?S.td.c:0,
  streakNow:()=>(S.last===today()||S.last===yesterday())?S.streak:0,
  readToday:()=>S.last===today(),
  markRead(id){if(S.read.includes(id))return NOT;S.read.push(id);S.total++;return count();},
  markReview(id,stage){const st=S.rv[id]||(S.rv[id]={});if(st[stage])return NOT;st[stage]=today();S.rvDone=(S.rvDone||0)+1;return count();},
  /* up to two kept cards due today, not yet reviewed first, then oldest first; exists(id) says whether the card is still in the library */
  dueReviews(exists){
   const T=today(),ids=new Set([...Object.keys(S.saved),...S.h]),out=[];
   ids.forEach(id=>{const mk=S.marks[id];if(!exists(id)||!mk)return;const age=daysSince(mk),st=S.rv[id]||{};
    for(const [k,days] of STAGES){if(age>=days&&(!st[k]||st[k]===T)){out.push({id,stage:k,age,done:st[k]===T,why:S.saved[id]?"saved":"h"});break;}}});
   out.sort((x,y)=>(y.done?0:1)-(x.done?0:1)||y.age-x.age);
   return out.slice(0,2);
  },
  toggleH(id){const k=S.h.indexOf(id);if(k>=0){S.h.splice(k,1);save();return false;}S.h.push(id);keep(id);save();return true;},
  saveTo(id,stashId){S.saved[id]=stashId;keep(id);save();},
  unsave(id){delete S.saved[id];save();},
  addStash(name){const s={id:"s"+clock().getTime(),n:name};S.stashes.push(s);save();return s;},
  set(patch){Object.assign(S,patch);save();}, /* preferences: lang, skin, goal, filter, tab, int, onb */
  reset(){const lang=S.lang,skin=S.skin;try{storage.remove();}catch(e){}S=fresh();S.onb=true;S.lang=lang;S.skin=skin;save();}
 };
}
if(typeof module!=="undefined"&&module.exports)module.exports={createProgress};
