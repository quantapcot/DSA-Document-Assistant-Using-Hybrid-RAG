import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { AuthError } from "./api";
import { NEW_PASSWORD_MIN, PASSWORD_MAX, validEmail, validPassword } from "./types";

export const ACCEPTED_MESSAGE = "Nếu yêu cầu hợp lệ, bạn sẽ nhận được email. Hãy kiểm tra hộp thư đến và thư rác.";

type FormValues = ReadonlyMap<string, string>;

export function formEmail(form: FormValues): string {
  const value = (form.get("email") ?? "").trim();
  if (!validEmail(value)) throw new AuthError(422, "invalid_input");
  return value;
}

export function formPassword(form: FormValues, name = "password", isNew = false): string {
  const value = form.get(name) ?? "";
  if (!validPassword(value, isNew)) {
    throw new Error(isNew
      ? `Mật khẩu mới cần từ ${NEW_PASSWORD_MIN} đến ${PASSWORD_MAX} ký tự.`
      : `Vui lòng nhập mật khẩu từ 1 đến ${PASSWORD_MAX} ký tự.`);
  }
  return value;
}

export function useAuthForm() {
  const running = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [retryUntil, setRetryUntil] = useState(0);
  const [now, setNow] = useState(Date.now);
  const seconds = Math.max(0, Math.ceil((retryUntil - now) / 1000));
  const limited = seconds > 0;
  useEffect(() => {
    if (!limited) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [limited]);

  async function run(action: () => Promise<void>, confirmation = "") {
    if (running.current || Date.now() < retryUntil) return;
    running.current = true;
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await action();
      setSuccess(confirmation);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Đã có lỗi khi gửi yêu cầu.");
      if (problem instanceof AuthError && problem.status === 429) {
        const time = Date.now();
        setNow(time);
        setRetryUntil(time + Math.max(1, problem.retryAfter) * 1000);
      }
    } finally {
      running.current = false;
      setBusy(false);
    }
  }
  return { busy, error, success, seconds, run };
}

type FormState = ReturnType<typeof useAuthForm>;

export function Feedback({ form }: { form: FormState }) {
  return (
    <>
      {form.error && <p role="alert" className="rounded-lg bg-[var(--danger-bg)] p-3 text-sm text-[var(--danger-text)]">{form.error}</p>}
      {form.success && <p role="status" className="rounded-lg bg-[var(--success-bg)] p-3 text-sm text-[var(--success-text)]">{form.success}</p>}
      {form.seconds > 0 && <p role="timer" className="text-sm text-[var(--text-muted)]">Thử lại sau {form.seconds} giây.</p>}
    </>
  );
}

export function AccountForm({ form, onSubmit, children }: {
  form: FormState; onSubmit: (body: FormValues) => void; children: ReactNode;
}) {
  return (
    <form className="space-y-4" noValidate aria-busy={form.busy}
      onSubmit={(event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        const data = new Map<string, string>();
        for (const field of event.currentTarget.elements) {
          if (field instanceof HTMLInputElement && field.name && !field.disabled) data.set(field.name, field.value);
        }
        const submitter = (event.nativeEvent as SubmitEvent).submitter;
        if (submitter instanceof HTMLButtonElement && submitter.name) data.set(submitter.name, submitter.value);
        onSubmit(data);
      }}>
      {children}
      <Feedback form={form} />
    </form>
  );
}

export function EmailField({ id = "auth-email" }: { id?: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-sm font-medium">Email</label>
      <Input id={id} name="email" type="email" autoComplete="email" required />
    </div>
  );
}

export function PasswordField({ id, name, label, isNew = false }: {
  id: string; name: string; label: string; isNew?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      <Input id={id} name={name} type="password" autoComplete={isNew ? "new-password" : "current-password"}
        aria-describedby={isNew ? `${id}-hint` : undefined} required />
      {isNew && <p id={`${id}-hint`} className="text-xs text-[var(--text-muted)]">{NEW_PASSWORD_MIN}–{PASSWORD_MAX} ký tự.</p>}
    </div>
  );
}

export function Submit({ form, children }: { form: FormState; children: ReactNode }) {
  return <Button type="submit" loading={form.busy} disabled={form.seconds > 0} className="w-full sm:w-auto">{children}</Button>;
}

export function AccountCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-labelledby="account-heading"
      className="mx-auto w-full max-w-lg space-y-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-8">
      <h1 id="account-heading" className="text-2xl font-semibold">{title}</h1>
      {children}
    </section>
  );
}

export function AuthLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link to={to} className="rounded-sm text-sm font-medium text-[var(--accent-text)] underline underline-offset-4 focus-visible:outline-2">{children}</Link>;
}
