'use strict';
/**
 * CodeForge Agent — main process.
 * Owns the window, the agent loop, and every privileged operation.
 * The renderer never gets raw Node access: it goes through the preload bridge.
 */
const { app, BrowserWindow, ipcMain, dialog, shell, Menu } = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');

const { Settings } = require('./src/settings');
const { Workspace } = require('./src/workspace');
const { AgentSession } = require('./src/agent');

const isDev = process.argv.includes('--dev');

let mainWindow = null;
let activeSession = null; // AgentSession | null

/* ------------------------------------------------------------------ */
/* Single-instance lock                                                */
/* ------------------------------------------------------------------ */
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

/* ------------------------------------------------------------------ */
/* Window                                                              */
/* ------------------------------------------------------------------ */
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 960,
    minHeight: 600,
    backgroundColor: '#111318',
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      spellcheck: false
    }
  });

  mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();

    // Automated smoke test: CFA_SCREENSHOT=<file.png> captures the UI and exits.
    if (process.env.CFA_SCREENSHOT) {
      setTimeout(async () => {
        try {
          const img = await mainWindow.webContents.capturePage();
          require('node:fs').writeFileSync(process.env.CFA_SCREENSHOT, img.toPNG());
          console.log('SCREENSHOT_SAVED');
        } catch (e) {
          console.error('SCREENSHOT_FAILED', e.message);
        }
        app.quit();
      }, 3500);
    }
  });

  // Block navigation away from the app shell
  mainWindow.webContents.on('will-navigate', (e, url) => {
    if (url !== mainWindow.webContents.getURL()) e.preventDefault();
  });
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
    activeSession = null;
  });

  if (isDev) mainWindow.webContents.openDevTools({ mode: 'detach' });
}

app.whenReady().then(() => {
  Menu.setApplicationMenu(null); // frameless-ish, we render our own top bar
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

/* ------------------------------------------------------------------ */
/* Shared helpers                                                      */
/* ------------------------------------------------------------------ */
const settings = new Settings(app.getPath('userData'));
let workspace = null; // Workspace | null

function ensureWorkspace() {
  if (!workspace) {
    throw new Error('작업 폴더가 열려 있지 않습니다. 먼저 폴더를 열어 주세요.');
  }
  return workspace;
}

function send(channel, payload) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, payload);
  }
}

/* ------------------------------------------------------------------ */
/* IPC: app-level                                                      */
/* ------------------------------------------------------------------ */
ipcMain.handle('app:version', () => app.getVersion());
ipcMain.handle('app:platform', () => process.platform);

ipcMain.handle('workspace:open', async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openDirectory', 'createDirectory']
  });
  if (result.canceled || result.filePaths.length === 0) return null;
  const dir = result.filePaths[0];
  workspace = new Workspace(dir);
  const tree = await workspace.tree();
  send('workspace:changed', { root: dir, tree });
  return { root: dir, tree };
});

ipcMain.handle('workspace:current', async () => {
  if (!workspace) return null;
  return { root: workspace.root, tree: await workspace.tree() };
});

ipcMain.handle('workspace:refresh', async () => {
  if (!workspace) return null;
  const tree = await workspace.tree();
  send('workspace:changed', { root: workspace.root, tree });
  return { root: workspace.root, tree };
});

/* ------------------------------------------------------------------ */
/* IPC: settings                                                       */
/* ------------------------------------------------------------------ */
ipcMain.handle('settings:get', () => settings.data());
ipcMain.handle('settings:set', (_e, patch) => settings.update(patch));

/* ------------------------------------------------------------------ */
/* IPC: file editing (user-initiated, not agent)                       */
/* ------------------------------------------------------------------ */
ipcMain.handle('file:read', async (_e, relPath) => {
  const ws = ensureWorkspace();
  return ws.readText(relPath);
});

/* ------------------------------------------------------------------ */
/* IPC: agent                                                          */
/* ------------------------------------------------------------------ */
ipcMain.handle('agent:start', async (_e, userText) => {
  // If no workspace is open yet, offer the folder picker right away.
  if (!workspace) {
    const picked = await dialog.showOpenDialog(mainWindow, {
      properties: ['openDirectory', 'createDirectory']
    });
    if (picked.canceled || picked.filePaths.length === 0) {
      throw new Error('작업 폴더가 열려 있지 않습니다. 먼저 폴더를 열어 주세요.');
    }
    workspace = new Workspace(picked.filePaths[0]);
    const tree = await workspace.tree();
    send('workspace:changed', { root: workspace.root, tree });
  }
  const cfg = settings.data();
  if (!cfg.apiBaseUrl || !cfg.apiKey || !cfg.model) {
    throw new Error('API 설정이 완료되지 않았습니다. 설정에서 baseURL / API 키 / 모델을 지정해 주세요.');
  }
  if (activeSession && activeSession.running) {
    throw new Error('에이전트가 이미 실행 중입니다.');
  }
  activeSession = new AgentSession(workspace, cfg, {
    onEvent: (event) => send('agent:event', event)
  });
  activeSession.run(userText).catch((err) => {
    send('agent:event', { type: 'error', message: String(err && err.message || err) });
  });
  return { sessionId: activeSession.id };
});

ipcMain.handle('agent:stop', () => {
  if (activeSession) activeSession.abort();
  return true;
});

ipcMain.handle('agent:approve', (_e, { callId, approved }) => {
  if (activeSession) activeSession.resolveApproval(callId, approved);
  return true;
});

ipcMain.handle('agent:clear', () => {
  if (activeSession) activeSession.abort();
  activeSession = null;
  return true;
});
