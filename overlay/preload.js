const { contextBridge } = require('electron')

contextBridge.exposeInMainWorld('neurotact', {
  version: '0.1.0',
  platform: process.platform,
})
