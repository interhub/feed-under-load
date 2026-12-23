"""Demo content: users, authors, categories, posts and follows."""

# Russian one-letter words look like Latin ones to the linter
# ruff: noqa: RUF001

from dataclasses import dataclass


@dataclass(frozen=True)
class SeedPost:
    author: str
    photo: str
    title: str
    body: str
    categories: tuple[str, ...]


# handle, name, bio
DEMO_USERS = (
    ("anna", "Анна", "Читает про путешествия и еду."),
    ("boris", "Борис", "Любит прогулки и фотографии."),
    ("vera", "Вера", "Собирает идеи для выходных."),
)
# handle, name, bio; the first one is the big author
AUTHORS = (
    ("night_city", "Ночной город", "Улицы, окна и люди после заката."),
    ("rehearsal", "Репетиция", "Музыка за час до концерта."),
    ("hot_kitchen", "Горячий цех", "Рестораны со стороны плиты."),
    ("in_motion", "В движении", "Танец, бокс и длинные дистанции."),
    ("facade", "Фасад", "Дома, макеты и мастерские."),
    ("far_light", "Дальний свет", "Дороги, вокзалы и ночные переезды."),
)
# demo user handle, followed author handles, followed category slug
DEMO_FOLLOWS = (
    ("anna", ("night_city", "hot_kitchen", "far_light"), "travel"),
    ("boris", ("night_city", "rehearsal", "in_motion"), "city"),
    ("vera", ("night_city", "facade", "far_light", "rehearsal"), "stage"),
)
# slug, title
CATEGORIES = (
    ("city", "Город"),
    ("food", "Кухня"),
    ("travel", "Дорога"),
    ("stage", "Сцена"),
    ("sport", "Спорт"),
)
# Oldest first
POSTS = (
    SeedPost(
        author="far_light",
        photo="night-airport",
        title="Вечерний аэропорт: все летят, и никто не спешит.",
        body="Табло обновляется, кофе остывает, до посадки полтора часа.",
        categories=("travel",),
    ),
    SeedPost(
        author="in_motion",
        photo="tango",
        title="Танго: первые полчаса просто ходят.",
        body="Шаг, пауза, шаг. Фигуры начинаются, когда шаг стал общим.",
        categories=("stage",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="fish-market",
        title="Рынок в пять утра: шеф выбирает рыбу сам.",
        body="Смотрит на глаза и жабры, цену спрашивает последней.",
        categories=("food", "travel"),
    ),
    SeedPost(
        author="rehearsal",
        photo="orchestra",
        title="Оркестр садится на места.",
        body="Гобой даёт ля, остальные подстраиваются под одну ноту.",
        categories=("stage",),
    ),
    SeedPost(
        author="far_light",
        photo="campfire",
        title="Костёр развели к десяти, звёзды проступили позже.",
        body="Ближайший фонарь в сорока километрах.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="office-lights",
        title="Стеклянный фасад в семь вечера: видно, кто ещё работает.",
        body="Через час окна погаснут, останется свет в холле.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="dawn-ride",
        title="Лесная дорога на рассвете, пока машины спят.",
        body="Сорок километров до завтрака, обратно по ветру.",
        categories=("sport", "travel"),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="long-table",
        title="Свечи зажгли раньше, чем подали горячее.",
        body="Стол стоит во дворе, тарелки передают по кругу.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="vinyl",
        title="Пластинка 1974 года и новая игла.",
        body="Треск убирать не стали, он часть записи.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="late-cafe",
        title="Кафе у перекрёстка закрывается последним на улице.",
        body="Сегодня последним гостем был человек с ноутбуком. Ушёл в час ночи.",
        categories=("city", "food"),
    ),
    SeedPost(
        author="far_light",
        photo="motorcycle",
        title="Мотоцикл, одна сумка и дорога на юг.",
        body="Вещей взяли на неделю, а маршрут придумали на две.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="high-rise",
        title="Тридцатый этаж без стен.",
        body="Ветер такой, что арматуру вяжут вдвоём.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="climbing",
        title="Последний зацеп берут на выдохе.",
        body="Трасса короткая, но к третьей попытке предплечья уже не слушаются.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="night-bakery",
        title="Хлеб для ресторана пекут в три часа ночи.",
        body="К открытию он успевает остыть ровно настолько, чтобы его резать.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="studio-mic",
        title="Один микрофон, один дубль.",
        body="Записывали ночью: после одиннадцати стихают машины.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="rooftop",
        title="С крыши город звучит тише.",
        body="Сигналы машин сюда долетают, слова уже нет.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="ferry",
        title="Паром идёт два часа, с палубы никто не уходит.",
        body="Чайки отстали через десять минут, берег пропал через сорок.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="drafting",
        title="Чертёж от руки быстрее, пока идея ещё сырая.",
        body="Компьютер включают, когда спорить больше не о чем.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="fencing",
        title="Фехтование: вся атака занимает три секунды.",
        body="Потом полчаса разбирают, кто ошибся первым.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="barista",
        title="Эспрессо в десять вечера берут те, кому ещё работать.",
        body="Зерно для вечерней смены обжаривают темнее.",
        categories=("food", "city"),
    ),
    SeedPost(
        author="rehearsal",
        photo="drummer",
        title="Барабанщица считает вслух, остальные ждут.",
        body="Размер семь восьмых. С шестого раза вошли все вместе.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="last-metro",
        title="Последний вагон, книга и две станции до дома.",
        body="До конца главы четыре страницы. Успеть можно, если не поднимать глаз.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="mountain-pass",
        title="Серпантин лучше проходить до темноты.",
        body="Остановились на верхней точке: телефон не ловит, тишина полная.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="museum",
        title="В музее после шести остаются только свет и шаги.",
        body="По четвергам он открыт до девяти.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="night-run",
        title="Двенадцать километров по набережной, город почти пустой.",
        body="Солнце садится на десятом километре, дальше бежишь на свет фонарей.",
        categories=("sport", "city"),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="fresh-pasta",
        title="Паста на завтра: мука, желтки и сильные руки.",
        body="Тесто отдыхает ночь. Утром его раскатывают до прозрачности.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="street-sax",
        title="Саксофон на углу, конец рабочего дня.",
        body="Кто-то замедляет шаг, кто-то снимает наушники.",
        categories=("stage", "city"),
    ),
    SeedPost(
        author="night_city",
        photo="night-bridge",
        title="Мост пустеет к одиннадцати.",
        body="Остаются рыбаки, бегуны и хозяева собак.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="last-train",
        title="Вечерний поезд опаздывает на двадцать минут.",
        body="На перроне шестеро, и все смотрят в одну сторону.",
        categories=("travel", "city"),
    ),
    SeedPost(
        author="facade",
        photo="staircase",
        title="Лестница, по которой хочется подниматься пешком.",
        body="Бетон, дуб и свет с крыши. Лифт в доме тоже есть, им почти не пользуются.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="hand-wraps",
        title="Перед боем бинтуют руки молча.",
        body="Четыре метра бинта на каждую. Последний узел проверяет тренер.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="plating",
        title="Последнюю щепотку соли добавляют на раздаче.",
        body="Тарелка живёт здесь сорок секунд, дальше соус остывает.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="cello",
        title="Виолончель звучит иначе, когда никто не слушает.",
        body="Сорок минут гамм, потом одна фраза двадцать раз подряд.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="umbrella-taxi",
        title="Дождь, свет фар и чёрный зонт.",
        body="Идти недалеко, поэтому никто не спешит.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="night-drive",
        title="Триста километров до моря, в машине говорят шёпотом.",
        body="Заправка, кофе, ещё час. Рассвет встретим на берегу.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="architect",
        title="Макет переделывали четыре раза, окна стали выше.",
        body="Днём в них будет небо, вечером дом засветится изнутри.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="dance-hall",
        title="Зал свободен, музыка пока не нужна.",
        body="Сначала разминка у станка, потом одна связка, пока тело не запомнит.",
        categories=("stage", "sport"),
    ),
    SeedPost(
        author="night_city",
        photo="rain-street",
        title="После дождя весь город становится зеркалом.",
        body="Лучшее время для прогулки: полчаса после ливня, пока не высох асфальт.",
        categories=("city",),
    ),
    SeedPost(
        author="rehearsal",
        photo="piano",
        title="Рояль настроили к семи, зал ещё пустой.",
        body="Последний час перед концертом самый тихий. Слышно, как остывают прожекторы.",
        categories=("stage",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="chef-fire",
        title="Пять минут до первого заказа, плита уже раскалена.",
        body="До полуночи никто не сядет.",
        categories=("food",),
    ),
)
