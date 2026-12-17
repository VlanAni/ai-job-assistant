import { Form } from "react-router";

import {ThemeSwitch} from "./ThemeSwitch";

export function SignInPage() {
  return (
    <main className="login-page">
      <div className="login-content">
        <div className="login-header">
          <p className="login-brand">Kiko</p>
          <ThemeSwitch />
        </div>
        <h1>Вход в личный кабинет</h1>
        <p>Смотри вакансии и получай рекомендации по резюме</p>
        <Form method="post" replace>
          <button type="submit" className="button button-primary">
            Войти через Telegram
          </button>
        </Form>
      </div>
    </main>
  );
}
