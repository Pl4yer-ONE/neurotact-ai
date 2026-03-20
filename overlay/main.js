const { app, BrowserWindow, screen } = require('electron')
const path = require('path')

function createOverlay() {
  const { width, height } = screen.getPrimaryDisplay().workAreaSize

  const win = new BrowserWindow({
    width: 340,
    height: 240,
    x: width - 360,
    y: 20,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    focusable: false,
    resizable: false,
    hasShadow: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    }
  })

  // Click-through: mouse events pass to the game underneath
  win.setIgnoreMouseEvents(true, { forward: true })

  // Prevent window from being hidden by CS2
  win.setVisibleOnAllWorkspaces(true)

  win.loadFile(path.join(__dirname, 'renderer', 'index.html'))

  // Don't show in alt-tab
  win.setSkipTaskbar(true)
}

app.whenReady().then(createOverlay)

app.on('window-all-closed', () => {
  app.quit()
})
