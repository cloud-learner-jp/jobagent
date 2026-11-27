import type { Metadata } from "next";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "@fontsource-variable/noto-sans-jp";
// 見出し用の丸みのある書体（日本語の文字も含む。使った文字の分だけ読み込まれる）
import "@fontsource/zen-maru-gothic/500.css";
import "@fontsource/zen-maru-gothic/700.css";
import "./globals.css";
import { MotionProvider } from "@/components/motion/motion-provider";
import { ThemeProvider } from "@/components/theme/theme-provider";
import { THEME_INIT_SCRIPT } from "@/lib/theme";

export const metadata: Metadata = {
  title: "Job Agent",
  description: "自律型マルチエージェントの転職活動アシスタント",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // data-theme はブラウザ側のスクリプトが付けるので、サーバーの HTML と違っても警告を出さない
    <html lang="ja" data-theme="simple" suppressHydrationWarning>
      <head>
        {/* 最初の描画の前に、保存されたテーマを適用する（ちらつき防止） */}
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="antialiased">
        <ThemeProvider>
          <MotionProvider>{children}</MotionProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
