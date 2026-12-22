import {Link, useLocation, useParams} from "react-router";

import {getDemoRecommendation} from "../data/demo-recommendations";
import {vacanciesPath} from "./vacancy-navigation";

export function DemoVacancySourcePage() {
  const {vacancyId} = useParams();
  const {search} = useLocation();
  const vacancy = getDemoRecommendation(vacancyId);

  return (
    <div className="cabinet-page">
      <Link to={vacancy ? `${vacanciesPath}/${vacancy.id}${search}` : vacanciesPath} className="vacancy-back">
        {vacancy ? "К карточке вакансии" : "К рекомендациям"}
      </Link>
      {vacancy ? (
        <article className="cabinet-panel">
          <p className="cabinet-note">Демонстрационная вакансия</p>
          <h1>{vacancy.title}</h1>
          <p className="cabinet-note">{vacancy.company}, {vacancy.workFormat}</p>
          <p><strong>{vacancy.salary}</strong></p>
          {vacancy.fullDescription.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
        </article>
      ) : <h1>Вакансия не найдена</h1>}
    </div>
  );
}
