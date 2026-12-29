import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const frontend = dirname(fileURLToPath(import.meta.url));
const root = resolve(frontend, '..');
function files(directory) {
  return readdirSync(directory, {withFileTypes: true}).flatMap(entry => {
    const path = resolve(directory, entry.name);
    return entry.isDirectory() ? files(path) : entry.isFile() ? [path] : [];
  });
}
function fingerprint(paths) {
  const hash = createHash('sha256');
  for (const path of paths.sort()) { hash.update(relative(root, path)); hash.update(readFileSync(path)); }
  return hash.digest('hex');
}
function sourceHash() {
  return fingerprint([...files(resolve(frontend, 'src')),
    ...['index.html', 'package.json', 'package-lock.json', 'vite.config.js'].map(name => resolve(frontend, name))]);
}
function buildMetadata() {
  let before;
  return {name: 'prometheus-build-metadata',
    buildStart() { before = sourceHash(); },
    closeBundle() {
      const after = sourceHash();
      if (before !== after) throw new Error('Frontend source changed during build');
      const dist = resolve(frontend, 'dist');
      const metadataPath = resolve(dist, '.prometheus-build.json');
      writeFileSync(metadataPath, JSON.stringify({schema_version: 1, source_hash: after,
        dist_hash: fingerprint(files(dist).filter(path => path !== metadataPath))}) + '\n');
    }};
}
export default defineConfig({plugins:[react(),buildMetadata()],server:{proxy:{'/api':`http://127.0.0.1:${process.env.BACKEND_PORT || 8000}`}}});
