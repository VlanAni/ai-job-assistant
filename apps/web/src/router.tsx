import {createBrowserRouter, Link, NavLink, Outlet, replace} from "react-router";

import { getDemoDestination, isDemoSignedIn, signInDemoUser } from "./data/demo-session";
import { ProfilePage } from "./profile/ProfilePage";
import {getSearchStatistics} from "./data/search-statistics";
import {SignInPage} from "./SignInPage";
import {StatisticsPage} from "./StatisticsPage";
import {ThemeSwitch} from "./ThemeSwitch";
import {loadVacancyDetails, updateVacancyFavorite, VacancyDetailsPage} from "./vacancies/VacancyDetailsPage";
import {loadVacanciesPage, VacanciesPage} from "./vacancies/VacanciesPage";
import {VacancyLoadError} from "./vacancies/VacancyLoadError";

const pages = {
  vacancies: { path: "/vacancies", title: "Вакансии" },
  profile: { path: "/profile", title: "Профиль" },
  stats: { path: "/stats", title: "Статистика" },
};

function AppLayout() {
  return (
    <>
      <header className="app-header">
        <div className="header-content">
          <Link className="brand" to={pages.vacancies.path}>Kiko</Link>
          <nav className="app-nav" aria-label="Разделы кабинета">
            {Object.values(pages).map(({ path, title }) => (
              <NavLink key={path} to={path}>{title}</NavLink>
            ))}
          </nav>
          <ThemeSwitch />
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  );
}

function NotFoundPage() {
  return (
    <>
      <h1>Страница не найдена</h1>
      <Link to={pages.vacancies.path}>К вакансиям</Link>
    </>
  );
}

function signInDestination(request: Request) {
  return getDemoDestination(new URL(request.url).searchParams.get("next"));
}

const cabinetLoading = <p role="status">Загрузка кабинета…</p>;
const vacanciesLoading = <p role="status">Загрузка вакансий…</p>;
const vacanciesError = <VacancyLoadError />;

export const router = createBrowserRouter([
  {
    index: true,
    loader: () => replace(isDemoSignedIn() ? pages.vacancies.path : "/login"),
    hydrateFallbackElement: cabinetLoading,
  },
  {
    path: "/login",
    loader: ({ request }) => (isDemoSignedIn() ? replace(signInDestination(request)) : null),
    action: ({ request }) => {
      signInDemoUser();
      return replace(signInDestination(request));
    },
    element: <SignInPage />,
    hydrateFallbackElement: cabinetLoading,
  },
  {
    element: <AppLayout />,
    children: [
      {
        path: pages.profile.path,
        loader: () => (isDemoSignedIn() ? null : replace("/login?next=profile")),
        element: <ProfilePage />,
        hydrateFallbackElement: cabinetLoading,
      },
      {
        path: pages.vacancies.path,
        element: <VacanciesPage />,
        loader: loadVacanciesPage,
        errorElement: vacanciesError,
        hydrateFallbackElement: vacanciesLoading,
        children: [
          {
            path: ":vacancyId",
            element: <VacancyDetailsPage />,
            loader: loadVacancyDetails,
            action: updateVacancyFavorite,
            errorElement: <VacancyLoadError detail />,
          },
        ],
      },
      {
        path: pages.stats.path,
        element: <StatisticsPage />,
        loader: () => getSearchStatistics(),
        hydrateFallbackElement: cabinetLoading,
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
