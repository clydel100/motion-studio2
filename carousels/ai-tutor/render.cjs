// Usage: node carousels/ai-tutor/render.cjs  -> slides/01.png ... 08.png (1080x1350, Instagram 4:5)
const {chromium}=require('playwright'),path=require('path'),fs=require('fs');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:8640,height:1350}});
await p.goto('file://'+path.join(__dirname,'carousel.html'));await p.evaluate(()=>document.fonts.ready);
fs.mkdirSync(path.join(__dirname,'slides'),{recursive:true});
const s=await p.$$('.s');
for(let i=0;i<s.length;i++){
 // Report the gap between the lowest text and the slide bottom
 const gap=await s[i].evaluate(e=>1350-Math.max(...[...e.children].filter(c=>c.tagName!='svg').map(c=>c.getBoundingClientRect().bottom)));
 await s[i].screenshot({path:path.join(__dirname,'slides',`0${i+1}.png`)});console.log(i+1,'space below text',Math.round(gap));}
console.log('font',await p.evaluate(()=>document.fonts.check('700 40px Montserrat')));
await b.close()})();
