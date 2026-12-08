import { RequireRole } from "@/components/shell/require-role";
import { PortalShell } from "@/components/shell/portal-shell";

export default function BrandLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireRole role="BRAND">
      <PortalShell role="brand">{children}</PortalShell>
    </RequireRole>
  );
}
