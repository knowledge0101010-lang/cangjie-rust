'use strict';
/**
 * Preload bridge: the ONLY surface the renderer can use.
 * No Node APIs leak into the page context.
 */
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('agentApp', {
  // app info
  version: () => ipcRenderer.invoke('app:version'),
  platform: () => ipcRenderer.invoke('app:platform'),

  // workspace
  openWorkspace: () => ipcRenderer.invoke('workspace:open'),
  currentWorkspace: () => ipcRenderer.invoke('workspace:current'),
  refreshWorkspace: () => ipcRenderer.invoke('workspace:refresh'),
  readWorkspaceFile: (relPath) => ipcRenderer.invoke('file:read', relPath),

  // settings
  getSettings: () => ipcRenderer.invoke('settings:get'),
  setSettings: (patch) => ipcRenderer.invoke('settings:set', patch),

  // agent control
  startAgent: (text) => ipcRenderer.invoke('agent:start', text),
  stopAgent: () => ipcRenderer.invoke('agent:stop'),
  clearAgent: () => ipcRenderer.invoke('agent:clear'),
  approveTool: (callId, approved) => ipcRenderer.invoke('agent:approve', { callId, approved }),

  // main -> renderer events
  on: (channel, listener) => {
    const allowed = ['agent:event', 'workspace:changed'];
    if (!allowed.includes(channel)) return () => {};
    const wrapped = (_e, payload) => listener(payload);
    ipcRenderer.on(channel, wrapped);
    return () => ipcRenderer.removeListener(channel, wrapped);
  }
});
