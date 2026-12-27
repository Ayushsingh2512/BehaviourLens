export default { devIndicators: false, experimental: { cpus: 2 }, ...(process.env.BL_STANDALONE ? {output: "standalone"} : {}) };
