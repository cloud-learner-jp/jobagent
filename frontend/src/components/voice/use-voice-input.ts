"use client";

/**
 * 音声入力のフック（マイクボタンと入力欄をつなぐ）
 * ------------------------------------------------------------
 *   const mic = useVoiceInput({ getText, setText, onListenStart, onAutoSend, onAutoEmpty });
 *   mic.available       … マイクボタンを出してよいか（対応ブラウザ かつ 音声あり）
 *   mic.toggle()        … 聞き取りを始める／止める（ふつうの音声入力）
 *   mic.start({ auto }) … auto=true は会話モード：黙ったら自動で止めて onAutoSend を呼ぶ
 *   mic.abort()         … すぐ止める（送らない）
 *   mic.listening / mic.speaking … 聞き取り中か / 声を拾っている最中か（波形を動かす）
 *
 * ふつうの音声入力では、聞き取った文字を入力欄に足すだけで、自動では送信しない
 * （送る前に入力欄で確認・修正できるように）。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { isRecognitionSupported, startRecognition, type Recognizer } from "@/lib/speech/recognition";
import { useVoice } from "./voice-provider";

// 会話モードで「話し終えた」とみなす無音の長さ。短いと考え中に送られ、長いと待たされる
const SILENCE_MS = 1600;

type Options = {
  getText: () => string;
  setText: (text: string) => void;
  /** 聞き取りを始める直前に呼ぶ（エージェントの読み上げを止めて、その声を拾わないようにする） */
  onListenStart?: () => void;
  /** 会話モード：話し終えたら、聞き取った文（入力欄の文）を渡す */
  onAutoSend?: (text: string) => void;
  /** 会話モード：何も話さないまま聞き取りが終わった */
  onAutoEmpty?: () => void;
};

// 1回の聞き取りの状態。止めた後に届く古い通知と混ざらないよう、聞き取りごとに作り直す
type Session = { recognizer: Recognizer; auto: boolean; heard: boolean; cancelled: boolean; text: string };

export function useVoiceInput({ getText, setText, onListenStart, onAutoSend, onAutoEmpty }: Options) {
  const { enabled } = useVoice();
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [auto, setAuto] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const session = useRef<Session | null>(null);
  const silenceTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  // 最新のコールバックを ref で持つ（聞き取りの途中で親が描き直されても、古い関数を呼ばないように）
  const handlers = useRef({ getText, setText, onListenStart, onAutoSend, onAutoEmpty });
  handlers.current = { getText, setText, onListenStart, onAutoSend, onAutoEmpty };

  // 対応しているかはブラウザでしか分からないので、画面が出た後に調べる
  useEffect(() => setSupported(isRecognitionSupported()), []);

  const abort = useCallback(() => {
    clearTimeout(silenceTimer.current);
    const s = session.current;
    if (s) {
      s.cancelled = true; // この後に来る終了通知では、自動送信しない
      s.recognizer.abort();
    }
    session.current = null;
    setListening(false);
    setSpeaking(false);
  }, []);

  const start = useCallback(({ auto = false }: { auto?: boolean } = {}) => {
    if (session.current) return;
    setError(null);
    handlers.current.onListenStart?.();
    // 始めたときの入力欄の文。日本語は区切りの空白がいらないので、そのままつなげる
    const base = handlers.current.getText();
    const s: Session = { recognizer: { stop: () => {}, abort: () => {} }, auto, heard: false, cancelled: false, text: base };

    const r = startRecognition({
      onText: (finalText, interim) => {
        if (s.cancelled) return;
        s.text = base + finalText + interim;
        handlers.current.setText(s.text);
        if (finalText || interim) s.heard = true;
        // 会話モード：文字が届くたびに無音のタイマーを延ばす。止まったら「話し終えた」
        if (s.auto) {
          clearTimeout(silenceTimer.current);
          silenceTimer.current = setTimeout(() => s.recognizer.stop(), SILENCE_MS);
        }
      },
      onVoiceActivity: (v) => {
        if (!s.cancelled) setSpeaking(v);
      },
      onEnd: () => {
        clearTimeout(silenceTimer.current);
        if (session.current === s) {
          session.current = null;
          setListening(false);
          setSpeaking(false);
        }
        if (s.cancelled || !s.auto) return;
        // stop() で確定した最後の文字まで含めて送る（入力欄の表示を待たず、聞き取った文そのものを使う）
        const text = s.text.trim();
        if (s.heard && text) handlers.current.onAutoSend?.(text);
        else handlers.current.onAutoEmpty?.();
      },
      onError: (msg) => {
        if (!s.cancelled) setError(msg);
      },
    });
    if (!r) {
      setError("音声入力を始められませんでした。もう一度押してください");
      return;
    }
    s.recognizer = r;
    session.current = s;
    setAuto(auto);
    setListening(true);
  }, []);

  const toggle = useCallback(() => {
    // 聞き取り中なら止める（話した途中の分も確定させる）。会話モードなら、そのまま送信になる
    if (session.current) session.current.recognizer.stop();
    else start();
  }, [start]);

  const available = supported && enabled;

  // 「音声なし」に切り替えたら、聞き取り中でも止める（マイクボタンも消える）
  useEffect(() => {
    if (!available) abort();
  }, [available, abort]);

  // 画面を離れたら止める
  useEffect(() => abort, [abort]);

  return { available, listening, auto, speaking, error, start, toggle, abort };
}
