"use client";

import { useCallback, useRef, useState, type KeyboardEvent } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowUp, Mic, Square } from "lucide-react";
import { cn } from "@/lib/utils";
import { useVoiceInput } from "@/components/voice/use-voice-input";
import { VoiceWave } from "@/components/voice/voice-wave";

type Props = {
  disabled: boolean;
  onSend: (text: string) => void;
  /** マイクで聞き取りを始める直前に呼ぶ（読み上げを止めるため） */
  onListenStart?: () => void;
};

export function ChatInput({ disabled, onSend, onListenStart }: Props) {
  const [text, setText] = useState("");
  // 音声入力のフックから「今の入力欄の文」を読めるように ref にも入れておく
  const textRef = useRef(text);
  textRef.current = text;
  const getText = useCallback(() => textRef.current, []);

  const mic = useVoiceInput({ getText, setText, onListenStart });

  const send = () => {
    const t = text.trim();
    if (!t || disabled) return;
    mic.abort(); // 聞き取り中に送ったら、聞き取りは止める（送った後に文字が入らないように）
    onSend(t);
    setText("");
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // 日本語入力の変換中（isComposing）の Enter は送信しない
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div>
      <div
        className={cn(
          "rounded-2xl border border-border-strong bg-card/90 p-2 pl-4 backdrop-blur",
          "focus-within:border-primary/50 focus-within:shadow-[0_0_0_3px_rgb(124_140_255/0.12)]",
          mic.listening && "border-primary/60",
        )}
      >
        {/* 聞き取り中だけ、入力欄の上に波形を出す */}
        <AnimatePresence initial={false}>
          {mic.listening && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="flex items-center gap-3 pt-1 pb-0.5" role="status">
                <VoiceWave active={mic.speaking} />
                <span className="text-[11px] text-muted-foreground">
                  {mic.speaking ? "聞き取っています…" : "どうぞ話してください"}（■で止める。送る前に直せます）
                </span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex items-end gap-2">
          <textarea
            value={text}
            onChange={(e) => {
              // 聞き取り中に手で直し始めたら、聞き取りは止める（直した文が上書きされないように）
              if (mic.listening) mic.abort();
              setText(e.target.value);
            }}
            onKeyDown={onKeyDown}
            rows={1}
            placeholder={mic.available ? "自由に答えてください（🎤で音声入力 / Shift+Enter で改行）" : "自由に答えてください（Shift+Enter で改行）"}
            className="max-h-40 min-h-[36px] flex-1 resize-none bg-transparent py-2 text-sm outline-none placeholder:text-muted-foreground/70 field-sizing-content"
          />
          {/* マイクは、対応ブラウザで「音声あり」のときだけ出す */}
          {mic.available && (
            <button
              type="button"
              onClick={mic.toggle}
              aria-pressed={mic.listening}
              aria-label={mic.listening ? "音声入力を止める" : "音声で入力する"}
              title={mic.listening ? "音声入力を止める" : "音声で入力する"}
              className={cn(
                "relative grid size-9 shrink-0 place-items-center rounded-xl border transition-colors",
                mic.listening
                  ? "border-primary bg-primary/15 text-primary"
                  : "border-border text-muted-foreground hover:text-foreground",
              )}
            >
              {/* 聞き取り中は、ボタンのまわりがゆっくり光る */}
              {mic.listening && <span className="absolute inset-0 animate-ping rounded-xl border border-primary/60" />}
              {mic.listening ? <Square className="size-3.5 fill-current" /> : <Mic className="size-4" />}
            </button>
          )}
          <button
            type="button"
            onClick={send}
            disabled={disabled || !text.trim()}
            aria-label="送信"
            className="grid size-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-cyan text-primary-foreground transition-opacity disabled:opacity-30"
          >
            <ArrowUp className="size-4" />
          </button>
        </div>
      </div>
      {mic.error && (
        <p role="alert" className="mt-1.5 px-1 text-[11px] text-warning">
          {mic.error}
        </p>
      )}
    </div>
  );
}
