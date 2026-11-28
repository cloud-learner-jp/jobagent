/**
 * メニューの項目（PC のサイドバーと、スマホのメニューで共通）
 * 1か所にまとめておくと、ページを足したときに両方のメニューへ同時に反映される。
 */
import {
  LayoutDashboard,
  Briefcase,
  FileText,
  Database,
  MessagesSquare,
  Target,
  GraduationCap,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string; // まだ作っていない画面は href なし（「準備中」と表示）
  count?: number;
};

export const NAV: NavItem[] = [
  { label: "ダッシュボード", icon: LayoutDashboard, href: "/" },
  { label: "希望条件", icon: Target, href: "/preferences" },
  { label: "インタビュー", icon: MessagesSquare, href: "/interview" },
  { label: "求人採点", icon: Briefcase, href: "/jobs" },
  { label: "書類", icon: FileText, href: "/documents" },
  { label: "経歴DB", icon: Database },
  { label: "学習", icon: GraduationCap, href: "/learning" },
];
