"use client";

/**
 * SSE のイベントに合わせて、アバターの状態（mood）とフキダシを決めるフック
 * ------------------------------------------------------------
 *   text     → 口パク（最後の文字から少しして待機に戻る）
 *   tool     → 考え中
 *   saved    → うなずき（推定なら鋭い目＋集中線）。場面に当てはまればフキダシ
 *   choices  → 首をかしげる（ユーザーが答えるまで）
 *   rejected → 鋭い目＋集中線（事実確認担当ができたら、その差し戻しで呼ぶ）
 *
 * うなずき・鋭い目は短い「決めの動き」なので、その間は口パクなどで上書きしない（lock）。
 *
 * 音声の読み上げが「あり」のとき（voiceDriven=true）は、文字の到着ではなく
 * 実際に声が出ている間（setSpeaking(true)〜(false)）だけ口パクする。文字は声より速く届くため。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import type { AvatarMood } from "@/lib/avatar";
import type { InterviewEvent } from "@/lib/types";
import { BUBBLE_SHOW_MS, SCENES, canShowBubble, pickLine, sceneForSaved, type Scene } from "@/lib/reactions";

export type Bubble = { id: number; scene: Scene; text: string; sfx: string; spiky: boolean; notice: string };

const TALK_IDLE_MS = 600; // 最後の文字からこの時間で口パクをやめる
const LOCK_MS: Partial<Record<AvatarMood, number>> = { nodding: 1100, sharp: 1800 };

export function useAvatarReactions({ voiceDriven = false }: { voiceDriven?: boolean } = {}) {
  const [mood, setMoodState] = useState<AvatarMood>("idle");
  const [bubble, setBubble] = useState<Bubble | null>(null);
  const lockUntil = useRef(0);
  const talkTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lockTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bubbleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const bubbleId = useRef(0);
  const moodRef = useRef<AvatarMood>("idle");
  const speakingRef = useRef(false);
  const waitingAnswer = useRef(false); // 選択肢を出して、回答を待っている（首をかしげる）
  const voiceDrivenRef = useRef(voiceDriven);
  voiceDrivenRef.current = voiceDriven;

  const setMood = useCallback((m: AvatarMood) => {
    moodRef.current = m;
    setMoodState(m);
  }, []);

  // 決めの動きや読み上げが終わったときに戻る状態：話し中なら口パク、回答待ちなら首をかしげる、それ以外は待機
  const restMood = useCallback(
    (): AvatarMood => (speakingRef.current ? "talking" : waitingAnswer.current ? "tilting" : "idle"),
    [],
  );

  // 決めの動き（うなずき・鋭い目）：一定時間は上書きさせず、終わったら待機に戻す
  const playLocked = useCallback(
    (m: AvatarMood) => {
      const ms = LOCK_MS[m] ?? 1000;
      lockUntil.current = Date.now() + ms;
      setMood(m);
      if (lockTimer.current) clearTimeout(lockTimer.current);
      // 決めの動きが終わったら、元の状態（口パク・首をかしげる・待機）に戻す
      lockTimer.current = setTimeout(() => setMood(restMood()), ms);
    },
    [setMood, restMood],
  );

  const showScene = useCallback(
    (scene: Scene) => {
      const def = SCENES[scene];
      playLocked(def.mood);
      const now = Date.now();
      if (!canShowBubble(scene, now)) return; // 出しすぎない
      const id = ++bubbleId.current;
      setBubble({ id, scene, text: pickLine(scene, now), sfx: def.sfx, spiky: def.spiky, notice: def.notice });
      if (bubbleTimer.current) clearTimeout(bubbleTimer.current);
      bubbleTimer.current = setTimeout(() => setBubble((b) => (b?.id === id ? null : b)), BUBBLE_SHOW_MS);
    },
    [playLocked],
  );

  const onEvent = useCallback(
    (ev: InterviewEvent) => {
      const locked = Date.now() < lockUntil.current;
      switch (ev.type) {
        case "text":
          if (locked || voiceDrivenRef.current) return; // 音声ありなら、口パクは声に合わせる（setSpeaking）
          setMood("talking");
          if (talkTimer.current) clearTimeout(talkTimer.current);
          talkTimer.current = setTimeout(() => {
            if (moodRef.current === "talking") setMood("idle");
          }, TALK_IDLE_MS);
          return;
        case "tool":
        case "continuing":
          if (!locked) setMood("thinking");
          return;
        case "saved": {
          const scene = sceneForSaved(ev);
          if (scene) showScene(scene);
          else playLocked("nodding");
          return;
        }
        case "choices":
          waitingAnswer.current = true;
          lockUntil.current = 0;
          if (!speakingRef.current) setMood("tilting"); // 読み上げ中なら、話し終えてからかしげる
          return;
        case "error":
          if (!locked) setMood("idle");
          return;
        case "done":
          // 首をかしげている（選択肢の回答待ち）ときは、そのまま
          if (!locked && moodRef.current !== "tilting" && !speakingRef.current) setMood("idle");
          return;
      }
    },
    [setMood, showScene, playLocked],
  );

  // 読み上げの開始・終了（use-speech-stream から呼ぶ）
  const setSpeaking = useCallback(
    (speaking: boolean) => {
      speakingRef.current = speaking;
      if (Date.now() < lockUntil.current) return; // 決めの動きの最中は、終わったときに反映される
      setMood(restMood());
    },
    [setMood, restMood],
  );

  // ユーザーが答えたら、首をかしげるのをやめる
  const onUserSend = useCallback(() => {
    waitingAnswer.current = false;
    if (moodRef.current === "tilting") setMood("idle");
  }, [setMood]);

  // 画面から消えるときにタイマーを片付ける
  useEffect(
    () => () => {
      [talkTimer, lockTimer, bubbleTimer].forEach((t) => t.current && clearTimeout(t.current));
    },
    [],
  );

  return { mood, bubble, onEvent, onUserSend, showScene, setSpeaking };
}
