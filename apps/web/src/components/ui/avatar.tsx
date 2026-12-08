import * as React from "react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  const letters = parts.slice(0, 2).map((p) => p[0]?.toUpperCase() ?? "");
  return letters.join("") || "?";
}

export interface AvatarProps {
  name: string;
  src?: string | null;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const sizes = {
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-14 w-14 text-lg",
};

export const Avatar: React.FC<AvatarProps> = ({ name, src, size = "md", className }) => {
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element -- avatars are
    // arbitrary remote URLs; next/image's domain allowlist isn't worth the
    // ceremony for a dev-stage marketplace of user-submitted profile photos.
    return (
      <img
        src={src}
        alt={name}
        className={twMerge(clsx("rounded-full object-cover", sizes[size], className))}
      />
    );
  }

  return (
    <div
      className={twMerge(
        clsx(
          "flex items-center justify-center rounded-full bg-emerald-600 font-display font-bold text-white",
          sizes[size],
          className,
        ),
      )}
    >
      {initials(name)}
    </div>
  );
};
