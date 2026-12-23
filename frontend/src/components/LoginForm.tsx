import { login } from "@/app/actions";

const DEMO_USERS = [
  { id: 1, name: "Анна" },
  { id: 2, name: "Борис" },
  { id: 3, name: "Вера" },
];

export function LoginForm() {
  return (
    <form action={login} className="login">
      <p>Войти без пароля как</p>
      <div className="login-buttons">
        {DEMO_USERS.map((user) => (
          <button key={user.id} type="submit" name="user_id" value={user.id} className="button">
            {user.name}
          </button>
        ))}
      </div>
    </form>
  );
}
