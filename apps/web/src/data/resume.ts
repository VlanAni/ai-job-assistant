import { demoStorage, type DemoStorage } from "./demo-storage.ts";

export type Resume = Readonly<{ name: string }>;

type ResumeDocument = Readonly<{ format: "pdf" | "docx"; url: string; preview?: string }>;

type ResumeSelection =
  | { status: "saved"; resume: Resume }
  | { status: "rejected"; reason: "format" | "empty" };

const resumeKey = "kiko.demo.resume";
const demoResumeValue = "demo:alexey-smirnov";
const demoResumeName = "Алексей Смирнов.pdf";
const resumeTypes = {
  pdf: ["application/pdf", "application/x-pdf"],
  docx: ["application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
};

let selectedDocument: (ResumeDocument & Resume) | null = null;

export function loadResume(storage: DemoStorage = demoStorage): Resume | null {
  const saved = storage.getItem(resumeKey);
  const name = saved === demoResumeValue ? demoResumeName : saved;
  return name ? { name } : null;
}

export function seedDemoResume(storage: DemoStorage = demoStorage): void {
  if (!loadResume(storage)) {
    storage.setItem(resumeKey, demoResumeValue);
  }
}

export function loadResumeDocument(storage: DemoStorage = demoStorage): ResumeDocument | null {
  const saved = storage.getItem(resumeKey);
  if (saved === demoResumeValue) {
    return {format: "pdf", url: "/demo/alexey-smirnov.pdf", preview: "/demo/alexey-smirnov-preview.png"};
  }

  return storage === demoStorage && selectedDocument?.name === saved ? selectedDocument : null;
}

export function selectResume(
  file: Pick<File, "name" | "size" | "type">,
  storage: DemoStorage = demoStorage,
): ResumeSelection {
  const extension = /\.([^.]+)$/.exec(file.name.toLowerCase())?.[1];
  if (extension !== "pdf" && extension !== "docx") {
    return { status: "rejected", reason: "format" };
  }

  const allowedTypes = resumeTypes[extension];
  const hasSpecificType = file.type !== "" && file.type !== "application/octet-stream";

  if (hasSpecificType && !allowedTypes.includes(file.type)) {
    return { status: "rejected", reason: "format" };
  }

  if (file.size === 0) {
    return { status: "rejected", reason: "empty" };
  }

  if (storage === demoStorage) {
    const url = file instanceof Blob
      ? URL.createObjectURL(file.slice(0, file.size, allowedTypes[0]))
      : null;
    if (selectedDocument) {
      URL.revokeObjectURL(selectedDocument.url);
    }

    selectedDocument = url ? { format: extension, name: file.name, url } : null;
  }

  storage.setItem(resumeKey, file.name);
  return { status: "saved", resume: { name: file.name } };
}
