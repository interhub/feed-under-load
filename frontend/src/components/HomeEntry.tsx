import { LoginForm } from "@/components/LoginForm";
import { bindShortWords } from "@/lib/format";

/** What the site is about and the way in. */
export function HomeEntry({ isLoginRequired }: { isLoginRequired: boolean }) {
  return (
    <section className="entry wrap">
      <div>
        <h1 className="entry-title">{bindShortWords("Истории, которые вслух не рассказывают")}</h1>
        <p className="entry-text">{bindShortWords("Город, музыка, кухня и дорога. Подпишитесь на авторов, и их посты соберутся в вашей ленте.")}</p>
      </div>
      <LoginForm isLoginRequired={isLoginRequired} />
    </section>
  );
}
