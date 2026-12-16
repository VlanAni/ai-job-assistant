import { Form } from "react-router";

export function SignInPage() {
  return (
    <main className="login-page">
      <div className="login-content">
        <p className="login-brand">Kiko</p>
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
