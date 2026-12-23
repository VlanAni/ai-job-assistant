import type {DemoRecommendation} from "../data/demo-recommendations";

export function VacancySummary({recommendation}: {recommendation: DemoRecommendation}) {
  const {title, company, salary, workFormat, score, intro, fit, gaps, improvements} = recommendation;

  return (
    <>
      <h2 className="vacancy-detail-title">{title}</h2>
      <p className="vacancy-meta">{company}</p>
      <p className="vacancy-detail-pay">{salary}</p>
      <p className="vacancy-meta">{workFormat}</p>
      <p className="vacancy-detail-intro">{intro}</p>
      <div className="vacancy-match">
        <p className="vacancy-match-score">Совпадение <strong>{score}%</strong></p>
        <section>
          <h3>Почему подходит</h3>
          <p>{fit}</p>
        </section>
        <section>
          <h3>Чего не хватает</h3>
          <p>{gaps}</p>
        </section>
        <section>
          <h3>Что улучшить в резюме</h3>
          <p>{improvements}</p>
        </section>
      </div>
    </>
  );
}
