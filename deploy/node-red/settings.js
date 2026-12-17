module.exports = {
  uiPort: 1880,
  flowFile: "flows.json",
  editorTheme: { projects: { enabled: false }, readOnly: true },
  contextStorage: { default: { module: "localfilesystem" } },
  httpRequestTimeout: 4000,
  logging: { console: { level: "info", metrics: false, audit: false } }
};
