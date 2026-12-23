import {Form} from "react-router";
import {useState} from "react";

import {ThemeSwitch} from "./ThemeSwitch";

export function SignInPage() {
  const [confirming, setConfirming] = useState(false);

  return (
    <main className="login-page">
      <div className="login-content">
        <div className="login-header">
          <p className="login-brand">Kiko</p>
          <ThemeSwitch />
        </div>
        <h1>Личный кабинет Kiko</h1>
        <p>Войдите или зарегистрируйтесь через Telegram, чтобы открыть личный кабинет</p>
        {confirming ? (
          <div className="telegram-demo">
            <h2>Подтверждение входа</h2>
            <p>Демонстрация входа через Telegram. Для просмотра будет открыт готовый профиль</p>
            <Form method="post" replace>
              <button type="submit" className="button button-primary">Продолжить в демо</button>
            </Form>
            <button type="button" className="button button-secondary" onClick={() => setConfirming(false)}>
              Назад
            </button>
          </div>
        ) : (
          <button type="button" className="button button-primary" onClick={() => setConfirming(true)}>
            Войти через Telegram
          </button>
        )}
      </div>
    </main>
  );
}
