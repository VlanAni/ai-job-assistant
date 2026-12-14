import {Link, useLoaderData} from "react-router";

import type {getSearchStatistics} from "./data/search-statistics";
import {vacanciesPath} from "./vacancies/vacancy-navigation";
import "./statistics.css";

export function StatisticsPage() {
  const {recommendations, viewed, favorites} = useLoaderData<typeof getSearchStatistics>();
  const counters = [
    {label: "Рекомендации", value: recommendations},
    {label: "Просмотрено", value: viewed},
    {label: "В избранном", value: favorites},
  ];

  return (
    <div className="cabinet-page">
      <h1>Статистика</h1>
      <p className="cabinet-note">Обновляется после просмотра и сохранения вакансий</p>
      <dl className="statistics-list">
        {counters.map(({label, value}) => (
          <div className="cabinet-panel" key={label}>
            <dt className="cabinet-note">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <Link to={vacanciesPath} className="button button-secondary statistics-back">К вакансиям</Link>
    </div>
  );
}
