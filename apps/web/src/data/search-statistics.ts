import {demoStorage, type DemoStorage} from "./demo-storage.ts";
import {listRecommendations} from "./recommendations.ts";
import {getVacancyActivity} from "./vacancy-activity.ts";
import {listVacancies} from "./vacancies.ts";

export async function getSearchStatistics(storage: DemoStorage = demoStorage) {
  const recommendations = await listRecommendations(storage);
  if (recommendations === null) {
    return {recommendations: 0, viewed: 0, favorites: 0};
  }

  const vacancies = await listVacancies();
  return {
    recommendations: recommendations.length,
    viewed: recommendations.filter(({vacancy}) => getVacancyActivity(vacancy.id, storage).viewed).length,
    favorites: vacancies.filter(({id}) => getVacancyActivity(id, storage).favorite).length,
  };
}
