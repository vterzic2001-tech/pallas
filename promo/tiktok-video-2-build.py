# -*- coding: utf-8 -*-
"""PALLAS TikTok video #2: puzzle visible in frame 0, countdown 7s, total ~14s."""
import base64, os
PALLAS = r"C:\dev\universal-agent\builds\pallas"
icon = base64.b64encode(open(os.path.join(PALLAS, "static", "icon-192.png"), "rb").read()).decode()

html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: #12060d; }
  body { font-family: 'Segoe UI', 'Nunito', Arial, sans-serif; color: #fff; }
  #stage { position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background: radial-gradient(900px 900px at 85% -5%, rgba(236,72,153,.55), transparent 60%),
                radial-gradient(800px 800px at 5% 105%, rgba(244,63,94,.45), transparent 60%),
                linear-gradient(160deg, #1a0712 0%, #12060d 45%, #0c0a14 100%); }
  .abs { position: absolute; left: 0; width: 1080px; text-align: center; }
  #brand { top: 64px; left: 64px; width: auto; display: flex; align-items: center; gap: 18px; opacity: .95; }
  #brand img { width: 64px; height: 64px; border-radius: 18px; }
  #brand span { font-size: 40px; font-weight: 900; letter-spacing: 3px; }

  /* Hook + question visible from frame 0 */
  #hook { top: 168px; padding: 0 40px; }
  #hook h1 { font-size: 80px; font-weight: 900; line-height: 1.02; letter-spacing: -1px; }
  #hook h1 em { font-style: normal; color: #ff4f9a; }
  #hook p { margin-top: 14px; font-size: 40px; font-weight: 800; color: rgba(255,255,255,.72); }

  #qcard { top: 430px; padding: 0 50px; }
  #qcard .prompt { font-size: 42px; font-weight: 800; color: rgba(255,255,255,.78); text-transform: uppercase; letter-spacing: 5px; }
  #seq { margin-top: 16px; font-size: 108px; font-weight: 900; letter-spacing: 1px; line-height: 1.1; white-space: nowrap; }
  #seq b { color: #ff4f9a; }
  #timerwrap { margin: 26px auto 0; width: 162px; height: 162px; position: relative; }
  #timerwrap svg { transform: rotate(-90deg); }
  #timerwrap .ring-bg { stroke: rgba(255,255,255,.14); }
  #timerwrap .ring-fg { stroke: #ff4f9a; stroke-linecap: round; }
  #tnum { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 84px; font-weight: 900; }

  #opts { top: 1000px; padding: 0 84px; display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
  .opt { display: flex; align-items: center; gap: 22px; background: rgba(255,255,255,.07); border: 3px solid rgba(255,255,255,.14);
         border-radius: 36px; padding: 28px 32px; font-size: 68px; font-weight: 900; transition: all .35s ease; }
  .opt .letter { width: 76px; height: 76px; border-radius: 50%; background: rgba(255,255,255,.14); color: rgba(255,255,255,.75);
         display: flex; align-items: center; justify-content: center; font-size: 40px; flex: 0 0 auto; }
  .opt.win { background: rgba(34,197,94,.22); border-color: #22c55e; transform: scale(1.05); box-shadow: 0 0 60px rgba(34,197,94,.35); }
  .opt.win .letter { background: #22c55e; color: #052e13; }
  .opt.dim { opacity: .26; }

  /* Reveal + rule */
  #reveal { top: 330px; opacity: 0; }
  #reveal .big { font-size: 190px; font-weight: 900; color: #22c55e; line-height: 1; }
  #reveal .lbl { font-size: 56px; font-weight: 800; color: rgba(255,255,255,.85); margin-top: 6px; }
  #rulecard { top: 900px; margin: 0 70px; width: 940px; background: rgba(236,72,153,.13); border: 3px solid rgba(236,72,153,.45);
              border-radius: 42px; padding: 40px 36px; opacity: 0; }
  #rulecard h3 { font-size: 38px; font-weight: 900; letter-spacing: 4px; text-transform: uppercase; color: #ff6aa9; }
  #rulecard .rows { margin-top: 22px; font-size: 48px; font-weight: 800; line-height: 1.5; color: #fff; }
  #rulecard .rows .ok { color: #4ade80; }

  /* End card with comment CTA */
  #end { top: 250px; opacity: 0; padding: 0 60px; }
  #end .cta { font-size: 86px; font-weight: 900; color: #fff; }
  #end .cta span { color: #ff4f9a; }
  #end .cta2 { margin-top: 6px; font-size: 62px; font-weight: 800; color: #fff; }
  #end img { margin-top: 44px; width: 170px; height: 170px; border-radius: 42px; box-shadow: 0 24px 70px rgba(236,72,153,.45); }
  #end h2 { margin-top: 26px; font-size: 104px; font-weight: 900; letter-spacing: 8px; }
  #end .tag { margin-top: 4px; font-size: 46px; font-weight: 700; color: rgba(255,255,255,.82); }
  #end .pill { margin: 36px auto 0; display: inline-block; background: #ec4899; color: #fff; font-size: 50px; font-weight: 900;
               padding: 28px 58px; border-radius: 999px; box-shadow: 0 18px 60px rgba(236,72,153,.5); }
  #end .meta { margin-top: 34px; font-size: 38px; font-weight: 700; color: rgba(255,255,255,.68); line-height: 1.55; }
  #end .meta b { color: #ff6aa9; }
</style>
</head>
<body>
<div id="stage">
  <div id="brand" class="abs"><img src="__ICON__" alt=""><span>PALLAS</span></div>

  <div id="hook" class="abs">
    <h1>Only <em>1 in 5</em> gets this.</h1>
    <p>7 seconds. No calculator.</p>
  </div>

  <div id="qcard" class="abs">
    <div class="prompt">What comes next?</div>
    <div id="seq">13, 20, 27, 34, 41, <b>?</b></div>
    <div id="timerwrap">
      <svg width="162" height="162" viewBox="0 0 162 162">
        <circle class="ring-bg" cx="81" cy="81" r="69" fill="none" stroke-width="13"></circle>
        <circle id="ring" class="ring-fg" cx="81" cy="81" r="69" fill="none" stroke-width="13" stroke-dasharray="433.5" stroke-dashoffset="0"></circle>
      </svg>
      <div id="tnum">7</div>
    </div>
  </div>

  <div id="opts" class="abs">
    <div class="opt" id="oA"><span class="letter">A</span>47</div>
    <div class="opt" id="oB"><span class="letter">B</span>48</div>
    <div class="opt" id="oC"><span class="letter">C</span>46</div>
    <div class="opt" id="oD"><span class="letter">D</span>45</div>
  </div>

  <div id="reveal" class="abs">
    <div class="big">48</div>
    <div class="lbl">The rule: +7 every time</div>
  </div>

  <div id="rulecard" class="abs">
    <h3>The Rule</h3>
    <div class="rows">
      20 − 13 = 7 &nbsp; · &nbsp; 27 − 20 = 7<br>
      34 − 27 = 7 &nbsp; · &nbsp; 41 − 34 = 7<br>
      <span class="ok">→ 41 + 7 = 48</span>
    </div>
  </div>

  <div id="end" class="abs">
    <div class="cta">Did you get it? <span>48</span></div>
    <div class="cta2">Comment your answer 👇</div>
    <img src="__ICON__" alt="">
    <h2>PALLAS</h2>
    <div class="tag">Adaptive IQ test &amp; brain trainer</div>
    <div class="pill">Free test — link in bio</div>
    <div class="meta"><b>5 skills · 10 levels · 1,500+ questions</b><br>Every answer explained · AI Coach</div>
  </div>
</div>

<script>
const $ = (id) => document.getElementById(id);
const CIRC = 433.5;
const COUNT_DUR = 7000;
let timers = [];
function at(t, fn) { timers.push(setTimeout(fn, t)); }
function show(id, val, dur) {
  const el = $(id);
  el.style.transition = 'opacity ' + (dur || 300) + 'ms ease, transform ' + (dur || 300) + 'ms ease';
  el.style.opacity = val;
}
function hide(id, dur) { show(id, 0, dur || 300); }

function resetAll() {
  timers.forEach(clearTimeout); timers = [];
  ['hook','qcard','opts','reveal','rulecard','end'].forEach(id => { $(id).style.opacity = 0; });
  ['oA','oB','oC','oD'].forEach(id => { const e = $(id); e.classList.remove('win','dim'); });
  $('tnum').textContent = '7';
  $('ring').style.strokeDashoffset = 0;
}

function startVideo() {
  resetAll();
  // Frame 0: hook + question + options all visible immediately (no intro card)
  $('hook').style.opacity = 1;
  $('qcard').style.opacity = 1;
  $('opts').style.opacity = 1;
  $('opts').style.transform = 'scale(.94)';
  at(40, () => { $('opts').style.transition = 'transform 220ms ease-out'; $('opts').style.transform = 'scale(1)'; });
  // Countdown 7s from the very first frame
  const t0 = performance.now();
  function tick(now) {
    const p = Math.min(1, (now - t0) / COUNT_DUR);
    const left = Math.max(1, Math.ceil((1 - p) * 7));
    $('tnum').textContent = String(left);
    $('ring').style.strokeDashoffset = String(CIRC * p);
    if (p < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  // Reveal at 7.0s
  at(COUNT_DUR, () => {
    hide('qcard', 250);
    ['oA','oC','oD'].forEach(id => $(id).classList.add('dim'));
    setTimeout(() => { $('oB').classList.add('win'); }, 100);
    $('reveal').style.transform = 'scale(.86)';
    setTimeout(() => {
      $('reveal').style.transition = 'opacity 240ms ease, transform 240ms ease';
      $('reveal').style.opacity = 1;
      $('reveal').style.transform = 'scale(1)';
    }, 220);
  });
  // Rule card at 8.6s (options fade out first so the card is clean)
  at(8300, () => { hide('opts', 220); });
  at(8600, () => { $('rulecard').style.opacity = 1; });
  // End card at 11.2s
  at(11200, () => { hide('hook', 250); hide('reveal', 250); hide('rulecard', 250); hide('opts', 250); $('end').style.opacity = 1; });
}
window.startVideo = startVideo;
window.addEventListener('load', () => { resetAll(); $('hook').style.opacity = 1; $('qcard').style.opacity = 1; $('opts').style.opacity = 1; window.ready = true; });
</script>
</body>
</html>
"""
html = html.replace("__ICON__", "data:image/png;base64," + icon)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "promo_video2.html")
open(out, "w", encoding="utf-8").write(html)
print("written", out, len(html))
