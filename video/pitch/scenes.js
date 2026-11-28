// Reparto · pitch de 90 s para el reto Belo (banca agéntica).
// Lienzo 1920x1080, pero cada escena se dibuja con zoom 1,2 desde el centro:
// en coordenadas crudas todo debe vivir entre x=210 y x=1710, y=300 e y=900.
// Ojo: un tween `from` se renderiza al crearse y captura la escala actual, así que
// cualquier elemento escalado se anima con `fromTo` fijando scale en los dos extremos.

const at = (lines, i, S, fallback) =>
  lines && lines[i] && lines[i].start != null ? lines[i].start : S + fallback

const CSS = `
.who{position:absolute;width:150px;display:flex;flex-direction:column;align-items:center;gap:12px}
.who .av{width:104px;height:104px;border-radius:50%;
  background:linear-gradient(145deg,#1d3a55,#0d1c2e);border:3px solid var(--accent2);
  display:flex;align-items:center;justify-content:center;font-size:40px;font-weight:900;
  color:var(--accent2);box-shadow:0 0 34px rgba(45,212,191,.4)}
.who .nm{font-size:22px;font-weight:800;color:#DCE7F0}
.who .cy{font-size:17px;font-weight:700;color:var(--accent2_soft);opacity:.85}
.bignum{position:absolute;font-size:148px;font-weight:900;color:#fff;letter-spacing:-5px;
  text-shadow:0 0 80px rgba(45,212,191,.55);white-space:nowrap}
.slab{position:absolute;border-radius:16px;display:flex;align-items:center;justify-content:center;
  font-size:30px;font-weight:900;color:#fff;letter-spacing:1px;
  box-shadow:0 20px 50px rgba(0,0,0,.55)}
.jlab{position:absolute;width:190px;text-align:center;font-size:30px;font-weight:800;letter-spacing:.5px}
.ring{position:absolute;border-radius:50%;border:6px solid var(--accent2);opacity:0}
.bigname{position:absolute;left:0;right:0;text-align:center;font-size:150px;font-weight:900;
  color:#fff;letter-spacing:-4px;text-shadow:0 0 90px rgba(45,212,191,.9)}
.orb{position:absolute;width:190px;height:190px;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#8FF3E6,#14B8C4 55%,#0C6F78);
  box-shadow:0 0 90px rgba(45,212,191,.85);display:flex;align-items:center;justify-content:center;
  font-size:66px;font-weight:900;color:#06313A}
.pzbar{position:absolute;height:14px;border-radius:7px;background:rgba(255,255,255,.1)}
.pzbar i{display:block;height:100%;border-radius:7px;width:0}
.msg{position:absolute;width:660px;border-radius:20px;background:rgba(255,255,255,.07);
  border:2px solid var(--accent2);padding:28px 32px;box-sizing:border-box}
.msg .ttl{font-size:21px;font-weight:800;color:var(--accent2_soft);margin-bottom:18px}
.msg .row{display:flex;justify-content:space-between;font-size:28px;font-weight:800;
  color:#E8F4F6;margin:14px 0}
.msg .row b{color:var(--accent2)}
.okbtn{position:absolute;width:320px;height:92px;border-radius:18px;background:var(--green_bright);
  display:flex;align-items:center;justify-content:center;font-size:34px;font-weight:900;color:#05241A}
.pct{position:absolute;font-size:92px;font-weight:900;color:var(--green_bright);
  text-shadow:0 0 50px rgba(31,201,138,.7)}
.card3{position:absolute;width:330px;height:225px;border-radius:22px;
  background:linear-gradient(150deg,#1d3a55,#0e1f33);border:3px solid var(--accent2);
  padding:22px 26px;box-sizing:border-box;color:#E8F4F6}
.card3 .p{font-size:20px;font-weight:700;color:var(--accent2_soft);white-space:nowrap;overflow:hidden}
.card3 .t{font-size:48px;font-weight:900;color:#fff;margin-top:12px;letter-spacing:-1px;line-height:1}
.card3 .a{font-size:25px;font-weight:700;opacity:.85;margin-top:12px}
.flag{position:absolute;width:104px;height:30px;border-radius:5px;overflow:hidden;display:flex;
  flex-direction:column;box-shadow:0 5px 16px rgba(0,0,0,.5)}
.flag i{flex:1}
.form{position:absolute;width:460px;border-radius:18px;background:#F4F6F8;padding:30px;
  box-sizing:border-box}
.form .f{height:46px;border-radius:9px;background:#DCE2E8;margin-bottom:18px}
.form .ttl2{font-size:27px;font-weight:900;color:#12304a;margin-bottom:22px}
.strike{position:absolute;height:11px;border-radius:6px;background:var(--red);
  box-shadow:0 0 30px rgba(240,85,107,.8)}
.acct{position:absolute;width:168px;height:112px;border-radius:14px;
  background:linear-gradient(145deg,#1d3a55,#102134);border:2px solid var(--accent2);
  display:flex;align-items:center;justify-content:center;font-size:34px;font-weight:900;
  color:var(--accent2)}
`

// chorro de partículas de (x0,y0) a (x1,y1)
const stream = ({ tl, el, rnd, fx }, host, x0, y0, x1, y1, t0, n, color) => {
  for (let i = 0; i < n; i++) {
    const p = el('coin', host, {
      left: x0 + 'px', top: y0 + 'px', width: '34px', height: '34px', fontSize: '17px',
      background: color || 'linear-gradient(145deg,#FFE79A,#F7C948)'
    }, '$')
    const t = t0 + i * .055
    tl.set(p, { opacity: 0 }, 0)
    tl.set(p, { opacity: 1 }, t)
    tl.to(p, {
      left: x1 + (rnd() - .5) * 90, top: y1, rotate: 360 + rnd() * 240,
      duration: .62, ease: 'power2.in'
    }, t)
    tl.to(p, { opacity: 0, duration: .12 }, t + .55)
  }
  if (fx) fx('pop', t0 + .5, .28)
}

window.SCENES = {
  // 1 · cinco personas, tres países
  team: {
    css: CSS,
    html: `<div id="tmWho"></div>
      <svg id="tmLines" viewBox="0 0 1920 1080" style="position:absolute;left:0;top:0;width:1920px;height:1080px">
        <path id="tmPath" d="M400 470 L680 470 L960 470 L1240 470 L1520 470" fill="none"
          stroke="#14B8C4" stroke-width="4" stroke-dasharray="1200" stroke-dashoffset="1200" opacity=".55"/></svg>`,
    anim: ({ tl, S, fx, el }) => {
      const gente = [['A', 'Ana', 'Colombia'], ['C', 'Caro', 'Argentina'], ['L', 'Luis', 'México'],
      ['D', 'Dani', 'Colombia'], ['V', 'Vale', 'México']]
      gente.forEach((g, i) => {
        const w = el('who', '#tmWho', { left: 325 + i * 280 + 'px', top: 420 + 'px' },
          `<div class="av">${g[0]}</div><div class="nm">${g[1]}</div><div class="cy">${g[2]}</div>`)
        tl.fromTo(w, { y: 90, opacity: 0, scale: .7 },
          { y: 0, opacity: 1, scale: 1, duration: .5, ease: 'back.out(2)' }, S + .1 + i * .16)
        fx('pop', S + .1 + i * .16, .26)
        // anillo que late
        const r = el('ring', '#tmWho', {
          left: 325 + i * 280 + 23 + 'px', top: '420px', width: '104px', height: '104px'
        })
        tl.fromTo(r, { opacity: .85, scale: 1 },
          { opacity: 0, scale: 2.1, duration: 1.1, ease: 'power2.out', immediateRender: false }, S + .5 + i * .16)
      })
      tl.to('#tmPath', { strokeDashoffset: 0, duration: 1.1, ease: 'power2.out' }, S + .9)
    }
  },

  // 2 · el número que no sabes de quién es
  pain: {
    html: `<div class="bignum" id="pnNum" style="left:0;right:0;text-align:center;top:420px">$ 5.000.000</div>
      <div id="pnQ"></div>
      <div class="slab" id="pnS1" style="left:430px;top:600px;width:330px;height:120px;background:linear-gradient(145deg,#2b4f6e,#17304a)">NÓMINA</div>
      <div class="slab" id="pnS2" style="left:790px;top:600px;width:330px;height:120px;background:linear-gradient(145deg,#6b4a1f,#3d2a10)">IVA</div>
      <div class="slab" id="pnS3" style="left:1150px;top:600px;width:330px;height:120px;background:linear-gradient(145deg,#5c2b36,#36161d)">PROMETIDO</div>`,
    anim: ({ tl, S, fx, el, rnd, lines }) => {
      const t2 = at(lines, 1, S, 3.0), t3 = at(lines, 2, S, 5.4)
      tl.fromTo('#pnNum', { scale: .5, opacity: 0 },
        { scale: 1, opacity: 1, duration: .7, ease: 'back.out(1.8)' }, S)
      fx('ding', S, .45)
      tl.to('#pnNum', { textShadow: '0 0 130px rgba(45,212,191,.95)', duration: 1, yoyo: true, repeat: 1 }, S + .7)
      // enjambre de preguntas
      for (let i = 0; i < 7; i++) {
        const q = el('q', '#pnQ', { left: 330 + i * 190 + rnd() * 40 + 'px', top: 640 + 'px', fontSize: '76px' }, '?')
        tl.fromTo(q, { opacity: 0, scale: .3, y: 40 },
          { opacity: 1, scale: 1, y: 0, duration: .4, ease: 'back.out(2.4)' }, t2 - .3 + i * .1)
        tl.to(q, { y: -22, rotate: (i % 2 ? 9 : -9), duration: 1, yoyo: true, repeat: 2, ease: 'sine.inOut' }, t2 + .2 + i * .1)
        if (i % 2 === 0) fx('pop', t2 - .3 + i * .1, .18)
      }
      tl.to('#pnQ', { opacity: 0, duration: .35 }, t3 - .4)
        // las tres losas tapan el número
        ;['#pnS1', '#pnS2', '#pnS3'].forEach((s, i) => {
          tl.fromTo(s, { y: 320, opacity: 0, scale: .9 },
            { y: -130, opacity: 1, scale: 1, duration: .55, ease: 'power3.out' }, t3 + .1 + i * .42)
          fx('click', t3 + .35 + i * .42, .5)
          tl.to('#pnNum', { x: i % 2 ? 9 : -9, duration: .07, yoyo: true, repeat: 3 }, t3 + .4 + i * .42)
        })
      tl.to('#pnNum', { opacity: .22, duration: .6 }, t3 + 1.0)
    }
  },

  // 3 · el giro: Reparto
  turn: {
    html: `<div class="slab" id="tnS1" style="left:430px;top:470px;width:330px;height:120px;background:linear-gradient(145deg,#2b4f6e,#17304a)">NÓMINA</div>
      <div class="slab" id="tnS2" style="left:790px;top:470px;width:330px;height:120px;background:linear-gradient(145deg,#6b4a1f,#3d2a10)">IVA</div>
      <div class="slab" id="tnS3" style="left:1150px;top:470px;width:330px;height:120px;background:linear-gradient(145deg,#5c2b36,#36161d)">PROMETIDO</div>
      <div class="ring" id="tnRing" style="left:810px;top:380px;width:300px;height:300px"></div>
      <div class="bigname" id="tnName" style="top:600px">Reparto</div>`,
    anim: ({ tl, S, fx }) => {
      // las losas salen volando
      tl.to('#tnS1', { x: -760, y: -300, rotate: -38, opacity: 0, duration: .7, ease: 'power3.in' }, S + .1)
      tl.to('#tnS2', { y: -520, rotate: 14, opacity: 0, duration: .7, ease: 'power3.in' }, S + .18)
      tl.to('#tnS3', { x: 760, y: -300, rotate: 38, opacity: 0, duration: .7, ease: 'power3.in' }, S + .26)
      fx('whoosh', S + .1, .6)
      // onda de choque
      tl.fromTo('#tnRing', { opacity: .9, scale: .2 },
        { opacity: 0, scale: 5, duration: .9, ease: 'power2.out', immediateRender: false }, S + .55)
      tl.fromTo('#tnName', { scale: 2.4, opacity: 0, letterSpacing: '60px' },
        { scale: 1, opacity: 1, letterSpacing: '-4px', duration: .6, ease: 'power4.out' }, S + .6)
      fx('ding', S + .6, .65)
    }
  },

  // 4 · LA toma: la wallet se parte en cuatro chorros
  split: {
    html: `<div class="orb" id="spOrb" style="left:865px;top:300px">$</div>
      <div id="spP"></div>
      <div class="jar" id="sj1" style="left:440px;top:420px"><div class="fill" style="background:linear-gradient(#7FE7DC,#14B8C4)"></div><div class="lab" style="color:#9FEDE4">Nómina</div></div>
      <div class="jar" id="sj2" style="left:730px;top:420px"><div class="fill" style="background:linear-gradient(#FFD08A,#F0A526)"></div><div class="lab" style="color:#FFCF85">IVA</div></div>
      <div class="jar" id="sj3" style="left:1020px;top:420px"><div class="fill" style="background:linear-gradient(#7FF0C6,#1FC98A)"></div><div class="lab" style="color:#8BF0CB">Reserva</div></div>
      <div class="jar" id="sj4" style="left:1310px;top:420px"><div class="fill" style="background:linear-gradient(#C9D6E2,#8FA4B8)"></div><div class="lab" style="color:#CBD9E4">Libre</div></div>
      <div class="ring" id="spRing" style="left:815px;top:250px;width:290px;height:290px"></div>
      <div class="jlab" id="sl1" style="left:440px;top:800px;color:#9FEDE4">Nómina</div>
      <div class="jlab" id="sl2" style="left:730px;top:800px;color:#FFCF85">IVA</div>
      <div class="jlab" id="sl3" style="left:1020px;top:800px;color:#8BF0CB">Reserva</div>
      <div class="jlab" id="sl4" style="left:1310px;top:800px;color:#CBD9E4">Libre</div>`,
    anim: (k) => {
      const { tl, S, fx, lines } = k
      const t2 = at(lines, 1, S, 4.2)
      tl.fromTo('#spOrb', { y: -460, opacity: 0, scale: .5 },
        { y: 0, opacity: 1, scale: 1, duration: .8, ease: 'bounce.out' }, S + .2)
      fx('ding', S + .9, .5)
      tl.to('#spOrb', { scale: 1.07, duration: .9, yoyo: true, repeat: 2, ease: 'sine.inOut' }, S + 1.0)
        ;['#sj1', '#sj2', '#sj3', '#sj4'].forEach((j, i) => {
          tl.fromTo(j, { y: 110, opacity: 0 }, { y: 0, opacity: 1, duration: .5, ease: 'back.out(1.5)' }, S + 1.3 + i * .12)
          tl.fromTo('#sl' + (i + 1), { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: .4 }, S + 1.45 + i * .12)
        })
      // el reparto
      tl.to('#spOrb', { scale: 1.3, duration: .2, ease: 'power2.in' }, t2 - .25)
      tl.to('#spOrb', { scale: 0, opacity: 0, duration: .25, ease: 'power3.in' }, t2 - .05)
      tl.fromTo('#spRing', { opacity: .95, scale: .3 },
        { opacity: 0, scale: 4.4, duration: .85, ease: 'power2.out', immediateRender: false }, t2 - .05)
      fx('whoosh', t2 - .05, .65)
      const dest = [[505, 48, '%'], [795, 19, '%'], [1085, 20, '%'], [1375, 13, '%']]
      const alturas = ['76%', '42%', '46%', '28%']
      const cols = ['linear-gradient(145deg,#8FF3E6,#14B8C4)', 'linear-gradient(145deg,#FFE0A8,#F0A526)',
        'linear-gradient(145deg,#A7F5D4,#1FC98A)', 'linear-gradient(145deg,#E2EAF2,#8FA4B8)']
      dest.forEach((d, i) => {
        stream(k, '#spP', 960, 400, d[0], 580, t2 + .1 + i * .1, 7, cols[i])
        tl.to(`#sj${i + 1} .fill`, { height: alturas[i], duration: .9, ease: 'power2.out' }, t2 + .75 + i * .1)
        tl.to(`#sj${i + 1}`, { boxShadow: '0 0 0 3px rgba(45,212,191,.7)', duration: .3 }, t2 + .75 + i * .1)
      })
    }
  },

  // 5 · el agente propone y tú apruebas
  agent: {
    html: `<div class="msg" id="agMsg" style="left:360px;top:400px">
        <div class="ttl">Reparto · ahora</div>
        <div class="row" id="ag0"><span>Entraron</span><b>$5.000.000</b></div>
        <div class="row" id="ag1"><span>Nómina · 5 personas</span><b>$2.400.000</b></div>
        <div class="row" id="ag2"><span>IVA</span><b>$950.000</b></div>
        <div class="row" id="ag3"><span>Reserva</span><b>$1.000.000</b></div>
        <div class="row" id="ag4"><span>Libre</span><b>$650.000</b></div></div>
      <div class="okbtn" id="agOk" style="left:1130px;top:560px">Aprobar</div>
      <div class="ring" id="agRing" style="left:1130px;top:560px;width:320px;height:92px;border-radius:18px"></div>`,
    anim: ({ tl, S, fx, lines }) => {
      const t2 = at(lines, 1, S, 5.2)
      tl.fromTo('#agMsg', { x: -260, opacity: 0 }, { x: 0, opacity: 1, duration: .55, ease: 'power3.out' }, S - .1)
      fx('whoosh', S - .1, .35)
        ;[0, 1, 2, 3, 4].forEach((i) => {
          tl.fromTo('#ag' + i, { opacity: 0, x: -26 }, { opacity: 1, x: 0, duration: .3 }, S + .45 + i * .42)
          fx('click', S + .45 + i * .42, .26)
        })
      tl.fromTo('#agOk', { scale: .5, opacity: 0 },
        { scale: 1, opacity: 1, duration: .45, ease: 'back.out(2.2)' }, t2 - .3)
      tl.to('#agOk', { scale: .9, duration: .12, yoyo: true, repeat: 1 }, t2 + .9)
      fx('ding', t2 + .95, .6)
      tl.fromTo('#agRing', { opacity: .9, scale: 1 },
        { opacity: 0, scale: 1.9, duration: .7, ease: 'power2.out', immediateRender: false }, t2 + .95)
      tl.to('#agMsg', { borderColor: 'var(--green_bright)', duration: .4 }, t2 + 1.0)
    }
  },

  // 6 · lo que no sale todavía, rinde
  yield: {
    html: `<div class="jar" id="ydJar" style="left:700px;top:400px"><div class="fill" style="height:46%;background:linear-gradient(#7FF0C6,#1FC98A)"></div><div class="lab" style="color:#8BF0CB">Reserva</div></div>
      <svg id="ydArrow" viewBox="0 0 120 200" style="position:absolute;left:960px;top:400px;width:150px;height:250px">
        <path id="ydUp" d="M60 190 L60 30" stroke="#1FC98A" stroke-width="13" stroke-linecap="round"
          fill="none" stroke-dasharray="180" stroke-dashoffset="180"/>
        <path id="ydTip" d="M24 62 L60 24 L96 62" stroke="#1FC98A" stroke-width="13" stroke-linecap="round"
          stroke-linejoin="round" fill="none" opacity="0"/></svg>
      <div class="pct" id="ydPct" style="left:1130px;top:470px">0,0 %</div>
      <div id="ydSpark"></div>`,
    anim: ({ tl, S, fx, el, rnd, $ }) => {
      tl.fromTo('#ydJar', { y: 90, opacity: 0 }, { y: 0, opacity: 1, duration: .5, ease: 'back.out(1.5)' }, S)
      tl.to('#ydUp', { strokeDashoffset: 0, duration: .8, ease: 'power2.out' }, S + .5)
      tl.to('#ydTip', { opacity: 1, duration: .25 }, S + 1.2)
      fx('whoosh', S + .5, .4)
      const n = { v: 0 }
      tl.fromTo('#ydPct', { opacity: 0, scale: .6 }, { opacity: 1, scale: 1, duration: .4, ease: 'back.out(2)' }, S + 1.1)
      tl.to(n, {
        v: 8.4, duration: 1.8, ease: 'power1.out',
        onUpdate: () => { $('#ydPct').textContent = n.v.toFixed(1).replace('.', ',') + ' %' }
      }, S + 1.3)
      tl.to('#ydJar .fill', { height: '68%', duration: 1.8, ease: 'power1.out' }, S + 1.3)
      for (let i = 0; i < 10; i++) {
        const s = el('coin', '#ydSpark', {
          left: 735 + rnd() * 110 + 'px', top: '640px', width: '26px', height: '26px', fontSize: '13px'
        }, '$')
        const t = S + 1.4 + i * .13
        tl.set(s, { opacity: 0 }, 0)
        tl.to(s, { opacity: 1, duration: .12 }, t)
        tl.to(s, { top: 390 + rnd() * 60, duration: .9, ease: 'power1.out' }, t)
        tl.to(s, { opacity: 0, duration: .3 }, t + .6)
      }
      fx('ding', S + 3.0, .45)
    }
  },

  // 7 · cada uno cobra en su moneda
  pay: {
    html: `<div class="card3" id="pc1" style="left:360px;top:470px"><div class="p">Ana · Medellín</div><div class="t">COLt</div><div class="a">1.200.000</div></div>
      <div class="card3" id="pc2" style="left:795px;top:470px"><div class="p">Caro · Córdoba</div><div class="t">ARGt</div><div class="a">480.000</div></div>
      <div class="card3" id="pc3" style="left:1230px;top:470px"><div class="p">Luis · Puebla</div><div class="t">MEXt</div><div class="a">22.000</div></div>
      <div class="flag" id="pf1" style="left:360px;top:415px"><i style="background:#FCD116;flex:2"></i><i style="background:#003893"></i><i style="background:#CE1126"></i></div>
      <div class="flag" id="pf2" style="left:795px;top:415px"><i style="background:#74ACDF"></i><i style="background:#fff"></i><i style="background:#74ACDF"></i></div>
      <div class="flag" id="pf3" style="left:1230px;top:415px"><i style="background:#006847"></i><i style="background:#fff"></i><i style="background:#CE1126"></i></div>
      <div id="pyP"></div>
      <div class="chip g" id="pyNoBank" style="left:760px;top:760px;opacity:0">sin pasar por un banco</div>`,
    anim: (k) => {
      const { tl, S, fx, lines } = k
      const t2 = at(lines, 1, S, 3.4)
        ;[1, 2, 3].forEach((i) => {
          tl.fromTo('#pc' + i, { rotationY: -85, opacity: 0, transformPerspective: 1300, scale: .85 },
            { rotationY: 0, opacity: 1, scale: 1, duration: .6, ease: 'back.out(1.5)' }, S + .1 + (i - 1) * .3)
          tl.fromTo('#pf' + i, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: .3 }, S + .5 + (i - 1) * .3)
          fx('ding', S + .1 + (i - 1) * .3, .33)
          stream(k, '#pyP', 960, 320, 360 + (i - 1) * 435 + 130, 530, S + 1.5 + (i - 1) * .28, 5)
        })
      tl.fromTo('#pyNoBank', { opacity: 0, scale: .6 },
        { opacity: 1, scale: 1, duration: .45, ease: 'back.out(2.4)' }, t2 + .9)
      fx('pop', t2 + .9, .4)
    }
  },

  // 8 · nadie se registra para ver su plata
  nofric: {
    html: `<div class="form" id="nfForm" style="left:330px;top:420px">
        <div class="ttl2">Crear cuenta</div><div class="f"></div><div class="f"></div><div class="f"></div><div class="f"></div></div>
      <div class="strike" id="nfX" style="left:310px;top:580px;width:0"></div>
      <div class="card3" id="nfBal" style="left:1030px;top:460px;width:440px;height:245px;opacity:0">
        <div class="p">Ana ve su saldo</div><div class="t">$1.200.000</div><div class="a">listo para retirar</div></div>`,
    anim: ({ tl, S, fx }) => {
      tl.fromTo('#nfForm', { y: 70, opacity: 0 }, { y: 0, opacity: 1, duration: .5 }, S)
      tl.to('#nfX', { width: 500, duration: .4, ease: 'power3.in' }, S + 1.0)
      fx('click', S + 1.0, .6)
      tl.to('#nfForm', { opacity: .18, scale: .92, duration: .5 }, S + 1.4)
      tl.to('#nfX', { opacity: .25, duration: .5 }, S + 1.4)
      tl.to('#nfBal', { opacity: 1, duration: .5, ease: 'back.out(1.6)' }, S + 1.8)
      tl.fromTo('#nfBal', { x: 120, scale: .85 }, { x: 0, scale: 1, duration: .55, ease: 'back.out(1.6)' }, S + 1.8)
      fx('ding', S + 1.8, .55)
    }
  },

  // 9 · cada retiro es una cuenta nueva para belo
  belo: {
    html: `<div id="blA"></div>
      <div id="blWord" style="position:absolute;left:0;right:0;top:700px;text-align:center;
        font-size:96px;font-weight:900;color:#fff;letter-spacing:-3px;
        text-shadow:0 0 70px rgba(45,212,191,.8)">belo</div>`,
    anim: ({ tl, S, fx, el }) => {
      for (let i = 0; i < 5; i++) {
        const a = el('acct', '#blA', { left: 490 + i * 195 + 'px', top: '430px' }, 'belo')
        tl.fromTo(a, { y: -230, opacity: 0, scale: .4, rotate: -14 },
          { y: 0, opacity: 1, scale: 1, rotate: 0, duration: .55, ease: 'back.out(2)' }, S + .3 + i * .24)
        fx('pop', S + .3 + i * .24, .32)
      }
      tl.fromTo('#blWord', { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .5 }, S + 1.5)
      tl.to('#blWord', { scale: 1.09, duration: .3, yoyo: true, repeat: 1 }, S + 2.0)
      fx('ding', S + 2.0, .55)
    }
  }
  // «outro» lo pone la plantilla: logo de codelab + tagline del script.json
}
