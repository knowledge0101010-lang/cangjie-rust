'use strict';
/**
 * Extension loader (original implementation).
 *
 * Extensions live in <forge-root>/extensions/<name>/extension.json —
 * a manifest describing what the extension recognizes. The loader is
 * deliberately tiny: read manifests, match project markers, report.
 */
const fs = require('node:fs');
const path = require('node:path');

/** The unified tree root (…/cangjie-forge). */
function forgeRoot() {
  // …/cangjie-forge/tools/hwsearch/lib -> up 3
  return path.resolve(__dirname, '..', '..', '..');
}

/**
 * Load all extension manifests under <forgeRoot>/extensions/.
 * Invalid manifests are skipped, never thrown — extensions are optional.
 */
function loadExtensions() {
  const dir = path.join(forgeRoot(), 'extensions');
  const out = [];
  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return out;
  }
  for (const e of entries) {
    if (!e.isDirectory()) continue;
    const manifest = path.join(dir, e.name, 'extension.json');
    try {
      const raw = JSON.parse(fs.readFileSync(manifest, 'utf8'));
      if (!raw.name || !raw.capabilities) continue;
      out.push({ dir: path.join(dir, e.name), ...raw });
    } catch {
      /* malformed or missing manifest — skip */
    }
  }
  return out;
}

/**
 * Detect which extension applies to a project root.
 * Returns { extension, marker, gateCommand } or null. gateCommand is
 * the manifest's hint for running this project type's gates.
 */
function detectProject(root, extensions) {
  const abs = path.resolve(root);
  for (const ext of extensions) {
    for (const marker of ext.capabilities.projectMarkers || []) {
      if (fs.existsSync(path.join(abs, marker))) {
        const gate = ext.capabilities.gateCommand || null;
        return { extension: ext.name, marker, gateCommand: gate };
      }
    }
  }
  return null;
}

module.exports = { loadExtensions, detectProject, forgeRoot };
