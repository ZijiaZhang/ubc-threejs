import { strength } from './wind.js';
// Campus coordinates are metres east / south. Water locations come from
// Street.tscn and LandscapeStudies_*, rotated from the 28° garden frame.
const water = [
  [29.68, -45.45, 13], // Buck Fountain
  [52.73, 346.68, 8], // Scarfe stream
  [221.9, -519.36, 6], // Theology
  [424.48, 898.51, 7], [409.04, 863.95, 7], // Old Barn
  [1268.71, 1335.65, 10], [1163.73, 1489.51, 11], // Granite Terrace, Brockhouse
  [1298.73, 1601.68, 8], [1286.28, 1631.89, 8], // Cypress
];

// Sole resonance (Hz), impact gain, scrape centre (Hz), texture gain, grit count.
const surfaces = {
  stone:   [160, 1.18, 2650, 0.085, 2],
  asphalt: [129, 1.04, 1820, 0.105, 5],
  wood:    [202, 1.10, 1190, 0.085, 1],
  gravel:  [134, 0.87, 3020, 0.122, 16],
  sand:    [94, 0.62, 2230, 0.128, 9],
  grass:   [102, 0.87, 3970, 0.085, 6],
};

const rand = (a, b) => a + Math.random() * (b - a);
const falloff = (d, radius) => 1 / (1 + (d / radius) ** 2);
// One small wave over 0 to 1: it leans up, breaks and runs out.
const wave = p => (p -= Math.floor(p)) < 0.2 ? (p / 0.2) ** 2 : Math.exp(-4.2 * (p - 0.2));

function gain(out, volume) {
  const node = out.context.createGain();
  node.gain.value = volume;
  node.connect(out);
  return node;
}

function stereo(out, pan = 0) {
  const node = out.context.createStereoPanner();
  node.pan.value = pan;
  node.connect(out);
  return node;
}

function envelope(out, at, peak, attack, duration) {
  const node = gain(out, 0);
  node.gain.setValueAtTime(0, at);
  node.gain.linearRampToValueAtTime(peak, at + attack);
  node.gain.exponentialRampToValueAtTime(0.00001, at + duration);
  return node;
}

function partial(out, at, hz, volume, attack, duration) {
  const osc = out.context.createOscillator();
  osc.frequency.value = hz;
  osc.connect(envelope(out, at, volume, attack, duration));
  osc.start(at);
  osc.stop(at + duration);
  return osc;
}

export class Soundscape {
  enabled = true;
  stride = 0.68;
  foot = 1;

  async unlock() {
    if (!this.enabled || document.hidden || !window.AudioContext) return false;
    if (!this.ctx) {
      try {
        this.ctx = new AudioContext();
      } catch {
        // A device without an available output should still allow walking.
        return false;
      }
      this.build();
      document.addEventListener('visibilitychange', () => this.sync());
    }
    return this.sync();
  }

  setEnabled(enabled) {
    this.enabled = enabled;
    if (this.ctx) this.sync();
  }

  async sync() {
    const active = this.enabled && !document.hidden;
    if (active && this.active && this.ctx.state === 'running') return true;
    this.active = active;
    const volume = this.master.gain;
    clearTimeout(this.pause);
    volume.setTargetAtTime(active ? 1.45 : 0, this.ctx.currentTime, active ? 0.16 : 0.013);
    if (!active) {
      // Leave time for a click-free fade before stopping the audio thread.
      this.pause = setTimeout(() => this.ctx.suspend(), 130);
      return false;
    }
    try {
      await this.ctx.resume();
    } catch {
      return false;
    }
    return this.ctx.state === 'running';
  }

  build() {
    const ctx = this.ctx;
    this.master = gain(ctx.destination, 0);
    this.white = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate);
    const samples = this.white.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = rand(-1, 1);

    // Early reflections off façades. Keep the diffuse wind out of these taps.
    this.events = gain(this.master, 1);
    const reflected = ctx.createBiquadFilter();
    reflected.frequency.value = 3200;
    this.events.connect(reflected);
    this.echo = gain(this.master, 1);
    this.outdoors = gain(this.master, 1);
    for (const [t, pan, level] of [[0.046, -0.6, 0.14], [0.083, 0.55, 0.094], [0.147, 0.2, 0.05]]) {
      const delay = ctx.createDelay();
      delay.delayTime.value = t;
      reflected.connect(delay).connect(stereo(gain(this.echo, level), pan));
    }

    this.wind = [-0.81, 0.81].map(pan => {
      const layer = gain(stereo(this.outdoors, pan), 0);
      this.noise(gain(layer, 0.15), 114, 0.7);
      this.noise(gain(layer, 0.043), 508, 0.85);
      this.noise(gain(layer, 0.011), 2340, 0.77);
      return layer;
    });
    this.traffic = stereo(this.outdoors);
    this.road = gain(this.traffic, 0);
    this.noise(gain(this.road, 0.31), 87, 1.05);
    this.noise(gain(this.road, 0.062), 645, 1.1);
    this.spray = stereo(this.master);
    this.pool = gain(this.spray, 0);
    this.noise(gain(this.pool, 0.102), 650, 0.79);
    this.noise(gain(this.pool, 0.059), 3420, 0.9);
    this.surf = stereo(this.outdoors);
    this.swell = gain(this.surf, 0);
    this.noise(gain(this.swell, 0.14), 260, 0.6);
    this.noise(gain(this.swell, 0.062), 900, 0.7);
    this.wash = gain(this.surf, 0);
    this.noise(gain(this.wash, 0.052), 3900, 0.6);
    this.bell = stereo(this.events);
    this.tower = gain(this.bell, 0);
    this.perch = stereo(this.events);
    this.bird = gain(this.perch, 1);
    this.nextCall = ctx.currentTime + rand(0.8, 2);
    this.nextBell = ctx.currentTime + rand(8, 14);
    this.nextMix = 0;
  }

  noise(out, hz, q, at = this.ctx.currentTime, duration = 0) {
    const src = this.ctx.createBufferSource();
    const filter = this.ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = hz;
    filter.Q.value = q;
    src.buffer = this.white;
    src.loop = true;
    src.playbackRate.value = rand(0.81, 1.18);
    src.connect(filter).connect(out);
    src.start(at, rand(0, this.white.duration));
    if (duration) src.stop(at + duration);
  }

  step(t, speed, surface) {
    const [base, weight, scrape, texture, grit] = surfaces[surface] || surfaces.stone;
    const force = rand(0.87, 1.09) * Math.min(1.22, 0.52 + speed * 0.26);
    const sole = gain(stereo(this.events, this.foot * 0.16), force);
    const toe = t + rand(0.05, 0.09) / force;
    const pitch = base * rand(0.87, 1.15);
    this.foot *= -1;
    this.noise(envelope(sole, t, weight, 0.005, 0.32), pitch, 0.76, t, 0.32);
    this.noise(envelope(sole, toe, weight * 0.44, 0.009, 0.25), pitch * 1.3, 1, toe, 0.25);
    this.noise(envelope(sole, t, texture, 0.006, 0.18), scrape, 0.82, t, 0.18);
    this.noise(envelope(sole, toe, texture * 0.56, 0.024, 0.24), scrape * 0.7, 0.7, toe, 0.24);
    if (surface === 'wood') partial(sole, t, pitch, 0.075, 0.003, 0.29);
    for (let i = 0; i < grit; i++) {
      const at = t + rand(0, 0.147);
      this.noise(envelope(sole, at, texture * rand(0.25, 0.9), 0.001, 0.052), scrape * rand(0.5, 1.7), 2, at, 0.052);
    }
  }

  chime(t) {
    // Slightly detuned rim modes beat against one another as the bell fades.
    for (const [when, fundamental] of [[t, 370], [t + 2.57, 294]]) {
      for (const [ratio, level, length] of [
        [0.499, 0.26, 12], [1, 0.8, 12], [1.003, 0.21, 10], [1.19, 0.31, 7],
        [1.498, 0.19, 5], [2.003, 0.41, 6], [2.011, 0.2, 5], [2.56, 0.13, 3], [4.18, 0.085, 1.8],
      ]) partial(this.tower, when, fundamental * ratio, level * 0.055, 0.009, length);
    }
    this.nextBell = t + 150;
  }

  sing(t, x, z) {
    const angle = rand(0, 2 * Math.PI);
    this.perchX = x + 16 * Math.sin(angle);
    this.perchZ = z + 16 * Math.cos(angle);
    const pitch = rand(1620, 2980);
    const volume = rand(0.009, 0.025);
    const count = Math.floor(rand(2, 6));
    let at = t;
    for (let i = 0; i < count; i++) {
      const d = rand(0.084, 0.18);
      const hz = pitch * rand(0.9, 1.08);
      const call = partial(this.bird, at, hz * 1.18, volume * rand(0.65, 1), d * 0.38, d * 1.75);
      call.frequency.setValueAtTime(hz * 1.18, at);
      call.frequency.exponentialRampToValueAtTime(hz * 0.9, at + d * 0.3);
      call.frequency.exponentialRampToValueAtTime(hz * rand(1.04, 1.32), at + d * 0.75);
      call.frequency.exponentialRampToValueAtTime(hz * 0.8, at + d);
      at += d + rand(0.016, 0.095);
    }
    this.nextCall = at + rand(2.2, 8.4);
  }

  // sea: the nearest place on the waterline and its distance, if there is one.
  update(dt, x, z, yaw, speed, surface, indoors=false, sea) {
    if (!this.enabled || document.hidden || this.ctx?.state !== 'running') return;
    const t = this.ctx.currentTime;
    if (speed < 0.12) {
      this.stride = 0.68;
    } else {
      this.stride += speed * Math.min(dt, 0.2) / (0.5 + speed * 0.19);
      if (this.stride >= 1) {
        this.stride %= 1;
        this.step(t, speed, surface);
      }
    }

    if (t < this.nextMix) return;
    this.nextMix = t + 0.055;
    if (this.indoors!==indoors) {
      this.indoors=indoors;
      this.outdoors.gain.setTargetAtTime(indoors ? .13 : 1,t,.28);
      this.echo.gain.setTargetAtTime(indoors ? 1.85 : 1,t,.18);
    }
    const pan = (node, sx, sz) => {
      const dx = sx - x, dz = sz - z;
      const right = dx * Math.cos(yaw) - dz * Math.sin(yaw);
      node.pan.setTargetAtTime(0.78 * right / Math.max(5, Math.hypot(dx, dz)), t, 0.055);
    };
    const gust = 0.72 + 0.21 * Math.sin(t * 0.57) + 0.13 * Math.sin(t * 1.26);
    const level = strength().level, loud = level < 1 ? 0.2 + 0.8 * level : 1 + 0.75 * (level - 1);
    this.wind.forEach((node, i) => node.gain.setTargetAtTime(loud * (gust + 0.15 * Math.sin(t * 1.84 + i * 2)), t, 0.3));
    // Approximate Wesbrook Mall corridor and the bus exchange.
    const lateral = (564 + 0.529 * z - x) / 1.28;
    const corridor = falloff(lateral, 90);
    const exchange = falloff(Math.hypot(x - 464, z + 99), 128);
    const road = Math.max(corridor, exchange);
    if (road < 0.14) this.traffic.pan.setTargetAtTime(0, t, 0.5);
    else if (corridor > exchange) pan(this.traffic, x + lateral, z - 0.529 * lateral);
    else pan(this.traffic, 464, -99);
    this.road.gain.setTargetAtTime(0.19 + road * (0.72 + 0.34 * Math.sin(t * 0.76)), t, 0.25);
    let wet = 0;
    for (const [sx, sz, radius] of water) {
      const strength = falloff(Math.hypot(x - sx, z - sz), radius);
      if (strength <= wet || strength < 0.015) continue;
      wet = strength;
      pan(this.spray, sx, sz);
    }
    this.pool.gain.setTargetAtTime(wet * (1 + 0.07 * Math.sin(4 * t)), t, 0.13);
    if (wet && t >= (this.nextDrop || 0)) {
      const bubble = partial(this.pool, t, rand(490, 2900), rand(0.01, 0.032), 0.002, 0.066);
      bubble.frequency.setValueAtTime(bubble.frequency.value, t);
      bubble.frequency.linearRampToValueAtTime(bubble.frequency.value * 1.24, t + 0.05);
      this.nextDrop = t + rand(0.02, 0.18);
    }
    // Low waves of the strait, one in about six seconds, no two alike.
    const near = sea ? falloff(sea.distance, 42) : 0;
    if (near > 0.01) {
      pan(this.surf, sea.x, sea.z);
      const phase = t * 0.16 + 0.11 * Math.sin(t * 0.23), size = 0.75 + 0.25 * Math.sin(2.4 * Math.floor(phase));
      this.swell.gain.setTargetAtTime(near * (0.35 + 0.65 * size * wave(phase)), t, 0.12);
      this.wash.gain.setTargetAtTime(near * (0.15 + 0.85 * size * wave(phase - 0.1)), t, 0.2);
    } else for (const node of [this.swell, this.wash]) node.gain.setTargetAtTime(0, t, 0.4);
    const towerDistance = Math.hypot(x - 10.44, z + 55.55);
    pan(this.bell, 10.44, -55.55);
    this.tower.gain.setTargetAtTime(falloff(towerDistance, 134), t, 0.16);
    if (t >= this.nextBell && towerDistance < 430) this.chime(t);
    if (!indoors && t >= this.nextCall) this.sing(t, x, z);
    if (this.perchX !== undefined) {
      pan(this.perch, this.perchX, this.perchZ);
      const distance = Math.hypot(x - this.perchX, z - this.perchZ);
      this.bird.gain.setTargetAtTime(indoors ? 0 : 1.45 * falloff(distance, 24), t, 0.065);
    }
  }
}
