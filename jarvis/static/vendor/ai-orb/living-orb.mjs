export const ORB_PHASES = {
  idle: "Au repos", voice: "Voix", thinking: "Réflexion",
  searching: "Recherche", working: "Travail", error: "Erreur",
};

const violet = "#7c3aed";
const cyan = "#22d3ee";
const green = "#34d399";
const TAU = Math.PI * 2;
const looks = {
  idle: { color: [violet, "#7788ff", "#c3aaff"], speed: .24, folds: .34, span: .42, rays: 0, sparks: .18, interior: .85, belt: 0 },
  voice: { color: [cyan, green, "#cefbff"], speed: .65, folds: .23, span: .19, rays: 0, sparks: .23, interior: .23, belt: 0 },
  thinking: { color: [violet, "#6694ff", "#e0bcff"], speed: .83, folds: .83, span: .76, rays: .1, sparks: .80, interior: 1, belt: 0 },
  searching: { color: [cyan, green, "#9dfaff"], speed: .74, folds: .30, span: .62, rays: 1, sparks: .62, interior: .57, belt: 0 },
  working: { color: [violet, "#d089ff", "#ff9b59"], speed: .98, folds: .56, span: .38, rays: 0, sparks: .38, interior: .95, belt: 1 },
  error: { color: ["#b9151c", "#c63773", "#ff9177"], speed: .24, folds: .34, span: .42, rays: 0, sparks: .18, interior: .85, belt: 0 },
};
const refinements = {
  idle: { speed: .13, folds: .14, interior: .10, sparks: .04 },
  thinking: { speed: 1.02, folds: .92, rays: 0, focus: 1 },
  searching: { sweep: 1 },
  working: { speed: 1.28, folds: .68, sparks: .56, workPulse: 1 },
};
const phaseAccents = {
  thinking: { focus: 0, iris: 1, interior: .64, sparks: .06 },
  working: { belt: 0, workPulse: 0, assembly: 1, interior: .12, sparks: .22 },
};
const finishingTouches = {
  idle: { speed: .27, folds: .25, interior: .26, sparks: .09 },
  thinking: { focus: 0, iris: 0, interior: 1, sparks: .80, speed: 1.13, span: .82 },
  working: { smoke: 1 },
};
const blendedWork = { assembly: .48, interior: .95, span: .72, workPulse: .88 };
const motionKeys = ["speed", "folds", "span", "rays", "sparks", "interior", "belt", "focus", "sweep", "workPulse", "iris", "assembly", "smoke"];
const ember = [255, 61, 88];
const errorBounce = [0, -3.5, 3, -2.2, 1.5, -.95, .5, 0].map((x, index) => ({
  transform: `translateX(${x}%)`,
  offset: [0, 4, 9, 14, 19, 24, 29, 34][index] / 34,
  easing: "ease-in-out",
}));
const errorCrack = [[-.26, -.76], [-.12, -.47], [-.22, -.29], [.02, -.09], [-.04, .12], [.17, .25], [.12, .46], [.33, .68]];
const errorBranch = [[.02, -.09], [.22, -.18], [.37, -.12], [.52, -.25]];

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [n >> 16, (n >> 8) & 255, n & 255];
}

const colors = Object.fromEntries(Object.entries(looks).map(([key, look]) => [key, look.color.map(rgb)]));
const rgba = (color, alpha) => `rgba(${color.map(Math.round).join(",")},${alpha})`;
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
const fraction = n => n - Math.floor(n);

// Each filament is a moving strip on a sphere. Its near and far sides are
// drawn separately so strands disappear into the material as it turns.
function point(angle, latitude, tilt, radius) {
  const x = Math.cos(angle) * Math.cos(latitude);
  const y = Math.sin(latitude);
  const z = Math.sin(angle) * Math.cos(latitude);
  return {
    x: radius * (x * Math.cos(tilt) - y * Math.sin(tilt)),
    y: radius * (x * Math.sin(tilt) + y * Math.cos(tilt)),
    z,
  };
}

export class LivingOrb {
  constructor(canvas, getLevel = () => 0, { revision = 15, loopErrorBounce = false } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.supported = Boolean(this.ctx);
    this.getLevel = getLevel;
    this.revision = revision;
    this.loopErrorBounce = loopErrorBounce;
    this.phase = "idle";
    this.look = {
      focus: 0, sweep: 0, workPulse: 0, iris: 0, assembly: 0, smoke: 0, ...looks.idle,
      ...(revision >= 11 && revision < 15 ? refinements.idle : {}),
      ...(revision >= 13 && revision < 15 ? finishingTouches.idle : {}),
      color: colors.idle.map(c => [...c]),
    };
    this.motion = matchMedia("(prefers-reduced-motion: reduce)");
    this.clock = 0;
    this.flow = 0;
    this.level = 0;
  }

  update({ state, restartError = false }) {
    const next = Object.hasOwn(looks, state) && (state !== "error" || this.revision >= 16) ? state : "idle";
    if (next === this.phase && !(next === "error" && restartError)) return;
    this.bounce?.cancel();
    this.phase = next;
    if (next === "error") {
      this.errorStarted = this.clock;
      if (!this.motion.matches) {
        this.bounce = this.canvas.animate?.(errorBounce, {
          duration: 680,
          iterations: this.loopErrorBounce ? Infinity : 1,
        });
      }
    }
  }

  start() {
    if (!this.ctx || this.frame) return;
    this.visible = true;
    new IntersectionObserver(([entry]) => { this.visible = entry.isIntersecting; }).observe(this.canvas);
    const tick = now => {
      const dt = Math.min((now - (this.last ?? now)) / 1000, .05);
      this.last = now;
      if (this.visible) this.draw(dt);
      this.frame = requestAnimationFrame(tick);
    };
    this.frame = requestAnimationFrame(tick);
  }

  draw(dt) {
    const ctx = this.ctx;
    const { width, height } = this.canvas.getBoundingClientRect();
    if (!width || !height) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.round(width * dpr), h = Math.round(height * dpr);
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    const blend = 1 - Math.exp(-dt * 5);
    const target = looks[this.phase];
    const classicRest = this.revision >= 15 && this.phase === "idle";
    const refinement = this.revision >= 11 && !classicRest ? refinements[this.phase] : undefined;
    const phaseAccent = this.revision >= 12 ? phaseAccents[this.phase] : undefined;
    const finishing = this.revision >= 13 && !classicRest ? finishingTouches[this.phase] : undefined;
    const blendWork = this.revision >= 14 && this.phase === "working" ? blendedWork : undefined;
    for (const key of motionKeys) {
      const value = blendWork?.[key] ?? finishing?.[key] ?? phaseAccent?.[key] ?? refinement?.[key] ?? target[key] ?? 0;
      this.look[key] += (value - this.look[key]) * blend;
    }
    const errorTime = this.phase === "error" ? this.clock - this.errorStarted : null;
    const breathing = errorTime === null || this.motion.matches ? 1 : .9 + .1 * Math.cos(errorTime * 2);
    this.look.color.forEach((color, index) => {
      color.forEach((channel, i) => { color[i] += (colors[this.phase][index][i] * breathing - channel) * blend; });
    });
    const level = this.phase === "voice" ? clamp(this.getLevel() || 0, 0, 1) : 0;
    this.level += (level - this.level) * (1 - Math.exp(-dt * 12));
    if (!this.motion.matches) {
      this.clock += dt;
      this.flow += dt * (this.look.speed + this.level * .9);
    }
    const scale = Math.min(w, h) * .34;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.translate(w / 2, h / 2);
    ctx.scale(scale, scale);
    const radius = .94 + Math.sin(this.clock * 1.65) * .015 + this.level * .085;
    const [base, accent, light] = this.look.color;
    this.halo(0, 0, radius * 1.45, base, .26);
    this.halo(-.12, .06, radius, accent, .16);
    const body = ctx.createRadialGradient(-.29, -.37, .05, 0, 0, radius);
    body.addColorStop(0, "#070b1e");
    body.addColorStop(.64, "#040819");
    body.addColorStop(.89, rgba(base, .24));
    body.addColorStop(1, rgba(accent, .08));
    ctx.fillStyle = body;
    ctx.beginPath();
    ctx.arc(0, 0, radius, 0, TAU);
    ctx.fill();

    ctx.globalCompositeOperation = "lighter";
    this.scan(radius, accent);
    if (errorTime !== null) this.drawErrorWave(radius, errorTime);
    this.membrane(radius);
    for (const front of [false, true]) {
      for (let i = 0; i < 8; i++) this.ribbon(i, radius, front);
    }
    this.halo(-.16, .08, .64, base, .12 + this.look.folds * .13);
    this.halo(-.12, -.02, .25, light, Math.max(0, this.look.folds - .5) * .7);
    this.converge(radius, light);
    this.foldVeils(radius, base, light);
    this.smokeBehindBands(radius, base, accent);
    this.assemble(radius, base, light);
    this.particles(radius, light);
    if (errorTime !== null) this.drawErrorFissure(errorTime);
    ctx.globalCompositeOperation = "source-over";
  }

  drawErrorWave(radius, time) {
    const position = this.motion.matches ? .42 : (time % 3.5) / 1.9;
    if (position >= 1) return;
    const y = (position * 2 - 1) * radius;
    const width = Math.sqrt(radius ** 2 - y ** 2);
    const strength = Math.sin(position * Math.PI);
    const ctx = this.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.arc(0, 0, radius, 0, TAU);
    ctx.clip();
    const wave = ctx.createLinearGradient(0, y - .12, 0, y + .12);
    wave.addColorStop(0, "transparent");
    wave.addColorStop(.5, rgba([255, 84, 64], strength * .25));
    wave.addColorStop(1, "transparent");
    ctx.fillStyle = wave;
    ctx.fillRect(-width, y - .12, width * 2, .24);
    ctx.strokeStyle = rgba([255, 162, 133], strength * .67);
    ctx.lineWidth = .008;
    ctx.beginPath();
    ctx.ellipse(0, y, Math.max(.01, width), .09 * width, -.09, 0, TAU);
    ctx.stroke();
    ctx.restore();
  }

  drawErrorFissure(time) {
    const reveal = this.motion.matches ? 1 : clamp((time - .2) / .8, 0, 1);
    const ctx = this.ctx;
    ctx.save();
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    for (const [points, progress, opacity] of [[errorCrack, reveal, 1], [errorBranch, clamp((reveal - .5) * 2, 0, 1), .46]]) {
      if (!progress) continue;
      const length = progress * (points.length - 1);
      ctx.beginPath();
      ctx.moveTo(...points[0]);
      for (let i = 1; i <= Math.ceil(length); i++) {
        const [x, y] = points[i - 1];
        const part = clamp(length - i + 1, 0, 1);
        ctx.lineTo(x + (points[i][0] - x) * part, y + (points[i][1] - y) * part);
      }
      const alpha = opacity * (.68 + .12 * Math.cos(time * 1.8));
      ctx.strokeStyle = rgba([255, 34, 75], alpha * .28);
      ctx.lineWidth = .05;
      ctx.stroke();
      ctx.strokeStyle = rgba([255, 148, 122], alpha);
      ctx.lineWidth = .009;
      ctx.stroke();
    }
    ctx.restore();
  }

  smokeBehindBands(radius, base, accent) {
    const amount = this.look.smoke;
    if (amount < .01) return;
    const ctx = this.ctx;
    const flow = this.flow;
    ctx.save();
    ctx.filter = `blur(${ctx.getTransform().a * .027}px)`;
    for (let i = 0; i < 7; i++) {
      const phase = flow * (.48 + i * .033) + i * 2.39996;
      const angle = phase * .37 + i * .89;
      const reach = radius * (1 + .16 * Math.sin(phase));
      const ribbon = ctx.createLinearGradient(-reach, 0, reach, 0);
      const tint = i % 3 ? base : accent;
      const opacity = amount * (.17 + .12 * Math.sin(phase + i));
      ribbon.addColorStop(0, rgba(tint, 0));
      ribbon.addColorStop(.32, rgba(tint, opacity));
      ribbon.addColorStop(.66, rgba(tint, opacity * .70));
      ribbon.addColorStop(1, rgba(tint, 0));
      ctx.save();
      ctx.rotate(angle);
      ctx.beginPath();
      ctx.moveTo(-reach, radius * .19);
      ctx.bezierCurveTo(-reach * .45, radius * (.92 + .21 * Math.sin(phase)),
        reach * .38, radius * (-.45 + .27 * Math.cos(phase)), reach, radius * .26);
      ctx.strokeStyle = ribbon;
      ctx.lineWidth = radius * (.11 + .045 * Math.sin(phase - 1));
      ctx.stroke();
      ctx.restore();
    }
    ctx.restore();
  }

  foldVeils(radius, base, light) {
    const amount = this.look.iris;
    if (amount < .01) return;
    const ctx = this.ctx;
    const open = .5 + .5 * Math.sin(this.flow * 2.4);
    for (let i = 0; i < 5; i++) {
      ctx.save();
      ctx.rotate(i * TAU / 5 + this.flow * .23);
      ctx.scale(radius, radius);
      const tip = .18 + open * .20;
      const veil = ctx.createLinearGradient(-.22, -.52, .84, .44);
      veil.addColorStop(0, rgba(base, 0));
      veil.addColorStop(.55, rgba(base, amount * .36));
      veil.addColorStop(.8, rgba(light, amount * .23));
      veil.addColorStop(1, rgba(base, 0));
      ctx.beginPath();
      ctx.moveTo(tip, .06);
      ctx.bezierCurveTo(.32, -.24 - open * .12, .66, -.65, .89, -.18);
      ctx.bezierCurveTo(.75, .18, .48, .39, tip, .06);
      ctx.fillStyle = veil;
      ctx.fill();
      ctx.strokeStyle = veil;
      ctx.lineWidth = .023;
      ctx.stroke();
      ctx.restore();
    }
    this.halo(0, 0, radius * .52, base, amount * (.11 + .16 * open));
  }

  assemble(radius, violet, amber) {
    const amount = this.look.assembly;
    if (amount < .01) return;
    const ctx = this.ctx;
    const cell = TAU / 10;
    const roll = this.revision >= 13 ? this.flow : 0;
    const tilt = -.31 + Math.sin(this.flow * .63) * .19 + roll * .47;
    for (let row = 0; row < 6; row++) {
      const cycle = this.flow * .95 + row * .24;
      const phase = fraction(cycle);
      const snap = clamp((phase - .37) / .35, 0, 1);
      const eased = snap * snap * (3 - 2 * snap);
      const turn = (Math.floor(cycle) + eased) * (row % 2 ? -1 : 1);
      const position = turn + row * .27 + roll * .28;
      const shift = fraction(position) * cell;
      const moving = Math.sin(Math.PI * eased);
      const low = -1.34 + row * .447 + .022;
      const high = low + .40;
      const shell = radius * (1 + moving * .052);
      for (let column = -1; column <= 4; column++) {
        const from = Math.max(0, shift + column * cell + .028);
        const to = Math.min(Math.PI, shift + (column + 1) * cell - .028);
        if (to <= from) continue;
        const face = Math.sin((from + to) / 2);
        const heat = .5 + .5 * Math.cos((column + row * 2 - Math.floor(position)) * TAU * .3);
        const tint = heat > .66 ? ember : heat > .32 ? amber : violet;
        ctx.beginPath();
        for (let i = 0; i <= 16; i++) {
          const angle = from + (to - from) * i / 16;
          const p = point(angle, low, tilt, shell);
          if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
        }
        for (let i = 16; i >= 0; i--) {
          const angle = from + (to - from) * i / 16;
          const p = point(angle, high, tilt, shell);
          ctx.lineTo(p.x, p.y);
        }
        ctx.closePath();
        ctx.fillStyle = rgba(tint, amount * face * (.10 + moving * .16));
        ctx.fill();
        ctx.lineWidth = .010 + moving * .013;
        ctx.strokeStyle = rgba(tint, amount * face * (.49 + moving * .50));
        ctx.stroke();
      }
    }
  }

  membrane(radius) {
    const ctx = this.ctx;
    const [base, accent, light] = this.look.color;
    for (let strand = 0; strand < 3; strand++) {
      const phase = this.flow * (1.3 + .23 * strand);
      ctx.beginPath();
      for (let i = 0; i <= 144; i++) {
        const angle = i / 144 * TAU;
        const fold = Math.sin(angle * 3 + phase + strand * 1.6);
        const ripple = Math.sin(angle * 8 - phase * 1.9 + strand);
        const r = radius * (.97 - strand * .047 + fold * (.025 + this.look.folds * .039)
          + ripple * (.009 + this.level * .037));
        const x = Math.cos(angle) * r, y = Math.sin(angle) * r;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
      const color = ctx.createLinearGradient(-radius, -radius, radius, radius);
      color.addColorStop(0, rgba(light, .08));
      color.addColorStop(.24, rgba(accent, .78));
      color.addColorStop(.50, rgba(base, .30));
      color.addColorStop(.74, rgba(light, .88));
      color.addColorStop(1, rgba(accent, .12));
      ctx.strokeStyle = rgba(strand === 1 ? accent : base, .13);
      ctx.lineWidth = .065 + this.level * .05;
      ctx.stroke();
      ctx.strokeStyle = color;
      ctx.lineWidth = .007 + this.level * .006;
      ctx.stroke();
    }
  }

  halo(x, y, radius, color, opacity) {
    const ctx = this.ctx;
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius);
    gradient.addColorStop(0, rgba(color, opacity));
    gradient.addColorStop(.48, rgba(color, opacity * .32));
    gradient.addColorStop(1, rgba(color, 0));
    ctx.fillStyle = gradient;
    ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  }

  ribbon(index, radius, front) {
    const ctx = this.ctx;
    const { span, folds, color, belt, interior } = this.look;
    const tilt = ((index - 3.5) * span * .66 + Math.sin(this.flow * .31 + index) * .25) * (1 - belt * .8);
    const offset = (index / 7 - .5) * span * 1.55 * (1 - belt * .6) + belt * (.13 + .25 * index / 7);
    const colorIndex = index < 4 ? index % 2 : 1 + index % 2;
    const tint = color[colorIndex];
    const halfWidth = .025 + folds * .04 + this.level * .06;
    const samples = [];
    for (let i = 0; i <= 104; i++) {
      const angle = i / 104 * TAU;
      const wave = Math.sin(angle * 2 + index * 1.41 + this.flow * (1.1 + index * .08));
      const fine = Math.sin(angle * 5 - this.flow * 1.7 + index * .82);
      const latitude = offset + wave * folds * .52 + fine * (.046 + this.level * .15);
      const shell = radius * (.93 + index * .012 + wave * .035 + this.level * fine * .035);
      const edge = halfWidth * (.64 + .36 * Math.sin(angle * 3 + index + this.flow));
      samples.push([
        point(angle, latitude - edge, tilt, shell),
        point(angle, latitude + edge, tilt, shell),
      ]);
    }
    const brush = ctx.createLinearGradient(-radius, -radius * .6, radius, radius * .7);
    brush.addColorStop(0, rgba(tint, .04));
    brush.addColorStop(.3, rgba(tint, front ? .38 : .13));
    brush.addColorStop(.66, rgba(tint, front ? .14 : .055));
    brush.addColorStop(1, rgba(tint, front ? .39 : .12));
    const side = front ? samples.slice(0, 53) : samples.slice(52);
    if (this.phase === "error") {
      const time = this.motion.matches ? .55 : this.clock - this.errorStarted;
      const gap = Math.max(0, Math.sin(time * 3.4 - index * .85)) ** 5;
      ctx.save();
      ctx.rotate(Math.sin(time * 2.6 + index) * .15 * gap);
      ctx.globalAlpha = interior * (1 - gap * .94);
    } else {
      ctx.globalAlpha = interior;
    }
    ctx.beginPath();
    side.forEach(([p], i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y));
    for (let i = side.length - 1; i >= 0; i--) ctx.lineTo(side[i][1].x, side[i][1].y);
    ctx.closePath();
    ctx.fillStyle = brush;
    ctx.fill();
    ctx.beginPath();
    side.forEach(([p], i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y));
    ctx.strokeStyle = rgba(tint, front ? .24 : .095);
    ctx.lineWidth = .028 + this.level * .018;
    ctx.stroke();
    ctx.strokeStyle = brush;
    ctx.lineWidth = .008;
    ctx.stroke();
    const carriesPulse = this.revision >= 14 ? index % 2 === 1 : index >= 4;
    if (front && carriesPulse && this.look.workPulse > .015) {
      const head = Math.floor(fraction(this.flow * .33 + index * .23) * side.length);
      const energy = this.look.workPulse * Math.sin(Math.PI * head / (side.length - 1));
      const trail = side.slice(Math.max(0, head - 14), head + 1);
      ctx.beginPath();
      trail.forEach(([p], i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y));
      ctx.strokeStyle = rgba(color[2], energy * .48);
      ctx.lineWidth = .031;
      ctx.stroke();
      const [spark] = side[head];
      this.halo(spark.x, spark.y, .16, color[2], energy * .95);
    }
    if (this.phase === "error") ctx.restore();
    ctx.globalAlpha = 1;
  }

  converge(radius, tint) {
    const strength = this.look.focus;
    if (strength < .01) return;
    const pulse = .5 + .5 * Math.sin(this.flow * 5.5);
    this.halo(0, 0, .47, tint, strength * (.22 + pulse * .28));
    this.halo(0, 0, .10 + pulse * .025, tint, strength * .8);
    const ctx = this.ctx;
    for (let i = 0; i < 12; i++) {
      const travel = fraction(this.flow * (.59 + i % 3 * .08) + i / 12);
      const angle = i * 2.39996 + travel * 1.7;
      const r = radius * (.84 - .77 * travel);
      const glow = strength * Math.sin(Math.PI * travel);
      const x = Math.cos(angle) * r, y = Math.sin(angle) * r;
      ctx.beginPath();
      ctx.moveTo(Math.cos(angle - .15) * (r + .12), Math.sin(angle - .15) * (r + .12));
      ctx.lineTo(x, y);
      ctx.lineWidth = .009;
      ctx.strokeStyle = rgba(tint, glow * .72);
      ctx.stroke();
      this.halo(x, y, .063, tint, glow * .72);
    }
  }

  scan(radius, tint) {
    const strength = this.look.rays;
    if (strength < .01) return;
    const ctx = this.ctx;
    for (let i = 0; i < 3; i++) {
      const turn = this.flow * .51 + i * 1.05;
      ctx.beginPath();
      ctx.ellipse(0, 0, radius * (1.09 + i * .1), radius * (.34 + i * .08), turn, 0, TAU);
      ctx.lineWidth = .009;
      ctx.strokeStyle = rgba(tint, strength * (.37 - i * .07));
      ctx.stroke();
      const angle = this.flow * (1.1 + i * .27) + i * 2;
      const x = Math.cos(angle) * radius * (1.09 + i * .1);
      const y = Math.sin(angle) * radius * (.34 + i * .08);
      this.halo(x * Math.cos(turn) - y * Math.sin(turn), x * Math.sin(turn) + y * Math.cos(turn), .14, tint, strength * .68);
    }
    this.halo(0, 0, .52, tint, strength * .38);
    if (this.look.sweep > .01) this.radar(radius, tint);
  }

  radar(radius, tint) {
    const ctx = this.ctx;
    const strength = this.look.sweep;
    const angle = this.flow * 1.5;
    const reach = radius * 1.36;
    const fan = ctx.createConicGradient(angle - .55, 0, 0);
    fan.addColorStop(0, rgba(tint, 0));
    fan.addColorStop(.086, rgba(tint, strength * .25));
    fan.addColorStop(.09, rgba(tint, 0));
    fan.addColorStop(1, rgba(tint, 0));
    ctx.beginPath();
    ctx.arc(0, 0, reach, 0, TAU);
    ctx.fillStyle = fan;
    ctx.fill();

    for (let i = 0; i < 14; i++) {
      const bearing = i * 2.39996;
      const distance = radius * (1.01 + (i % 4) * .10);
      const x = Math.cos(bearing) * distance, y = Math.sin(bearing) * distance;
      const age = fraction((angle - bearing) / TAU);
      const signal = strength * Math.exp(-age * 11);
      ctx.beginPath();
      ctx.moveTo(x * .54, y * .54);
      ctx.lineTo(x, y);
      ctx.lineWidth = .006;
      ctx.strokeStyle = rgba(tint, signal * .63);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(x, y, .008 + signal * .013, 0, TAU);
      ctx.fillStyle = rgba(tint, strength * .16 + signal * .75);
      ctx.fill();
      this.halo(x, y, .095, tint, signal * .8);
    }
  }

  particles(radius, tint) {
    const ctx = this.ctx;
    for (let i = 0; i < 124; i++) {
      const seed = fraction(Math.sin(i * 127.1 + 1) * 43758.5453);
      const angle = i * 2.39996 + this.flow * (.08 + seed * .15);
      const distance = radius * (.25 + seed * .99);
      const alpha = this.look.sparks * (.25 + .75 * Math.pow(.5 + .5 * Math.sin(this.clock * 2 + i), 2));
      ctx.fillStyle = rgba(tint, alpha);
      ctx.beginPath();
      ctx.arc(Math.cos(angle) * distance, Math.sin(angle) * distance, .0025 + seed * .0045, 0, TAU);
      ctx.fill();
    }
  }
}
