import {Link, useLoaderData} from "react-router";

import {listVacancies} from "../data/vacancies";
import "./vacancies.css";

export function VacanciesPage() {
  const vacancies = useLoaderData<typeof listVacancies>();

  return (
    <div className="vacancy-page">
      <h1>Вакансии</h1>
      <ul className="vacancy-list">
        {vacancies.map(({id, title, company, location, salary}) => (
          <li key={id} className="vacancy-panel vacancy-preview">
            <h2>{title}</h2>
            <p className="vacancy-note">{[company, location.text, salary].join(" · ")}</p>
            <Link to={`/vacancies/${id}`} aria-label={`Открыть вакансию «${title}»`}>
              Открыть вакансию
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
