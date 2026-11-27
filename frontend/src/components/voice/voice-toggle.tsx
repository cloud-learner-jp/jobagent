"use client";

// 画面右上の「音声あり／なし」の切り替え
import { Volume2, VolumeX } from "lucide-react";
import { cn } from "@/lib/utils";
import { useVoice } from "./voice-provider";

export function VoiceToggle() {
  const { enabled, supported, setEnabled } = useVoice();
  const label = !supported
    ? "このブラウザでは音声の読み上げを使えません"
    : enabled
      ? "音声あり（押すと音声なし）"
      : "音声なし（押すと音声あり）";

  return (
    <button
      type="button"
      aria-pressed={enabled}
      aria-label={label}
      title={label}
      disabled={!supported}
      onClick={() => setEnabled(!enabled)}
      className={cn(
        "flex h-8 shrink-0 items-center gap-1 whitespace-nowrap rounded-full border px-2 text-[11px] transition-colors sm:px-2.5",
        enabled
          ? "border-primary/40 bg-primary/15 text-primary"
          : "border-border bg-white/[0.03] text-muted-foreground hover:text-foreground",
        !supported && "cursor-not-allowed opacity-40",
      )}
    >
      {enabled ? <Volume2 className="size-3.5" /> : <VolumeX className="size-3.5" />}
      {/* 狭い画面ではアイコンだけ */}
      <span className="hidden sm:inline">{enabled ? "音声あり" : "音声なし"}</span>
    </button>
  );
}
