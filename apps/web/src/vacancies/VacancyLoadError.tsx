import {useRevalidator} from "react-router";

import "./vacancies.css";

export function VacancyLoadError() {
  const revalidator = useRevalidator();

  return (
    <div className="cabinet-page">
      <h1>Не удалось загрузить вакансии</h1>
      <div className="vacancy-actions">
        <button
          type="button"
          className="button button-primary"
          onClick={() => void revalidator.revalidate()}
          disabled={revalidator.state !== "idle"}
        >
          Повторить
        </button>
      </div>
    </div>
  );
}
