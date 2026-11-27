"use client";

/**
 * 時間帯に合わせた挨拶（おはようございます／こんにちは／こんばんは）
 * ------------------------------------------------------------
 * 時刻はブラウザ側で判定する。サーバー側で判定すると、AWS に置いたときに
 * サーバーの時計（UTC）で判定されて、日本の朝に「こんばんは」と出てしまうため。
 * 名前が無い（profile が未登録）ときは、名前を省いて挨拶だけ出す。
 */
import { useEffect, useState } from "react";
import { Moon, Sun, Sunrise, type LucideIcon } from "lucide-react";

type GreetingInfo = { text: string; icon: LucideIcon };

function greetingFor(hour: number): GreetingInfo {
  if (hour >= 4 && hour < 11) return { text: "おはようございます", icon: Sunrise };
  if (hour >= 11 && hour < 18) return { text: "こんにちは", icon: Sun };
  return { text: "こんばんは", icon: Moon };
}

export function Greeting({ name }: { name: string | null }) {
  // 最初は null（サーバーでは時刻が分からない）。ブラウザで描いた後に時刻を見て決める
  const [greeting, setGreeting] = useState<GreetingInfo | null>(null);

  useEffect(() => {
    setGreeting(greetingFor(new Date().getHours()));
  }, []);

  const Icon = greeting?.icon;

  return (
    // 決まるまでは透明にして、文字が入れ替わるチラつきを見せない（高さは先に確保してずれを防ぐ）
    <p
      className={`flex min-h-7 items-center gap-2 font-display text-base font-medium tracking-wide text-foreground/80 transition-opacity duration-700 sm:text-lg ${
        greeting ? "opacity-100" : "opacity-0"
      }`}
    >
      {Icon && (
        <span className="grid size-7 place-items-center rounded-full border border-primary/30 bg-primary/10 text-primary shadow-[0_0_14px_-4px_var(--primary)]">
          <Icon className="size-3.5" />
        </span>
      )}
      <span>
        {greeting?.text}
        {greeting && name && (
          <>
            、<span className="text-foreground">{name}</span> さん
          </>
        )}
      </span>
    </p>
  );
}
