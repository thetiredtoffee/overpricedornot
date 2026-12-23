// The guide opens on the first visit, and from the Guide button after that.
{
const g=document.getElementById('guide'),KEY='guide-seen';
const seen=()=>{try{return localStorage.getItem(KEY)}catch(e){return null}};
const show=()=>{if(!g.open)g.showModal();try{localStorage.setItem(KEY,'1')}catch(e){}};
document.getElementById('help').addEventListener('click',show);
g.addEventListener('click',e=>{if(e.target===g||e.target.closest('[data-close]'))g.close()});
if(!seen()||location.hash==='#guide')show();
}
