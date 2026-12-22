// The page is drawn inside a workspace block, so its styles travel with it. Colors are the desk's own.
export const STYLE = `
.mp { color: var(--text-color); font-size: 14px; line-height: 1.5; padding: 2px 2px 24px; }
.mp * { box-sizing: border-box; }
.mp h2, .mp h3, .mp p { margin: 0; }
.mp button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; text-align: start; }
.mp button:focus-visible, .mp a:focus-visible { outline: 2px solid var(--text-color); outline-offset: 2px; }
.mp-muted { color: var(--text-muted); }
/* a little of the text color: darker on a light page, lighter on a dark one */
.mp-tile, .mp-card, .mp-ico, .mp-pill { --mp-ink: color-mix(in srgb, var(--mp-c) 75%, var(--text-color)); }
.mp-num { font-variant-numeric: tabular-nums; }

.mp-head { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-bottom: 22px; }
.mp-photo { width: 56px; height: 56px; border-radius: 50%; object-fit: cover; flex: none; background: var(--control-bg);
	color: var(--text-muted); display: grid; place-items: center; font-size: 22px; font-weight: 600; }
.mp-who { flex: 1 1 220px; min-width: 0; }
.mp-who h2 { font-size: 21px; font-weight: 600; line-height: 1.3; }
.mp-tools { display: flex; gap: 8px; }
.mp .mp-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 11px; border-radius: 8px; background: var(--control-bg); font-size: 13px; }
.mp .mp-btn:hover { background: var(--mp-hover); }

.mp-section { margin-bottom: 26px; }
.mp-section > h3 { font-size: 15px; font-weight: 600; margin-bottom: 10px; }
.mp-group + .mp-group { margin-top: 12px; }
.mp-group h4 { margin: 0 0 7px; font-size: 12.5px; font-weight: 500; color: var(--text-muted); }
.mp-new { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
.mp .mp-tile { display: flex; align-items: center; gap: 10px; padding: 9px 11px; border: 1px solid var(--border-color); border-radius: 12px;
	background: var(--card-bg); font-weight: 500; font-size: 13.5px; line-height: 1.35; transition: border-color .12s, transform .12s; }
.mp .mp-tile:hover { border-color: var(--mp-c); transform: translateY(-1px); }
.mp-ico { width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center; flex: none; color: var(--mp-ink);
	background: color-mix(in srgb, var(--mp-c) 13%, transparent); }

.mp-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(258px, 1fr)); gap: 12px; margin-bottom: 26px; }
.mp-card { border: 1px solid var(--border-color); border-radius: 12px; background: var(--card-bg); padding: 15px 16px; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.mp-card > header { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 13.5px; }
.mp-card > header svg { color: var(--mp-ink); flex: none; }
.mp-card > header button { margin-inline-start: auto; color: var(--text-muted); display: grid; }
.mp-big { font-size: 27px; font-weight: 600; line-height: 1.15; }
.mp-big small { font-size: 14px; font-weight: 500; color: var(--text-muted); }
.mp-bar { height: 6px; border-radius: 3px; background: var(--control-bg); overflow: hidden; }
.mp-bar i { display: block; height: 100%; border-radius: 3px; background: var(--mp-c); }
.mp-lines { display: grid; gap: 5px; font-size: 13px; }
.mp-lines > div { display: flex; justify-content: space-between; gap: 10px; }
.mp-lines > div > span:first-child { color: var(--text-muted); }
.mp-lines > div > span:last-child { text-align: end; font-weight: 500; }
.mp-note { font-size: 12.5px; padding: 7px 10px; border-radius: 8px; background: color-mix(in srgb, var(--mp-c) 10%, transparent); }
.mp .mp-link { margin-top: auto; color: var(--mp-ink); font-weight: 500; font-size: 13px; display: inline-flex; gap: 5px; align-items: center; align-self: start; padding-top: 2px; }
.mp .mp-link:hover { text-decoration: underline; }

.mp-bartop { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.mp-bartop h3 { font-size: 15px; font-weight: 600; margin-inline-end: auto; }
.mp-tabs { display: flex; gap: 2px; padding: 3px; border-radius: 9px; background: var(--control-bg); overflow-x: auto; }
.mp .mp-tabs button { padding: 4px 11px; border-radius: 7px; font-size: 13px; white-space: nowrap; color: var(--text-muted); }
.mp .mp-tabs button[aria-pressed=true] { background: var(--card-bg); color: var(--text-color); box-shadow: var(--shadow-xs, 0 1px 2px rgba(0,0,0,.12)); font-weight: 500; }
.mp-select { font: inherit; font-size: 13px; color: var(--text-color); background: var(--control-bg); border: 0; border-radius: 8px; padding: 6px 10px; height: 32px; }
.mp-list { border: 1px solid var(--border-color); border-radius: 12px; background: var(--card-bg); overflow: hidden; }
.mp .mp-row { display: flex; align-items: center; gap: 12px; width: 100%; padding: 11px 14px; border-top: 1px solid var(--border-color); }
.mp .mp-row:first-child { border-top: 0; }
.mp .mp-row:hover { background: var(--mp-hover); }
.mp-main { flex: 1; min-width: 0; }
.mp-main b { font-weight: 500; display: block; }
.mp-main span { font-size: 13px; display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mp-state { flex: none; text-align: end; font-size: 12.5px; }
.mp-pill { display: inline-block; padding: 2px 9px; border-radius: 99px; font-size: 12.5px; font-weight: 500; white-space: nowrap; color: var(--mp-ink); background: color-mix(in srgb, var(--mp-c) 13%, transparent); }
.mp-empty { padding: 26px 16px; text-align: center; color: var(--text-muted); }
.mp .mp-more { width: 100%; padding: 10px; text-align: center; border-top: 1px solid var(--border-color); font-weight: 500; font-size: 13px; }
.mp-wait { height: 120px; border-radius: 12px; background: var(--control-bg); margin-bottom: 14px; animation: mp-pulse 1.2s ease-in-out infinite; }
@keyframes mp-pulse { 50% { opacity: .5; } }
@media (prefers-reduced-motion: reduce) { .mp-wait { animation: none; } .mp .mp-tile { transition: none; } }
@media (max-width: 560px) {
	.mp .mp-row { flex-wrap: wrap; }
	.mp-main { flex-basis: calc(100% - 60px); }
	.mp-main span { white-space: normal; }
	.mp-state { margin-inline-start: 46px; text-align: start; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
	.mp-new { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
}
`;
