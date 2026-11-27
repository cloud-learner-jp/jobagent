"use client";

/**
 * 少しずつ届くエージェントの文章を、文ごとに読み上げるフック
 * ------------------------------------------------------------
 *   const speech = useSpeechStream({ onSpeakingChange });
 *   speech.push(delta)  … 文字が届くたびに呼ぶ（文が区切れたら読み上げる）
 *   speech.flush()      … 応答が終わったら呼ぶ（区切れていない残りも読む）
 *   speech.cancel()     … ユーザーが話し始めた・画面を離れたときに止める。
 *                         その応答の残りは、届いても読まない（マイクで聞き取り中に声を出さないため）
 *   speech.begin()      … 次の応答を待つ前に呼ぶ（読み上げを再開する）
 *   speech.spokenText() … 今の応答で読み上げる（読み上げた）文章。会話モードの割り込みで、マイクが拾った声が
 *                         エージェント自身の声かを見分けるのに使う
 *
 * onSpeakingChange(true/false) で「声が出ているか」を知らせる（アバターの口パクに使う）。
 * onActiveChange(true/false) は「話し中か、話す順番待ちの文があるか」。会話モードで、話し終えてから聞き取りを始めるのに使う。
 * 音声が「なし」のときは何もしない。
 */
import { useCallback, useEffect, useMemo, useRef } from "react";
import { getSpeechEngine } from "@/lib/speech/engine";
import { takeSentences, cleanForSpeech } from "@/lib/speech/text";
import { VOICE_PROFILES } from "@/lib/speech/voice-profiles";
import { useTheme } from "@/components/theme/theme-provider";
import { useVoice } from "./voice-provider";

type Options = {
  onSpeakingChange: (speaking: boolean) => void;
  onActiveChange?: (active: boolean) => void;
};

export function useSpeechStream({ onSpeakingChange, onActiveChange }: Options) {
  const { enabled } = useVoice();
  const { theme } = useTheme();
  const buffer = useRef("");
  const pending = useRef(0); // 話し中＋順番待ちの文の数。0 になったら話し終わり
  const generation = useRef(0); // cancel のたびに増やし、止めた後に届く古い終了通知を無視する
  const muted = useRef(false); // cancel 後、次の begin までは読まない
  const spoken = useRef(""); // 今の応答で読み上げに回した文章（begin で空にする）

  // 最新の値をコールバックから読めるように ref にも入れておく
  const enabledRef = useRef(enabled);
  const themeRef = useRef(theme);
  const onChangeRef = useRef(onSpeakingChange);
  const onActiveRef = useRef(onActiveChange);
  enabledRef.current = enabled;
  themeRef.current = theme;
  onChangeRef.current = onSpeakingChange;
  onActiveRef.current = onActiveChange;

  const speakOne = useCallback((sentence: string) => {
    const gen = generation.current;
    if (pending.current === 0) onActiveRef.current?.(true);
    pending.current += 1;
    getSpeechEngine().speak(sentence, VOICE_PROFILES[themeRef.current], {
      onStart: () => {
        if (gen === generation.current) onChangeRef.current(true);
      },
      onEnd: () => {
        if (gen !== generation.current) return;
        pending.current = Math.max(0, pending.current - 1);
        if (pending.current === 0) {
          onChangeRef.current(false);
          onActiveRef.current?.(false);
        }
      },
    });
  }, []);

  const push = useCallback(
    (delta: string) => {
      if (!enabledRef.current || muted.current) return;
      spoken.current += delta;
      const { sentences, rest } = takeSentences(buffer.current + delta);
      buffer.current = rest;
      sentences.forEach(speakOne);
    },
    [speakOne],
  );

  const flush = useCallback(() => {
    if (!enabledRef.current || muted.current) return;
    const rest = cleanForSpeech(buffer.current);
    buffer.current = "";
    if (rest) speakOne(rest);
  }, [speakOne]);

  const cancel = useCallback(() => {
    generation.current += 1;
    muted.current = true;
    buffer.current = "";
    pending.current = 0;
    getSpeechEngine().cancel();
    onChangeRef.current(false);
    onActiveRef.current?.(false);
  }, []);

  const begin = useCallback(() => {
    muted.current = false;
    buffer.current = "";
    spoken.current = "";
  }, []);

  const spokenText = useCallback(() => spoken.current, []);

  // 音声を「なし」にしたら、話している途中でも止める
  useEffect(() => {
    if (!enabled) cancel();
  }, [enabled, cancel]);

  // 画面を離れたら止める（別のページに移っても話し続けないように）
  useEffect(() => cancel, [cancel]);

  // 毎回同じオブジェクトを返す（使う側の useCallback の依存が、描き直しのたびに変わらないように）
  return useMemo(() => ({ push, flush, cancel, begin, spokenText }), [push, flush, cancel, begin, spokenText]);
}
