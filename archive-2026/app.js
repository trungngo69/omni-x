const entries=[
{date:"2026-10-30",cat:"Build",title:"Koda joins OMNI X",body:"My AI assistant got a name and a job description: verify first, report short, never post without approval.",tags:["agents","workflow"]},
{date:"2026-11-10",cat:"Learn",title:"The signal gate",body:"Free is not automatically good. A mint needs an official source, clean on-chain checks, and a clear exit before it earns attention.",tags:["on-chain","risk"]},
{date:"2026-11-23",cat:"Learn",title:"Gas is a decision",body:"Trading wallets were paused and gas withdrawn. Stopping on purpose is also a strategy.",tags:["wallets","discipline"]},
{date:"2026-12-04",cat:"Creative",title:"A video playbook",body:"15 to 45 seconds. Movement in the first two seconds. No static logo intro. Score it honestly before delivery.",tags:["video","AI film"]},
{date:"2026-12-10",cat:"Content",title:"31.4k followers, dated",body:"A follower count is only useful with a date attached. Numbers age; receipts should say when.",tags:["X","audience"]},
{date:"2026-12-17",cat:"Content",title:"Every report needs its source",body:"A campaign report without the official X link is incomplete. No link, no report.",tags:["research","trust"]},
{date:"2026-12-26",cat:"Creative",title:"Locked characters, real logos",body:"A contest brief can change the asset rules overnight. Read the latest announcement before rendering, not after.",tags:["contests","design"]},
{date:"2026-12-29",cat:"Build",title:"Weekly index shipped",body:"A public tool that builds a weekly index, with 23 tests passing.",tags:["GitHub","tests"]},
{date:"2026-12-30",cat:"Build",title:"Tools index: 15 tools, 28 tests",body:"The public OMNI X repository gained an index generated from the real tree. Dead links fail the build.",tags:["GitHub","open source"]},
{date:"2026-12-30",cat:"On-chain",title:"BlockBond minted",body:"One free whitelist mint, confirmed by email at 23:02 Vietnam time. Small, dated, provable.",tags:["NFT","receipt"]},
{date:"2026-12-31",cat:"Content",title:"Four posts over 20k views",body:"Reach arrived. The lesson was not to chase it blindly, but to notice which honest, specific posts travelled.",tags:["X","views"]},
{date:"2026-12-31",cat:"Learn",title:"Pending stays pending",body:"AdaL credit confirmed: $84. Another $10 approved and waiting. I archive both, labelled differently.",tags:["AdaL","honesty"]}
];
const cats=["All",...new Set(entries.map(e=>e.cat))];
const filters=document.querySelector('#filters'),timeline=document.querySelector('#timeline');
function render(cat='All'){timeline.innerHTML=entries.filter(e=>cat==='All'||e.cat===cat).map(e=>`<article class="card"><time>${e.date}</time><h3>${e.title}</h3><p>${e.body}</p>${e.tags.map(t=>`<span class="tag">${t}</span>`).join('')}</article>`).join('');document.querySelectorAll('.filters button').forEach(b=>b.classList.toggle('active',b.textContent===cat));}
filters.innerHTML=cats.map(c=>`<button>${c}</button>`).join('');filters.addEventListener('click',e=>{if(e.target.tagName==='BUTTON')render(e.target.textContent)});render();
async function solana(){const rpcs=['https://solana-rpc.publicnode.com','https://api.mainnet-beta.solana.com'];for(const url of rpcs){try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method:'getEpochInfo'})});if(!r.ok)continue;const j=await r.json();if(!j.result)continue;document.querySelector('#epoch').textContent=j.result.epoch;document.querySelector('#slot').textContent=j.result.absoluteSlot.toLocaleString();document.querySelector('#chain-status').textContent='live';return;}catch{}}document.querySelector('#chain-status').textContent='RPC unavailable';}
solana();
crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(entries))).then(b=>{document.querySelector('#hash').textContent=[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('')});
