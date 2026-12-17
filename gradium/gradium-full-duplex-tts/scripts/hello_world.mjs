// The hello world in Node, in one file: voices hello.json and writes mix.wav plus one track per speaker.
//   npm install ws && GRADIUM_API_KEY=... node hello_world.mjs [script.json] [out-dir]
// duplex.py is the fuller client (lint, retries, stall watchdog, line-aligned transcript); this file shows
// the whole protocol with nothing hidden, as a base for a JavaScript app.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import WebSocket from 'ws';

const here = dirname(fileURLToPath(import.meta.url));
const script = JSON.parse(readFileSync(process.argv[2] || join(here, 'hello.json'), 'utf8'));
const out = process.argv[3] || 'hello-out';
const KEY = process.env.GRADIUM_API_KEY;
const URL = process.env.GRADIUM_TTS_URL || 'wss://api.gradium.ai/api/speech/tts';
if (!KEY) { console.error('GRADIUM_API_KEY is not set'); process.exit(1); }

const speakers = script.voices.length;
const tracks = Array.from({ length: speakers }, () => []);
const words = [];
let sampleRate = 48000;

const ws = new WebSocket(URL, { headers: { 'x-api-key': KEY }, maxPayload: 0 });
const fail = (why) => { console.error(`error: ${why}`); process.exit(1); };

ws.on('open', () => ws.send(JSON.stringify({
  type: 'setup',
  model_name: process.env.GRADIUM_TTS_MODEL || 'full-duplex-tts',
  voice_id: script.voices[0],                       // speaker 0
  additional_voice_ids: script.voices.slice(1),     // speakers 1 and 2
  output_format: 'pcm',
  json_config: { separate_output_streams: true, ...script.config },
  log_level: 'warning',                             // the server reports the tags it skipped
})));
ws.on('unexpected-response', (_req, res) => fail(`HTTP ${res.statusCode} (401 or 403: check the API key)`));
ws.on('error', (err) => fail(err.message));

ws.on('message', (raw) => {
  const msg = JSON.parse(raw.toString());
  if (msg.type === 'ready') {
    // Text goes only after `ready`. speaker_id is a number on every line; the same id twice continues a turn.
    sampleRate = msg.sample_rate || sampleRate;
    for (const line of script.lines) ws.send(JSON.stringify({ type: 'text', text: line.text, speaker_id: line.speaker }));
    ws.send(JSON.stringify({ type: 'end_of_stream' }));
  } else if (msg.type === 'audio') {
    // With two voices the server can open a third, silent stream: ignore anything past your speakers.
    if (msg.stream_id < speakers) tracks[msg.stream_id].push(Buffer.from(msg.audio, 'base64'));
  } else if (msg.type === 'text') {
    if (msg.stream_id < speakers) words.push({ text: msg.text, start_s: msg.start_s, stop_s: msg.stop_s, speaker: msg.stream_id });
  } else if (msg.type === 'log') {
    console.log(`server: ${String(msg.message).split('\n')[0]}`);
  } else if (msg.type === 'error') {
    fail(String(msg.message).split('\n')[0]);
  } else if (msg.type === 'end_of_stream') {
    ws.close();
    finish();
  }
});

function wav(pcm) {
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(sampleRate, 24); h.writeUInt32LE(sampleRate * 2, 28);
  h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}

function finish() {
  mkdirSync(out, { recursive: true });
  const pcm = tracks.map((chunks) => Buffer.concat(chunks));
  const length = Math.max(...pcm.map((t) => t.length));
  // The tracks are sample-aligned: pad to one length, and their clipped sum is the conversation.
  const mix = Buffer.alloc(length);
  pcm.forEach((t, i) => {
    writeFileSync(join(out, `speaker_${i}.wav`), wav(Buffer.concat([t, Buffer.alloc(length - t.length)])));
    for (let o = 0; o + 1 < t.length; o += 2) mix.writeInt16LE(Math.max(-32768, Math.min(32767, mix.readInt16LE(o) + t.readInt16LE(o))), o);
  });
  writeFileSync(join(out, 'mix.wav'), wav(mix));
  writeFileSync(join(out, 'words.json'), JSON.stringify(words, null, 1));
  const names = script.names || script.voices.map((_, i) => `speaker ${i}`);
  console.log(words.map((w) => `${w.start_s.toFixed(2).padStart(6)}s ${names[w.speaker]}: ${w.text}`).join('\n'));
  console.log(`\n${(length / 2 / sampleRate).toFixed(1)} s -> ${join(out, 'mix.wav')}`);
}
