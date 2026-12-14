import {Link, useLoaderData, type LoaderFunctionArgs} from "react-router";

import {getVacancy} from "../data/vacancies";
import "./vacancies.css";

export function loadVacancyDetails({params}: LoaderFunctionArgs) {
  return getVacancy(params.vacancyId);
}

export function VacancyDetailsPage() {
  const vacancy = useLoaderData<typeof loadVacancyDetails>();

  return (
    <div className="vacancy-page">
      <Link to="/vacancies" className="button button-secondary vacancy-back">К списку</Link>
      {vacancy ? (
        <>
          <h1>{vacancy.title}</h1>
          <p className="vacancy-note">
            {[vacancy.company, vacancy.location.text, vacancy.salary].join(" · ")}
          </p>
          <section className="vacancy-panel">
            <h2>О вакансии</h2>
            <p className="vacancy-note">{vacancy.description}</p>
          </section>
          <div className="vacancy-actions">
            <a href={vacancy.sourceUrl} target="_blank" rel="noopener noreferrer" className="button button-secondary">
              Поиск на {vacancy.source}
            </a>
          </div>
        </>
      ) : <h1>Вакансия не найдена</h1>}
    </div>
  );
}
