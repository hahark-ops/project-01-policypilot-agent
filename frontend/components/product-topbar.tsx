"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { userInitials } from "@/components/topbar-utils";

type ProductTopbarProps = {
  activeSection?: "chat" | "none";
  profileName: string;
  rightActions?: ReactNode;
};

const navigationItems = [
  {
    key: "chat",
    href: "/",
    label: "정책 상담"
  }
] as const;

export function ProductTopbar({
  activeSection = "none",
  profileName,
  rightActions
}: ProductTopbarProps) {
  return (
    <header className="product-topbar">
      <div className="product-topbar-left">
        <Link className="product-topbar-brand" href="/">
          <div className="product-topbar-brand-icon">
            <span className="material-symbols-outlined">policy</span>
          </div>
          <h1>PolicyPilot</h1>
        </Link>

        <nav aria-label="전역 메뉴" className="product-topnav">
          {navigationItems.map((item) => (
            <Link
              className={`product-topnav-link ${
                activeSection === item.key ? "product-topnav-link-active" : ""
              }`}
              href={item.href}
              key={item.key}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </div>

      <div className="product-topbar-right">
        {rightActions ?? (
          <>
            <button
              aria-label="알림"
              className="product-topbar-icon-button"
              type="button"
            >
              <span className="material-symbols-outlined">notifications</span>
            </button>
            <div className="product-topbar-avatar">{userInitials(profileName)}</div>
          </>
        )}
      </div>
    </header>
  );
}
