import { RequireRole } from "@/components/shell/require-role";
import { PortalShell } from "@/components/shell/portal-shell";

export default function CreatorLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireRole role="CREATOR">
      <PortalShell role="creator">{children}</PortalShell>
    </RequireRole>
  );
}
