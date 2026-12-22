import {Form} from "react-router";

import {ThemeSwitch} from "./ThemeSwitch";

export function SignInPage() {
  return (
    <main className="login-page">
      <div className="login-content">
        <div className="login-header">
          <p className="login-brand">Kiko</p>
          <ThemeSwitch />
        </div>
        <h1>Личный кабинет Kiko</h1>
        <p>Посмотрите рекомендации на примере готового профиля</p>
        <Form method="post" replace>
          <button type="submit" className="button button-primary">
            Открыть демо
          </button>
        </Form>
      </div>
    </main>
  );
}
