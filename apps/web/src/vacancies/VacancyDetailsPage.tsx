import {useEffect, useRef, useState} from "react";
import {Link, useFetcher, useLoaderData, useLocation, useRevalidator, type ActionFunctionArgs, type LoaderFunctionArgs} from "react-router";

import {getDemoRecommendation} from "../data/demo-recommendations";
import {loadResume} from "../data/resume";
import {getVacancyActivity, markRecommendationViewed, setVacancyFavorite} from "../data/vacancy-activity";
import {vacanciesPath} from "./vacancy-navigation";
import {VacancySummary} from "./VacancySummary";
import "./vacancies.css";

export function loadVacancyDetails({params, request}: LoaderFunctionArgs) {
  const recommendation = getDemoRecommendation(params.vacancyId);
  const favorite = recommendation ? getVacancyActivity(recommendation.id).favorite : false;
  return {recommendation, favorite, needsResume: !loadResume(), listPath: vacanciesPath + new URL(request.url).search};
}

export async function updateVacancyFavorite({params, request}: ActionFunctionArgs) {
  const recommendation = getDemoRecommendation(params.vacancyId);
  const favorite = (await request.formData()).get("favorite");
  if (recommendation && loadResume() && (favorite === "true" || favorite === "false")) {
    setVacancyFavorite(recommendation.id, favorite === "true");
  }
  return null;
}

function CoverLetter({template}: {template: string}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [copyStatus, setCopyStatus] = useState("");
  const draftInput = useRef<HTMLTextAreaElement>(null);
  const isOpen = draft !== null;

  useEffect(() => {
    if (isOpen) {
      draftInput.current?.focus();
    }
  }, [isOpen]);

  async function copyLetter() {
    if (draft === null) {
      return;
    }
    try {
      await navigator.clipboard.writeText(draft);
      setCopyStatus("Письмо скопировано");
    } catch {
      draftInput.current?.select();
      setCopyStatus("Не удалось скопировать автоматически. Скопируйте выделенный текст вручную");
    }
  }

  return (
    <section className="vacancy-letter" aria-label="Сопроводительное письмо">
      {draft === null ? (
        <button type="button" className="button button-primary" onClick={() => setDraft(template)}>
          Сгенерировать сопроводительное письмо
        </button>
      ) : (
        <>
          <label htmlFor="cover-letter-draft">Черновик сопроводительного письма</label>
          <p className="cabinet-note" id="cover-letter-note">Демо-текст можно отредактировать перед копированием</p>
          <textarea
            id="cover-letter-draft"
            ref={draftInput}
            aria-describedby="cover-letter-note"
            value={draft}
            rows={8}
            onChange={(event) => {
              setDraft(event.currentTarget.value);
              setCopyStatus("");
            }}
          />
          <button type="button" className="button button-primary" disabled={!draft.trim()} onClick={() => void copyLetter()}>
            Скопировать письмо
          </button>
          <p className="cabinet-note vacancy-status" role="status">{copyStatus}</p>
        </>
      )}
    </section>
  );
}

export function VacancyDetailsPage() {
  const {recommendation, favorite, listPath, needsResume} = useLoaderData<typeof loadVacancyDetails>();
  const fetcher = useFetcher();
  const {search} = useLocation();
  const {revalidate} = useRevalidator();
  const backLink = useRef<HTMLAnchorElement>(null);
  const vacancyId = recommendation?.id;

  useEffect(() => {
    backLink.current?.focus({preventScroll: true});
  }, [vacancyId]);

  useEffect(() => {
    if (vacancyId && !needsResume && !getVacancyActivity(vacancyId).viewed) {
      markRecommendationViewed(vacancyId);
      void revalidate();
    }
  }, [vacancyId, needsResume, revalidate]);

  return (
    <article className="vacancy-detail">
      <Link ref={backLink} to={listPath} className="vacancy-back">К рекомендациям</Link>
      {recommendation ? (
        needsResume ? (
          <section aria-labelledby="resume-required-heading">
            <h2 id="resume-required-heading">Добавьте резюме</h2>
            <p className="cabinet-note">Загрузите файл в профиле, чтобы открыть демо-подборку</p>
            <div className="vacancy-actions">
              <Link to="/profile" className="button button-primary">Загрузить резюме</Link>
            </div>
          </section>
        ) : (
          <>
            <VacancySummary recommendation={recommendation} />
            <CoverLetter key={recommendation.id} template={recommendation.letter} />
            <div className="vacancy-actions">
              <fetcher.Form method="post">
                <button
                  type="submit"
                  name="favorite"
                  value={String(!favorite)}
                  className="button button-secondary"
                  disabled={fetcher.state !== "idle"}
                >
                  {favorite ? "Убрать из избранного" : "В избранное"}
                </button>
              </fetcher.Form>
              <Link to={`/demo/vacancies/${recommendation.id}/source${search}`} target="_blank" rel="noopener noreferrer" className="vacancy-source">
                Полное описание
              </Link>
            </div>
          </>
        )
      ) : <h2 className="vacancy-detail-title">Вакансия не найдена</h2>}
    </article>
  );
}
