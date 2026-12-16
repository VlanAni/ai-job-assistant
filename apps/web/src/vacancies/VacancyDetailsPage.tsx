import {useEffect} from "react";
import {Link, useFetcher, useLoaderData, type ActionFunctionArgs, type LoaderFunctionArgs} from "react-router";

import {publicVacancyApi} from "../data/public-vacancy-api";
import {listRecommendations} from "../data/recommendations";
import {getVacancy} from "../data/vacancies";
import {getVacancyActivity, markRecommendationViewed, setVacancyFavorite} from "../data/vacancy-activity";
import {getVacancyView} from "./vacancy-navigation";
import "./vacancies.css";

export async function loadVacancyDetails({params, request}: LoaderFunctionArgs) {
  const view = getVacancyView(request.url);
  if (publicVacancyApi && !view.personal) {
    const vacancy = await publicVacancyApi.get(params.vacancyId, request.signal);
    return {vacancy, recommendation: undefined, favorite: false, listPath: view.listPath, fromApi: true};
  }

  const vacancy = getVacancy(params.vacancyId);
  const recommendations = vacancy && view.personal ? await listRecommendations() : null;
  const recommendation = recommendations?.find((item) => item.vacancy.id === vacancy?.id);
  const favorite = vacancy ? getVacancyActivity(vacancy.id).favorite : false;
  return {vacancy, recommendation, favorite, listPath: view.listPath, fromApi: false};
}

export async function updateVacancyFavorite({params, request}: ActionFunctionArgs) {
  if (publicVacancyApi && !getVacancyView(request.url).personal) {
    return null;
  }

  const vacancy = getVacancy(params.vacancyId);
  const favorite = (await request.formData()).get("favorite");
  if (vacancy && (favorite === "true" || favorite === "false")) {
    setVacancyFavorite(vacancy.id, favorite === "true");
  }
  return null;
}

export function VacancyDetailsPage() {
  const {vacancy, recommendation, favorite, listPath, fromApi} = useLoaderData<typeof loadVacancyDetails>();
  const fetcher = useFetcher();
  const recommendationId = recommendation?.vacancy.id;

  useEffect(() => {
    if (recommendationId) {
      markRecommendationViewed(recommendationId);
    }
  }, [recommendationId]);

  return (
    <div className="cabinet-page">
      <Link to={listPath} className="button button-secondary vacancy-back">К списку</Link>
      {vacancy ? (
        <>
          <h1>{vacancy.title}</h1>
          <p className="cabinet-note">
            {[vacancy.company, vacancy.location.text, vacancy.salary, fromApi ? vacancy.source : null].filter(Boolean).join(" · ")}
          </p>
          {recommendation && (
            <section className="cabinet-panel">
              <h2>Совпадение {recommendation.score}%</h2>
              <p className="cabinet-note">{recommendation.explanation}</p>
            </section>
          )}
          {vacancy.description && (
            <section className="cabinet-panel">
              <h2>О вакансии</h2>
              <p className="cabinet-note">{vacancy.description}</p>
            </section>
          )}
          {!fromApi && (
            <p className="cabinet-note vacancy-status" role="status">{favorite ? "Вакансия в избранном" : ""}</p>
          )}
          <div className="vacancy-actions">
            {!fromApi && (
              <fetcher.Form method="post">
                <button
                  type="submit"
                  name="favorite"
                  value={String(!favorite)}
                  className={`button ${favorite ? "button-secondary" : "button-primary"}`}
                  disabled={fetcher.state !== "idle"}
                >
                  {favorite ? "Убрать из избранного" : "В избранное"}
                </button>
              </fetcher.Form>
            )}
            {vacancy.sourceUrl && (
              <a href={vacancy.sourceUrl} target="_blank" rel="noopener noreferrer" className="button button-secondary">
                {fromApi ? "Открыть на" : "Поиск на"} {vacancy.source}
              </a>
            )}
          </div>
        </>
      ) : <h1>Вакансия не найдена</h1>}
    </div>
  );
}
