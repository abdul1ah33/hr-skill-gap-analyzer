import { t } from "../lib/i18n";
import ChangePasswordForm from "../components/ChangePasswordForm";

export default function MyAccountPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold" style={{ color: "var(--foreground)" }}>
        {t("My Account")}
      </h1>
      <ChangePasswordForm />
    </div>
  );
}
