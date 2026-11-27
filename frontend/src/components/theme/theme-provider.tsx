"use client";

/**
 * 【TypeScript基本②の応用：Context（コンテキスト）】
 * ------------------------------------------------------------
 * 「今のテーマ」のように、画面のあちこちの部品が使う値は、props で何段も渡すと大変。
 * createContext で「共有の置き場」を作り、Provider で囲んだ中なら
 * どの部品からでも useTheme() で読み書きできるようにする。
 */
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { DEFAULT_THEME, readStoredTheme, storeTheme, type Theme } from "@/lib/theme";

type ThemeContextValue = {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  // ブラウザでテーマを読み終えたか。読み終えるまでは、テーマで絵が変わる部品を控えめに出す
  ready: boolean;
};

const ThemeContext = createContext<ThemeContextValue>({
  theme: DEFAULT_THEME,
  setTheme: () => {},
  ready: false,
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // サーバーでは localStorage が読めないので、最初は既定値。ブラウザで描いた後に保存値を読む
  const [theme, setThemeState] = useState<Theme>(DEFAULT_THEME);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setThemeState(readStoredTheme());
    setReady(true);
  }, []);

  const setTheme = useCallback((next: Theme) => {
    setThemeState(next);
    storeTheme(next);
    document.documentElement.dataset.theme = next; // 色の変数（globals.css）を切り替える
  }, []);

  return <ThemeContext.Provider value={{ theme, setTheme, ready }}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}
