import Link from "next/link";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-surface-page">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center px-4">
          <Link href="/" className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 font-display text-sm font-extrabold text-white">
              BK
            </div>
            <span className="font-display text-base font-extrabold tracking-tight text-ink-900">
              BrandKotha
            </span>
          </Link>
        </div>
      </header>
      <main className="flex items-center justify-center px-4 py-12">{children}</main>
    </div>
  );
}
