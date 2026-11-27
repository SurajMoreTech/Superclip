import Link from "next/link";
import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { getServerSession } from "@/server/session";

export default async function AIAdminLayout({ children }: { children: React.ReactNode }) {
  const session = await getServerSession();
  if (!session?.user?.id) redirect("/sign-in");
  if (!(session.user as { is_admin?: boolean }).is_admin) {
    const t = await getTranslations("admin");
    return <main className="mx-auto max-w-md px-4 py-24 text-center">{t("gate.notAdmin")}</main>;
  }
  return (
    <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-8 sm:px-8">
      <Link href="/admin" className="text-sm text-muted-foreground hover:underline">← Admin</Link>
      {children}
    </main>
  );
}
