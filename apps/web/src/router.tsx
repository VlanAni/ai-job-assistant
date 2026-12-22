import {createBrowserRouter, Link, NavLink, Outlet, replace} from "react-router";

import {initializeDemoProfile} from "./data/demo-profile";
import {getDemoDestination, isDemoSignedIn, signInDemoUser} from "./data/demo-session";
import { ProfilePage } from "./profile/ProfilePage";
import {SignInPage} from "./SignInPage";
import {ThemeSwitch} from "./ThemeSwitch";
import {DemoVacancySourcePage} from "./vacancies/DemoVacancySourcePage";
import {loadVacancyDetails, updateVacancyFavorite, VacancyDetailsPage} from "./vacancies/VacancyDetailsPage";
import {loadVacanciesPage, VacanciesPage} from "./vacancies/VacanciesPage";
import {VacancyLoadError} from "./vacancies/VacancyLoadError";

const pages = {
  vacancies: { path: "/vacancies", title: "Рекомендации" },
  profile: { path: "/profile", title: "Профиль" },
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
      <Link to={pages.vacancies.path}>К рекомендациям</Link>
    </>
  );
}

function signInDestination(request: Request) {
  return getDemoDestination(new URL(request.url).searchParams.get("next"));
}

const cabinetLoading = <p role="status">Загрузка кабинета…</p>;
const vacanciesLoading = <p role="status">Загрузка рекомендаций…</p>;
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
    action: ({request}) => {
      initializeDemoProfile();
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
        loader: (args) => {
          if (!isDemoSignedIn()) {
            const {pathname, search} = new URL(args.request.url);
            const query = new URLSearchParams({next: pathname + search});
            return replace(`/login?${query}`);
          }
          initializeDemoProfile();
          return loadVacanciesPage(args);
        },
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
      {path: "/stats", loader: () => replace(pages.vacancies.path)},
      {path: "/demo/vacancies/:vacancyId/source", element: <DemoVacancySourcePage />},
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
