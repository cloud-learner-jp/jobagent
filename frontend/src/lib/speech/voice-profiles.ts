/**
 * テーマごとの声の設定
 *   シンプル：明るめ（少し高く、少し速め）
 *   劇画　　：低く、少し速め（オーナーの確認で 0.82 → 1.0 → 1.2 に。低さは pitch で出す）
 * 声の名前は、Windows（Edge / Chrome）・macOS・Android でよくある日本語の声。
 * Edge の「七海」「圭太」は自然な声（Natural）で、ネット接続が必要（つながらないと声が出ないことがある）。
 * 見つからなければ、その端末の日本語の声で話す（声の種類は端末によって変わる）。
 */
import type { Theme } from "@/lib/theme";
import type { VoiceProfile } from "./engine";

export const VOICE_PROFILES: Record<Theme, VoiceProfile> = {
  simple: {
    lang: "ja-JP",
    rate: 1.2,
    pitch: 1.25,
    volume: 1,
    preferredVoices: ["七海", "Nanami", "Haruka", "Ayumi", "Kyoko", "Google 日本語"],
    pollyVoiceId: "Kazuha",
  },
  gekiga: {
    lang: "ja-JP",
    rate: 1.2,
    pitch: 0.55,
    volume: 1,
    preferredVoices: ["圭太", "Keita", "Ichiro", "Otoya", "Hattori", "Google 日本語"],
    pollyVoiceId: "Takumi",
  },
};
