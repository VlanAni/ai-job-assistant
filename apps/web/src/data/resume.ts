import { demoStorage, type DemoStorage } from "./demo-storage.ts";

export type Resume = Readonly<{ name: string }>;

type ResumeSelection =
  | { status: "saved"; resume: Resume }
  | { status: "rejected"; reason: "format" | "empty" };

const resumeKey = "kiko.demo.resume";
const resumeTypes = new Map([
  ["pdf", ["application/pdf", "application/x-pdf"]],
  ["docx", ["application/vnd.openxmlformats-officedocument.wordprocessingml.document"]],
]);

export function loadResume(storage: DemoStorage = demoStorage): Resume | null {
  const name = storage.getItem(resumeKey);
  return name ? { name } : null;
}

export function selectResume(
  file: Pick<File, "name" | "size" | "type">,
  storage: DemoStorage = demoStorage,
): ResumeSelection {
  const extension = /\.([^.]+)$/.exec(file.name.toLowerCase())?.[1] ?? "";
  const allowedTypes = resumeTypes.get(extension);
  const hasSpecificType = file.type !== "" && file.type !== "application/octet-stream";

  if (!allowedTypes || (hasSpecificType && !allowedTypes.includes(file.type))) {
    return { status: "rejected", reason: "format" };
  }

  if (file.size === 0) {
    return { status: "rejected", reason: "empty" };
  }

  storage.setItem(resumeKey, file.name);
  return { status: "saved", resume: { name: file.name } };
}
