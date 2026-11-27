import { redirect } from "next/navigation";

// 希望条件は「希望条件」のページ（/preferences）に移した。古いリンクから来たら、そちらへ送る
export default function SettingsPage() {
  redirect("/preferences");
}
