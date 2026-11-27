import { getPreferences } from "@/lib/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { PreferencesForm } from "@/components/preferences/preferences-form";

export const metadata = { title: "希望条件 | Job Agent" };
export const dynamic = "force-dynamic";

export default async function PreferencesPage() {
  const { data, ok } = await getPreferences();
  return (
    <AppShell status={<StatusPill>希望条件</StatusPill>}>
      <div className="mx-auto max-w-3xl space-y-6 p-4 sm:p-6">
        <header>
          <h1 className="font-display text-2xl font-bold">希望条件の登録</h1>
          <p className="mt-1 text-xs text-muted-foreground">希望の職種・年収・働き方などを登録すると、③マッチング担当が求人の採点に使います</p>
        </header>
        <PreferencesForm initial={data} connected={ok} />
      </div>
    </AppShell>
  );
}
