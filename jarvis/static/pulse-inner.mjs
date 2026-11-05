/*
BorderBeam styles and pulse driver adapted from Libraries.dev.
Source https://github.com/Jakubantalik/Libraries.dev/tree/main/packages/border-beam
Modifications: Jarvis violet/cyan/green palette, standalone HTML integration, animation durations.
MIT License
Copyright (c) 2026 Jakub Antalik
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const instances = new Set               ();
let rafId                = null;
let lastFrame = 0;

// ~30 fps. Subtract a small slack so a frame that lands a hair early still runs.
const FRAME_INTERVAL = 1000 / 30 - 2;

const TWO_PI = Math.PI * 2;

function now()         {
  return typeof performance !== 'undefined' ? performance.now() : Date.now();
}

/** Cosine ease-in-out factor in [0, 1]: 0 at phase 0/1, 1 at phase 0.5. */
function pingPong(phase        )         {
  return (1 - Math.cos(TWO_PI * phase)) / 2;
}

function frame(ts        )       {
  rafId = requestAnimationFrame(frame);

  if (ts - lastFrame < FRAME_INTERVAL) return;
  lastFrame = ts;

  const tSec = ts / 1000;

  instances.forEach(({ el, config }) => {
    for (const osc of config.oscillators) {
      // Match CSS animation-delay semantics: a positive delay starts later.
      const phase = (tSec - osc.delay) / osc.period;
      const value = osc.a + (osc.b - osc.a) * pingPong(phase);
      el.style.setProperty(
        osc.prop,
        osc.unit === 'px' ? `${value.toFixed(2)}px` : value.toFixed(4)
      );
    }

    if (config.hue) {
      const { prop, range, period, continuous } = config.hue;
      // `continuous` rotates a full circle (0→range, looping) so every color
      // sweeps through every edge; otherwise drift between -range and +range.
      const value = continuous
        ? ((tSec / period) % 1) * range
        : -range + 2 * range * pingPong(tSec / period);
      el.style.setProperty(prop, `${value.toFixed(2)}deg`);
    }
  });
}

function startLoop()       {
  if (rafId == null) {
    lastFrame = 0;
    rafId = requestAnimationFrame(frame);
  }
}

function stopLoopIfIdle()       {
  if (instances.size === 0 && rafId != null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
}

/**
 * Register an element to be driven by the shared pulse loop.
 *
 * @returns a cleanup function that unregisters the instance (and stops the
 *          shared loop once no instances remain).
 */
function registerPulseInstance(
  el             ,
  config                   
)             {
  const instance                = { el, config };
  instances.add(instance);
  startLoop();

  return () => {
    instances.delete(instance);
    stopLoopIfIdle();
  };
}

    const pulseElement = document.querySelector('[data-beam="jarvis-pulse"]');
    const pulseConfig = {"oscillators":[{"prop":"--bw1-jarvis-pulse","a":0.72,"b":1.308,"period":4.069565217391305,"delay":0,"unit":""},{"prop":"--bh1-jarvis-pulse","a":1.252,"b":0.762,"period":5.697391304347827,"delay":0,"unit":""},{"prop":"--bx1-jarvis-pulse","a":-33,"b":29.7,"period":5.286956521739131,"delay":0,"unit":"px"},{"prop":"--by1-jarvis-pulse","a":18.150000000000002,"b":-23.099999999999998,"period":5.286956521739131,"delay":0,"unit":"px"},{"prop":"--bw2-jarvis-pulse","a":1.28,"b":0.762,"period":4.9739130434782615,"delay":0,"unit":""},{"prop":"--bh2-jarvis-pulse","a":0.776,"b":1.294,"period":3.6626086956521746,"delay":0,"unit":""},{"prop":"--bx2-jarvis-pulse","a":26.400000000000002,"b":-29.7,"period":6.212173913043478,"delay":0,"unit":"px"},{"prop":"--by2-jarvis-pulse","a":-33,"b":21.45,"period":6.212173913043478,"delay":0,"unit":"px"},{"prop":"--bw3-jarvis-pulse","a":0.832,"b":1.322,"period":4.431304347826088,"delay":0,"unit":""},{"prop":"--bh3-jarvis-pulse","a":1.21,"b":0.72,"period":6.330434782608696,"delay":0,"unit":""},{"prop":"--bx3-jarvis-pulse","a":-19.8,"b":33,"period":4.791304347826087,"delay":0,"unit":"px"},{"prop":"--by3-jarvis-pulse","a":-28.05,"b":14.85,"period":4.791304347826087,"delay":0,"unit":"px"},{"prop":"--bgh-jarvis-pulse","a":0.6599999999999999,"b":1.34,"period":4.173913043478261,"delay":0,"unit":""},{"prop":"--bop-tl-jarvis-pulse","a":0.52,"b":1,"period":3.3043478260869565,"delay":0,"unit":""},{"prop":"--bop-tr-jarvis-pulse","a":0.52,"b":1,"period":4.361739130434783,"delay":0.9252173913043479,"unit":""},{"prop":"--bop-bl-jarvis-pulse","a":0.52,"b":1,"period":2.7756521739130435,"delay":1.8173913043478263,"unit":""},{"prop":"--bop-br-jarvis-pulse","a":0.52,"b":1,"period":5.2208695652173915,"delay":2.742608695652174,"unit":""}],"hue":null};
    for (const osc of pulseConfig.oscillators) pulseElement.style.setProperty(osc.prop, String((osc.a + osc.b) / 2) + osc.unit);
    let unregisterPulse;
    let pulseVisible = false;
    function syncPulse() {
      unregisterPulse?.();
      unregisterPulse = undefined;
      if (pulseVisible && !document.hidden && !reducedMotion.matches) unregisterPulse = registerPulseInstance(pulseElement, pulseConfig);
    }
    new IntersectionObserver(([entry]) => { pulseVisible = entry.isIntersecting; syncPulse(); }).observe(pulseElement);
    document.addEventListener('visibilitychange', syncPulse);
    reducedMotion.addEventListener('change', syncPulse);
