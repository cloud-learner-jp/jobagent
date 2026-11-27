/**
 * localStorage の安全な読み書き
 * ------------------------------------------------------------
 * プライベートブラウズや設定でストレージが使えないと、読み書きが例外になる。
 * ここで受け止めて、読めなければ null、書けなければ何もしない（画面はそのまま動く）。
 */
export function readStorage(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function writeStorage(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // 保存できなくても、今開いている画面では設定が効く（次に開くと既定値に戻る）
  }
}
