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
        title="Опоздал на самолёт на четыре минуты и смотрел, как он взлетает",
        body="До следующего девять часов. Телефон выключил и впервые за год выспался.",
        categories=("travel",),
    ),
    SeedPost(
        author="in_motion",
        photo="tango",
        title="Жена позвала на танго, и весь зал увидел, что я не умею танцевать",
        body="Полчаса я смотрел только на ноги. Потом она сказала: просто иди, и стало получаться.",
        categories=("stage",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="fish-market",
        title="Продавец рыбы показал, как на рынке подсовывают вчерашнюю",
        body=(
            "Он поднял свежую рыбу, а под ней лежала старая. "
            "Мутные глаза и серые жабры выдают её сразу."
        ),
        categories=("food", "travel"),
    ),
    SeedPost(
        author="rehearsal",
        photo="orchestra",
        title="Скрипач опоздал на концерт, и весь оркестр ждал его на сцене",
        body="Зал решил, что так задумано, и захлопал, когда он вошёл.",
        categories=("stage",),
    ),
    SeedPost(
        author="far_light",
        photo="campfire",
        title="У костра друг признался, что год назад остался без денег и молчал",
        body=(
            "Мы весь год звали его в кафе и обижались на отказы. Он не мог заплатить даже за кофе."
        ),
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="office-lights",
        title="Ушёл с работы в шесть и увидел с улицы, что мой этаж ещё сидит",
        body="Неделю чувствовал себя преступником. На восьмой день в шесть ушли ещё трое.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="dawn-ride",
        title="Врач сказал, что моему сердцу шестьдесят лет, а мне тридцать восемь",
        body=(
            "В тот же день я купил велосипед. "
            "Через год в пять утра еду через лес, и пульс как у всех."
        ),
        categories=("sport", "travel"),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="long-table",
        title="Соседи три года звали нас на ужин, а мы думали, что они нас не любят",
        body=(
            "Записки они бросали в чужой ящик. "
            "Вчера отключили свет, и мы наконец сели за один стол."
        ),
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="vinyl",
        title="Отцовская пластинка двадцать лет пылилась, а стоит как отпуск",
        body="Первый тираж 1974 года. Продавать не стали: поставили новую иглу и слушаем.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="late-cafe",
        title="Официант в ночном кафе помнит, с кем вы приходили в прошлый раз",
        body="И молчит. За это сюда возвращаются, даже когда кухня уже закрыта.",
        categories=("city", "food"),
    ),
    SeedPost(
        author="far_light",
        photo="motorcycle",
        title="Двадцать лет откладывал мотоцикл на потом и купил его в пятьдесят",
        body="Первый выезд на закате, скорость шестьдесят. Жалею только о том, что ждал.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="high-rise",
        title="Монтажник забыл пристегнуться на тридцатом этаже и понял это через час",
        body=(
            "Ветер в тот день стих, ему повезло. "
            "Теперь перед сменой карабины проверяют друг у друга."
        ),
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="climbing",
        title="Сорвался со скалодрома у самого верха, и это видел весь зал",
        body="Упал на мат, и вокруг стало тихо. Минуту лежал и делал вид, что так и задумал.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="night-bakery",
        title="Пекарь признался, когда нам продают вчерашний хлеб",
        body="Ночная партия выходит к семи утра. Всё, что лежит на полке раньше, пекли вчера.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="studio-mic",
        title="За час до записи певица узнала, что муж ей изменяет, и всё равно спела",
        body=(
            "Звукорежиссёр предложил перенести. "
            "Она попросила выключить свет и записала песню с первого раза."
        ),
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="rooftop",
        title="Пять лет жил под крышей с лучшим видом в городе и ни разу не поднялся",
        body="Сосед просто открыл люк. Весь город в огнях, и всё это было над моей квартирой.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="ferry",
        title="Уронил телефон с парома, и отпуск наконец начался",
        body="Паром идёт два часа. Первые десять минут я злился, потом заметил чаек.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="drafting",
        title="Отец сам начертил наш дом, и строители сказали, что он рухнет",
        body="Чертёж он переделывать не стал, только утолстил одну стену. Дом стоит двадцать лет.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="fencing",
        title="Считал себя лучшим в фехтовании и проиграл новичку за три секунды",
        body="Он просто не знал, что так не делают. Потом полчаса разбирали, кто ошибся первым.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="barista",
        title="Бариста призналась, что слышит все ваши разговоры у стойки",
        body=(
            "Кофемашина шумит, и люди говорят громче. "
            "За год она узнала о трёх разводах раньше мужей."
        ),
        categories=("food", "city"),
    ),
    SeedPost(
        author="rehearsal",
        photo="piano",
        title="Пианист сбился посреди концерта, а зал захлопал ещё громче",
        body="Он остановился, улыбнулся и начал фразу заново. До этого зал слушал из вежливости.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="last-metro",
        title="Зачитался в метро и не заметил, как у меня вытащили телефон",
        body="Книга была хорошая, вор тоже. До конца главы оставалось четыре страницы.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="mountain-pass",
        title="Муж не признался, что заблудился, и мы два часа ехали не туда",
        body="Навигатор молчал, он тоже. Потом остановились на перевале, и ругаться расхотелось.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="museum",
        title="Соврал сыну в музее, и экскурсовод поправил меня при всех",
        body=(
            "Сын спросил, почему у статуй нет рук. Я придумал про древнюю моду, а их просто отбили."
        ),
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="night-run",
        title="Стыдился бегать при людях, а через год пробежал двенадцать километров",
        body="Начинал на закате, когда набережная пустеет. На первом километре хватал ртом воздух.",
        categories=("sport", "city"),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="fresh-pasta",
        title="Сделал пасту сам, и теперь в ресторане жалко за неё платить",
        body="Мука, желтки и ночь в холодильнике. Утром тесто раскатывают до прозрачности.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="street-sax",
        title="В уличном саксофонисте я узнал учителя, которому хамил в школе",
        body="Он тоже меня узнал и кивнул. Я дослушал до конца и впервые сказал ему спасибо.",
        categories=("stage", "city"),
    ),
    SeedPost(
        author="night_city",
        photo="night-bridge",
        title="После развода собака всё ещё ждёт бывшего мужа на нашем мосту",
        body=(
            "Каждый вечер она садится посередине и смотрит в темноту. "
            "Сегодня встала сама и пошла домой."
        ),
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="last-train",
        title="Поезд опоздал на двадцать минут, и на перроне я встретил бывшую",
        body="Мы поговорили впервые за пять лет, потом подали её вагон.",
        categories=("travel", "city"),
    ),
    SeedPost(
        author="facade",
        photo="staircase",
        title="Лифт сломали на месяц, и я похудел на шесть килограммов без спортзала",
        body="Живу на седьмом, ходил пешком по этой лестнице. Лифт починили, а я так и хожу.",
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="hand-wraps",
        title="Тренер сказал, что для бокса я стар, а через год я вышел на ринг",
        body="Мне сорок один, руки бинтую сам. Первый бой проиграл и всё равно улыбался.",
        categories=("sport",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="plating",
        title="Повар показал, почему дома не так вкусно: вы солите слишком рано",
        body="Он бросает последнюю щепотку на раздаче, когда тарелка уже собрана.",
        categories=("food",),
    ),
    SeedPost(
        author="rehearsal",
        photo="cello",
        title="Соседи три года терпели мою виолончель, а потом пришли на концерт",
        body="Сорок минут гамм каждый вечер. В первом ряду сидели все, кто стучал по батарее.",
        categories=("stage",),
    ),
    SeedPost(
        author="night_city",
        photo="umbrella-taxi",
        title="Таксист в ливень попросил тройную цену, и я пошёл домой пешком",
        body="Сорок минут под зонтом, ботинки насквозь. Зато на эти деньги я поужинал.",
        categories=("city",),
    ),
    SeedPost(
        author="far_light",
        photo="night-drive",
        title="Отец впервые рассказал за рулём, почему ушёл от нас",
        body="Триста километров до моря, темно, радио молчит. Днём он бы так и не решился.",
        categories=("travel",),
    ),
    SeedPost(
        author="facade",
        photo="architect",
        title="Жильцы увидели макет новой высотки и поняли, что останутся без солнца",
        body=(
            "Архитектор показал, куда ляжет тень. Дом сделали ниже на четыре этажа ещё до стройки."
        ),
        categories=("city",),
    ),
    SeedPost(
        author="in_motion",
        photo="dance-hall",
        title="В сорок лет пришёл на танцы и зря боялся зеркала",
        body="Сначала разминка у станка. К концу часа на себя уже никто не смотрит.",
        categories=("stage", "sport"),
    ),
    SeedPost(
        author="night_city",
        photo="rain-street",
        title="Мы с женой хотели развестись, но попали под ливень и всё решили иначе",
        body=(
            "Метро закрылось, до дома шли пешком и впервые за год разговаривали. "
            "Заявление так и не подали."
        ),
        categories=("city",),
    ),
    SeedPost(
        author="rehearsal",
        photo="drummer",
        title="Ей говорили, что барабаны не для девушек, а теперь её ждёт вся группа",
        body="Она считает вслух, остальные вступают по её счёту.",
        categories=("stage",),
    ),
    SeedPost(
        author="hot_kitchen",
        photo="chef-fire",
        title="Повар чуть не сжёг ресторан, а гостям сказал, что так и задумано",
        body=(
            "Пламя поднялось до вытяжки, в зале ахнули. "
            "Он накрыл сковороду крышкой и назвал это фирменным рецептом."
        ),
        categories=("food",),
    ),
)
