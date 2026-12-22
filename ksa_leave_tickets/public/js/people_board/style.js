// Series colors: blue for who is at work, orange for who is away, green for the family. Checked for
// color blindness on both backgrounds. Everything else is the desk's own.
export const STYLE = `
.pb { --at-work: #257de0; --away: #f47230; --family: #00b894; --rest: color-mix(in srgb, var(--text-color) 22%, transparent);
	--bad: #dc3c3d; --warn: #c2700a; --good: #15803d; --track: color-mix(in srgb, var(--text-color) 7%, transparent);
	--line: var(--border-color); --ease: cubic-bezier(.2,.75,.25,1);
	color: var(--text-color); font-size: 14px; line-height: 1.5; padding: 4px 2px 40px; }
.pb.pb-flush { padding-inline: 15px; } /* v16 leaves the margins to the page */
[data-theme=dark] .pb { --at-work: #338ced; --away: #e76624; --family: #00a888; --warn: #e0a03a; --good: #3fb868; --bad: #eb6263; }
.pb * { box-sizing: border-box; }
.pb h2, .pb h3, .pb p, .pb ul { margin: 0; padding: 0; list-style: none; }
.pb button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; text-align: start; }
.pb button:focus-visible, .pb a:focus-visible, .pb select:focus-visible, .pb input:focus-visible { outline: 2px solid var(--at-work); outline-offset: 2px; }
.pb-muted { color: var(--text-muted); }
.pb-num { font-variant-numeric: tabular-nums; }

.pb-filters { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 16px; }
.pb-filters input, .pb-filters select { font: inherit; font-size: 13px; height: 32px; padding: 4px 10px; border: 0; border-radius: 8px; background: var(--control-bg); color: var(--text-color); max-width: 260px; }
.pb .pb-btn { display: inline-flex; gap: 6px; align-items: center; height: 32px; padding: 4px 11px; border-radius: 8px; background: var(--control-bg); font-size: 13px; white-space: nowrap; }
.pb .pb-btn:hover { background: color-mix(in srgb, var(--text-color) 10%, transparent); }
.pb-filters .pb-at { margin-inline-start: auto; font-size: 12.5px; }
.pb-spin svg { animation: pb-spin .8s linear infinite; }
@keyframes pb-spin { to { transform: rotate(360deg); } }

/* the four topics: a number each, and the way into its details */
.pb-topics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 22px; }
.pb .pb-topic { position: relative; border: 1px solid var(--line); border-radius: 14px; background: var(--card-bg); padding: 15px 16px 14px; display: grid; gap: 2px; align-content: start;
	transition: transform .25s var(--ease), border-color .2s; overflow: hidden; }
.pb .pb-topic:hover { transform: translateY(-2px); }
.pb .pb-topic::after { content: ""; position: absolute; inset-inline: 0; bottom: 0; height: 3px; background: var(--c); transform: scaleX(0); transition: transform .4s var(--ease); }
.pb .pb-topic[aria-selected=true]::after { transform: scaleX(1); }
.pb .pb-topic[aria-selected=true] { border-color: color-mix(in srgb, var(--c) 55%, var(--line)); }
.pb-topic > span:first-child { display: flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 500; }
.pb-topic svg { color: var(--c); flex: none; }
.pb-topic b { font-size: 31px; font-weight: 600; line-height: 1.25; }
.pb-topic b small { font-size: 14px; font-weight: 500; color: var(--text-muted); }
.pb-topic em { font-style: normal; font-size: 13px; color: var(--text-muted); }

.pb-grid { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 14px; }
.pb-card { border: 1px solid var(--line); border-radius: 14px; background: var(--card-bg); padding: 17px 18px; min-width: 0; }
.pb-card.wide { grid-column: 1 / -1; }
.pb-card > header { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
.pb-card > header h3 { font-size: 15px; font-weight: 600; margin-inline-end: auto; }
.pb .pb-link { color: var(--at-work); font-size: 13px; font-weight: 500; }
.pb .pb-link:hover { text-decoration: underline; }
.pb-empty { padding: 22px 8px; text-align: center; color: var(--text-muted); }
.pb-note { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; padding: 10px 14px; border-radius: 10px; font-size: 13.5px; background: color-mix(in srgb, var(--warn) 12%, transparent); margin-bottom: 14px; }
.pb-note > span { flex: 1 1 260px; }

/* ring: how many are at work */
.pb-ring { display: grid; grid-template-columns: 178px 1fr; gap: 20px; align-items: center; }
.pb-ring figure { position: relative; margin: 0; width: 178px; height: 178px; }
.pb-ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
[dir=rtl] .pb-ring svg { transform: rotate(-90deg) scaleY(-1); }
.pb-ring circle { fill: none; stroke-width: 15; stroke-linecap: butt; transition: stroke-dasharray 1.1s var(--ease), stroke-dashoffset 1.1s var(--ease); }
.pb-ring figcaption { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; }
.pb-ring figcaption b { font-size: 48px; font-weight: 600; line-height: 1.05; }
.pb-legend { display: grid; gap: 9px; max-width: 300px; }
.pb-legend li { display: flex; align-items: center; gap: 9px; }
.pb-legend li b { margin-inline-start: auto; font-weight: 600; }
.pb-key { width: 11px; height: 11px; border-radius: 3px; background: var(--c); flex: none; }

/* departments */
.pb-rows { display: grid; gap: 3px; }
.pb .pb-dept { display: grid; grid-template-columns: minmax(90px, 150px) 1fr var(--end, 92px); gap: 12px; align-items: center; width: 100%; padding: 6px 8px; border-radius: 9px; }
.pb .pb-dept:hover { background: var(--track); }
.pb .pb-dept[aria-pressed=true] { background: color-mix(in srgb, var(--at-work) 11%, transparent); }
.pb-dept > span:first-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
.pb-dept > span:last-child { text-align: end; font-size: 13px; color: var(--text-muted); }
.pb-dept > span:last-child b { color: var(--text-color); font-weight: 600; }
.pb-bar { display: flex; gap: 2px; height: 12px; }
.pb-bar.tall { height: 28px; }
.pb-bar.thin { height: 8px; }
.pb-bar i { display: block; width: 0; background: var(--c); border-radius: 3px; transition: width .9s var(--ease); transition-delay: calc(var(--i, 0) * 45ms); font-style: normal; min-width: 0; }
.pb-on .pb-bar i { width: var(--w); }
.pb-bar.tall i { border-radius: 5px; display: flex; align-items: center; padding-inline-start: 10px; color: #0d141c; font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; }

/* people */
.pb-seg { display: flex; gap: 2px; padding: 3px; border-radius: 9px; background: var(--control-bg); overflow-x: auto; max-width: 100%; }
.pb .pb-seg button { padding: 4px 11px; border-radius: 7px; font-size: 13px; white-space: nowrap; color: var(--text-muted); }
.pb .pb-seg button[aria-pressed=true] { background: var(--card-bg); color: var(--text-color); font-weight: 500; box-shadow: 0 1px 2px rgba(0,0,0,.12); }
.pb-people { display: grid; grid-template-columns: repeat(auto-fill, minmax(270px, 1fr)); gap: 10px; }
.pb .pb-person { display: grid; grid-template-columns: 40px 1fr auto; gap: 2px 11px; align-items: center; padding: 11px 12px; border: 1px solid var(--line); border-radius: 12px; transition: border-color .2s, transform .2s var(--ease); }
.pb .pb-person:hover { border-color: var(--away); transform: translateY(-1px); }
.pb-face { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; background: color-mix(in srgb, var(--away) 15%, transparent); display: grid; place-items: center; font-weight: 600; }
.pb-person > div { min-width: 0; }
.pb-person > div b { display: block; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pb-person > div span { display: block; font-size: 12.5px; color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pb-person > strong { text-align: end; font-size: 13px; font-weight: 600; line-height: 1.35; }
.pb-person > strong small { display: block; font-weight: 400; color: var(--text-muted); font-size: 12px; }
.pb-person > .pb-bar { grid-column: 1 / -1; margin-top: 8px; height: 5px; background: var(--track); border-radius: 3px; }

/* the next 30 days */
.pb-days { display: flex; align-items: flex-end; gap: 3px; height: 150px; border-bottom: 1px solid var(--line); position: relative; }
.pb-days > button { flex: 1; min-width: 0; height: 100%; display: flex !important; flex-direction: column; justify-content: flex-end; align-items: center; gap: 2px; border-radius: 5px; position: relative; }
.pb-days > button:hover { background: var(--track); }
.pb-days i { display: block; width: 100%; max-width: 22px; height: 0; background: var(--c); transition: height .8s var(--ease); transition-delay: calc(var(--i, 0) * 18ms); }
.pb-days i:first-child { border-radius: 4px 4px 0 0; }
.pb-on .pb-days i { height: var(--h); }
.pb-days span { font-size: 12px; font-weight: 600; opacity: 0; transition: opacity .5s .8s; }
.pb-on .pb-days span { opacity: 1; }
.pb-axis { display: flex; justify-content: space-between; font-size: 12px; color: var(--text-muted); padding-top: 6px; }
.pb-tip { position: fixed; z-index: 1050; pointer-events: none; background: var(--card-bg); border: 1px solid var(--line); box-shadow: 0 6px 20px rgba(0,0,0,.16); border-radius: 9px; padding: 8px 11px; font-size: 12.5px; opacity: 0; transition: opacity .12s; max-width: 240px; }
.pb-tip b { font-size: 14px; }

/* lists */
.pb-list { display: grid; }
.pb-item { display: flex; align-items: center; gap: 12px; padding: 10px 4px; border-top: 1px solid var(--line); }
.pb-item:first-child { border-top: 0; }
.pb-item > div { flex: 1; min-width: 0; }
.pb-item > div b, .pb-item > div button b { font-weight: 500; }
.pb-item > div > button { display: inline-flex; align-items: center; gap: 8px; }
.pb-item > div > button:hover b { text-decoration: underline; }
.pb-item > div > span { display: block; font-size: 13px; color: var(--text-muted); }
.pb .pb-pill { --ink: color-mix(in srgb, var(--c) 82%, var(--text-color)); display: inline-flex; gap: 5px; align-items: center; padding: 3px 10px; border-radius: 99px; flex: none; font-size: 12.5px; font-weight: 500; white-space: nowrap; color: var(--ink); background: color-mix(in srgb, var(--c) 13%, transparent); }
.pb-ico { width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center; flex: none; color: var(--c); background: color-mix(in srgb, var(--c) 13%, transparent); }
.pb-docs { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 14px; }
.pb-doc { border: 1px solid var(--line); border-radius: 14px; background: var(--card-bg); padding: 14px 16px; display: grid; gap: 9px; }
.pb-doc > p { display: flex; align-items: center; gap: 9px; font-weight: 600; }
.pb-doc ul { display: grid; gap: 3px; font-size: 13px; }
.pb-doc li { display: flex; align-items: center; gap: 8px; color: var(--text-muted); }
.pb-doc li b { margin-inline-start: auto; color: var(--text-color); font-weight: 600; }
.pb-big { font-size: 34px; font-weight: 600; line-height: 1.2; }
.pb-who { display: inline-flex; gap: 0; align-items: center; color: var(--at-work); }
.pb-who svg.f { color: var(--family); }
.pb-who svg.c { color: var(--family); width: 14px; height: 14px; align-self: flex-end; }

/* arrival: parts rise one after the other */
.pb-in { opacity: 0; transform: translateY(10px); }
.pb-on .pb-in, .pb-in.pb-on { opacity: 1; transform: none; transition: opacity .5s var(--ease), transform .5s var(--ease); transition-delay: calc(var(--n, 0) * 55ms); }
.pb-wait { border-radius: 14px; background: var(--track); animation: pb-pulse 1.2s ease-in-out infinite; }
@keyframes pb-pulse { 50% { opacity: .45; } }
.pb-busy { opacity: .55; transition: opacity .2s; }

@media (max-width: 900px) {
	.pb-topics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.pb-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 560px) {
	.pb-topics { gap: 8px; }
	.pb .pb-topic { padding: 12px; }
	.pb-topic b { font-size: 24px; }
	.pb-ring { grid-template-columns: 1fr; justify-items: center; }
	.pb-legend { width: 100%; max-width: none; }
	.pb .pb-dept { grid-template-columns: 1fr auto; }
	.pb-dept > span:nth-child(2) { grid-column: 1 / -1; grid-row: 2; }
	.pb-item { flex-wrap: wrap; }
	.pb-item > div { flex-basis: calc(100% - 60px); }
	.pb-filters .pb-at { margin-inline-start: 0; }
}
@media (prefers-reduced-motion: reduce) {
	.pb *, .pb *::after { transition: none !important; animation: none !important; }
	.pb-in { opacity: 1; transform: none; }
}
`;
