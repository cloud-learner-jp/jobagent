/**
 * UI テーマ（シンプル / 劇画）
 * ------------------------------------------------------------
 * <html data-theme="simple|gekiga"> を切り替えると、globals.css の色の変数が切り替わる。
 * 選んだテーマはブラウザの localStorage に保存する。
 * localStorage が使えない環境（プライベートブラウズ・設定で無効など）では、読み書きが例外になるので
 * try/catch で受け止めて、既定値（シンプル）で動かす。
 */
export const THEMES = ["simple", "gekiga"] as const;
// 【TypeScript基本①】(typeof THEMES)[number] は「配列の要素のどれか」の型 → "simple" | "gekiga"
export type Theme = (typeof THEMES)[number];

export const DEFAULT_THEME: Theme = "simple";
export const THEME_STORAGE_KEY = "jobagent.theme";

export const THEME_LABEL: Record<Theme, string> = {
  simple: "シンプル",
  gekiga: "劇画",
};

export function isTheme(value: unknown): value is Theme {
  return typeof value === "string" && (THEMES as readonly string[]).includes(value);
}

export function readStoredTheme(): Theme {
  try {
    const v = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(v) ? v : DEFAULT_THEME;
  } catch {
    return DEFAULT_THEME;
  }
}

export function storeTheme(theme: Theme): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // 保存できなくても、今開いている画面では切り替わる（次に開くと既定値に戻る）
  }
}

/**
 * 最初の描画の前に <head> で実行する小さなスクリプト（layout.tsx で埋め込む）。
 * React が動き出す前にテーマを適用するので、劇画を選んでいる人にシンプルの色が一瞬見えることがない。
 */
export const THEME_INIT_SCRIPT = `(function(){var t="${DEFAULT_THEME}";try{var v=localStorage.getItem("${THEME_STORAGE_KEY}");if(${JSON.stringify(
  THEMES,
)}.indexOf(v)>=0)t=v}catch(e){}document.documentElement.dataset.theme=t})();`;
