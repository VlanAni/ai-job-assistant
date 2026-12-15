import { createBrowserRouter, Link, Navigate, NavLink, Outlet, useLoaderData } from "react-router";

import { listVacancies } from "./data/vacancies";

const pages = {
  profile: { path: "/profile", title: "Профиль" },
  vacancies: { path: "/vacancies", title: "Вакансии" },
  stats: { path: "/stats", title: "Статистика" },
};

function AppLayout() {
  return (
    <>
      <header className="app-header">
        <div className="header-content">
          <Link className="brand" to={pages.vacancies.path}>Kiko</Link>
          <nav aria-label="Разделы кабинета">
            {Object.values(pages).map(({ path, title }) => (
              <NavLink key={path} to={path}>{title}</NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  );
}

function VacanciesPage() {
  const vacancies = useLoaderData<typeof listVacancies>();

  return (
    <>
      <h1>{pages.vacancies.title}</h1>
      <ul className="vacancy-list">
        {vacancies.map(({ id, title, company, location, source }) => (
          <li key={id}>
            <h2>{title}</h2>
            <p>{[company, location?.text, source].filter(Boolean).join(" · ")}</p>
          </li>
        ))}
      </ul>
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

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { index: true, element: <Navigate to={pages.vacancies.path} replace /> },
      { path: pages.profile.path, element: <h1>{pages.profile.title}</h1> },
      {
        path: pages.vacancies.path,
        element: <VacanciesPage />,
        loader: listVacancies,
        hydrateFallbackElement: <p role="status">Загрузка вакансий…</p>,
      },
      { path: pages.stats.path, element: <h1>{pages.stats.title}</h1> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
