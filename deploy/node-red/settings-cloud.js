module.exports = {
    uiPort: Number(process.env.PORT || 1880),
    uiHost: "::",

    flowFile: "/opt/telco/flows.json",

    httpAdminRoot: false,

    contextStorage: {
        default: {
            module: "localfilesystem"
        }
    },

    httpRequestTimeout: 4000,

    logging: {
        console: {
            level: "info",
            metrics: false,
            audit: false
        }
    }
};
