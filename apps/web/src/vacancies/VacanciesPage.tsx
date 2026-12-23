import {Suspense, useEffect, useRef} from "react";
import {Await, Link, useLoaderData, useOutlet, useParams, useRevalidator, type LoaderFunctionArgs} from "react-router";

import {demoRecommendations} from "../data/demo-recommendations";
import {publicVacancyApi} from "../data/public-vacancy-api";
import {listFilteredPublicVacancies} from "../data/public-vacancy-filters";
import {employmentOptions, loadSearchSettings} from "../data/search-settings";
import {getVacancyActivity} from "../data/vacancy-activity";
import {VacancySummary} from "./VacancySummary";
import {getCatalogPath, vacanciesPath} from "./vacancy-navigation";
import "./vacancies.css";

async function loadPublicPage(request: Request, offset: number, emptyScenario: boolean) {
  const emptyPage = {items: [], nextOffset: null};
  if (emptyScenario || !publicVacancyApi) {
    return {page: emptyPage, status: emptyScenario ? "ready" : "unconfigured"};
  }
  try {
    const page = await listFilteredPublicVacancies(publicVacancyApi, loadSearchSettings(), offset, request.signal);
    return {page, status: "ready"};
  } catch {
    return {page: emptyPage, status: "error"};
  }
}

export function loadVacanciesPage({request}: LoaderFunctionArgs) {
  const {search, searchParams} = new URL(request.url);
  const requestedOffset = Number(searchParams.get("offset"));
  const offset = Number.isSafeInteger(requestedOffset) && requestedOffset >= 0 ? requestedOffset : 0;
  const emptyScenario = searchParams.get("scenario") === "empty";
  const entries = demoRecommendations.map((recommendation) => ({
    recommendation, ...getVacancyActivity(recommendation.id),
  }));
  return {search, offset, entries, publicPage: loadPublicPage(request, offset, emptyScenario)};
}

export function VacanciesPage() {
  const {search, offset, entries, publicPage} = useLoaderData<typeof loadVacanciesPage>();
  const {vacancyId} = useParams();
  const detail = useOutlet();
  const {revalidate, state} = useRevalidator();
  const publicHeading = useRef<HTMLHeadingElement>(null);
  const previousOffset = useRef(offset);
  const preview = entries[0]?.recommendation;
  const vacancyPath = (id: string) => `${vacanciesPath}/${id}${search}`;

  useEffect(() => {
    if (previousOffset.current !== offset) {
      previousOffset.current = offset;
      publicHeading.current?.focus();
    }
  }, [offset]);

  return (
    <div className="cabinet-page vacancies-page">
      <header className="vacancy-page-heading">
        <h1>Рекомендации</h1>
        <p className="cabinet-note">Рекомендации и вакансии по вашим настройкам поиска</p>
      </header>
      <div className={detail ? "vacancy-workspace vacancy-workspace--selected" : "vacancy-workspace"}>
        <div className="vacancy-catalog">
          <section aria-labelledby="demo-recommendations-heading">
            <div className="vacancy-section-heading">
              <h2 id="demo-recommendations-heading">Рекомендации ИИ</h2>
              <p className="cabinet-note">Три примера работы ИИ-модуля</p>
            </div>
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
          </section>
          <section className="public-vacancies" aria-labelledby="public-vacancies-heading">
            <div className="vacancy-section-heading">
              <h2 ref={publicHeading} tabIndex={-1} id="public-vacancies-heading">Вакансии по вашим настройкам</h2>
              <Link to="/profile" className="vacancy-source">Изменить настройки</Link>
            </div>
            <Suspense fallback={<p className="cabinet-note" role="status">Загрузка вакансий по вашим настройкам…</p>}>
              <Await resolve={publicPage}>
                {({page, status}: Awaited<ReturnType<typeof loadPublicPage>>) => (
                  <>
                    {status === "unconfigured" && (
                      <p className="cabinet-note">Подключите API, чтобы получать вакансии от парсеров</p>
                    )}
                    {status === "error" && (
                      <div className="vacancy-empty">
                        <p role="alert">Не удалось загрузить вакансии</p>
                        <button type="button" className="button button-secondary" disabled={state !== "idle"}
                          onClick={() => void revalidate()}>Повторить</button>
                      </div>
                    )}
                    {status === "ready" && page.items.length === 0 && (
                      <p className="cabinet-note vacancy-empty">
                        {offset > 0 ? "Больше подходящих вакансий не найдено" : "Пока нет вакансий по вашим настройкам поиска"}
                      </p>
                    )}
                    <ul className="vacancy-list">
                      {page.items.map((vacancy) => (
                        <li key={vacancy.id}>
                          <Link className="vacancy-preview" to={vacancyPath(vacancy.id)}
                            aria-current={vacancy.id === vacancyId ? "page" : undefined}>
                            <span className="vacancy-title">{vacancy.title}</span>
                            <span className="vacancy-meta">{[vacancy.company, vacancy.source].filter(Boolean).join(" · ")}</span>
                            <span className="vacancy-intro">{vacancy.salary || "Зарплата не указана"}</span>
                            <span className="vacancy-meta">
                              {[vacancy.location.text, ...employmentOptions
                                .filter(({value}) => vacancy.employmentTypes.includes(value))
                                .map(({label}) => label)].filter(Boolean).join(" · ")}
                            </span>
                          </Link>
                        </li>
                      ))}
                    </ul>
                    {(offset > 0 || page.nextOffset !== null) && (
                      <nav className="vacancy-actions vacancy-pagination" aria-label="Страницы вакансий">
                        {offset > 0 && <Link to={getCatalogPath(0)} className="button button-secondary">К началу</Link>}
                        {page.nextOffset !== null && (
                          <Link to={getCatalogPath(page.nextOffset)} className="button button-secondary">Следующие вакансии</Link>
                        )}
                      </nav>
                    )}
                  </>
                )}
              </Await>
            </Suspense>
          </section>
        </div>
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
