export type DemoStorage = Pick<Storage, "getItem" | "setItem">;

export function createDemoStorage(getBrowserStorage: () => DemoStorage): DemoStorage {
  const unsavedValues = new Map<string, string>();

  return {
    getItem(key) {
      const unsavedValue = unsavedValues.get(key);
      if (unsavedValue !== undefined) {
        return unsavedValue;
      }

      try {
        return getBrowserStorage().getItem(key);
      } catch {
        return null;
      }
    },
    setItem(key, value) {
      try {
        getBrowserStorage().setItem(key, value);
        unsavedValues.delete(key);
      } catch {
        unsavedValues.set(key, value);
      }
    },
  };
}

export const demoStorage = createDemoStorage(() => window.localStorage);
