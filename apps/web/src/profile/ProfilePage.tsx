import { useRef, useState, type ChangeEvent } from "react";
import {Link, useNavigate} from "react-router";

import {signOutDemoUser} from "../data/demo-session";
import { loadResume, loadResumeDocument, selectResume } from "../data/resume";
import { getRecommendationsPath } from "../vacancies/vacancy-navigation";
import { SearchSettingsForm } from "./SearchSettingsForm";
import "./profile.css";

const resumeErrors = {
  format: "Выбери файл в формате PDF или DOCX",
  empty: "Файл пустой. Выбери другое резюме",
};

export function ProfilePage() {
  const navigate = useNavigate();
  const [resume, setResume] = useState(loadResume);
  const [error, setError] = useState<string | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const previewDialog = useRef<HTMLDialogElement>(null);
  const resumeDocument = loadResumeDocument();

  function handleResumeChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    if (!file) {
      return;
    }

    event.currentTarget.value = "";
    const selection = selectResume(file);
    if (selection.status === "rejected") {
      setError(resumeErrors[selection.reason]);
      return;
    }

    setResume(selection.resume);
    setError(null);
  }

  function openPreview() {
    previewDialog.current?.showModal();
    setPreviewOpen(true);
  }

  return (
    <div className="profile-page">
      <h1>Профиль</h1>
      <section className="profile-card" aria-labelledby="resume-heading">
        <h2 id="resume-heading">Резюме</h2>
        <p id="resume-description" className="profile-note" aria-live="polite">
          {resume?.name ?? "Допустимые форматы PDF и DOCX"}
        </p>
        {resume && !resumeDocument && (
          <p className="profile-note">Выбери файл снова, чтобы открыть или скачать его</p>
        )}
        <div className="resume-actions">
          {resumeDocument?.format === "pdf" && (
            <button type="button" className="button button-secondary" onClick={openPreview}>
              Посмотреть PDF
            </button>
          )}
          {resumeDocument?.format === "docx" && (
            <a href={resumeDocument.url} download={resume?.name} className="button button-secondary">
              Скачать DOCX
            </a>
          )}
          <label className={`resume-picker button ${resume ? "button-secondary" : "button-primary"}`}>
            {resume ? "Заменить резюме" : "Загрузить резюме"}
            <input
              type="file"
              name="resume"
              accept=".pdf,.docx"
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? "resume-description resume-error" : "resume-description"}
              onChange={handleResumeChange}
            />
          </label>
        </div>
        {error && <p id="resume-error" className="profile-error" role="alert">{error}</p>}
      </section>
      <SearchSettingsForm />
      {resume && (
        <Link to={getRecommendationsPath()} className="button button-primary profile-recommendations">
          Посмотреть рекомендации
        </Link>
      )}
      <button type="button" className="button button-secondary profile-recommendations" onClick={() => {
        signOutDemoUser();
        void navigate("/login", {replace: true});
      }}>
        Выйти из аккаунта
      </button>
      {resumeDocument?.format === "pdf" && (
        <dialog
          ref={previewDialog}
          className="resume-preview"
          aria-labelledby="resume-preview-heading"
          onClose={() => setPreviewOpen(false)}
        >
          <div className="resume-preview-header">
            <div>
              <h2 id="resume-preview-heading">Просмотр резюме</h2>
              <p className="profile-note">{resume?.name}</p>
            </div>
            <form method="dialog">
              <button type="submit" className="button button-secondary">Закрыть</button>
            </form>
          </div>
          {previewOpen && (
            resumeDocument.preview ? (
              <div className="resume-preview-document resume-preview-scan">
                <img src={resumeDocument.preview} alt="Резюме Алексея Смирнова, Junior Python-разработчика" />
              </div>
            ) : (
              <object
                className="resume-preview-document"
                data={resumeDocument.url}
                type="application/pdf"
                aria-label={resume?.name}
              >
                <p className="profile-note">Открой PDF в новой вкладке для просмотра</p>
              </object>
            )
          )}
          <div className="resume-preview-footer">
            <a href={resumeDocument.url} target="_blank" rel="noopener noreferrer">
              Открыть PDF в новой вкладке
            </a>
          </div>
        </dialog>
      )}
    </div>
  );
}
