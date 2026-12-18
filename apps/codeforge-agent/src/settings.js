'use strict';
/**
 * Simple JSON-backed settings store in the OS user-data directory.
 * The API key is stored locally on the user's machine only.
 */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const DEFAULTS = {
  apiBaseUrl: 'https://api.mistral.ai/v1',
  apiKey: '',
  model: 'mistral-large-latest',
  temperature: 0.2,
  maxTokens: 4096,
  autoApproveReadonly: true, // read-only tools skip the approval prompt
  language: 'ko'
};

class Settings {
  constructor(userDataDir) {
    this.file = path.join(userDataDir, 'settings.json');
    this._data = { ...DEFAULTS };
    this._load();
  }

  _load() {
    try {
      const raw = fs.readFileSync(this.file, 'utf8');
      const parsed = JSON.parse(raw);
      this._data = { ...DEFAULTS, ...parsed };
    } catch {
      /* first run — defaults are fine */
    }
  }

  data() {
    return { ...this._data, apiKey: this._data.apiKey ? '<set>' : '' , apiKeyMasked: maskKey(this._data.apiKey) };
  }

  full() {
    return { ...this._data };
  }

  update(patch) {
    const allowed = Object.keys(DEFAULTS);
    for (const [k, v] of Object.entries(patch || {})) {
      if (!allowed.includes(k)) continue;
      if (k === 'apiKey' && (v === '<set>' || v === '')) {
        // "<set>" is what the masked getter returns; empty string clears it.
        if (v === '') this._data.apiKey = '';
        continue;
      }
      this._data[k] = v;
    }
    this._save();
    return this.data();
  }

  _save() {
    fs.mkdirSync(path.dirname(this.file), { recursive: true });
    const tmp = this.file + '.' + crypto.randomUUID().slice(0, 8) + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify(this._data, null, 2), 'utf8');
    fs.renameSync(tmp, this.file);
  }
}

function maskKey(key) {
  if (!key) return '';
  if (key.length <= 8) return '••••';
  return key.slice(0, 4) + '••••' + key.slice(-4);
}

module.exports = { Settings };
