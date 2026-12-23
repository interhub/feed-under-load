import { login } from "@/app/actions";

const DEMO_USERS = [
  { handle: "anna", name: "Анна" },
  { handle: "boris", name: "Борис" },
  { handle: "vera", name: "Вера" },
];

export function LoginForm({ isLoginRequired }: { isLoginRequired: boolean }) {
  return (
    <form action={login} className="login">
      <div>
        {isLoginRequired && (
          <p className="alert" role="alert">
            Чтобы подписаться, сначала войдите.
          </p>
        )}
        <p>Войти без пароля как</p>
      </div>
      <div className="login-buttons">
        {DEMO_USERS.map((user) => (
          <button
            key={user.handle}
            type="submit"
            name="handle"
            value={user.handle}
            className="button"
            data-motion="press"
          >
            {user.name}
          </button>
        ))}
      </div>
    </form>
  );
}
