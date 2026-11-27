"use client";

/**
 * 音声入力のフック（マイクボタンと入力欄をつなぐ）
 * ------------------------------------------------------------
 *   const mic = useVoiceInput({ getText, setText, onListenStart });
 *   mic.available  … マイクボタンを出してよいか（対応ブラウザ かつ 音声あり）
 *   mic.toggle()   … 聞き取りを始める／止める
 *   mic.listening  … 聞き取り中か
 *   mic.speaking   … 声を拾っている最中か（波形を動かす）
 *
 * 聞き取った文字は、始めたときに入力欄にあった文の後ろに足していく。自動では送信しない
 * （送る前に入力欄で確認・修正できるように）。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { isRecognitionSupported, startRecognition, type Recognizer } from "@/lib/speech/recognition";
import { useVoice } from "./voice-provider";

type Options = {
  getText: () => string;
  setText: (text: string) => void;
  /** 聞き取りを始める直前に呼ぶ（エージェントの読み上げを止めて、その声を拾わないようにする） */
  onListenStart?: () => void;
};

export function useVoiceInput({ getText, setText, onListenStart }: Options) {
  const { enabled } = useVoice();
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recognizer = useRef<Recognizer | null>(null);

  // 対応しているかはブラウザでしか分からないので、画面が出た後に調べる
  useEffect(() => setSupported(isRecognitionSupported()), []);

  const abort = useCallback(() => {
    recognizer.current?.abort();
    recognizer.current = null;
    setListening(false);
    setSpeaking(false);
  }, []);

  const start = useCallback(() => {
    setError(null);
    onListenStart?.();
    // 始めたときの入力欄の文。日本語は区切りの空白がいらないので、そのままつなげる
    const base = getText();
    const r = startRecognition({
      onText: (finalText, interim) => setText(base + finalText + interim),
      onVoiceActivity: setSpeaking,
      onEnd: () => {
        recognizer.current = null;
        setListening(false);
      },
      onError: setError,
    });
    if (!r) {
      setError("音声入力を始められませんでした。もう一度押してください");
      return;
    }
    recognizer.current = r;
    setListening(true);
  }, [getText, setText, onListenStart]);

  const toggle = useCallback(() => {
    if (recognizer.current) {
      recognizer.current.stop(); // 話した途中の分も確定させてから止める
    } else {
      start();
    }
  }, [start]);

  const available = supported && enabled;

  // 「音声なし」に切り替えたら、聞き取り中でも止める（マイクボタンも消える）
  useEffect(() => {
    if (!available) abort();
  }, [available, abort]);

  // 画面を離れたら止める
  useEffect(() => abort, [abort]);

  return { available, listening, speaking, error, toggle, abort };
}
