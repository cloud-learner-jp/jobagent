import type { Metadata } from "next";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "@fontsource-variable/noto-sans-jp";
// 見出し用の丸みのある書体（日本語の文字も含む。使った文字の分だけ読み込まれる）
import "@fontsource/zen-maru-gothic/500.css";
import "@fontsource/zen-maru-gothic/700.css";
import "./globals.css";
import { MotionProvider } from "@/components/motion/motion-provider";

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
    <html lang="ja">
      <body className="antialiased">
        <MotionProvider>{children}</MotionProvider>
      </body>
    </html>
  );
}
