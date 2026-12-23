import { Illustration } from "@/components/Illustration";
import { LoginForm } from "@/components/LoginForm";

export function HomeHero({ isLoginRequired }: { isLoginRequired: boolean }) {
  return (
    <section className="hero">
      <div>
        <h1>Тихая лента у пруда</h1>
        <p className="lead">Авторы, которые вам по душе, в одном месте.</p>
        {isLoginRequired && (
          <p className="note" role="alert">
            Чтобы подписаться, сначала войдите.
          </p>
        )}
        <LoginForm />
      </div>
      <Illustration name="hero" width={440} height={330} loading="eager" />
    </section>
  );
}
