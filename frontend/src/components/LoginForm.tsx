import { login } from "@/app/actions";

const DEMO_USERS = [
  { handle: "anna", name: "Анна" },
  { handle: "boris", name: "Борис" },
  { handle: "vera", name: "Вера" },
];

export function LoginForm() {
  return (
    <form action={login} className="login">
      <p>Войти без пароля как</p>
      <div className="login-buttons">
        {DEMO_USERS.map((user) => (
          <button key={user.handle} type="submit" name="handle" value={user.handle} className="button">
            {user.name}
          </button>
        ))}
      </div>
    </form>
  );
}
