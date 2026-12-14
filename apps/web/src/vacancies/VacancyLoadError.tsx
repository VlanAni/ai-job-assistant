import {Link, useLocation, useRevalidator} from "react-router";

import {vacanciesPath} from "./vacancy-navigation";
import "./vacancies.css";

export function VacancyLoadError({detail = false}: {detail?: boolean}) {
  const revalidator = useRevalidator();
  const {search} = useLocation();

  return (
    <div className="cabinet-page">
      <h1>{detail ? "Не удалось загрузить вакансию" : "Не удалось загрузить вакансии"}</h1>
      <div className="vacancy-actions">
        <button
          type="button"
          className="button button-primary"
          onClick={() => void revalidator.revalidate()}
          disabled={revalidator.state !== "idle"}
        >
          Повторить
        </button>
        {detail && (
          <Link to={{pathname: vacanciesPath, search}} className="button button-secondary">К списку</Link>
        )}
      </div>
    </div>
  );
}
