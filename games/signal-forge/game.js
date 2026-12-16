// Signal Forge — original OMNI X mini tactics game. No third-party code.
(function (root) {
  'use strict';
  var ANOMALIES = ['fake-volume','wash-trade','spoof-wall','dead-pool','bot-swarm','stale-oracle','honeypot','rug-shadow'];
  function rng(seed){var s=seed>>>0||1;return function(){s=(s*1664525+1013904223)>>>0;return s/4294967296;};}
  function makeLevel(seed){
    var r=rng(seed), size=6, cells=[], i;
    for(i=0;i<size*size;i++) cells.push({signal:Math.floor(r()*9)+1, anomaly:null, found:false});
    var placed=0;
    while(placed<6){var idx=Math.floor(r()*cells.length);
      if(idx!==0 && !cells[idx].anomaly){cells[idx].anomaly=ANOMALIES[Math.floor(r()*ANOMALIES.length)];placed++;}}
    return {seed:seed,size:size,cells:cells,player:{x:0,y:0,hp:10},bots:[{x:5,y:5,hp:3},{x:5,y:0,hp:3}],
      turn:1,energy:3,found:0,score:0,over:false,won:false,log:['sector '+seed+' online. find 6 anomalies.']};
  }
  function idx(s,x,y){return y*s.size+x;}
  function inside(s,x,y){return x>=0&&y>=0&&x<s.size&&y<s.size;}
  // Transparent score, inspired by public leaderboard formulas: weighted, readable.
  function scoreFor(found,turn,hp){return found*200 + Math.max(0,30-turn)*10 + hp*25;}
  function forecast(s,x,y){ // damage preview before committing a move
    var dmg=0; s.bots.forEach(function(b){if(Math.abs(b.x-x)+Math.abs(b.y-y)<=1)dmg+=2;});
    var c=inside(s,x,y)?s.cells[idx(s,x,y)]:null;
    return {damage:dmg, anomaly:!!(c&&c.anomaly&&!c.found), signal:c?c.signal:0};
  }
  function move(s,dx,dy){
    if(s.over||s.energy<=0) return s;
    var x=s.player.x+dx,y=s.player.y+dy;
    if(!inside(s,x,y)||Math.abs(dx)+Math.abs(dy)!==1) return s;
    var f=forecast(s,x,y); s.player.x=x;s.player.y=y;s.energy--;s.player.hp-=f.damage;
    var c=s.cells[idx(s,x,y)];
    if(c.anomaly&&!c.found){c.found=true;s.found++;s.log.push('found '+c.anomaly+' (+200)');}
    else s.log.push('signal '+c.signal+(f.damage?', bot hit -'+f.damage:''));
    if(s.found>=6){s.over=true;s.won=true;}
    if(s.player.hp<=0){s.over=true;s.won=false;}
    s.score=scoreFor(s.found,s.turn,Math.max(0,s.player.hp));
    return s;
  }
  function endTurn(s){
    if(s.over) return s;
    s.bots.forEach(function(b){ // simple chase AI, one step toward player
      if(b.x!==s.player.x)b.x+=Math.sign(s.player.x-b.x);
      else if(b.y!==s.player.y)b.y+=Math.sign(s.player.y-b.y);
      if(Math.abs(b.x-s.player.x)+Math.abs(b.y-s.player.y)<=1)s.player.hp-=1;
    });
    s.turn++;s.energy=3;
    if(s.player.hp<=0){s.over=true;s.won=false;}
    s.score=scoreFor(s.found,s.turn,Math.max(0,s.player.hp));
    s.log.push('turn '+s.turn+'. bots closing in.');
    return s;
  }
  var api={ANOMALIES:ANOMALIES,makeLevel:makeLevel,forecast:forecast,move:move,endTurn:endTurn,scoreFor:scoreFor};
  if(typeof module!=='undefined')module.exports=api; root.SignalForge=api;
})(typeof window!=='undefined'?window:globalThis);
