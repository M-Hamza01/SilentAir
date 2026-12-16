/** Proxies /api to the single FastAPI backend, so every laptop only talks to this web server. */
export default {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${process.env.SILENTAIR_API ?? "http://127.0.0.1:8000"}/api/:path*` }];
  },
};
