/**
 * 読み上げ（音声合成）の差し替え口
 * ------------------------------------------------------------
 * 画面は SpeechEngine という「形」だけを知っていて、中身（どの仕組みで声を出すか）は知らない。
 * 今はブラウザの読み上げ機能（Web Speech API）で動かし、後で Amazon Polly に切り替えるときは
 * 同じ形の PollyEngine を作って getSpeechEngine() の中を1行変えるだけでよい。
 *
 *   Polly にするときの想定：
 *     バックエンドに /api/tts を作り、Polly の SynthesizeSpeech で音声（mp3）を返す。
 *     PollyEngine.speak() はそれを取得して <audio> で再生し、再生開始・終了で onStart / onEnd を呼ぶ。
 *     （Polly の認証情報はバックエンドの IAM ロールで扱い、ブラウザには渡さない）
 */
import { BrowserSpeechEngine } from "./browser-engine";

// テーマごとの声の設定（どのエンジンでも使える、共通の言い方にしておく）
export type VoiceProfile = {
  lang: string; // 例: "ja-JP"
  rate: number; // 話す速さ。1 が標準
  pitch: number; // 声の高さ。1 が標準（0〜2）
  volume: number; // 音量 0〜1
  // 使いたい声の名前の候補（前にあるほど優先）。見つからなければ、その言語の最初の声
  preferredVoices: string[];
  // Polly に切り替えたときに使う声の ID（例: "Takumi"）。ブラウザ版では使わない
  pollyVoiceId?: string;
};

export type SpeakHandlers = {
  onStart?: () => void; // 声が出始めた
  onEnd?: () => void; // 話し終えた（途中で止めた場合も呼ぶ）
};

/** 読み上げエンジンの「形」。ブラウザ版・Polly 版のどちらもこの形で作る */
export interface SpeechEngine {
  /** この環境で使えるか（使えなければ、音声の切り替えを押せないようにする） */
  isSupported(): boolean;
  /** 文を1つ読み上げる。前の文を話している途中なら、その後に順番に話す */
  speak(text: string, profile: VoiceProfile, handlers?: SpeakHandlers): void;
  /** 話している途中の文と、順番待ちの文をすべて止める */
  cancel(): void;
}

let engine: SpeechEngine | null = null;

/** 使う読み上げエンジン。ここを変えれば、画面側を変えずに Polly などへ切り替えられる */
export function getSpeechEngine(): SpeechEngine {
  engine ??= new BrowserSpeechEngine();
  return engine;
}
