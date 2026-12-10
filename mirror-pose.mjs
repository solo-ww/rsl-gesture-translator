export const fingers = [
  {name: 'большой палец', points: [1, 2, 3, 4]},
  {name: 'указательный палец', points: [5, 6, 7, 8]},
  {name: 'средний палец', points: [9, 10, 11, 12]},
  {name: 'безымянный палец', points: [13, 14, 15, 16]},
  {name: 'мизинец', points: [17, 18, 19, 20]}
];

function jointAngle(first, joint, last) {
  const a = [first.x - joint.x, first.y - joint.y, first.z - joint.z];
  const b = [last.x - joint.x, last.y - joint.y, last.z - joint.z];
  const denominator = Math.hypot(...a) * Math.hypot(...b);
  if (!denominator) return NaN;
  const cosine = a.reduce((sum, component, index) => sum + component * b[index], 0) / denominator;
  return Math.acos(Math.max(-1, Math.min(1, cosine))) * 180 / Math.PI;
}

export function fingerAngles(points) {
  return fingers.map(({points: [a, b, c, d]}) =>
    (jointAngle(points[a], points[b], points[c]) + jointAngle(points[b], points[c], points[d])) / 2
  );
}

export function correctionFor(angles, pose) {
  let correction = null;
  for (const [index, angle] of angles.entries()) {
    const difference = pose.angles[index] - angle;
    const excess = Math.abs(difference) - pose.tolerances[index];
    if (excess > (correction?.excess ?? 0)) {
      correction = {index, direction: difference > 0 ? 'Выпрямите' : 'Согните', excess};
    }
  }
  return correction;
}
