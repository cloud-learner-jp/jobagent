"use client";

/**
 * 音声の読み上げ「あり／なし」を、画面全体で共有する（テーマと同じ Context の仕組み）
 * ------------------------------------------------------------
 * - 既定は「なし」。夜間や外出先で、急に声が出ないようにするため
 * - 選んだ値は localStorage の "jobagent.voice" に保存（"on" / "off"）
 * - この環境で読み上げが使えなければ（supported=false）、切り替えは押せない
 */
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { readStorage, writeStorage } from "@/lib/storage";
import { getSpeechEngine } from "@/lib/speech/engine";
import { VOICE_PROFILES } from "@/lib/speech/voice-profiles";
import { useTheme } from "@/components/theme/theme-provider";

const VOICE_STORAGE_KEY = "jobagent.voice";

type VoiceContextValue = {
  enabled: boolean;
  supported: boolean;
  setEnabled: (on: boolean) => void;
};

const VoiceContext = createContext<VoiceContextValue>({ enabled: false, supported: false, setEnabled: () => {} });

export function VoiceProvider({ children }: { children: React.ReactNode }) {
  const [enabled, setEnabledState] = useState(false);
  const [supported, setSupported] = useState(false);
  const { theme } = useTheme();

  useEffect(() => {
    const ok = getSpeechEngine().isSupported();
    setSupported(ok);
    setEnabledState(ok && readStorage(VOICE_STORAGE_KEY) === "on");
  }, []);

  const setEnabled = useCallback(
    (on: boolean) => {
      const engine = getSpeechEngine();
      setEnabledState(on);
      writeStorage(VOICE_STORAGE_KEY, on ? "on" : "off");
      engine.cancel();
      // オンにした瞬間に短く話す。ボタンを押した直後なので、ブラウザの自動再生の制限にかからず、
      // 以後の読み上げも許可される。今の声（テーマ）を確かめる意味もある
      if (on) engine.speak("音声をオンにしました", VOICE_PROFILES[theme]);
    },
    [theme],
  );

  return <VoiceContext.Provider value={{ enabled, supported, setEnabled }}>{children}</VoiceContext.Provider>;
}

export function useVoice() {
  return useContext(VoiceContext);
}
