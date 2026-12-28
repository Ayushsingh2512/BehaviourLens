export default {
  devIndicators: false,
  staticPageGenerationTimeout: 240,
  experimental: { cpus: 2 },
  ...(process.env.BL_STANDALONE ? { output: "standalone" } : {}),
};
