import { UserRound } from "lucide-react";
import { toInitials } from "@/lib/initials";

// 右上のユーザーアイコン。profile の名前から英字イニシャルを作り、回る光のリングで囲む
export function UserAvatar({ name }: { name: string | null }) {
  const initials = toInitials(name);

  return (
    <div className="avatar-ring grid size-9 shrink-0 place-items-center rounded-full p-[2px]" title={name ?? undefined}>
      <div className="grid size-full place-items-center rounded-full bg-background font-display text-[11px] font-bold tracking-wider">
        {initials ?? <UserRound className="size-4 text-muted-foreground" aria-label="ユーザー" />}
      </div>
    </div>
  );
}
