import * as React from "react";
import { cn } from "@/lib/utils";

// shadcn/ui の Card と同じ構成（Card / CardHeader / CardTitle / CardContent）
export function Card({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn(
        // ui-card：劇画テーマで太い墨線にするための目印（globals.css）
        "ui-card rounded-xl border border-border bg-card/80 text-card-foreground backdrop-blur-sm",
        "shadow-[inset_0_1px_0_0_rgb(255_255_255/0.04)]",
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("flex items-center justify-between gap-2 px-5 pt-5", className)} {...props} />;
}

export function CardTitle({ className, ...props }: React.ComponentProps<"h3">) {
  return <h3 className={cn("text-sm font-medium tracking-tight", className)} {...props} />;
}

export function CardDescription({ className, ...props }: React.ComponentProps<"p">) {
  return <p className={cn("text-xs text-muted-foreground", className)} {...props} />;
}

export function CardContent({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("px-5 pb-5 pt-4", className)} {...props} />;
}
