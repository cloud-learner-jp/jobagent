"use client";

/**
 * 狭い画面（lg 未満）用のメニュー
 * ------------------------------------------------------------
 * 以前は狭い画面でサイドバーが消え、ほかのページへ移動できなかった。
 * ヘッダーにメニューボタンを出し、押すと左からサイドバーと同じメニューが出てくる。
 */
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { Menu, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Brand } from "./brand";
import { NavList, SettingsItem } from "./sidebar";

export function MobileNav() {
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const pathname = usePathname();

  // 【TypeScript基本②の応用：useEffect】
  // useEffect(処理, [値]) は「[値] が変わったら、画面を描いた後に処理を実行する」。
  // [] を渡すと「最初に1回だけ」。ここではブラウザで描き終わったことを覚えておく
  // （下の createPortal は document が必要で、サーバー側では使えないため）
  useEffect(() => setMounted(true), []);

  // ページが変わったら（pathname が変わったら）メニューを閉じる
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  // メニューが開いている間は Esc キーで閉じられるようにし、後ろの画面をスクロールさせない
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    // return で返した関数は「後片付け」。閉じたとき・画面から消えたときに実行される
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open]);

  // AnimatePresence：消えるときのアニメーション（exit）も再生してから取り除く
  const panel = (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            key="backdrop"
            className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setOpen(false)}
          />
          <motion.aside
            key="panel"
            id="mobile-nav"
            role="dialog"
            aria-modal="true"
            aria-label="メニュー"
            className="fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-border-strong bg-card px-3 py-4 shadow-[20px_0_60px_-20px_var(--primary)] lg:hidden"
            initial={{ x: "-100%" }}
            animate={{ x: 0 }}
            exit={{ x: "-100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 36 }}
          >
            <div className="mb-6 flex items-center justify-between px-2">
              <Brand />
              <Button size="icon" variant="ghost" aria-label="メニューを閉じる" onClick={() => setOpen(false)}>
                <X />
              </Button>
            </div>
            <NavList onNavigate={() => setOpen(false)} />
            <div className="mt-auto">
              <SettingsItem onNavigate={() => setOpen(false)} />
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );

  return (
    <div className="lg:hidden">
      <Button
        size="icon"
        variant="ghost"
        className="size-8"
        aria-label="メニューを開く"
        aria-expanded={open}
        aria-controls="mobile-nav"
        onClick={() => setOpen(true)}
      >
        <Menu className="!size-4" />
      </Button>

      {/* メニュー本体は body の直下に出す（ポータル）。
          ヘッダーには backdrop-blur が付いていて、その中に fixed の要素を置くと
          画面ではなくヘッダーを基準に配置されてしまう（高さ 56px に縮んで透ける）ため */}
      {mounted && createPortal(panel, document.body)}
    </div>
  );
}
