import { demoStorage, type DemoStorage } from "./demo-storage.ts";

const sessionKey = "kiko.demo.signed-in";

export function isDemoSignedIn(storage: DemoStorage = demoStorage): boolean {
  return storage.getItem(sessionKey) === "true";
}

export function signInDemoUser(storage: DemoStorage = demoStorage): void {
  storage.setItem(sessionKey, "true");
}

export function signOutDemoUser(storage: DemoStorage = demoStorage): void {
  storage.setItem(sessionKey, "false");
}

export function getDemoDestination(next: string | null): string {
  if (next === "profile") {
    return "/profile";
  }

  return next && /^\/vacancies(?:\/[0-9a-f-]{36})?(?:\?.*)?$/i.test(next) ? next : "/vacancies";
}
