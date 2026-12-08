import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { AuthError, authApi } from "./api";
import { useAuth } from "./context";
import {
  ACCEPTED_MESSAGE, AccountCard, AccountForm, AuthLink, EmailField, Feedback, PasswordField,
  Submit, formEmail, formPassword, useAuthForm,
} from "./forms";
import { isEmailToken } from "./types";

export const ACCOUNT_PATHS = new Set(["/login", "/register", "/verify-email", "/forgot-password", "/reset-password", "/account"]);

export function LoginPage() {
  const { auth } = useAuth();
  const navigate = useNavigate();
  const form = useAuthForm();

  return (
    <AccountCard title="Đăng nhập">
      <AccountForm form={form} onSubmit={(body) => {
        if (body.get("action") === "resend") {
          void form.run(() => authApi.resend(formEmail(body)), ACCEPTED_MESSAGE);
        } else {
          void form.run(async () => {
            await auth.login(formEmail(body), formPassword(body));
            navigate("/account", { replace: true });
          });
        }
      }}>
        <EmailField />
        <PasswordField id="login-password" name="password" label="Mật khẩu" />
        <div className="flex flex-wrap items-center gap-3">
          <Submit form={form}>Đăng nhập</Submit>
          <Button type="submit" name="action" value="resend" variant="outline" disabled={form.busy || form.seconds > 0}>
            Gửi lại thư xác minh
          </Button>
        </div>
      </AccountForm>
      <nav aria-label="Trợ giúp đăng nhập" className="flex flex-wrap gap-4">
        <AuthLink to="/forgot-password">Quên mật khẩu?</AuthLink>
        <AuthLink to="/register">Đăng ký tài khoản</AuthLink>
      </nav>
    </AccountCard>
  );
}

export function RegisterPage() {
  const form = useAuthForm();
  return (
    <AccountCard title="Đăng ký tài khoản">
      <AccountForm form={form} onSubmit={(body) =>
        void form.run(() => authApi.register(formEmail(body), formPassword(body, "password", true)), ACCEPTED_MESSAGE)}>
        <EmailField />
        <PasswordField id="register-password" name="password" label="Mật khẩu mới" isNew />
        <Submit form={form}>Đăng ký</Submit>
      </AccountForm>
      <AuthLink to="/login">Quay lại đăng nhập</AuthLink>
    </AccountCard>
  );
}

export function ForgotPasswordPage() {
  const form = useAuthForm();
  return (
    <AccountCard title="Khôi phục mật khẩu">
      <AccountForm form={form} onSubmit={(body) => void form.run(() => authApi.forgot(formEmail(body)), ACCEPTED_MESSAGE)}>
        <EmailField />
        <Submit form={form}>Gửi liên kết đặt lại mật khẩu</Submit>
      </AccountForm>
      <AuthLink to="/login">Quay lại đăng nhập</AuthLink>
    </AccountCard>
  );
}

function EmailChallengePage({ reset }: { reset: boolean }) {
  const { auth } = useAuth();
  const location = useLocation();
  const form = useAuthForm();
  const [token, setToken] = useState<string | null>(null);
  useEffect(() => {
    if (!window.location.hash) return;
    const value = new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
    window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
    setToken(isEmailToken(value) ? value : null);
  }, [location.key]);

  const title = reset ? "Đặt lại mật khẩu" : "Xác minh email";
  const confirmation = reset ? "Đã đặt lại mật khẩu. Vui lòng đăng nhập lại." : "Đã xác minh email. Bạn có thể đăng nhập.";
  return (
    <AccountCard title={title}>
      {token ? (
        <AccountForm form={form} onSubmit={(body) => void form.run(async () => {
          const password = formPassword(body, "password", reset);
          if (reset) await auth.resetPassword(token, password);
          else await authApi.verify(token, password);
          setToken(null);
        }, confirmation)}>
          <PasswordField id="challenge-password" name="password" label={reset ? "Mật khẩu mới" : "Mật khẩu tài khoản"} isNew={reset} />
          <Submit form={form}>{title}</Submit>
        </AccountForm>
      ) : form.success ? <Feedback form={form} /> : (
        <p role="alert" className="text-sm text-[var(--text-muted)]">Hãy mở liên kết đầy đủ trong email hoặc yêu cầu liên kết mới.</p>
      )}
      <div className="flex flex-wrap gap-4">
        <AuthLink to="/login">Quay lại đăng nhập</AuthLink>
        {reset && !form.success && <AuthLink to="/forgot-password">Yêu cầu liên kết mới</AuthLink>}
      </div>
    </AccountCard>
  );
}

export function VerifyEmailPage() { return <EmailChallengePage reset={false} />; }
export function ResetPasswordPage() { return <EmailChallengePage reset />; }

const STATUS_LABELS = { pending: "Chờ xác minh", active: "Đang hoạt động", locked: "Đã khóa" };

export function AccountPage() {
  const { auth, status, user, error } = useAuth();
  const { hash } = useLocation();
  const changeHeading = useRef<HTMLHeadingElement>(null);
  const [profileError, setProfileError] = useState("");
  const form = useAuthForm();
  const sessionForm = useAuthForm();
  const userId = user?.id;
  useEffect(() => {
    if (userId && hash === "#change-password") {
      changeHeading.current?.focus();
      changeHeading.current?.scrollIntoView({ block: "start" });
    }
  }, [hash, userId]);
  useEffect(() => {
    if (!userId) return;
    let active = true;
    void auth.loadProfile().catch((problem: unknown) => {
      if (active && problem instanceof AuthError && problem.status !== 401) setProfileError(problem.message);
    });
    return () => { active = false; };
  }, [auth, userId]);

  return (
    <AccountCard title="Tài khoản">
      {status === "loading" && <p role="status">Đang kiểm tra phiên đăng nhập…</p>}
      {status === "unavailable" && (
        <div className="space-y-3">
          <p role="alert" className="text-sm text-[var(--danger-text)]">{error.message}</p>
          <Button type="button" variant="outline" loading={sessionForm.busy} disabled={sessionForm.seconds > 0}
            onClick={() => void sessionForm.run(async () => { await auth.refresh(); })}>Thử kết nối lại</Button>
        </div>
      )}
      {user ? (
        <>
          {profileError && <p role="alert" className="text-sm text-[var(--danger-text)]">{profileError}</p>}
          <dl className="space-y-3 text-sm">
            <div><dt className="font-medium">Email</dt><dd className="break-all">{user.email}</dd></div>
            <div><dt className="font-medium">Vai trò</dt><dd>{user.role === "admin" ? "Quản trị viên" : "Người dùng"}</dd></div>
            <div><dt className="font-medium">Trạng thái</dt><dd><Badge variant="outline">{STATUS_LABELS[user.status]}</Badge></dd></div>
          </dl>
          <div id="change-password" className="space-y-3 border-t border-[var(--border)] pt-4">
            <h2 ref={changeHeading} tabIndex={-1} className="scroll-mt-28 text-base font-semibold">Đổi mật khẩu</h2>
            <AccountForm form={form} onSubmit={(body) => void form.run(
              () => auth.changePassword(formPassword(body, "current"), formPassword(body, "password", true)),
              "Đã đổi mật khẩu và thu hồi các phiên đăng nhập. Vui lòng đăng nhập lại.",
            )}>
              <PasswordField id="current-password" name="current" label="Mật khẩu hiện tại" />
              <PasswordField id="new-password" name="password" label="Mật khẩu mới" isNew />
              <Submit form={form}>Lưu mật khẩu mới</Submit>
            </AccountForm>
          </div>
          <div className="flex flex-wrap gap-2 border-t border-[var(--border)] pt-4">
            <Button type="button" variant="outline" disabled={form.busy || sessionForm.busy}
              onClick={() => void sessionForm.run(() => auth.logout(), "Đã đăng xuất.")}>Đăng xuất</Button>
            <Button type="button" variant="outline" disabled={form.busy || sessionForm.busy}
              onClick={() => void sessionForm.run(() => auth.logout(true), "Đã đăng xuất khỏi tất cả thiết bị.")}>Đăng xuất mọi thiết bị</Button>
          </div>
        </>
      ) : status !== "loading" && (
        <>
          <Feedback form={form} />
          <AuthLink to="/login">Đăng nhập để xem tài khoản</AuthLink>
        </>
      )}
      <Feedback form={sessionForm} />
    </AccountCard>
  );
}
