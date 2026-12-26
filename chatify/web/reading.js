(() => {
"use strict";
const key="cc_reading";
function load(){try{return JSON.parse(localStorage.getItem(key)||"{}")}catch(_){return {}}}
function apply(v){
 const width=[600,720,900].includes(+v.width)?+v.width:720;
 const size=[15,17,19,21].includes(+v.size)?+v.size:17;
 document.documentElement.classList.toggle("reading-width-selected",[600,720,900].includes(+v.width));
 document.documentElement.classList.add("reading-view");document.documentElement.style.setProperty("--reading-width",width+"px");
 document.documentElement.style.setProperty("--reading-size",size+"px");
 return {width,size};
}
apply(load());
document.addEventListener("DOMContentLoaded",()=>{
 const button=document.getElementById("readingBtn");if(!button)return;
 button.onclick=()=>{
  if(document.getElementById("readingDialog"))return;
  const origin=document.activeElement;
  const dialog=document.createElement("dialog");dialog.id="readingDialog";dialog.className="reading-dialog";dialog.setAttribute("aria-labelledby","readingTitle");
  const header=document.createElement("header");header.className="reading-head";
  const badge=document.createElement("span");badge.className="reading-badge";badge.setAttribute("aria-hidden","true");badge.innerHTML='<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20l6-16 6 16M6 15h8M18 10h4M20 10v10"/></svg>';
  const title=document.createElement("div");const heading=document.createElement("h2");heading.id="readingTitle";heading.textContent="Make room to read";
  const subtitle=document.createElement("p");subtitle.textContent="Choose text size and answer width.";title.append(heading,subtitle);header.append(badge,title);dialog.append(header);
  const value=apply(load());const preview=document.createElement("div");preview.className="reading-preview";
  const caption=document.createElement("span");caption.textContent="Sample text";preview.append(caption);
  const sample=document.createElement("p");sample.textContent="A little space makes a long answer easier to follow.";preview.append(sample);
  function sync(){sample.style.fontSize=value.size+"px";preview.dataset.width=value.width;}
  for(const [name,label,options] of [["width","Answer width",[[600,"Narrow"],[720,"Standard"],[900,"Wide"]]],["size","Answer text",[[15,"Small"],[17,"Default"],[19,"Large"],[21,"Largest"]]]]){
   const group=document.createElement("fieldset");group.className="reading-options";const legend=document.createElement("legend");legend.textContent=label;group.append(legend);
   for(const [n,text] of options){const item=document.createElement("label");const input=document.createElement("input");input.type="radio";input.name="reading-"+name;input.value=n;input.checked=n===value[name];input.setAttribute("aria-label",label+": "+text);const span=document.createElement("span");span.textContent=text;
    input.onchange=()=>{if(input.checked){value[name]=+input.value;apply(value);localStorage.setItem(key,JSON.stringify(value));sync()}};item.append(input,span);group.append(item)}
   dialog.append(group);
  }
  sync();dialog.append(preview);
  const note=document.createElement("p");note.className="reading-note";note.textContent="Saved on this browser. Scroll up during an answer to hold your place.";dialog.append(note);
  const footer=document.createElement("footer");const close=document.createElement("button");close.className="reading-done";close.textContent="Done";close.onclick=()=>dialog.close();footer.append(close);dialog.append(footer);
  dialog.addEventListener("close",()=>{dialog.remove();(window.focusBack||((...c)=>{for(const n of c)if(n&&n.isConnected&&n!==document.body&&n.getClientRects().length){n.focus();return}}))(origin,button,document.getElementById("q"))});document.body.append(dialog);dialog.showModal();
 };
});
})();
