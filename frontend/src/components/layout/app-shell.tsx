/**
 * 全ページ共通の外枠（背景のオーロラ・サイドバー・ヘッダー）
 * ------------------------------------------------------------
 * サーバーコンポーネントなので async にでき、ヘッダーに出す名前を profile から取ってこられる。
 * ページ側は <AppShell status={...}>中身</AppShell> と書くだけでよい。
 */
import { getProfile } from "@/lib/api";
import { AppHeader } from "./app-header";
import { Sidebar } from "./sidebar";

export async function AppShell({ status, children }: { status: React.ReactNode; children: React.ReactNode }) {
  const { data: profile } = await getProfile();

  return (
    <div className="flex min-h-screen">
      <Aurora />
      <Sidebar />
      <main className="min-w-0 flex-1">
        <AppHeader status={status} userName={profile.name} />
        {children}
      </main>
    </div>
  );
}

// 背景のゆっくり動くオーロラ（動きは globals.css の .aurora）
function Aurora() {
  return (
    <div className="aurora" aria-hidden>
      <div className="aurora__blob aurora__blob--1" />
      <div className="aurora__blob aurora__blob--2" />
      <div className="aurora__blob aurora__blob--3" />
      {/* うっすらしたグリッドを重ねる（以前の背景） */}
      <div className="bg-grid absolute inset-0 opacity-60" />
    </div>
  );
}
