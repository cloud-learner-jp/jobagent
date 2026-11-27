"use client";

import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowUp, AudioLines, Mic, Square } from "lucide-react";
import { cn } from "@/lib/utils";
import { useVoiceInput } from "@/components/voice/use-voice-input";
import { VoiceWave } from "@/components/voice/voice-wave";

// 会話モードで、何も話さないまま聞き取りが終わったら何回で会話モードを止めるか
// （ブラウザは数秒黙ると聞き取りを止める。ずっとマイクを開けっぱなしにしないため）
const MAX_SILENT_TURNS = 3;

type Props = {
  disabled: boolean;
  onSend: (text: string) => void;
  /** マイクで聞き取りを始める直前に呼ぶ（読み上げを止めるため） */
  onListenStart?: () => void;
  /** エージェントの応答も読み上げも終わったか（会話モードで、聞き取りを始めてよいか） */
  agentIdle?: boolean;
  /** エージェントが読み上げ中か（会話モードで、割り込み待ちの聞き取りをする） */
  agentSpeaking?: boolean;
  /** 割り込み：拾った声がエージェント自身の読み上げか */
  isEcho?: (heard: string) => boolean;
  /** 割り込み：ユーザーが話し始めた（読み上げを止める） */
  onBargeIn?: () => void;
};

export function ChatInput({ disabled, onSend, onListenStart, agentIdle = true, agentSpeaking = false, isEcho, onBargeIn }: Props) {
  const [text, setText] = useState("");
  // 会話モード：エージェントが話し終えたら自動で聞き取り、黙ったら自動で送る（ChatGPT の音声会話のような形）
  const [conversation, setConversation] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const silentTurns = useRef(0);
  // 会話モードで、応答が届いている途中に話し終えたら、応答が終わってから送る（応答が重ならないように）
  const [pendingSend, setPendingSend] = useState(false);

  // 音声入力のフックから「今の入力欄の文」を読めるように ref にも入れておく
  const textRef = useRef(text);
  textRef.current = text;
  const getText = useCallback(() => textRef.current, []);
  const disabledRef = useRef(disabled);
  disabledRef.current = disabled;

  const mic = useVoiceInput({
    getText,
    setText,
    onListenStart,
    onAutoSend: (t) => {
      silentTurns.current = 0;
      if (disabledRef.current) {
        setText(t);
        setPendingSend(true);
        return;
      }
      onSend(t);
      setText("");
    },
    onAutoEmpty: () => {
      silentTurns.current += 1;
      if (silentTurns.current >= MAX_SILENT_TURNS) {
        setConversation(false);
        setNotice("しばらく声が聞こえなかったので、会話モードを止めました");
      }
    },
  });

  // 「音声なし」やマイク非対応なら、会話モードも使えない
  const conversationOn = conversation && mic.available;

  // 会話モード：エージェントが話し終えて、入力欄が空なら、少し待って聞き取りを始める
  // （入力欄に文があるときは、手で直している最中なので始めない）
  const canAutoListen = conversationOn && agentIdle && !disabled && !mic.listening && !mic.error && !text.trim();
  const startListening = mic.start; // useCallback で作られた、毎回同じ関数
  useEffect(() => {
    if (!canAutoListen) return;
    const t = setTimeout(() => startListening({ auto: true }), 500);
    return () => clearTimeout(t);
  }, [canAutoListen, startListening]);

  // 会話モードの割り込み：エージェントが読み上げている最中から聞いておく。
  // ユーザーが話し始めたら（エージェントの声でなければ）読み上げを止めて、そのまま聞き取る
  const canStandby =
    conversationOn && agentSpeaking && !!isEcho && !!onBargeIn && !mic.listening && !mic.error && !text.trim();
  useEffect(() => {
    if (!canStandby || !isEcho || !onBargeIn) return;
    const t = setTimeout(() => startListening({ auto: true, standby: { isEcho, onBargeIn } }), 300);
    return () => clearTimeout(t);
  }, [canStandby, isEcho, onBargeIn, startListening]);

  // エージェントが話し終えたら、割り込み待ちをふつうの聞き取りに切り替える。
  // 少し待つのは、読み上げの最後の声が遅れてマイクに入ることがあるため（それを本人の声と間違えないように）
  const releaseStandby = mic.release;
  useEffect(() => {
    if (!mic.standby || agentSpeaking) return;
    const t = setTimeout(releaseStandby, 700);
    return () => clearTimeout(t);
  }, [mic.standby, agentSpeaking, releaseStandby]);

  // 応答が終わったら、待たせていた発言を送る
  useEffect(() => {
    if (!pendingSend || disabled) return;
    setPendingSend(false);
    const t = textRef.current.trim();
    if (t) {
      onSend(t);
      setText("");
    }
  }, [pendingSend, disabled, onSend]);

  // マイクのエラー（許可されていない等）が出たら、会話モードは止める（何度も始め直さないように）
  useEffect(() => {
    if (mic.error) setConversation(false);
  }, [mic.error]);

  const toggleConversation = () => {
    if (conversationOn) {
      setConversation(false);
      setPendingSend(false);
      if (mic.auto) mic.abort();
    } else {
      silentTurns.current = 0;
      setNotice(null);
      setConversation(true);
      // エージェントが待っているなら、押したその場で聞き取りを始める（前のエラー表示も消える）
      if (agentIdle && !disabled && !mic.listening && !text.trim()) mic.start({ auto: true });
    }
  };

  const onMicClick = () => {
    // 聞き取り中なら止める（会話モードなら、そのまま送信）。
    // 止まっているときは聞き取りを始める。エージェントが話している途中なら、それを止めて話せる
    if (mic.standby) {
      // 割り込み待ちの最中に押した＝今すぐ話したい。読み上げを止めて、ふつうの聞き取りに切り替える
      mic.abort();
      mic.start({ auto: true });
    } else if (mic.listening) mic.toggle();
    else mic.start({ auto: conversationOn });
  };

  const send = () => {
    const t = text.trim();
    if (!t || disabled) return;
    mic.abort(); // 聞き取り中に送ったら、聞き取りは止める（送った後に文字が入らないように）
    setPendingSend(false);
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

  const status = mic.standby
    ? "会話モード：話し始めると、読み上げを止めて聞き取ります"
    : pendingSend
      ? "応答が届き終わったら送ります"
      : mic.listening
    ? `${mic.speaking ? "聞き取っています…" : "どうぞ話してください"}${
        mic.auto ? "（黙ると自動で送ります。■ですぐ送信）" : "（■で止める。送る前に直せます）"
      }`
    : conversationOn
      ? disabled || !agentIdle
        ? "会話モード：インタビュアーが話し終えたら、聞き取りを始めます"
        : "会話モード：まもなく聞き取りを始めます"
      : null;

  return (
    <div>
      <div
        className={cn(
          "rounded-2xl border border-border-strong bg-card/90 p-2 pl-4 backdrop-blur",
          "focus-within:border-primary/50 focus-within:shadow-[0_0_0_3px_rgb(124_140_255/0.12)]",
          (mic.listening || conversationOn) && "border-primary/60",
        )}
      >
        {/* 聞き取り中（と会話モード中）は、入力欄の上に波形と状態を出す */}
        <AnimatePresence initial={false}>
          {status && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="flex items-center gap-3 pt-1 pb-0.5" role="status">
                <VoiceWave active={mic.listening && mic.speaking} className={cn((!mic.listening || mic.standby) && "opacity-50")} />
                <span className="text-[11px] text-muted-foreground">{status}</span>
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
          {/* マイクと会話モードは、対応ブラウザで「音声あり」のときだけ出す */}
          {mic.available && (
            <>
              <button
                type="button"
                onClick={toggleConversation}
                aria-pressed={conversationOn}
                aria-label={conversationOn ? "会話モードを終える" : "会話モード（話すだけでやり取りする）"}
                title={conversationOn ? "会話モードを終える" : "会話モード（話すだけでやり取りする）"}
                className={cn(
                  "flex h-9 shrink-0 items-center gap-1 rounded-xl border px-2.5 text-[11px] transition-colors",
                  conversationOn
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border text-muted-foreground hover:text-foreground",
                )}
              >
                <AudioLines className="size-4" />
                <span className="hidden sm:inline">{conversationOn ? "会話中" : "会話"}</span>
              </button>
              <button
                type="button"
                onClick={onMicClick}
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
            </>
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
      {(mic.error || notice) && (
        <p role="alert" className="mt-1.5 px-1 text-[11px] text-warning">
          {mic.error ?? notice}
        </p>
      )}
    </div>
  );
}
