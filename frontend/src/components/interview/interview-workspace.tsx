"use client";

/**
 * 経歴インタビュー画面の本体
 * ------------------------------------------------------------
 * 左：エージェントとのチャット / 右：記録された経歴（ファクトDB）
 *
 * 状態（state）の流れ
 *   1. ユーザーが送信 → messages にユーザー発言と「空のAI発言」を追加
 *   2. SSE でイベントが届くたびに、最後のAI発言を更新（文字・保存・選択肢）
 *   3. "saved" が届いたら右パネルを取り直して、更新された行を光らせる
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { RotateCcw, FlaskConical, Cpu } from "lucide-react";
import type { ChatMessage, FactProject, HistoryMessage, InterviewEvent, LlmProvider } from "@/lib/types";
import { fetchFactProjects, fetchInterviewHistory, streamInterview } from "@/lib/client-api";
import { readStorage, writeStorage } from "@/lib/storage";
import { ChatBubble } from "./chat-message";
import { ChatInput } from "./chat-input";
import { FactPanel } from "./fact-panel";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAnimate } from "motion/react";
import { AgentAvatar } from "@/components/avatar/agent-avatar";
import { ReactionOverlay } from "@/components/avatar/reaction-overlay";
import { useAvatarReactions } from "@/components/avatar/use-avatar-reactions";
import { useTheme } from "@/components/theme/theme-provider";
import { useVoice } from "@/components/voice/voice-provider";
import { useSpeechStream } from "@/components/voice/use-speech-stream";
import { isLikelyEcho } from "@/lib/speech/echo";

const START = "__start__";

function newId() {
  return Math.random().toString(36).slice(2, 10);
}

function newSessionId() {
  return `s-${Date.now().toString(36)}-${newId()}`;
}

// 今の会話の ID を覚えておく場所（ページを再読み込みしても、続きから話せるように）
const SESSION_KEY = "jobagent.interviewSession";

// 保存した会話を、画面の発言の形にする
function fromHistory(history: HistoryMessage[]): ChatMessage[] {
  return history.map((h) =>
    h.role === "user"
      ? { id: newId(), role: "user", text: h.text }
      : { id: newId(), role: "assistant", text: h.text, saved: h.saved, choices: h.choices,
          activeTool: null, continuing: null, error: null, streaming: false },
  );
}

// AI発言（assistant）だけを取り出す型
type AssistantMessage = Extract<ChatMessage, { role: "assistant" }>;

// 届いたイベントを、AI発言にどう反映するかを決める関数（純粋関数なのでテストしやすい）
function applyEvent(msg: AssistantMessage, ev: InterviewEvent): AssistantMessage {
  switch (ev.type) {
    case "text":
      return { ...msg, text: msg.text + ev.delta, activeTool: null, continuing: null };
    case "tool":
      return { ...msg, activeTool: ev.name, continuing: null };
    case "saved":
      return { ...msg, saved: [...msg.saved, ev], activeTool: null };
    case "choices":
      return { ...msg, choices: ev, activeTool: null };
    case "continuing":
      // 切れた応答の続きを待つ。途中で止まったツールの表示は消しておく
      return {
        ...msg,
        activeTool: null,
        continuing: { attempt: ev.attempt, maxAttempts: ev.maxAttempts },
      };
    case "error":
      return { ...msg, error: ev.message, continuing: null };
    case "done":
      return { ...msg, streaming: false, activeTool: null, continuing: null };
  }
}

export function InterviewWorkspace({
  initialProjects,
  provider,
}: {
  initialProjects: FactProject[];
  provider: LlmProvider;
}) {
  // 会話の ID。最初は未定（null）で、前回の続きがあるかを調べてから決める
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [resumed, setResumed] = useState(false); // 前回の会話の続きを表示しているか
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [projects, setProjects] = useState<FactProject[]>(initialProjects);
  const [highlight, setHighlight] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  // 読み上げ中か（順番待ちの文も含む）。会話モードでは、話し終えてから聞き取りを始める
  const [voiceActive, setVoiceActive] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const started = useRef<string | null>(null);
  // アバターの状態とフキダシ（SSE のイベントで変わる）。音声ありなら、口パクは読み上げに合わせる
  const { enabled: voiceOn } = useVoice();
  const { mood, bubble, onEvent, onUserSend, setSpeaking } = useAvatarReactions({ voiceDriven: voiceOn });
  // エージェントの発言を、文ごとに読み上げる（音声なしのときは何もしない）
  const speech = useSpeechStream({ onSpeakingChange: setSpeaking, onActiveChange: setVoiceActive });
  const { theme } = useTheme();
  // 劇画テーマのトゲトゲのフキダシが出たら、チャット欄を軽く揺らす
  const [chatScope, animateChat] = useAnimate<HTMLElement>();

  const refreshProjects = useCallback(async (keys: string[]) => {
    try {
      setProjects(await fetchFactProjects());
      setHighlight(new Set(keys));
      setTimeout(() => setHighlight(new Set()), 1800);
    } catch (e) {
      console.warn(e);
    }
  }, []);

  // 会話モードの割り込み：マイクが拾った声が、いま読み上げている文章（エージェント自身の声）か
  const isEcho = useCallback((heard: string) => isLikelyEcho(heard, speech.spokenText()), [speech]);

  const send = useCallback(
    async (text: string) => {
      if (!sessionId) return;
      setBusy(true);
      if (text !== START) {
        onUserSend();
        speech.cancel(); // ユーザーが答えたら、前の発言の読み上げは止める
      }
      speech.begin(); // これから届く応答は読み上げる
      const assistant: AssistantMessage = {
        id: newId(),
        role: "assistant",
        text: "",
        saved: [],
        choices: null,
        activeTool: null,
        continuing: null,
        error: null,
        streaming: true,
      };
      setMessages((prev) => [
        // 選択肢は答えた時点で古くなるので、前のAI発言からは消さずに残す（表示側で無効化）
        ...prev,
        ...(text === START ? [] : [{ id: newId(), role: "user" as const, text }]),
        assistant,
      ]);

      const savedKeys: string[] = [];
      const update = (ev: InterviewEvent) => {
        if (ev.type === "saved") {
          savedKeys.push(`${ev.kind}:${ev.label}`);
          if (ev.projectId) savedKeys.push(`project:${ev.projectId}`);
          void refreshProjects([...savedKeys]);
        }
        setMessages((prev) =>
          prev.map((m) => (m.id === assistant.id && m.role === "assistant" ? applyEvent(m, ev) : m)),
        );
        onEvent(ev); // アバターも反応させる
        if (ev.type === "text") speech.push(ev.delta);
        if (ev.type === "done") speech.flush();
      };

      try {
        await streamInterview(sessionId, text, update);
      } catch (e) {
        update({ type: "error", message: "サーバーに接続できませんでした。バックエンドが起動しているか確認してください。" });
        update({ type: "done" });
        console.error(e);
      } finally {
        setBusy(false);
      }
    },
    [sessionId, refreshProjects, onEvent, onUserSend, speech],
  );

  useEffect(() => {
    if (bubble?.spiky && theme === "gekiga" && chatScope.current) {
      void animateChat(chatScope.current, { x: [0, -7, 6, -4, 3, 0] }, { duration: 0.35 });
    }
  }, [bubble, theme, animateChat, chatScope]);

  // 画面を開いたら、前回の会話が保存されていれば続きから表示する。無ければ新しい会話にする
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const saved = readStorage(SESSION_KEY);
      const history = saved ? await fetchInterviewHistory(saved) : null;
      if (cancelled) return;
      if (saved && history) {
        started.current = saved; // 続きなので、あいさつ（開始の合図）は送らない
        setMessages(fromHistory(history));
        setResumed(true);
        setSessionId(saved);
      } else {
        const id = newSessionId();
        writeStorage(SESSION_KEY, id);
        setSessionId(id);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // 新しい会話なら、エージェントから話しかけてもらう（開発時の二重実行を防ぐ）
  useEffect(() => {
    if (!sessionId || started.current === sessionId) return;
    started.current = sessionId;
    void send(START);
  }, [sessionId, send]);

  // 新しい発言が来たら一番下までスクロール
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const restart = () => {
    speech.cancel();
    setMessages([]);
    setResumed(false);
    const id = newSessionId();
    writeStorage(SESSION_KEY, id);
    setSessionId(id);
  };

  return (
    <div className="grid h-[calc(100vh-3.5rem)] grid-cols-1 xl:grid-cols-[minmax(0,1fr)_400px]">
      {/* 左：チャット */}
      <section ref={chatScope} className="relative flex min-h-0 flex-col">
        <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3 sm:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <AgentAvatar agent="interviewer" mood={mood} size={44} />
            {/* 見出しと、アバターの反応（劇画：フキダシ / シンプル：通知）を同じ場所で入れ替える。
                チャットの上に重ねると、幅によって発言やアイコンに重なるため、ヘッダーの中だけに出す */}
            <div className="relative min-w-0 flex-1 self-stretch">
              <div className={cn("flex h-full min-w-0 flex-col justify-center transition-opacity", bubble && "opacity-0")}>
                <h1 className="truncate font-display text-base font-bold tracking-wide">経歴インタビュー</h1>
                <p className="hidden truncate text-[11px] text-muted-foreground sm:block">⑨ 経歴インタビュー担当が、質問しながら経歴DBを育てます</p>
              </div>
              <ReactionOverlay bubble={bubble} />
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {provider === "demo" ? (
              <span className="inline-flex items-center gap-1 rounded-md border border-warning/30 bg-warning/10 px-2 py-1 text-[11px] text-warning">
                <FlaskConical className="size-3" />
                デモモード
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-md border border-success/30 bg-success/10 px-2 py-1 text-[11px] text-success">
                <Cpu className="size-3" />
                {provider === "bedrock" ? "Bedrock" : "Claude API"}
              </span>
            )}
            <Button size="sm" variant="ghost" onClick={restart} disabled={busy} aria-label="新しいセッション">
              <RotateCcw />
              {/* 狭い画面ではアイコンだけ */}
              <span className="hidden sm:inline">新しいセッション</span>
            </Button>
          </div>
        </div>

        <div ref={scrollRef} className="relative flex-1 overflow-y-auto">
          <div className="mx-auto max-w-3xl space-y-6 px-6 py-8">
            {resumed && (
              <p className="text-center text-[11px] text-muted-foreground">
                前回の会話の続きです。最初からやり直すときは「新しいセッション」を押してください
              </p>
            )}
            {messages.map((m, i) => (
              <ChatBubble
                key={m.id}
                message={m}
                isLast={i === messages.length - 1}
                busy={busy}
                onAnswer={send}
                sessionId={sessionId}
                // ラベルを直したら、右側のパネルも取り直す
                onRelabeled={() => void refreshProjects([])}
              />
            ))}
          </div>
        </div>

        <div className="mx-auto w-full max-w-3xl px-6 pb-6">
          {/* マイクを使い始めたら読み上げを止める（エージェントの声を拾わないように）。
              agentIdle：応答も読み上げも終わった＝会話モードで聞き取りを始めてよい */}
          <ChatInput
            disabled={busy}
            onSend={send}
            onListenStart={speech.cancel}
            agentIdle={!busy && !voiceActive}
            agentSpeaking={voiceActive}
            isEcho={isEcho}
            onBargeIn={speech.cancel}
          />
          <p className="mt-2 text-center text-[11px] text-muted-foreground/70">
            覚えていないことは「覚えていない」で大丈夫です。推測で埋めることはしません。
          </p>
        </div>
      </section>

      {/* 右：ファクトDB */}
      <aside className="hidden min-h-0 border-l border-border bg-black/20 xl:block">
        <FactPanel projects={projects} highlight={highlight} />
      </aside>
    </div>
  );
}
