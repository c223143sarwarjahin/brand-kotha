import { RequireRole } from "@/components/shell/require-role";
import { PortalShell } from "@/components/shell/portal-shell";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireRole role="ADMIN">
      <PortalShell role="admin">{children}</PortalShell>
    </RequireRole>
  );
}
