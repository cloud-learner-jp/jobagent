/**
 * ブラウザの音声認識（Web Speech API の SpeechRecognition）の薄い包み
 * ------------------------------------------------------------
 * - Chrome / Edge / Safari は `webkitSpeechRecognition` という名前で持っている。Firefox には無い
 * - Chrome / Edge は、話した音声をブラウザの会社のサーバーに送って文字にする（ネット接続が必要）
 * - TypeScript の標準の型定義には入っていないので、使う分だけ自分で型を書く
 *
 * 読み上げ（engine.ts）と同じく、画面はここの関数だけを使う。
 * 後で Amazon Transcribe などに替えるときは、この中身を差し替える。
 */

// ---- 使う分だけの型（ブラウザの SpeechRecognition の一部） ----
type RecognitionAlternative = { transcript: string };
type RecognitionResult = { isFinal: boolean; 0: RecognitionAlternative; length: number };
type RecognitionResultEvent = { results: { length: number; [i: number]: RecognitionResult } };
type RecognitionErrorEvent = { error: string };

interface BrowserRecognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: RecognitionResultEvent) => void) | null;
  onerror: ((e: RecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  onspeechstart: (() => void) | null;
  onspeechend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionConstructor = new () => BrowserRecognition;

function getConstructor(): RecognitionConstructor | null {
  if (typeof window === "undefined") return null;
  // 【TypeScript基本】window に無い（型定義に無い）名前は、いったん形を決めて読む
  const w = window as unknown as { SpeechRecognition?: RecognitionConstructor; webkitSpeechRecognition?: RecognitionConstructor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

/** この環境で音声認識が使えるか（使えなければマイクボタンを出さない） */
export function isRecognitionSupported(): boolean {
  return getConstructor() !== null;
}

export type RecognitionHandlers = {
  /** 聞き取った文字。finalText は確定した部分、interim は話している途中の仮の部分 */
  onText: (finalText: string, interim: string) => void;
  /** 声を拾い始めた／やんだ（波形のアニメーションに使う） */
  onVoiceActivity: (speaking: boolean) => void;
  /** 聞き取りが終わった（止めた・黙っていた・エラーのどれでも呼ぶ） */
  onEnd: () => void;
  /** 利用者に伝えるべきエラー（マイクが許可されていない等）。伝えなくてよいものは呼ばない */
  onError: (message: string) => void;
};

// エラーの種類 → 画面に出す説明。no-speech（黙っていた）と aborted（自分で止めた）は出さない
const ERROR_MESSAGES: Record<string, string> = {
  "not-allowed": "マイクの使用が許可されていません。アドレスバーの鍵のマークから許可してください",
  "service-not-allowed": "このブラウザでは音声入力を使えない設定になっています",
  "audio-capture": "マイクが見つかりません。接続を確認してください",
  network: "音声認識に接続できませんでした（ネット接続が必要です）",
  "language-not-supported": "日本語の音声認識に対応していません",
};

export type Recognizer = { stop: () => void; abort: () => void };

/** 日本語の聞き取りを始める。返り値の stop()（確定してから止める）/ abort()（すぐ止める）で止める */
export function startRecognition(handlers: RecognitionHandlers): Recognizer | null {
  const Ctor = getConstructor();
  if (!Ctor) return null;
  const r = new Ctor();
  r.lang = "ja-JP";
  r.continuous = true; // 少し黙っても続けて聞く（長く黙るとブラウザ側で止まる）
  r.interimResults = true; // 話している途中の文字も受け取る（入力欄にすぐ出すため）

  r.onresult = (e) => {
    // results には、この聞き取りで話した内容が最初から全部入っている。毎回つなげ直す
    let finalText = "";
    let interim = "";
    for (let i = 0; i < e.results.length; i++) {
      const res = e.results[i];
      if (res.isFinal) finalText += res[0].transcript;
      else interim += res[0].transcript;
    }
    handlers.onText(finalText, interim);
  };
  r.onspeechstart = () => handlers.onVoiceActivity(true);
  r.onspeechend = () => handlers.onVoiceActivity(false);
  r.onerror = (e) => {
    const msg = ERROR_MESSAGES[e.error];
    if (msg) handlers.onError(msg);
  };
  r.onend = () => {
    handlers.onVoiceActivity(false);
    handlers.onEnd();
  };

  try {
    r.start();
  } catch {
    return null; // すでに別の聞き取りが動いている等
  }
  return { stop: () => r.stop(), abort: () => r.abort() };
}
