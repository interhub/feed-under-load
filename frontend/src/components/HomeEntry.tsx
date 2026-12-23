import { LoginForm } from "@/components/LoginForm";
import { bindShortWords } from "@/lib/format";

/** What the site is about and the way in. */
export function HomeEntry({ isLoginRequired }: { isLoginRequired: boolean }) {
  return (
    <section className="entry wrap">
      <div>
        <h1 className="entry-title">{bindShortWords("Вечерняя лента о городе, музыке и ремесле")}</h1>
        <p className="entry-text">{bindShortWords("Подпишитесь на авторов, и их посты соберутся в вашей ленте.")}</p>
      </div>
      <LoginForm isLoginRequired={isLoginRequired} />
    </section>
  );
}
