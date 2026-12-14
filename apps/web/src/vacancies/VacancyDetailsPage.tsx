import {Link, useLoaderData, type LoaderFunctionArgs} from "react-router";

import {listRecommendations} from "../data/recommendations";
import {getVacancy} from "../data/vacancies";
import {getVacancyView} from "./vacancy-navigation";
import "./vacancies.css";

export async function loadVacancyDetails({params, request}: LoaderFunctionArgs) {
  const vacancy = getVacancy(params.vacancyId);
  const view = getVacancyView(request.url);
  const recommendations = vacancy && view.personal ? await listRecommendations() : null;
  const recommendation = recommendations?.find((item) => item.vacancy.id === vacancy?.id);
  return {vacancy, recommendation, listPath: view.listPath};
}

export function VacancyDetailsPage() {
  const {vacancy, recommendation, listPath} = useLoaderData<typeof loadVacancyDetails>();

  return (
    <div className="vacancy-page">
      <Link to={listPath} className="button button-secondary vacancy-back">К списку</Link>
      {vacancy ? (
        <>
          <h1>{vacancy.title}</h1>
          <p className="vacancy-note">
            {[vacancy.company, vacancy.location.text, vacancy.salary].join(" · ")}
          </p>
          {recommendation && (
            <section className="vacancy-panel">
              <h2>Совпадение {recommendation.score}%</h2>
              <p className="vacancy-note">{recommendation.explanation}</p>
            </section>
          )}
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
