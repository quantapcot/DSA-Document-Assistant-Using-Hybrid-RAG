import { AuthError, authApi, type AuthApi } from "./api";
import type { AccessSession, Account } from "./types";

type AuthSnapshot =
  | { status: "loading" | "anonymous"; user: null; error: null }
  | { status: "unavailable"; user: null; error: AuthError }
  | { status: "authenticated"; user: Account; error: null };
type AuthSignal = "signed-out" | "signed-in";
type CookieLock = <T>(run: () => Promise<T>) => Promise<T>;

const channelName = "dsa-account-session";
const sessionChanged = () => new AuthError(401, "session_changed");
const invalidAccess = () => new AuthError(401, "invalid_access_token");
const isUnauthorized = (error: unknown) => error instanceof AuthError && error.status === 401;
const expired = (session: AccessSession) => session.expiresAt <= Date.now() + 1000;

async function lockCookies<T>(run: () => Promise<T>): Promise<T> {
  if (!navigator.locks) throw new AuthError(0, "lock_unavailable");
  return await navigator.locks.request(channelName, run);
}

export class AuthStore {
  private snapshot: AuthSnapshot = { status: "loading", user: null, error: null };
  private session: AccessSession | null = null;
  private listeners = new Set<() => void>();
  private epoch = 0;
  private mutations = 0;
  private refreshFlight: Promise<AccessSession> | undefined;
  private channel?: BroadcastChannel;

  constructor(private readonly api: AuthApi = authApi, private readonly cookieLock: CookieLock = lockCookies) {}

  getSnapshot = () => this.snapshot;
  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  };

  connect() {
    const channel = typeof BroadcastChannel === "undefined" ? undefined : new BroadcastChannel(channelName);
    this.channel = channel;
    if (channel) channel.onmessage = (event: MessageEvent<unknown>) => this.receive(event.data);
    if (this.snapshot.status === "loading") void this.refresh().catch(() => {});
    return () => {
      channel?.close();
      if (this.channel === channel) this.channel = undefined;
    };
  }

  private receive(signal: unknown) {
    if (signal !== "signed-in" && signal !== "signed-out") return;
    const epoch = ++this.epoch;
    this.clear(signal === "signed-in" ? "loading" : "anonymous");
    if (signal === "signed-in") {
      void Promise.resolve(this.refreshFlight).catch(() => {}).then(() => {
        if (epoch === this.epoch && !this.mutations) return this.refresh();
      }).catch(() => {});
    }
  }

  private emit(signal: AuthSignal) {
    this.channel?.postMessage(signal);
  }

  private publish(snapshot: AuthSnapshot) {
    this.snapshot = snapshot;
    this.listeners.forEach((listener) => listener());
  }

  private accept(session: AccessSession) {
    this.session = session;
    this.publish({ status: "authenticated", user: session.user, error: null });
  }

  private clear(status: "anonymous" | "loading" = "anonymous") {
    this.session = null;
    this.publish({ status, user: null, error: null });
  }

  private fail(error: unknown) {
    this.session = null;
    if (isUnauthorized(error)) this.clear();
    else this.publish({
      status: "unavailable", user: null,
      error: error instanceof AuthError ? error : new AuthError(0, "auth_unavailable"),
    });
  }

  private check(epoch: number) {
    if (epoch !== this.epoch) throw sessionChanged();
  }

  refresh = (): Promise<AccessSession> => {
    if (this.mutations) return Promise.reject(sessionChanged());
    if (this.refreshFlight) return this.refreshFlight;
    const epoch = this.epoch;
    this.refreshFlight = this.cookieLock(async () => {
      this.check(epoch);
      const session = await this.api.refresh();
      this.check(epoch);
      this.accept(session);
      return session;
    }).catch((error: unknown) => {
      if (epoch === this.epoch) this.fail(error);
      throw error;
    }).finally(() => { this.refreshFlight = undefined; });
    return this.refreshFlight;
  };

  private async mutate<T>(run: (epoch: number) => Promise<T>, clearFirst = false): Promise<T> {
    const epoch = ++this.epoch;
    this.mutations += 1;
    if (clearFirst) this.clear();
    try {
      return await this.cookieLock(async () => {
        this.check(epoch);
        return await run(epoch);
      });
    } catch (error) {
      if (epoch === this.epoch && (clearFirst || isUnauthorized(error))) this.fail(error);
      throw error;
    } finally {
      this.mutations -= 1;
    }
  }

  login = async (email: string, password: string) => {
    const session = await this.mutate(async (epoch) => {
      const next = await this.api.login(email, password);
      this.check(epoch);
      this.session = next;
      return next;
    });
    if (this.session === session) {
      this.accept(session);
      this.emit("signed-in");
    }
  };

  private async withAccess<T>(
    initial: AccessSession | null,
    renew: () => Promise<AccessSession>,
    request: (accessToken: string) => Promise<T>,
    unauthorized: (error: unknown) => boolean = isUnauthorized,
  ): Promise<T> {
    if (!initial) throw invalidAccess();
    async function sameAccount(session: Promise<AccessSession>) {
      const refreshed = await session;
      if (refreshed.user.id !== initial?.user.id) throw sessionChanged();
      return refreshed;
    }
    if (expired(initial)) return request((await sameAccount(renew())).accessToken);
    try {
      return await request(initial.accessToken);
    } catch (error) {
      if (!isUnauthorized(error) && !unauthorized(error)) throw error;
      return request((await sameAccount(renew())).accessToken);
    }
  }

  requestWithAccess = async <T>(
    request: (accessToken: string) => Promise<T>,
    unauthorized: (error: unknown) => boolean = isUnauthorized,
  ): Promise<T> => {
    if (this.mutations) throw sessionChanged();
    const epoch = this.epoch;
    const initial = this.session;
    try {
      const result = await this.withAccess(
        initial,
        () => {
          this.check(epoch);
          return this.session && this.session !== initial && !expired(this.session)
            ? Promise.resolve(this.session)
            : this.refresh();
        },
        request,
        unauthorized,
      );
      this.check(epoch);
      if (!this.session || this.session.user.id !== initial?.user.id) throw sessionChanged();
      return result;
    } catch (error) {
      if (initial && epoch === this.epoch && (isUnauthorized(error) || unauthorized(error))) this.clear();
      throw error;
    }
  };

  loadProfile = async (): Promise<Account> => {
    if (this.mutations) throw sessionChanged();
    const epoch = this.epoch;
    const initial = this.session;
    try {
      const user = await this.withAccess(initial, () => {
        this.check(epoch);
        return this.session && this.session !== initial ? Promise.resolve(this.session) : this.refresh();
      }, this.api.me);
      this.check(epoch);
      if (!this.session || this.session.user.id !== user.id) throw sessionChanged();
      this.accept({ ...this.session, user });
      return user;
    } catch (error) {
      if (epoch === this.epoch && isUnauthorized(error)) this.clear();
      throw error;
    }
  };

  private async renewLocked(epoch: number) {
    try {
      const session = await this.api.refresh();
      this.check(epoch);
      return session;
    } catch (error) {
      if (epoch === this.epoch) this.fail(error);
      throw error;
    }
  }

  logout = (all = false) => {
    const session = this.session;
    return this.mutate(async (epoch) => {
      if (all) await this.withAccess(session, () => this.renewLocked(epoch), this.api.logoutAll);
      else await this.api.logout();
      this.check(epoch);
      this.emit("signed-out");
    }, true);
  };

  changePassword = (current: string, password: string) => {
    const session = this.session;
    return this.mutate(async (epoch) => {
      await this.withAccess(session, async () => {
        const refreshed = await this.renewLocked(epoch);
        if (refreshed.user.id === session?.user.id) this.accept(refreshed);
        return refreshed;
      }, (token) => this.api.changePassword(token, current, password));
      this.check(epoch);
      this.clear();
      this.emit("signed-out");
    });
  };

  resetPassword = (challenge: string, password: string) => this.mutate(async (epoch) => {
    await this.api.reset(challenge, password);
    this.check(epoch);
    this.clear();
    try {
      await this.api.logout();
    } catch (error) {
      if (epoch === this.epoch) this.fail(error);
    }
    this.check(epoch);
    this.emit("signed-out");
  });
}
