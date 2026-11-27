"use client";

// 文字を入れて Enter（または「、」「,」）で札（タグ）として足す入力欄。× で消せる
import { useState, type KeyboardEvent } from "react";
import { X } from "lucide-react";

type Props = {
  id: string;
  values: string[];
  onChange: (values: string[]) => void;
  placeholder?: string;
  max?: number;
};

export function TagInput({ id, values, onChange, placeholder, max = 10 }: Props) {
  const [draft, setDraft] = useState("");

  const add = (raw: string) => {
    const v = raw.trim();
    if (!v || values.includes(v) || values.length >= max) return;
    onChange([...values, v]);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.nativeEvent.isComposing) return; // 日本語の変換中の Enter は確定に使う
    if (e.key === "Enter" || e.key === "," || e.key === "、") {
      e.preventDefault();
      add(draft);
      setDraft("");
    } else if (e.key === "Backspace" && !draft && values.length) {
      onChange(values.slice(0, -1));
    }
  };

  return (
    <div className="flex min-h-9 flex-wrap items-center gap-1.5 rounded-lg border border-border-strong bg-card/60 px-2 py-1.5 focus-within:border-primary/50">
      {values.map((v) => (
        <span key={v} className="inline-flex items-center gap-1 rounded-md border border-primary/30 bg-primary/10 px-1.5 py-0.5 text-xs text-primary">
          {v}
          <button type="button" aria-label={`${v} を消す`} onClick={() => onChange(values.filter((x) => x !== v))}>
            <X className="size-3" />
          </button>
        </span>
      ))}
      <input
        id={id}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKeyDown}
        // 欄から離れたときも、書きかけを札にする（Enter を押し忘れても消えないように）
        onBlur={() => {
          add(draft);
          setDraft("");
        }}
        placeholder={values.length ? "" : placeholder}
        className="min-w-[8rem] flex-1 bg-transparent py-0.5 text-sm outline-none placeholder:text-muted-foreground/60"
      />
    </div>
  );
}
