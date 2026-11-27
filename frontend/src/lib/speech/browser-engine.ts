/**
 * ブラウザの読み上げ機能（Web Speech API の speechSynthesis）を使うエンジン
 * ------------------------------------------------------------
 * - 文を1つずつ SpeechSynthesisUtterance にして speak() すると、ブラウザが順番に話してくれる
 * - 声の一覧（getVoices）は、ページを開いた直後は空のことがある。voiceschanged を待って読み直す
 * - Chrome などは、ユーザーが一度もクリックしていないページでは音を出せない（自動再生の制限）。
 *   そのときは error（not-allowed）になるので、onEnd を呼んで口パクを止めるだけにする
 */
import type { SpeakHandlers, SpeechEngine, VoiceProfile } from "./engine";

export class BrowserSpeechEngine implements SpeechEngine {
  private voices: SpeechSynthesisVoice[] = [];

  constructor() {
    if (!this.isSupported()) return;
    const load = () => {
      this.voices = window.speechSynthesis.getVoices();
    };
    load();
    window.speechSynthesis.addEventListener?.("voiceschanged", load);
  }

  isSupported(): boolean {
    return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  }

  speak(text: string, profile: VoiceProfile, handlers: SpeakHandlers = {}): void {
    if (!this.isSupported() || !text.trim()) return;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = profile.lang;
    u.rate = profile.rate;
    u.pitch = profile.pitch;
    u.volume = profile.volume;
    const voice = this.pickVoice(profile);
    if (voice) u.voice = voice;

    // onEnd は1回だけ呼ぶ（end と error の両方が来ることがあるため）
    let ended = false;
    const end = () => {
      if (ended) return;
      ended = true;
      handlers.onEnd?.();
    };
    u.onstart = () => handlers.onStart?.();
    u.onend = end;
    u.onerror = end;
    window.speechSynthesis.speak(u);
  }

  cancel(): void {
    if (this.isSupported()) window.speechSynthesis.cancel();
  }

  private pickVoice(profile: VoiceProfile): SpeechSynthesisVoice | undefined {
    if (this.voices.length === 0) this.voices = window.speechSynthesis.getVoices();
    const lang = profile.lang.toLowerCase();
    const candidates = this.voices.filter((v) => v.lang.toLowerCase().replace("_", "-").startsWith(lang.slice(0, 2)));
    for (const name of profile.preferredVoices) {
      const hit = candidates.find((v) => v.name.includes(name));
      if (hit) return hit;
    }
    return candidates.find((v) => v.lang.toLowerCase().replace("_", "-") === lang) ?? candidates[0];
  }
}
