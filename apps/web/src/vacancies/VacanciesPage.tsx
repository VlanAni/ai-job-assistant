import {Link, useLoaderData, useNavigate, type LoaderFunctionArgs} from "react-router";

import {publicVacancyApi} from "../data/public-vacancy-api";
import {listRecommendations} from "../data/recommendations";
import {getVacancyActivity} from "../data/vacancy-activity";
import {listVacancies, type Vacancy} from "../data/vacancies";
import {getCatalogPath, getRecommendationsPath, getVacancyView, matchThresholds, vacanciesPath} from "./vacancy-navigation";
import "./vacancies.css";

function toListEntry(vacancy: Vacancy, score?: number) {
  return {vacancy, score, ...getVacancyActivity(vacancy.id)};
}

export async function loadVacanciesPage({request}: LoaderFunctionArgs) {
  const view = getVacancyView(request.url);
  if (view.personal) {
    const recommendations = await listRecommendations();
    const entries = recommendations
      ?.filter(({score}) => score >= view.minimumMatch)
      .map(({vacancy, score}) => toListEntry(vacancy, score)) ?? [];
    return {view, entries, needsResume: recommendations === null, pagination: null};
  }

  if (publicVacancyApi) {
    const {items, ...pagination} = await publicVacancyApi.list(view.offset, request.signal);
    const entries = items.map((vacancy) => ({vacancy, score: undefined, viewed: false, favorite: false}));
    return {view, entries, needsResume: false, pagination};
  }

  const vacancies = await listVacancies();
  return {view, entries: vacancies.map((vacancy) => toListEntry(vacancy)), needsResume: false, pagination: null};
}

export function VacanciesPage() {
  const {view, entries, needsResume, pagination} = useLoaderData<typeof loadVacanciesPage>();
  const navigate = useNavigate();
  const previousPage = pagination && pagination.offset > 0
    ? getCatalogPath(Math.max(0, pagination.offset - pagination.limit))
    : null;
  const nextPage = pagination && pagination.offset + pagination.limit < pagination.total
    ? getCatalogPath(pagination.offset + pagination.limit)
    : null;

  return (
    <div className="cabinet-page">
      <h1>Вакансии</h1>
      <nav aria-label="Списки вакансий">
        <Link to={vacanciesPath} aria-current={view.personal ? undefined : "page"}>Все вакансии</Link>
        <Link to={getRecommendationsPath()} aria-current={view.personal ? "page" : undefined}>Для вас</Link>
      </nav>
      {needsResume && (
        <section className="cabinet-panel" aria-labelledby="add-resume-heading">
          <h2 id="add-resume-heading">Добавьте резюме</h2>
          <p className="cabinet-note">Тогда мы сможем подобрать вакансии под ваш опыт</p>
          <Link to="/profile" className="button button-primary">Загрузить резюме</Link>
        </section>
      )}
      {view.personal && !needsResume && (
        <label className="vacancy-filter">
          <span className="cabinet-note">Совпадение</span>
          <select
            className="button button-secondary"
            value={view.minimumMatch}
            onChange={(event) => void navigate(getRecommendationsPath(Number(event.currentTarget.value)))}
          >
            {matchThresholds.map((threshold) => (
              <option key={threshold} value={threshold}>{threshold ? `От ${threshold}%` : "Любое"}</option>
            ))}
          </select>
        </label>
      )}
      {entries.length > 0 && (
        <ul className="vacancy-list">
          {entries.map(({vacancy: {id, title, company, location, salary}, score, viewed, favorite}) => (
            <li key={id} className="cabinet-panel vacancy-preview">
              <h2>{title}</h2>
              <p className="cabinet-note">
                {[
                  company,
                  location.text,
                  score === undefined ? salary : `Совпадение ${score}%`,
                  viewed ? "Просмотрено" : null,
                  favorite ? "В избранном" : null,
                ].filter(Boolean).join(" · ")}
              </p>
              <Link to={`${vacanciesPath}/${id}${view.search}`} aria-label={`Открыть вакансию «${title}»`}>
                Открыть вакансию
              </Link>
            </li>
          ))}
        </ul>
      )}
      {!needsResume && entries.length === 0 && (
        <section className="cabinet-panel" aria-labelledby="empty-vacancies-heading">
          <h2 id="empty-vacancies-heading">Вакансий не найдено</h2>
          {view.minimumMatch ? (
            <>
              <p className="cabinet-note">Попробуйте убрать фильтр по совпадению</p>
              <Link to={getRecommendationsPath()} className="button button-primary">Сбросить фильтр</Link>
            </>
          ) : view.personal && (
            <>
              <p className="cabinet-note">Попробуйте изменить настройки поиска</p>
              <Link to="/profile" className="button button-secondary">В профиль</Link>
            </>
          )}
        </section>
      )}
      {(previousPage || nextPage) && (
        <nav aria-label="Страницы каталога">
          {previousPage && <Link to={previousPage}>Предыдущая страница</Link>}
          {nextPage && <Link to={nextPage}>Следующая страница</Link>}
        </nav>
      )}
    </div>
  );
}
