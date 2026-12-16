import { demoStorage, type DemoStorage } from "./demo-storage.ts";

const sessionKey = "kiko.demo.signed-in";

export function isDemoSignedIn(storage: DemoStorage = demoStorage): boolean {
  return storage.getItem(sessionKey) === "true";
}

export function signInDemoUser(storage: DemoStorage = demoStorage): void {
  storage.setItem(sessionKey, "true");
}

export function getDemoDestination(next: string | null): "/profile" | "/vacancies" {
  return next === "profile" ? "/profile" : "/vacancies";
}
