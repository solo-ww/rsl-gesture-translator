// Movement profiles follow the corresponding video examples in this trainer.
export const motions = {
  'Д': {kind: 'down', amount: .28, tip: 'Добавьте короткое движение кистью вниз, как на эталоне.'},
  'Ё': {kind: 'oscillate', amount: .32, tip: 'Покачайте кистью из стороны в сторону, как на эталоне.'},
  'З': {kind: 'zigzag', amount: .30, tip: 'Ведите кисть вниз с боковыми движениями, как на эталоне.'},
  'Й': {kind: 'turn', amount: .60, tip: 'Поверните кисть коротким движением, как на эталоне.'},
  'Ц': {kind: 'down', amount: .45, tip: 'Сделайте короткое движение кистью вниз, как на эталоне.'},
  'Щ': {kind: 'down', amount: .70, tip: 'Опустите кисть заметнее, как на эталоне.'},
  'Ъ': {kind: 'return', amount: .38, tip: 'Поднимите кисть и верните её вниз, как на эталоне.'},
  'Ь': {kind: 'turn', amount: .45, tip: 'Плавно поверните кисть, как на эталоне.'}
};

export function motionSample(points, worldPoints, aspect, time) {
  const wrist = points[0];
  const base = points[9];
  const a = worldPoints[5];
  const b = worldPoints[17];
  const origin = worldPoints[0];
  const ax = a.x - origin.x, ay = a.y - origin.y, az = a.z - origin.z;
  const bx = b.x - origin.x, by = b.y - origin.y, bz = b.z - origin.z;
  const nx = ay * bz - az * by;
  const ny = az * bx - ax * bz;
  const nz = ax * by - ay * bx;
  const normalLength = Math.hypot(nx, ny, nz);
  const size = Math.hypot((base.x - wrist.x) * aspect, base.y - wrist.y);
  if (!normalLength || size < .01) return null;
  return {
    time, point: {x: 1 - wrist.x, y: wrist.y},
    x: (1 - wrist.x) * aspect, y: wrist.y, size, depth: nz / normalLength
  };
}

function smooth(values) {
  return values.map((value, i) => (values[i - 1] ?? value) / 4 + value / 2 + (values[i + 1] ?? value) / 4);
}

function peakRise(values) {
  let low = values[0];
  let rise = 0;
  for (const value of values) {
    low = Math.min(low, value);
    rise = Math.max(rise, value - low);
  }
  return rise;
}

function strokes(values, amount) {
  let extreme = values[0], direction = 0, count = 0;
  for (const value of values) {
    const change = value - extreme;
    if (Math.sign(change) === direction) {
      extreme = value;
    } else if (Math.abs(change) >= amount) {
      direction = Math.sign(change);
      extreme = value;
      count++;
    }
  }
  return count;
}

function risesAndReturns(values, amount) {
  let high = values[0], trough = Infinity;
  for (const value of values) {
    high = Math.max(high, value);
    if (high - value >= amount) trough = Math.min(trough, value);
    if (value - trough >= amount) return true;
  }
  return false;
}

export function matchesMotion(samples, profile) {
  if (samples.length < 4 || samples.at(-1).time - samples[0].time < 220) return false;
  const sizes = samples.map(sample => sample.size).sort((a, b) => a - b);
  const scale = sizes[Math.floor(sizes.length / 2)];
  const vertical = smooth(samples.map(sample => sample.y / scale));
  const downward = peakRise(vertical);
  if (profile.kind === 'down') return downward >= profile.amount;
  if (profile.kind === 'return') return risesAndReturns(vertical, profile.amount);
  if (profile.kind === 'zigzag') {
    const horizontal = smooth(samples.map(sample => sample.x / scale));
    return downward >= profile.amount && strokes(horizontal, .12) >= 2;
  }

  const depth = samples.map(sample => sample.depth);
  const ranked = [...depth].sort((a, b) => a - b);
  const trim = Math.floor(ranked.length / 10);
  const turn = ranked[ranked.length - 1 - trim] - ranked[trim];
  if (profile.kind === 'turn') return turn >= profile.amount;
  return turn >= .4 && strokes(depth, profile.amount) >= 3;
}
