// Replay player: reconstructs building states at any time from the change log and plays
// one or two replays in lock-step (compare mode).

const CHECKPOINT_EVERY = 20;

export class Replay {
  constructor(data) {
    this.data = data;
    this.frames = data.frames;
    this.n = data.buildings.length;
    this.duration = this.frames.at(-1).t;
    this.blackoutT = this.frames.find((f) => f.x)?.t ?? Infinity;   // when the grid collapsed, if it did
    // Checkpoints of the full state array for fast seeking.
    this.checkpoints = [];
    const state = new Uint8Array(this.n);
    this.firstAffected = new Float32Array(this.n).fill(Infinity);
    const live = new Set(data.buildings.filter((b) => b.campus_id != null && !b.no_load).map((b) => b.i));
    const off = (code) => code === 2 || code === 3;
    let campusOff = 0, peak = 0;
    this.campusOffPeak = new Uint16Array(this.frames.length);
    this.frames.forEach((frame, i) => {
      for (const [b, code] of frame.c) {
        if (live.has(b)) campusOff += off(code) - off(state[b]);
        state[b] = code;
        // Interrupted: appliance paused (1), no supply (2) or grid lost with only backup (3).
        if (code >= 1 && !data.buildings[b]?.no_load) this.firstAffected[b] = Math.min(this.firstAffected[b], frame.t);
      }
      peak = Math.max(peak, campusOff);
      this.campusOffPeak[i] = peak;
      if (i % CHECKPOINT_EVERY === 0) this.checkpoints.push(state.slice());
    });
    this.campusIndex = new Map(data.buildings.filter((b) => b.campus_id != null).map((b, k) => [b.i, k]));
    // Flexible units per campus building (index as campus_ids): paused by the policy, and
    // restarting after an outage (compressor delay). One array per frame, copied on change.
    const nc = data.campus_ids?.length || 0;
    let q = new Uint16Array(2 * nc);
    this.unitsAt = this.frames.map((frame) => {
      if (frame.q) { q = q.slice(); for (const [k, p, w = 0] of frame.q) { q[2 * k] = p; q[2 * k + 1] = w; } }
      return q;
    });
  }

  /** Flexible units of campus building k (index in campus_ids) paused at time t. */
  pausedUnits(t, k) { return this.unitsAt[this.frameIndex(t)][2 * k] ?? 0; }

  /** Flexible units of campus building k still in their restart delay after an outage. */
  restartingUnits(t, k) { return this.unitsAt[this.frameIndex(t)][2 * k + 1] ?? 0; }

  frameIndex(t) {
    const dt = this.data.frame_dt;
    return Math.max(0, Math.min(this.frames.length - 1, Math.round(t / dt)));
  }

  stateAt(t) {
    const i = this.frameIndex(t);
    const cp = Math.floor(i / CHECKPOINT_EVERY);
    const state = this.checkpoints[cp].slice();
    for (let j = cp * CHECKPOINT_EVERY + 1; j <= i; j++) for (const [b, code] of this.frames[j].c) state[b] = code;
    return state;
  }

  frameAt(t) { return this.frames[this.frameIndex(t)]; }

  /** Running outcome counters up to time t. */
  countersAt(t) {
    let affected = 0, cut = 0, paused = 0;
    const state = this.stateAt(t);
    // Customers are counted per supply connection: all RVCE buildings share one HT connection;
    // tenants on campus (post office, bank, shop) are separate customers.
    const customerOf = this.customerOf ??= this.data.buildings.map((x) => x.customer ?? String(x.i));
    const hit = new Set();
    for (let b = 0; b < this.n; b++) {
      if (this.firstAffected[b] <= t) hit.add(customerOf[b]);
      if ((state[b] === 2 || state[b] === 3) && !this.data.buildings[b]?.no_load) cut++;
      if (state[b] === 1) paused++;
    }
    affected = hit.size;
    const stages = new Set(this.data.decisions.filter((d) => d.kind === "aufls" && d.t <= t).map((d) => d.stage)).size;
    let fmin = 50, fmax = 50;
    for (let i = 0; i <= this.frameIndex(t); i++) {
      fmin = Math.min(fmin, this.frames[i].f, this.frames[i].m?.[1] ?? 50);
      fmax = Math.max(fmax, this.frames[i].f);
    }
    const blackout = t >= this.blackoutT;
    const campus = this.campusLive ??= this.data.buildings.filter((b) => b.campus_id != null && !b.no_load);
    const campusCut = campus.filter((b) => state[b.i] === 2 || state[b.i] === 3).length;
    const campusCutPeak = this.campusOffPeak[this.frameIndex(t)];   // most campus buildings off grid so far
    return { affected, cut, paused, stages, fmin, fmax, blackout, campusCut, campusCutPeak, critical: this.data.metrics.protected_sites_interrupted };
  }

  decisionsUpTo(t) { return this.data.decisions.filter((d) => d.t <= t); }

  /** Frequency trace [t, f] up to tMax, including any dip that fell between two frames. */
  trace(tMin = 0, tMax = Infinity) {
    const pts = [];
    for (const f of this.frames) {
      if (f.t < tMin || f.t > tMax) continue;
      if (f.m && f.m[0] >= tMin) pts.push(f.m);
      pts.push([f.t, f.f]);
    }
    return pts;
  }
}

export class Player {
  constructor({ onFrame }) {
    this.onFrame = onFrame;
    this.replays = [];
    this.t = 0;
    this.speed = 4;
    this.playing = false;
    this.stopAt = null;
    this.last = null;
    const tick = (now) => {
      if (this.playing && this.replays.length) {
        const dt = this.last == null ? 0 : (now - this.last) / 1000;
        let t = this.t + dt * this.speed;
        const end = Math.min(...this.replays.map((r) => r.duration));
        if (this.stopAt != null && t >= this.stopAt) { t = this.stopAt; this.stopAt = null; this.pause(); this.onStop?.(); }
        if (t >= end) { t = end; this.pause(); }
        this.seek(t, false);
      }
      this.last = now;
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  load(replays) { this.replays = replays; this.seek(0); }
  play(stopAt = null) { this.stopAt = stopAt; this.playing = true; this.onPlayState?.(true); }
  pause() { this.playing = false; this.onPlayState?.(false); }
  toggle() { this.playing ? this.pause() : this.play(); }
  seek(t, user = true) {
    this.t = Math.max(0, t);
    if (user) this.stopAt = null;
    this.onFrame?.(this.t, this.replays);
  }
}
