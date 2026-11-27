"use client";

import { useState } from "react";
import { Check, Sparkles, Send } from "lucide-react";
import type { ChoicesPrompt } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const DONT_REMEMBER = "覚えていない";

// エージェントが出した選択肢をボタンで表示する（思い出すヒント／答えを選ぶだけの質問）
export function ChoiceChips({
  prompt,
  disabled,
  onSubmit,
  showQuestion = false,
}: {
  prompt: ChoicesPrompt;
  disabled: boolean;
  onSubmit: (answer: string) => void;
  showQuestion?: boolean;
}) {
  const recall = prompt.purpose !== "select";
  const [selected, setSelected] = useState<string[]>([]);

  const toggle = (opt: string) => {
    if (!prompt.allowMultiple || opt === DONT_REMEMBER) {
      onSubmit(opt); // 単一選択はクリックで即送信
      return;
    }
    setSelected((prev) => (prev.includes(opt) ? prev.filter((o) => o !== opt) : [...prev, opt]));
  };

  return (
    <div className="mt-3 rounded-xl border border-primary/20 bg-primary/[0.04] p-3">
      <p className="mb-2 flex items-center gap-1.5 text-[11px] text-primary">
        <Sparkles className="size-3" />
        {recall ? "思い出すヒント" : "選んで答える"}
        {prompt.allowMultiple && "（複数選択できます）"}
      </p>
      {showQuestion && <p className="mb-2 text-sm">{prompt.question}</p>}
      <div className="flex flex-wrap gap-1.5">
        {prompt.options.map((opt) => {
          const on = selected.includes(opt);
          return (
            <button
              key={opt}
              type="button"
              disabled={disabled}
              onClick={() => toggle(opt)}
              className={cn(
                "inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs transition-all disabled:opacity-40",
                opt === DONT_REMEMBER
                  ? "border-dashed border-border-strong text-muted-foreground hover:text-foreground"
                  : on
                    ? "border-primary bg-primary/20 text-foreground shadow-[0_0_16px_-4px_var(--primary)]"
                    : "border-border-strong bg-white/[0.03] hover:border-primary/50 hover:bg-primary/10",
              )}
            >
              {on && <Check className="size-3 text-primary" />}
              {opt}
            </button>
          );
        })}
      </div>
      {prompt.allowMultiple && selected.length > 0 && (
        <div className="mt-2.5 flex justify-end">
          <Button size="sm" variant="primary" disabled={disabled} onClick={() => onSubmit(selected.join("、"))}>
            <Send />
            {selected.length}件を送信
          </Button>
        </div>
      )}
    </div>
  );
}
