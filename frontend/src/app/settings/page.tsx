import { getPreferences } from "@/lib/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { PreferencesForm } from "@/components/settings/preferences-form";

export const metadata = { title: "設定 | Job Agent" };
export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const { data, ok } = await getPreferences();
  return (
    <AppShell status={<StatusPill>設定</StatusPill>}>
      <div className="mx-auto max-w-3xl space-y-6 p-4 sm:p-6">
        <header>
          <h1 className="font-display text-2xl font-bold">設定</h1>
          <p className="mt-1 text-xs text-muted-foreground">求人の採点に使う希望条件を設定します</p>
        </header>
        <PreferencesForm initial={data} connected={ok} />
      </div>
    </AppShell>
  );
}
