import type {Recommendation} from "../data/recommendations";
import type {VacancyDisplay} from "../data/vacancies";

interface VacancySummaryProps {
  vacancy: VacancyDisplay;
  recommendation?: Recommendation;
  fromApi?: boolean;
}

export function VacancySummary({vacancy, recommendation, fromApi}: VacancySummaryProps) {
  return (
    <>
      <h2 className="vacancy-detail-title">{vacancy.title}</h2>
      <p className="vacancy-meta">
        {[vacancy.company, vacancy.location.text, fromApi ? vacancy.source : null].filter(Boolean).join(", ")}
      </p>
      {vacancy.salary && <p className="vacancy-detail-pay">{vacancy.salary}</p>}
      {recommendation && (
        <section className="vacancy-match">
          <h3>Почему подходит · {recommendation.score}%</h3>
          <p>{recommendation.explanation}</p>
        </section>
      )}
      {vacancy.description && (
        <section className="vacancy-about">
          <h3>О вакансии</h3>
          <p>{vacancy.description}</p>
        </section>
      )}
    </>
  );
}
