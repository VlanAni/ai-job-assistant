import {useState, type ChangeEvent} from "react";
import {Link} from "react-router";

import {loadResume, selectResume} from "../data/resume";
import {getRecommendationsPath} from "../vacancies/vacancy-navigation";
import { SearchSettingsForm } from "./SearchSettingsForm";
import "./profile.css";

const resumeErrors = {
  format: "Выбери файл в формате PDF или DOCX",
  empty: "Файл пустой. Выбери другое резюме",
};

export function ProfilePage() {
  const [resume, setResume] = useState(loadResume);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="profile-page">
      <h1>Профиль</h1>
      <section className="profile-card" aria-labelledby="resume-heading">
        <h2 id="resume-heading">Резюме</h2>
        <p id="resume-description" className="profile-note" aria-live="polite">
          {resume ? `${resume.name} · Файл сохранён` : "Допустимые форматы PDF и DOCX"}
        </p>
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
        {error && <p id="resume-error" className="profile-error" role="alert">{error}</p>}
      </section>
      <SearchSettingsForm />
      {resume && (
        <Link to={getRecommendationsPath()} className="button button-primary profile-recommendations">
          Посмотреть рекомендации
        </Link>
      )}
    </div>
  );
}
