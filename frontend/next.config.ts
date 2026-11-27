import type { NextConfig } from "next";

const API_BASE = process.env.API_BASE_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // ブラウザからの /api/* を FastAPI に転送する。
  // これでブラウザは同じドメインに話しかけるだけでよく、CORS 設定も不要になる。
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_BASE}/api/:path*` }];
  },
  // コンテナで動かすための最小構成ビルド（AWS デプロイ時に使う）
  output: "standalone",
  // 開発中だけ出る Next.js のボタン（黒丸の N）。既定の左下だとメニューの「設定」に重なって押せないため右下へ
  devIndicators: { position: "bottom-right" },
  experimental: {
    // rewrite の中継で、バックエンドからの応答を待つ上限（ミリ秒）。既定の30秒だと、
    // 求人の採点（LLM の応答に30秒以上かかることがある）の途中で接続が切れるため延ばす
    proxyTimeout: 180_000,
  },
};

export default nextConfig;
