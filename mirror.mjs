import {correctionFor, fingerAngles, fingers} from './mirror-pose.mjs';
import {poses} from './mirror-reference.mjs';
import {matchesMotion, motionSample, motions} from './mirror-motion.mjs';

export async function createHandLandmarker(runningMode = 'VIDEO') {
  const {FilesetResolver, HandLandmarker} = await import('/mirror-assets/vision_bundle.mjs');
  const fileset = await FilesetResolver.forVisionTasks('/mirror-assets/wasm');
  return HandLandmarker.createFromOptions(fileset, {
    baseOptions: {modelAssetPath: '/mirror-assets/hand_landmarker.task', delegate: 'CPU'},
    runningMode,
    numHands: 1,
    minHandDetectionConfidence: .55,
    minHandPresenceConfidence: .55,
    minTrackingConfidence: .5
  });
}

const connections = [[0, 1], [0, 5], [5, 9], [9, 13], [13, 17], [17, 0],
  ...fingers.flatMap(({points}) => points.slice(1).map((point, index) => [points[index], point]))];

function drawHand(canvas, preview, points, index, motion) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const scale = Math.min(width / preview.videoWidth, height / preview.videoHeight);
  const videoWidth = preview.videoWidth * scale;
  const videoHeight = preview.videoHeight * scale;
  const left = (width - videoWidth) / 2;
  const top = (height - videoHeight) / 2;
  const resolution = Math.min(devicePixelRatio || 1, 2);
  const pixelWidth = Math.round(width * resolution);
  const pixelHeight = Math.round(height * resolution);
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth;
    canvas.height = pixelHeight;
  }
  const context = canvas.getContext('2d');
  context.setTransform(resolution, 0, 0, resolution, 0, 0);
  context.clearRect(0, 0, width, height);
  const toScreen = point => [left + point.x * videoWidth, top + point.y * videoHeight];
  const screenPoints = points.map(point => toScreen({x: 1 - point.x, y: point.y}));
  const marked = fingers[index]?.points ?? [];
  context.lineCap = 'round';
  context.shadowColor = '#101522';
  context.shadowBlur = 4;
  if (motion.length > 1) {
    context.strokeStyle = '#85d6f5ce';
    context.lineWidth = 2.5;
    context.beginPath();
    context.moveTo(...toScreen(motion[0].point));
    for (const sample of motion.slice(1)) context.lineTo(...toScreen(sample.point));
    context.stroke();
  }
  for (const [from, to] of connections) {
    const highlight = marked.includes(from) && marked.includes(to);
    context.strokeStyle = highlight ? '#ff8e78' : '#f3c586';
    context.lineWidth = highlight ? 4 : 2;
    context.beginPath();
    context.moveTo(...screenPoints[from]);
    context.lineTo(...screenPoints[to]);
    context.stroke();
  }
  for (const [point, [x, y]] of screenPoints.entries()) {
    const highlight = marked.includes(point);
    context.fillStyle = highlight ? '#ff8e78' : '#f7edda';
    context.beginPath();
    context.arc(x, y, highlight ? 4.5 : 2.7, 0, Math.PI * 2);
    context.fill();
  }
}

function mountMirror() {
  const toggle = document.querySelector('#mirror-toggle');
  if (!toggle) return;
  const tip = document.querySelector('#mirror-tip');
  const preview = document.querySelector('#preview');
  const canvas = document.querySelector('#mirror-overlay');
  let letter = document.querySelector('#current-letter').textContent;
  let enabled = false;
  let modelPromise;
  let animation = 0;
  let generation = 0;

  function say(message, tone = '') {
    if (tip.textContent !== message) tip.textContent = message;
    tip.dataset.tone = tone;
  }

  function getModel() {
    modelPromise ??= createHandLandmarker().catch(error => {
      modelPromise = undefined;
      throw error;
    });
    return modelPromise;
  }

  async function sync() {
    const current = ++generation;
    cancelAnimationFrame(animation);
    canvas.hidden = true;
    tip.hidden = !enabled;
    if (!enabled) return;
    const pose = poses[letter];
    const profile = motions[letter];
    if (!preview.srcObject) {
      say('Включите камеру, чтобы увидеть подсказку.');
      return;
    }

    say('Загружаю ИИ-зеркало…');
    let model;
    try {
      model = await getModel();
    } catch (error) {
      if (current === generation) {
        console.warn('Hand Landmarker initialization failed', error);
        say('ИИ-зеркало не загрузилось. Выключите и включите его снова.');
      }
      return;
    }
    if (current !== generation) return;

    let lastInference = -Infinity;
    let lastFrameTime = -1;
    let lastHint;
    let stableFrames = 0;
    let motion = [];
    let motionSeenUntil = 0;
    say('Покажите кисть целиком.');

    function tick(now) {
      if (current !== generation) return;
      if (now - lastInference >= 90 && preview.readyState >= 2 && preview.currentTime !== lastFrameTime) {
        lastInference = now;
        lastFrameTime = preview.currentTime;
        let output;
        try {
          output = model.detectForVideo(preview, now);
        } catch (error) {
          console.warn('Hand Landmarker inference failed', error);
          canvas.hidden = true;
          say('ИИ-зеркало временно недоступно. Проверка записи работает.');
          return;
        }
        const points = output.landmarks[0];
        const worldPoints = output.worldLandmarks[0];
        if (points?.length === 21 && worldPoints?.length === 21) {
          const angles = fingerAngles(worldPoints);
          const visible = angles.every(Number.isFinite)
            && points.every(point => point.x > .015 && point.x < .985 && point.y > .015 && point.y < .985);
          const correction = visible ? correctionFor(angles, pose) : null;
          const key = !visible ? 'edge' : correction ? `${correction.index}-${correction.direction}` : 'good';
          stableFrames = key === lastHint ? stableFrames + 1 : 1;
          lastHint = key;
          canvas.hidden = false;
          const stableCorrection = stableFrames >= 3 ? correction : null;
          if (profile && visible) {
            const sample = motionSample(points, worldPoints, preview.videoWidth / preview.videoHeight, now);
            if (sample) {
              if (motion.length && now - motion.at(-1).time > 350) motion = [];
              motion = motion.filter(frame => now - frame.time <= 1800);
              motion.push(sample);
              if (matchesMotion(motion, profile)) motionSeenUntil = now + 1100;
            }
          }
          drawHand(canvas, preview, points, stableCorrection?.index, motion);
          if (!visible) say('Держите кисть целиком в кадре.');
          else if (stableCorrection) say(`${stableCorrection.direction} ${fingers[stableCorrection.index].name}.`, 'correction');
          else if (profile) {
            say(now < motionSeenUntil ? 'Движение кисти видно. Повторите его в записи.' : profile.tip);
          }
          else if (stableFrames >= 3) say('По изгибу пальцев поза близка к эталону.');
          else say('Удерживайте положение кисти.');
        } else {
          canvas.hidden = true;
          lastHint = undefined;
          stableFrames = 0;
          if (motion.length && now - motion.at(-1).time > 350) {
            motion = [];
            motionSeenUntil = 0;
          }
          say('Покажите кисть целиком.');
        }
      }
      animation = requestAnimationFrame(tick);
    }
    animation = requestAnimationFrame(tick);
  }

  toggle.disabled = false;
  toggle.onclick = () => {
    enabled = !enabled;
    toggle.setAttribute('aria-pressed', String(enabled));
    sync();
  };
  document.querySelector('#alphabet').addEventListener('trainer:letter', event => {
    letter = event.detail;
    sync();
  });
  preview.addEventListener('trainer:camera', sync);
}

mountMirror();
