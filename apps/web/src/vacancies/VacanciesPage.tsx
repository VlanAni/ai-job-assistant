import {Link, useLoaderData, useNavigate, useOutlet, useParams, type LoaderFunctionArgs} from "react-router";

import {demoRecommendations} from "../data/demo-recommendations";
import {loadResume} from "../data/resume";
import {getVacancyActivity} from "../data/vacancy-activity";
import {VacancySummary} from "./VacancySummary";
import {matchThresholds, vacanciesPath} from "./vacancy-navigation";
import "./vacancies.css";

export function loadVacanciesPage({request}: LoaderFunctionArgs) {
  const {search, searchParams} = new URL(request.url);
  const minimumMatch = matchThresholds.find((value) => String(value) === searchParams.get("match")) ?? 0;
  const emptyScenario = searchParams.get("scenario") === "empty";
  const needsResume = !loadResume();
  const entries = needsResume || emptyScenario ? [] : demoRecommendations
    .filter(({score}) => score >= minimumMatch)
    .map((recommendation) => ({recommendation, ...getVacancyActivity(recommendation.id)}));

  return {search, minimumMatch, entries, needsResume, emptyScenario};
}

export function VacanciesPage() {
  const {search, minimumMatch, entries, needsResume, emptyScenario} = useLoaderData<typeof loadVacanciesPage>();
  const navigate = useNavigate();
  const {vacancyId} = useParams();
  const detail = useOutlet();
  const preview = entries[0]?.recommendation;
  const vacancyPath = (id: string) => `${vacanciesPath}/${id}${search}`;

  function listPathForMatch(match: string) {
    const params = new URLSearchParams(search);
    if (match === "0") {
      params.delete("match");
    } else {
      params.set("match", match);
    }
    const query = params.toString();
    return query ? `${vacanciesPath}?${query}` : vacanciesPath;
  }

  return (
    <div className="cabinet-page vacancies-page">
      <header className="vacancy-page-heading">
        <h1>Рекомендации</h1>
        <p className="cabinet-note">Демо-подборка вакансий по примеру резюме и настроек поиска</p>
      </header>
      <div className={detail ? "vacancy-workspace vacancy-workspace--selected" : "vacancy-workspace"}>
        <section className="vacancy-catalog" aria-label="Рекомендованные вакансии">
          {!needsResume && (
            <div className="vacancy-toolbar">
              <label className="vacancy-filter">
                <span>Совпадение</span>
                <select
                  aria-label="Минимальный процент совпадения"
                  value={minimumMatch}
                  onChange={(event) => void navigate(listPathForMatch(event.currentTarget.value))}
                >
                  {matchThresholds.map((threshold) => (
                    <option key={threshold} value={threshold}>{threshold ? `От ${threshold}%` : "Любой %"}</option>
                  ))}
                </select>
              </label>
            </div>
          )}
          {needsResume && (
            <section className="cabinet-panel" aria-labelledby="add-resume-heading">
              <h2 id="add-resume-heading">Добавьте резюме</h2>
              <p className="cabinet-note">Загрузите файл в профиле, чтобы открыть демо-подборку</p>
              <Link to="/profile" className="button button-primary">Загрузить резюме</Link>
            </section>
          )}
          {entries.length > 0 && (
            <ul className="vacancy-list">
              {entries.map(({recommendation: {id, title, company, intro, score}, viewed, favorite}) => (
                <li key={id}>
                  <Link
                    className="vacancy-preview"
                    to={vacancyPath(id)}
                    aria-current={id === vacancyId ? "page" : undefined}
                    data-preview={!detail && id === preview?.id ? "" : undefined}
                  >
                    <span className="vacancy-title">{title}</span>
                    <span className="vacancy-score" aria-label={`Совпадение ${score}%`}>{score}%</span>
                    <span className="vacancy-meta">{company}</span>
                    <span className="vacancy-intro">{intro}</span>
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
          {!needsResume && entries.length === 0 && (
            <section className="cabinet-panel vacancy-empty" aria-labelledby="empty-vacancies-heading">
              <h2 id="empty-vacancies-heading">
                {emptyScenario ? "Пока нет подходящих вакансий" : "Нет вакансий с таким совпадением"}
              </h2>
              {emptyScenario ? (
                <p className="cabinet-note">Новые появятся здесь</p>
              ) : (
                <>
                  <p className="cabinet-note">Снизьте порог, чтобы увидеть больше рекомендаций</p>
                  <Link to={listPathForMatch("0")} className="button button-primary">Сбросить фильтр</Link>
                </>
              )}
            </section>
          )}
        </section>
        {detail ?? (preview && (
          <article className="vacancy-detail vacancy-detail--preview">
            <VacancySummary recommendation={preview} />
            <div className="vacancy-actions">
              <Link to={vacancyPath(preview.id)} className="button button-primary">Открыть вакансию</Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
