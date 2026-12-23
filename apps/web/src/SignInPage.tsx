import {Form, Link, useLocation} from "react-router";

import {ThemeSwitch} from "./ThemeSwitch";

export function SignInPage({confirming = false}: {confirming?: boolean}) {
  const {search} = useLocation();

  if (confirming) {
    return (
      <main className="telegram-login-page">
        <section className="telegram-login-card" aria-labelledby="telegram-title">
          <div className="telegram-login-icon" aria-hidden="true">
            <svg width="35" height="35" viewBox="0 0 24 24" fill="currentColor">
              <path d="M21.6 3.1 18.4 20c-.2 1.2-.9 1.5-1.9.9l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L5.7 13.5.8 12c-1.1-.3-1.1-1.1.2-1.6L20 3.1c.9-.3 1.8.2 1.6 1z" />
            </svg>
          </div>
          <p className="telegram-login-caption">Демонстрация входа</p>
          <h1 id="telegram-title">Вход через Telegram</h1>
          <p>Kiko запрашивает подтверждение входа</p>
          <div className="telegram-login-account">
            <span className="telegram-login-avatar" aria-hidden="true">АС</span>
            <div><strong>Алексей Смирнов</strong><span>Тестовый аккаунт</span></div>
          </div>
          <Form method="post" action={`/login${search}`} replace>
            <button type="submit" className="telegram-login-confirm">Подтвердить вход</button>
          </Form>
          <Link className="telegram-login-back" to={`/login${search}`}>Вернуться в Kiko</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="login-page">
      <div className="login-content">
        <div className="login-header">
          <p className="login-brand">Kiko</p>
          <ThemeSwitch />
        </div>
        <h1>Личный кабинет Kiko</h1>
        <p>Войдите или зарегистрируйтесь через Telegram, чтобы открыть личный кабинет</p>
          <Link className="button button-primary" to={`/demo/telegram-login${search}`}>
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
              <path d="M21.6 3.1 18.4 20c-.2 1.2-.9 1.5-1.9.9l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L5.7 13.5.8 12c-1.1-.3-1.1-1.1.2-1.6L20 3.1c.9-.3 1.8.2 1.6 1z" />
            </svg>
            Войти через Telegram
          </Link>
      </div>
    </main>
  );
}
