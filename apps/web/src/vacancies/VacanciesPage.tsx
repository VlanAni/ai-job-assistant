import {Link, useLoaderData, useNavigate, useOutlet, useParams, useRevalidator, type LoaderFunctionArgs} from "react-router";

import {publicVacancyApi} from "../data/public-vacancy-api";
import {listRecommendations, type Recommendation} from "../data/recommendations";
import {getVacancyActivity} from "../data/vacancy-activity";
import {listVacancies, type VacancyDisplay} from "../data/vacancies";
import {VacancySummary} from "./VacancySummary";
import {getCatalogPath, getRecommendationsPath, getVacancyView, matchThresholds, vacanciesPath} from "./vacancy-navigation";
import "./vacancies.css";

function toListEntry(vacancy: VacancyDisplay, recommendation?: Recommendation) {
  return {vacancy, recommendation, ...getVacancyActivity(vacancy.id)};
}

export async function loadVacanciesPage({params, request}: LoaderFunctionArgs) {
  const view = getVacancyView(request.url);
  if (view.personal) {
    const recommendations = await listRecommendations();
    const entries = recommendations
      ?.filter(({score}) => score >= view.minimumMatch)
      .map((recommendation) => toListEntry(recommendation.vacancy, recommendation)) ?? [];
    return {view, entries, needsResume: recommendations === null, pagination: null};
  }

  if (publicVacancyApi) {
    try {
      const {items, ...pagination} = await publicVacancyApi.list(view.offset, request.signal);
      const entries = items.map((vacancy) => ({vacancy, recommendation: undefined, viewed: false, favorite: false}));
      return {view, entries, needsResume: false, pagination};
    } catch (error) {
      if (!params.vacancyId || request.signal.aborted) {
        throw error;
      }
      return {view, entries: [], needsResume: false, pagination: null, catalogUnavailable: true};
    }
  }

  const vacancies = await listVacancies();
  return {view, entries: vacancies.map((vacancy) => toListEntry(vacancy)), needsResume: false, pagination: null};
}

export function VacanciesPage() {
  const {view, entries, needsResume, pagination, catalogUnavailable} = useLoaderData<typeof loadVacanciesPage>();
  const navigate = useNavigate();
  const revalidator = useRevalidator();
  const {vacancyId} = useParams();
  const detail = useOutlet();
  const previousPage = pagination && pagination.offset > 0
    ? getCatalogPath(Math.max(0, pagination.offset - pagination.limit))
    : null;
  const nextPage = pagination?.hasNext
    ? getCatalogPath(pagination.offset + pagination.limit)
    : null;
  const preview = entries[0];
  const vacancyPath = (id: string) => `${vacanciesPath}/${id}${view.search}`;

  return (
    <div className="cabinet-page vacancies-page">
      <h1>Вакансии</h1>
      <div className={detail ? "vacancy-workspace vacancy-workspace--selected" : "vacancy-workspace"}>
        <section className="vacancy-catalog" aria-label="Каталог вакансий">
          <div className="vacancy-toolbar">
            <nav className="vacancy-tabs" aria-label="Списки вакансий">
              <Link to={vacanciesPath} aria-current={view.personal ? undefined : "page"}>Все вакансии</Link>
              <Link to={getRecommendationsPath()} aria-current={view.personal ? "page" : undefined}>Для вас</Link>
            </nav>
            {view.personal && !needsResume && (
              <label className="vacancy-filter">
                <span className="visually-hidden">Минимальный процент совпадения</span>
                <select
                  value={view.minimumMatch}
                  onChange={(event) => void navigate(getRecommendationsPath(Number(event.currentTarget.value)))}
                >
                  {matchThresholds.map((threshold) => (
                    <option key={threshold} value={threshold}>{threshold ? `От ${threshold}%` : "Любой %"}</option>
                  ))}
                </select>
              </label>
            )}
          </div>
          {needsResume && (
            <section className="cabinet-panel" aria-labelledby="add-resume-heading">
              <h2 id="add-resume-heading">Добавьте резюме</h2>
              <p className="cabinet-note">Тогда мы сможем подобрать вакансии под ваш опыт</p>
              <Link to="/profile" className="button button-primary">Загрузить резюме</Link>
            </section>
          )}
          {catalogUnavailable && (
            <section className="cabinet-panel">
              <h2>Не удалось загрузить список вакансий</h2>
              <button
                type="button"
                className="button button-secondary"
                disabled={revalidator.state !== "idle"}
                onClick={() => void revalidator.revalidate()}
              >
                Повторить
              </button>
            </section>
          )}
          {entries.length > 0 && (
            <ul className="vacancy-list">
              {entries.map(({vacancy: {id, title, company, location, salary}, recommendation, viewed, favorite}) => (
                <li key={id}>
                  <Link
                    className="vacancy-preview"
                    to={vacancyPath(id)}
                    aria-current={id === vacancyId ? "page" : undefined}
                    data-preview={!detail && id === preview?.vacancy.id ? "" : undefined}
                  >
                    <span className="vacancy-title">{title}</span>
                    {recommendation && (
                      <span className="vacancy-score" aria-label={`Совпадение ${recommendation.score}%`}>
                        {recommendation.score}%
                      </span>
                    )}
                    <span className="vacancy-meta">{[company, location.text].filter(Boolean).join(", ")}</span>
                    {salary && <span className="vacancy-salary">{salary}</span>}
                    {(viewed || favorite) && (
                      <span className="vacancy-flags">
                        {[viewed ? "Просмотрено" : null, favorite ? "В избранном" : null].filter(Boolean).join(", ")}
                      </span>
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {!catalogUnavailable && !needsResume && entries.length === 0 && (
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
            <nav className="vacancy-pagination" aria-label="Страницы каталога">
              {previousPage && <Link to={previousPage}>Предыдущая страница</Link>}
              {nextPage && <Link to={nextPage}>Следующая страница</Link>}
            </nav>
          )}
        </section>
        {detail ?? (preview && (
          <article className="vacancy-detail vacancy-detail--preview">
            <VacancySummary vacancy={preview.vacancy} recommendation={preview.recommendation} />
            <Link to={vacancyPath(preview.vacancy.id)} className="button button-primary">Открыть вакансию</Link>
          </article>
        ))}
      </div>
    </div>
  );
}
