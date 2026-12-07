// Une los clips de las escenas (build/clips/*.webm) en DEMO/SIMAPCI-demo.mp4 y genera los
// subtítulos (SIMAPCI-demo.srt) y la línea de tiempo (build/timeline.json).
//
// 1. Normaliza cada clip: recorta los cuadros en blanco iniciales (marca de la tarjeta),
//    1920×1080, 30 fps, H.264 yuv420p, sin audio.
// 2. Concatena los clips normalizados sin volver a codificar.
// 3. Comprueba duración (≤ 4:45) y tamaño (< 50 MB); si se pasa del tamaño, sube el CRF de 2 en 2.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import ffmpegPath from 'ffmpeg-static';
import ffprobeStatic from 'ffprobe-static';

const demoDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const buildDir = path.join(demoDir, 'build');
const clipsDir = path.join(buildDir, 'clips');
const marksDir = path.join(buildDir, 'marks');
const normDir = path.join(buildDir, 'norm');
const OUTPUT = path.join(demoDir, 'SIMAPCI-demo.mp4');
const SUBTITLES = path.join(demoDir, 'SIMAPCI-demo.srt');

const MAX_SECONDS = 4 * 60 + 45;
const MAX_BYTES = 50 * 1024 * 1024;
const FPS = 30;

const ffmpeg = (args) => execFileSync(ffmpegPath, ['-hide_banner', '-loglevel', 'error', '-y', ...args], { stdio: 'inherit' });
const probeDuration = (file) =>
  Number(
    execFileSync(ffprobeStatic.path, ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], {
      encoding: 'utf8',
    }).trim(),
  );

function clips() {
  if (!existsSync(clipsDir)) throw new Error('No hay clips en build/clips: corre primero las escenas (npm run scenes).');
  const names = readdirSync(clipsDir).filter((f) => /^\d\d-.*\.webm$/.test(f)).sort();
  if (names.length === 0) throw new Error('build/clips está vacío.');
  return names.map((file) => {
    const name = file.replace(/\.webm$/, '');
    const marksFile = path.join(marksDir, `${name}.json`);
    const marks = existsSync(marksFile) ? JSON.parse(readFileSync(marksFile, 'utf8')) : { trimStart: 0, cues: [] };
    return { name, file: path.join(clipsDir, file), ...marks };
  });
}

function normalize(clip, crf) {
  const out = path.join(normDir, `${clip.name}.mp4`);
  ffmpeg([
    '-ss', clip.trimStart.toFixed(3),
    '-i', clip.file,
    '-vf', `scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=${FPS},format=yuv420p`,
    '-an',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', String(crf),
    '-r', String(FPS),
    out,
  ]);
  return out;
}

function concat(files) {
  const list = path.join(normDir, 'concat.txt');
  writeFileSync(list, files.map((f) => `file '${f.replaceAll('\\', '/')}'`).join('\n'));
  ffmpeg(['-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', OUTPUT]);
}

const srtTime = (seconds) => {
  const ms = Math.max(0, Math.round(seconds * 1000));
  const pad = (n, w = 2) => String(n).padStart(w, '0');
  return `${pad(Math.floor(ms / 3600000))}:${pad(Math.floor(ms / 60000) % 60)}:${pad(Math.floor(ms / 1000) % 60)},${pad(ms % 1000, 3)}`;
};
const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

function buildTimeline(entries) {
  let offset = 0;
  const timeline = [];
  const cues = [];
  for (const entry of entries) {
    timeline.push({ scene: entry.name, start: offset, startClock: clock(offset), duration: entry.duration });
    const clipCues = (entry.cues ?? []).map((cue) => ({ at: offset + Math.max(0, cue.at - entry.trimStart), text: cue.text }));
    clipCues.forEach((cue, i) => {
      const end = i + 1 < clipCues.length ? clipCues[i + 1].at : offset + entry.duration;
      if (end - cue.at > 0.3) cues.push({ start: cue.at, end, text: cue.text });
    });
    offset += entry.duration;
  }
  const srt = cues.map((cue, i) => `${i + 1}\n${srtTime(cue.start)} --> ${srtTime(cue.end - 0.05)}\n${cue.text}\n`).join('\n');
  writeFileSync(SUBTITLES, srt);
  writeFileSync(path.join(buildDir, 'timeline.json'), JSON.stringify(timeline, null, 2));
  return { timeline, total: offset };
}

export function buildVideo() {
  const entries = clips();
  let crf = Number(process.env.DEMO_CRF ?? 23);
  for (;;) {
    rmSync(normDir, { recursive: true, force: true });
    mkdirSync(normDir, { recursive: true });
    console.log(`Normalizando ${entries.length} clips (CRF ${crf})…`);
    const normalized = entries.map((clip) => {
      const file = normalize(clip, crf);
      clip.duration = probeDuration(file);
      return file;
    });
    concat(normalized);
    const size = statSync(OUTPUT).size;
    if (size < MAX_BYTES || crf >= 35) break;
    console.log(`${(size / 1048576).toFixed(1)} MB ≥ 50 MB: se sube el CRF.`);
    crf += 2;
  }

  const { timeline } = buildTimeline(entries);
  const duration = probeDuration(OUTPUT);
  const size = statSync(OUTPUT).size;
  console.log('\nEscena                          Inicio   Duración');
  for (const row of timeline) console.log(`${row.scene.padEnd(32)}${row.startClock.padStart(6)}   ${row.duration.toFixed(1)} s`);
  console.log(`\nVideo: ${path.relative(process.cwd(), OUTPUT)} · ${clock(duration)} (${duration.toFixed(1)} s) · ${(size / 1048576).toFixed(1)} MB`);

  const problems = [];
  if (duration > MAX_SECONDS) problems.push(`dura ${duration.toFixed(1)} s (máximo ${MAX_SECONDS} s)`);
  if (size >= MAX_BYTES) problems.push(`pesa ${(size / 1048576).toFixed(1)} MB (máximo 50 MB)`);
  if (problems.length) throw new Error(`El video no cumple: ${problems.join('; ')}.`);
  return { duration, size, timeline };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    buildVideo();
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}
