import { Trouble } from "@/components/Trouble";

export default function UnavailablePage() {
  return (
    <Trouble
      title="Пруд замутился"
      text="Сервер не ответил вовремя. Вернитесь на главную и попробуйте ещё раз."
    />
  );
}
