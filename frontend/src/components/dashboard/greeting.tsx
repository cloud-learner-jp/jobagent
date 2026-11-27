"use client";

/**
 * 時間帯に合わせた挨拶（おはようございます／こんにちは／こんばんは）
 * ------------------------------------------------------------
 * 時刻はブラウザ側で判定する。サーバー側で判定すると、AWS に置いたときに
 * サーバーの時計（UTC）で判定されて、日本の朝に「こんばんは」と出てしまうため。
 * 名前が無い（profile が未登録）ときは、名前を省いて挨拶だけ出す。
 */
import { useEffect, useState } from "react";

function greetingFor(hour: number): string {
  if (hour >= 4 && hour < 11) return "おはようございます";
  if (hour >= 11 && hour < 18) return "こんにちは";
  return "こんばんは";
}

export function Greeting({ name }: { name: string | null }) {
  // 最初は null（サーバーでは時刻が分からない）。ブラウザで描いた後に時刻を見て決める
  const [greeting, setGreeting] = useState<string | null>(null);

  useEffect(() => {
    setGreeting(greetingFor(new Date().getHours()));
  }, []);

  return (
    // 決まるまでは透明にして、文字が入れ替わるチラつきを見せない
    <p className={`min-h-4 text-xs text-muted-foreground transition-opacity duration-500 ${greeting ? "opacity-100" : "opacity-0"}`}>
      {greeting ?? "　"}
      {greeting && name && (
        <>
          、<span className="text-foreground/90">{name}</span>さん
        </>
      )}
    </p>
  );
}
