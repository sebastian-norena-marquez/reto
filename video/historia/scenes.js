// Barandas · historia de 90 s para el reto Belo (banca agéntica).
// Cada escena: html (dentro de #sc-<id>), css opcional y anim({tl,S,D,fx,el,rnd,$,words,lines}).
// Lienzo 1920x1080; el contenido vive entre y=300 e y=900.

// Inicio de la línea i de la escena (las escenas con varias líneas lo usan para sincronizar).
const at = (lines, i, S, fallback) =>
  lines && lines[i] && lines[i].start != null ? lines[i].start : S + fallback

const CSS = `
.bchip{position:absolute;width:210px;height:210px;border-radius:30px;
  background:linear-gradient(145deg,#1b3550,#0d1d30);border:3px solid var(--accent2);
  box-shadow:0 0 50px rgba(45,212,191,.45),inset 0 0 40px rgba(20,184,196,.18);
  display:flex;align-items:center;justify-content:center;font-size:62px;font-weight:900;
  color:var(--accent2);letter-spacing:3px}
.bchip:before,.bchip:after{content:'';position:absolute;left:-26px;right:-26px;height:0;
  border-top:9px solid var(--accent);border-radius:5px}
.bchip:before{top:52px}.bchip:after{bottom:52px}
.door{position:absolute;width:210px;height:320px;border-radius:14px 14px 4px 4px;
  border:7px solid var(--accent2_soft);background:linear-gradient(#17293f,#0c1a2a)}
.door .knob{position:absolute;right:22px;top:150px;width:20px;height:20px;border-radius:50%;
  background:var(--gold)}
.tile{position:absolute;width:250px;height:104px;border-radius:16px;
  background:rgba(255,255,255,.07);border:2px solid rgba(255,255,255,.22);
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;
  font-size:21px;font-weight:700;color:#DCE7F0;text-align:center;line-height:1.2}
.tile small{font-size:16px;font-weight:600;color:var(--accent2_soft);opacity:.85}
.btn2{position:absolute;width:92px;height:92px;border-radius:50%;display:flex;
  align-items:center;justify-content:center;font-size:46px;font-weight:900;color:#fff}
.rail{position:absolute;height:22px;border-radius:11px;
  background:linear-gradient(90deg,var(--accent),var(--accent2));
  box-shadow:0 0 42px rgba(45,212,191,.6)}
.post{position:absolute;width:20px;height:96px;border-radius:10px;background:var(--accent)}
.ruleln{font-size:30px;font-weight:700;color:#12304a;margin:16px 30px;line-height:1.35}
.stamp{position:absolute;width:230px;height:230px;border-radius:50%;
  border:11px solid var(--green_bright);color:var(--green_bright);display:flex;
  align-items:center;justify-content:center;font-size:40px;font-weight:900;
  transform:rotate(-16deg);letter-spacing:2px;text-align:center;line-height:1.1}
.node{position:absolute;width:260px;height:150px;border-radius:20px;
  background:rgba(255,255,255,.08);border:3px solid var(--accent2);
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;
  font-size:26px;font-weight:800;color:#E6F4F6}
.node small{font-size:18px;font-weight:600;color:var(--accent2_soft)}
.phone{position:absolute;width:230px;height:400px;border-radius:34px;background:#0d1a26;
  border:7px solid var(--accent2_soft);padding:20px 16px;box-sizing:border-box}
.bub{background:rgba(45,212,191,.16);border-radius:14px;padding:12px 14px;margin-bottom:12px;
  font-size:19px;font-weight:700;color:#CFEFF0;line-height:1.3}
.slip{position:absolute;width:620px;border-radius:14px;background:#F6F8FA;color:#12304a;
  padding:30px 34px;box-sizing:border-box;box-shadow:0 26px 70px rgba(0,0,0,.5)}
.slip h4{margin:0 0 18px;font-size:30px;font-weight:900}
.slip p{margin:11px 0;font-size:25px;font-weight:600;line-height:1.3}
.flag{position:absolute;width:118px;height:34px;border-radius:6px;overflow:hidden;
  display:flex;flex-direction:column;box-shadow:0 5px 16px rgba(0,0,0,.5)}
.flag i{flex:1}
.acct{position:absolute;width:132px;height:88px;border-radius:12px;
  background:linear-gradient(145deg,#1d3a55,#102134);border:2px solid var(--accent2);
  display:flex;align-items:center;justify-content:center;font-size:30px;font-weight:900;
  color:var(--accent2)}
`

window.SCENES = {
  // 1 · le das plata a un agente, y la pregunta son los límites
  hook: {
    css: CSS,
    html: `<div class="bchip" id="hkChip" style="left:300px;top:490px">IA</div>
      <svg id="hkWire" viewBox="0 0 900 260" style="position:absolute;left:520px;top:520px;width:900px;height:260px">
        <path id="hkPath" d="M0 70 C 240 230, 560 230, 820 95" fill="none"
          stroke="#14B8C4" stroke-width="12" stroke-linecap="round"
          stroke-dasharray="1100" stroke-dashoffset="1100"/></svg>
      <div class="coin" id="hkCoin" style="left:1390px;top:560px;width:140px;height:140px;font-size:70px">$</div>
      <div class="q" id="hkQ" style="left:900px;top:380px;font-size:230px;opacity:0">?</div>`,
    anim: ({ tl, S, fx, lines }) => {
      const t2 = at(lines, 1, S, 4.2)
      tl.from('#hkChip', { x: -320, opacity: 0, duration: .7, ease: 'back.out(1.5)' }, S - .2)
      fx('whoosh', S - .2, .35)
      tl.from('#hkCoin', { y: -420, opacity: 0, duration: .8, ease: 'bounce.out' }, S + .5)
      fx('pop', S + 1.1, .35)
      tl.to('#hkPath', { strokeDashoffset: 0, duration: 1, ease: 'power2.out' }, S + 1.1)
      // el cable se tensa justo cuando entra la pregunta
      tl.to('#hkPath', { attr: { d: 'M0 70 C 240 92, 560 92, 820 95' }, duration: .45, ease: 'power3.in' }, t2 - .5)
      fx('click', t2 - .5, .5)
      tl.to('#hkChip', { x: 26, duration: .09, yoyo: true, repeat: 5 }, t2 - .5)
      tl.to('#hkCoin', { x: -26, duration: .09, yoyo: true, repeat: 5 }, t2 - .5)
      tl.fromTo('#hkQ', { opacity: 0, scale: .2, rotate: -22 },
        { opacity: 1, scale: 1, rotate: 0, duration: .55, ease: 'back.out(2.2)' }, t2 + .2)
      tl.to('#hkQ', { rotate: 7, duration: 1.1, yoyo: true, repeat: 3, ease: 'sine.inOut' }, t2 + .8)
    }
  },

  // 2 · ninguno o todos: una puerta abierta de par en par y otra con candado
  doors: {
    html: `<div class="door" id="dA" style="left:470px;top:420px"><div class="knob"></div></div>
      <div class="door" id="dB" style="left:1230px;top:420px"><div class="knob"></div></div>
      <svg id="lock" viewBox="0 0 60 70" style="position:absolute;left:1300px;top:530px;width:110px;height:128px">
        <path d="M16 30 V20 a14 14 0 0 1 28 0 V30" fill="none" stroke="#F7C948" stroke-width="8"/>
        <rect x="8" y="30" width="44" height="34" rx="7" fill="#F7C948"/></svg>
      <div class="chip a" id="dLa" style="left:452px;top:790px">sin límites</div>
      <div class="chip b" id="dLb" style="left:1212px;top:790px">no puede nada</div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#dA', { y: 90, opacity: 0, duration: .5, ease: 'back.out(1.5)' }, S - .2)
      tl.from('#dB', { y: 90, opacity: 0, duration: .5, ease: 'back.out(1.5)' }, S - .05)
      tl.to('#dA', { rotationY: -72, transformPerspective: 1400, transformOrigin: 'left center', duration: .8, ease: 'power2.out' }, S + .9)
      fx('whoosh', S + .9, .4)
      tl.from('#lock', { y: -220, opacity: 0, duration: .5, ease: 'bounce.out' }, S + 1.5)
      fx('click', S + 1.9, .6)
      tl.to('#dB', { x: 12, duration: .07, yoyo: true, repeat: 5 }, S + 1.9)
      tl.from('#dLa', { scale: 0, opacity: 0, duration: .4, ease: 'back.out(2.4)' }, S + 1.3)
      tl.from('#dLb', { scale: 0, opacity: 0, duration: .4, ease: 'back.out(2.4)' }, S + 2.2)
    }
  },

  // 3 · los ocho ladrillos de belo; siete se apagan y queda "aprobar"
  bricks: {
    html: `<div id="tiles"></div>
      <div class="btn2" id="bYes" style="left:1120px;top:720px;background:var(--green_bright);opacity:0">✓</div>
      <div class="btn2" id="bNo"  style="left:1250px;top:720px;background:var(--red);opacity:0">✕</div>`,
    anim: ({ tl, S, fx, el, lines }) => {
      const t2 = at(lines, 1, S, 5.4)
      const defs = [
        ['Sign in', 'entrar'], ['Balances', 'account.balances'], ['Yields', 'account.yields'],
        ['Activity', 'movimientos'], ['FX', 'exchange.fx'], ['Ramp', 'fiat ⇄ cripto'],
        ['Card', 'emitir · congelar'], ['Approve', 'approve transaction']
      ]
      const tiles = defs.map((d, i) => el('tile', '#tiles', {
        left: 350 + (i % 4) * 300 + 'px', top: 420 + Math.floor(i / 4) * 150 + 'px'
      }, `${d[0]}<small>${d[1]}</small>`))
      tl.from(tiles, { scale: 0, opacity: 0, duration: .4, ease: 'back.out(2)', stagger: .12 }, S + .1)
      defs.forEach((_, i) => fx('pop', S + .1 + i * .12, .16))
      // se apagan los siete primeros y queda el octavo
      tl.to(tiles.slice(0, 7), { opacity: .13, scale: .9, duration: .5, stagger: .05 }, t2 - .2)
      tl.to(tiles[7], {
        scale: 1.22, borderColor: 'var(--accent2)',
        boxShadow: '0 0 0 4px var(--accent2), 0 0 70px rgba(45,212,191,.75)', duration: .5
      }, t2 - .1)
      fx('ding', t2 - .1, .4)
      tl.to('#bYes', { opacity: 1, y: -16, duration: .35, ease: 'back.out(2)' }, t2 + 1.0)
      tl.to('#bNo', { opacity: 1, y: -16, duration: .35, ease: 'back.out(2)' }, t2 + 1.3)
      fx('pop', t2 + 1.0, .3); fx('pop', t2 + 1.3, .3)
    }
  },

  // 4 · el papel donde no hay dónde escribir las reglas
  blank: {
    html: `<div class="paper" id="blPaper" style="left:620px;top:360px;width:520px;height:480px">
        <b></b><b style="width:72%"></b><b></b><b style="width:58%"></b><b></b><b style="width:66%"></b></div>
      <div class="tagq" id="bq1" style="left:330px;top:420px">¿hasta cuánto?</div>
      <div class="tagq" id="bq2" style="left:1230px;top:530px">¿a quién?</div>
      <div class="tagq" id="bq3" style="left:250px;top:690px">¿cada cuánto?</div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#blPaper', { y: -360, opacity: 0, rotate: -5, duration: .7, ease: 'bounce.out' }, S - .2)
      tl.to('#blPaper b', { opacity: .12, duration: .4 }, S + .5)
        ;['#bq1', '#bq2', '#bq3'].forEach((q, i) => {
          tl.from(q, { scale: 0, opacity: 0, duration: .45, ease: 'back.out(2.5)' }, S + 1.1 + i * .95)
          tl.to(q, { rotate: i % 2 ? 6 : -6, duration: .9, yoyo: true, repeat: 2, ease: 'sine.inOut' }, S + 1.5 + i * .95)
          fx('pop', S + 1.1 + i * .95, .32)
        })
    }
  },

  // 5 · cinco equipos reinventando la misma pieza; uno se queda sin ponerla
  dup: {
    html: `<div id="machines"></div>
      <div class="tagq" id="dqNo" style="left:1530px;top:760px">sin reglas</div>`,
    anim: ({ tl, S, fx, el }) => {
      const ms = []
      for (let i = 0; i < 5; i++) {
        // la escena se dibuja con zoom 1,2 desde el centro: todo debe quedar entre x=160 y x=1760
        const m = el('machine', '#machines', { left: 300 + i * 275 + 'px', top: 450 + 'px' },
          `<div class="slot"></div><div class="name">equipo ${i + 1}</div>
           <div style="display:flex;gap:18px;align-items:center">
             <div class="gear" id="dg${i}" ${i === 4 ? 'style="opacity:.12"' : ''}></div>
             <div class="lights"><span></span><span></span><span></span></div></div>`)
        ms.push(m)
        // la escala va en fromTo: un `from` se renderiza al crearse y captura scale 1, así que un
        // scale() en el estilo o un set() anterior se pierden al terminar el tween.
        tl.fromTo(m, { y: 110, opacity: 0, scale: .50, transformOrigin: 'top left' },
          { y: 0, opacity: 1, scale: .50, duration: .5, ease: 'back.out(1.5)' }, S + .1 + i * .22)
        if (i < 4) {
          tl.to(`#dg${i}`, { rotate: 720, duration: 3.4, ease: 'power1.inOut' }, S + .7 + i * .22)
          tl.to(`#dg${i}`, { boxShadow: '0 0 26px var(--accent2)', duration: .3 }, S + .7 + i * .22)
        }
        fx('pop', S + .1 + i * .22, .18)
      }
      // el quinto no tiene la pieza
      tl.to(ms[4], { filter: 'grayscale(1)', duration: .4 }, S + 3.2)
      tl.to('#dg4', { opacity: .12, duration: .2 }, S + 3.2)
      tl.from('#dqNo', { scale: 0, opacity: 0, duration: .45, ease: 'back.out(2.5)' }, S + 3.5)
      fx('click', S + 3.5, .45)
      tl.to(ms[4], { x: 10, duration: .08, yoyo: true, repeat: 5 }, S + 3.5)
    }
  },

  // 6 · las cinco piezas se funden en una sola baranda: el nombre
  name: {
    html: `<div class="rail" id="nRail" style="left:360px;top:560px;width:1200px"></div>
      <div class="post" id="nP1" style="left:420px;top:580px"></div>
      <div class="post" id="nP2" style="left:950px;top:580px"></div>
      <div class="post" id="nP3" style="left:1480px;top:580px"></div>
      <div id="nName" style="position:absolute;left:0;right:0;top:680px;text-align:center;
        font-size:132px;font-weight:900;color:#fff;letter-spacing:-3px;
        text-shadow:0 0 70px rgba(45,212,191,.8)">Barandas</div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#nRail', { scaleX: 0, transformOrigin: 'center center', duration: .85, ease: 'power3.out' }, S)
      fx('whoosh', S, .5)
        ;['#nP1', '#nP2', '#nP3'].forEach((p, i) =>
          tl.from(p, { scaleY: 0, transformOrigin: 'top center', duration: .35, ease: 'back.out(2)' }, S + .55 + i * .12))
      tl.from('#nName', { scale: .55, opacity: 0, duration: .7, ease: 'back.out(1.8)' }, S + .95)
      fx('ding', S + .95, .55)
      tl.to('#nRail', { boxShadow: '0 0 90px rgba(45,212,191,.95)', duration: .6, yoyo: true, repeat: 1 }, S + 1.3)
    }
  },

  // 7 · escribes las reglas una sola vez y quedan selladas
  rules: {
    html: `<div class="paper" id="rPaper" style="left:480px;top:360px;width:720px;height:470px;padding-top:34px">
        <div class="ruleln" id="rl1">hasta <b>2M</b> al mes en nómina</div>
        <div class="ruleln" id="rl2">solo a <b>cuentas conocidas</b></div>
        <div class="ruleln" id="rl3">arriba de <b>500 mil</b>, me preguntas</div></div>
      <div class="stamp" id="rStamp" style="left:1270px;top:470px;opacity:0">REGLA<br>ACTIVA</div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#rPaper', { y: 150, opacity: 0, duration: .6, ease: 'back.out(1.4)' }, S - .2)
        ;['#rl1', '#rl2', '#rl3'].forEach((r, i) => {
          tl.from(r, { opacity: 0, x: -50, duration: .45, ease: 'power2.out' }, S + .6 + i * .75)
          fx('click', S + .6 + i * .75, .3)
        })
      tl.fromTo('#rStamp', { opacity: 0, scale: 3.2, rotate: -40 },
        { opacity: 1, scale: 1, rotate: -16, duration: .4, ease: 'power4.in' }, S + 3.2)
      fx('ding', S + 3.55, .6)
      tl.to('#rPaper', { y: 10, duration: .1, yoyo: true, repeat: 1 }, S + 3.55)
    }
  },

  // 8 · el agente propone, la regla filtra, tú apruebas
  flow: {
    html: `<div class="node" id="fA" style="left:170px;top:470px">Agente<small>propone</small></div>
      <div class="rail" id="fGate" style="left:640px;top:430px;width:26px;height:240px;border-radius:13px"></div>
      <div id="fGateLab" style="position:absolute;left:560px;top:700px;font-size:27px;font-weight:800;color:var(--accent2)">Barandas</div>
      <div class="phone" id="fPhone" style="left:1240px;top:360px">
        <div style="font-size:17px;font-weight:800;color:var(--accent2_soft);margin-bottom:14px">Telegram</div>
        <div class="bub" id="fB1">Pagar $1.200.000<br>a Ana · nómina</div>
        <div class="bub" id="fB2" style="opacity:0">Dentro del tope ✓<br>queda $800.000</div>
        <div style="display:flex;gap:10px"><div id="fOk" style="flex:1;text-align:center;background:var(--green_bright);border-radius:12px;padding:13px;font-size:20px;font-weight:900;color:#06241a;opacity:0">Aprobar</div></div>
      </div>
      <div class="coin" id="fTokA" style="left:420px;top:530px;width:62px;height:62px;font-size:30px;opacity:0">$</div>
      <div class="coin" id="fTokB" style="left:420px;top:530px;width:62px;height:62px;font-size:30px;opacity:0;
        background:linear-gradient(145deg,#FF8A96,#F0556B)">✕</div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#fA', { x: -200, opacity: 0, duration: .5, ease: 'back.out(1.5)' }, S - .2)
      tl.from('#fGate', { scaleY: 0, transformOrigin: 'center center', duration: .45, ease: 'back.out(2)' }, S + .1)
      tl.from('#fGateLab', { opacity: 0, y: 20, duration: .35 }, S + .4)
      tl.from('#fPhone', { x: 220, opacity: 0, duration: .6, ease: 'back.out(1.4)' }, S + .3)
      // una propuesta rebota en la regla
      tl.to('#fTokB', { opacity: 1, duration: .15 }, S + 1.0)
      tl.to('#fTokB', { left: 600, duration: .45, ease: 'power2.out' }, S + 1.0)
      tl.to('#fTokB', { left: 430, top: 700, rotate: -180, opacity: 0, duration: .55, ease: 'power2.in' }, S + 1.5)
      fx('click', S + 1.45, .5)
      tl.to('#fGate', { backgroundColor: '#F0556B', duration: .2, yoyo: true, repeat: 1 }, S + 1.45)
      // la siguiente pasa y llega al teléfono
      tl.to('#fTokA', { opacity: 1, duration: .15 }, S + 2.3)
      tl.to('#fTokA', { left: 1300, duration: 1, ease: 'power2.inOut' }, S + 2.3)
      tl.to('#fTokA', { opacity: 0, scale: .4, duration: .2 }, S + 3.3)
      fx('whoosh', S + 2.3, .35)
      tl.to('#fB2', { opacity: 1, y: -6, duration: .35 }, S + 3.4)
      tl.to('#fOk', { opacity: 1, duration: .3 }, S + 3.8)
      tl.to('#fOk', { scale: .92, duration: .12, yoyo: true, repeat: 1 }, S + 4.3)
      fx('ding', S + 4.3, .55)
    }
  },

  // 9 · el recibo en español
  receipt: {
    html: `<div class="slip" id="rcp" style="left:650px;top:360px">
        <h4>Pago hecho · 14:32</h4>
        <p id="rp1">Le pagué <b>$1.200.000</b> a Ana.</p>
        <p id="rp2">Motivo: <b>nómina de noviembre</b>.</p>
        <p id="rp3">Regla usada: <b>tope mensual</b>.</p>
        <p id="rp4">Te queda <b>$800.000</b> del tope.</p></div>
      <div class="bigcheck" id="rcpChk" style="left:1340px;top:420px">
        <svg viewBox="0 0 24 24" style="width:120px;height:120px"><path id="rcpTick"
          d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#fff" stroke-width="2.8"
          stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="24" stroke-dashoffset="24"/></svg></div>`,
    anim: ({ tl, S, fx }) => {
      tl.from('#rcp', { y: -520, opacity: 0, duration: .8, ease: 'power3.out' }, S - .2)
      fx('whoosh', S - .2, .4)
        ;['#rp1', '#rp2', '#rp3', '#rp4'].forEach((p, i) => {
          tl.from(p, { opacity: 0, x: -26, duration: .35 }, S + .7 + i * .6)
          fx('pop', S + .7 + i * .6, .2)
        })
      tl.from('#rcpChk', { scale: 0, opacity: 0, duration: .55, ease: 'back.out(2.2)' }, S + 3.2)
      tl.to('#rcpTick', { strokeDashoffset: 0, duration: .45 }, S + 3.6)
      fx('ding', S + 3.2, .5)
    }
  },

  // 10 · un estudio paga a su equipo en tres países, cada uno en su moneda
  team: {
    html: `<div class="jar" id="tj1" style="left:420px;top:440px"><div class="fill" style="background:linear-gradient(#7FE7DC,#14B8C4)"></div><div class="lab" style="color:#9FEDE4">Colombia</div></div>
      <div class="jar" id="tj2" style="left:880px;top:440px"><div class="fill" style="background:linear-gradient(#7FE7DC,#14B8C4)"></div><div class="lab" style="color:#9FEDE4">Argentina</div></div>
      <div class="jar" id="tj3" style="left:1340px;top:440px"><div class="fill" style="background:linear-gradient(#7FE7DC,#14B8C4)"></div><div class="lab" style="color:#9FEDE4">México</div></div>
      <div class="flag" id="tf1" style="left:432px;top:385px;opacity:0"><i style="background:#FCD116;flex:2"></i><i style="background:#003893"></i><i style="background:#CE1126"></i></div>
      <div class="flag" id="tf2" style="left:892px;top:385px;opacity:0"><i style="background:#74ACDF"></i><i style="background:#fff"></i><i style="background:#74ACDF"></i></div>
      <div class="flag" id="tf3" style="left:1352px;top:385px;opacity:0"><i style="background:#006847"></i><i style="background:#fff"></i><i style="background:#CE1126"></i></div>
      <div class="inc" id="tc1" style="left:360px;top:470px;opacity:0"><div class="l">Ana · Medellín</div><div class="v">COLt</div><div class="n">1.200.000</div></div>
      <div class="inc" id="tc2" style="left:820px;top:470px;opacity:0"><div class="l">Caro · Córdoba</div><div class="v">ARGt</div><div class="n">480.000</div></div>
      <div class="inc" id="tc3" style="left:1280px;top:470px;opacity:0"><div class="l">Luis · Puebla</div><div class="v">MEXt</div><div class="n">22.000</div></div>
      <div id="tCoins"></div>`,
    anim: ({ tl, S, fx, el, rnd, lines }) => {
      const t2 = at(lines, 1, S, 4.0)
      const jars = ['#tj1', '#tj2', '#tj3'], flags = ['#tf1', '#tf2', '#tf3'], cards = ['#tc1', '#tc2', '#tc3']
      jars.forEach((j, i) => {
        tl.from(j, { y: 90, opacity: 0, duration: .5, ease: 'back.out(1.5)' }, S - .1 + i * .14)
        tl.to(flags[i], { opacity: 1, y: -10, duration: .35 }, S + .5 + i * .14)
      })
      // monedas que caen en cada frasco
      jars.forEach((j, g) => {
        for (let i = 0; i < 5; i++) {
          const c = el('coin', '#tCoins', { left: '930px', top: '330px', width: '48px', height: '48px', fontSize: '23px' }, '$')
          const t0 = S + 1.0 + g * .5 + i * .11
          tl.set(c, { opacity: 0 }, 0)
          tl.set(c, { opacity: 1 }, t0)
          tl.to(c, { left: 440 + g * 460 + rnd() * 60, top: 640, rotate: 360, duration: .6, ease: 'power2.in' }, t0)
          tl.to(c, { opacity: 0, duration: .1 }, t0 + .6)
        }
        tl.to(j + ' .fill', { height: '72%', duration: .9, ease: 'power2.out' }, S + 1.4 + g * .5)
        fx('pop', S + 1.4 + g * .5, .3)
      })
      // los frascos se vuelven tarjetas en moneda local
      tl.to(jars, { opacity: 0, scale: .8, duration: .4, stagger: .08 }, t2 - .1)
      tl.to(flags, { opacity: 0, duration: .3 }, t2 - .1)
      cards.forEach((c, i) => {
        tl.fromTo(c, { opacity: 0, rotationY: -80, transformPerspective: 1200, scale: .85 },
          { opacity: 1, rotationY: 0, scale: 1, duration: .55, ease: 'back.out(1.6)' }, t2 + .2 + i * .22)
        fx('ding', t2 + .2 + i * .22, .3)
      })
    }
  },

  // 11 · cada persona que cobra abre su cuenta: un cliente, cinco cuentas
  growth: {
    html: `<div id="gAccts"></div>
      <div id="gBelo" style="position:absolute;left:0;right:0;top:700px;text-align:center;
        font-size:86px;font-weight:900;color:#fff;letter-spacing:-2px;
        text-shadow:0 0 60px rgba(45,212,191,.75)">belo</div>
      <div class="count" id="gN" style="left:280px;top:400px">1</div>
      <div style="position:absolute;left:295px;top:640px;font-size:32px;font-weight:700;color:#BFD6E0">cuentas nuevas</div>`,
    anim: ({ tl, S, fx, el, rnd, $ }) => {
      // cinco cuentas, que es lo que dice la voz
      const accts = []
      for (let i = 0; i < 5; i++) {
        const a = el('acct', '#gAccts', { left: 700 + i * 185 + 'px', top: 440 + 'px', width: '160px', height: '110px' }, 'belo')
        accts.push(a)
      }
      tl.from(accts, { scale: 0, opacity: 0, y: -200, duration: .5, ease: 'back.out(2)', stagger: .22 }, S + .3)
      accts.forEach((_, i) => fx('pop', S + .3 + i * .22, .3))
      const n = { v: 1 }
      tl.to(n, {
        v: 5, duration: 5 * .22, ease: 'none',
        onUpdate: () => { $('#gN').textContent = Math.round(n.v) }
      }, S + .3)
      tl.from('#gBelo', { opacity: 0, y: 40, duration: .5 }, S + 1.6)
      tl.to('#gBelo', { scale: 1.08, duration: .3, yoyo: true, repeat: 1 }, S + 2.1)
      fx('ding', S + 2.1, .5)
    }
  }
  // «outro» no se define: la plantilla pone el logo de codelab y el tagline del script.json
}
