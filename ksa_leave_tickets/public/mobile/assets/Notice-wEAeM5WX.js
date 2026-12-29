import{c as i,o as t,d as a,a as d,a2 as m,u as s,ay as u,f as p,h as c,s as b,F as x,r as g,m as h,A as k}from"./index-C6i_K2WW.js";/**
 * @license lucide-vue-next v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const f=i("TriangleAlertIcon",[["path",{d:"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",key:"wmoenq"}],["path",{d:"M12 9v4",key:"juzpu7"}],["path",{d:"M12 17h.01",key:"p32p05"}]]),y={class:"min-w-0 break-words"},v={key:0,class:"font-bold"},N={__name:"Notice",props:{notice:Object},setup(e){const r=e,n={red:"bg-bad/10 text-bad",orange:"bg-warn/10 text-warn",blue:"bg-info/10 text-info"},l=k(()=>n[r.notice.color]||n.blue);return(w,A)=>(t(),a("div",{class:h(["flex items-start gap-2.5 rounded-xl px-3 py-2.5 text-sm leading-relaxed",l.value])},[(t(),d(m(e.notice.color==="blue"?s(u):s(f)),{size:17,class:"mt-[3px] shrink-0"})),p("div",y,[e.notice.title?(t(),a("p",v,c(e.notice.title),1)):b("",!0),(t(!0),a(x,null,g(e.notice.lines,o=>(t(),a("p",{key:o},c(o),1))),128))])],2))}};export{N as _};
