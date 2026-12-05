ROSTER = [
    "Tronzo",
    "naked king_1",
    "indovinus",
    "chebureck_2",
    "ne m0NESY_1",
    "ssscary666",
    "0newaY666",
    "gulipops",
]
DEMO_PLAYERS = {"kapitan", "sniper", "entry", "support", "lurker"}

ROLES = ["IGL", "AWP", "Entry", "Support", "Lurker"]
COLORS = ["#ff6b35", "#38bdf8", "#22c55e", "#a78bfa", "#facc15"]


def arrow(x1, y1, x2, y2, color="#ff6b35", width=7):
    return {"type": "arrow", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "color": color, "width": width}


def smoke(x, y, r=58):
    return {"type": "smoke", "x1": x, "y1": y, "r": r, "color": "#9ca3af", "width": 3}


def flash(x, y, r=38):
    return {"type": "flash", "x1": x, "y1": y, "r": r, "color": "#ffffff", "width": 3}


def label(x, y, text, color="#ffffff"):
    return {"type": "text", "x1": x, "y1": y, "text": text, "size": 40, "color": color, "width": 2}


def assignments(offset, tasks):
    return [
        {
            "player": ROSTER[(offset + index) % len(ROSTER)],
            "role": ROLES[index],
            "task": task,
            "color": COLORS[index],
        }
        for index, task in enumerate(tasks)
    ]


BASE_STRATS = [
    {
        "title": "Mirage — быстрый A через short (T)",
        "map": "mirage",
        "side": "T",
        "offset": 0,
        "description": (
            "Тайминг 0:08 — саппорт ставит дым на short, энтри входит сразу за дымом.\n"
            "AWP держит мид и не даёт подключиться. Лёркер выходит на conn и ловит ротацию."
        ),
        "tasks": [
            "Коллит «идём», считает тайминг дыма и добирает фраги на выходе.",
            "Контроль мида: не пускает CT на подключение, страхует спину команды.",
            "Первым входит на A через short после дыма, чистит ближний угол.",
            "Дым на short на 0:08 + флеш под вход. После — второй входит следом.",
            "Тихо выходит на connector, мешает ротации с B на A.",
        ],
        "shapes": [
            arrow(560, 800, 740, 470, "#ff6b35"),
            arrow(740, 470, 860, 350, "#ff6b35"),
            smoke(742, 455),
            flash(835, 355),
            label(690, 520, "SHORT", "#38bdf8"),
            label(845, 300, "A", "#22c55e"),
        ],
    },
    {
        "title": "Inferno — заход на B через подземку (T)",
        "map": "inferno",
        "side": "T",
        "offset": 1,
        "description": (
            "Собираемся у подземки, дым в канал и флеш на выходе. Быстрый выход на B до ротации.\n"
            "Лёркер поднимается на мид и дублирует информацию."
        ),
        "tasks": [
            "Колл на быстрый B, держит темп и делает фейк на A голосом.",
            "Стоит на миде, удерживает снайперский контроль и подсказывает о ротации.",
            "Входит первым на B, чистит угол у канала.",
            "Дым в канал + флеш под выход, дальше идёт вторым.",
            "Выходит на мид/арку, не даёт CT быстро перейти на B.",
        ],
        "shapes": [
            arrow(520, 830, 380, 600, "#ff6b35"),
            arrow(380, 600, 250, 320, "#ff6b35"),
            smoke(300, 430),
            flash(260, 335),
            label(220, 270, "B", "#22c55e"),
        ],
    },
    {
        "title": "Nuke — сплит на A через вент (T)",
        "map": "nuke",
        "side": "T",
        "offset": 2,
        "description": (
            "Дым в вент-зону, флеш перед подъёмом. Одна группа давит с рампы, вторая — через вент.\n"
            "AWP страхует нижний переход от фланка."
        ),
        "tasks": [
            "Делит команду на две группы и синхронизирует вход.",
            "Контролирует нижний этаж/переход, не пускает фланк.",
            "Идёт через вент первым, чистит верхний угол.",
            "Дым под вент и флеш перед подъёмом, затем заходит следом.",
            "Давит с рампы, оттягивает внимание защитников.",
        ],
        "shapes": [
            arrow(540, 820, 650, 470, "#ff6b35"),
            arrow(650, 470, 760, 250, "#ff6b35"),
            arrow(540, 820, 780, 600, "#38bdf8"),
            smoke(700, 420),
            flash(780, 305),
            label(770, 215, "A", "#22c55e"),
        ],
    },
    {
        "title": "Ancient — контроль мида и выход на A (T)",
        "map": "ancient",
        "side": "T",
        "offset": 3,
        "description": (
            "Сначала берём мид, ставим дым на донут и выходим на A.\n"
            "Саппорт и AWP удерживают мид, пока группа заходит на площадку."
        ),
        "tasks": [
            "Коллит взятие мида и переход на A.",
            "С мида удерживает angles и сбивает попытки выйти на connection.",
            "Входит на A первым после дыма, чистит донут.",
            "Дым на донут + флеш в площадку, идёт вторым.",
            "Остаётся на миде, ловит ротацию с B.",
        ],
        "shapes": [
            arrow(540, 830, 520, 540, "#ff6b35"),
            arrow(520, 540, 700, 400, "#ff6b35"),
            arrow(700, 400, 800, 300, "#ff6b35"),
            smoke(720, 410),
            flash(810, 310),
            label(810, 260, "A", "#22c55e"),
        ],
    },
    {
        "title": "Anubis — быстрый B через тоннели (T)",
        "map": "anubis",
        "side": "T",
        "offset": 4,
        "description": (
            "Дым в выход из тоннеля, флеш на площадку. Быстрый заход на B до подхода ротации.\n"
            "Лёркер остаётся на A и создаёт иллюзию основного захода."
        ),
        "tasks": [
            "Колл «быстрый B», считает дым и синхронизирует вход.",
            "Держит центральный контроль, подсказывает о подключении.",
            "Первым выходит из тоннеля на B, чистит ближний угол.",
            "Ставит дым на выходе и флеш в площадку, заходит вторым.",
            "Фейчит A: стреляет/инфо, не даёт CT уйти с B.",
        ],
        "shapes": [
            arrow(520, 820, 450, 520, "#ff6b35"),
            arrow(450, 520, 740, 320, "#ff6b35"),
            smoke(660, 400),
            flash(750, 335),
            label(750, 270, "B", "#22c55e"),
        ],
    },
    {
        "title": "Dust2 — A long с дымом на короткую (T)",
        "map": "dust2",
        "side": "T",
        "offset": 5,
        "description": (
            "Пять человек идут на long. Дым на short-угол и флеш через стену.\n"
            "AWP остаётся на mid и не даёт защитникам подключиться."
        ),
        "tasks": [
            "Коллит выход на long и темп захода.",
            "Контроль mid: удерживает подключение и даёт информацию.",
            "Первым выходит на long и чистит угол у синей.",
            "Дым на short и флеш через стену, второй на входе.",
            "Держит фланг за спиной и добирает отставших.",
        ],
        "shapes": [
            arrow(540, 830, 800, 430, "#ff6b35"),
            arrow(800, 430, 830, 280, "#ff6b35"),
            smoke(810, 360),
            flash(840, 300),
            label(750, 470, "LONG", "#38bdf8"),
            label(845, 250, "A", "#22c55e"),
        ],
    },
    {
        "title": "Train — взрыв B с дымом на вход (T)",
        "map": "train",
        "side": "T",
        "offset": 6,
        "description": (
            "Быстрый заход на B с дымом на входе и флешем за вагон.\n"
            "Один игрок остаётся на A и мешает ротации."
        ),
        "tasks": [
            "Колл на B, выбирает тайминг и держит темп.",
            "Контроль верхнего A / mid, не даёт уйти на ротацию.",
            "Первым прыгает на B, чистит угол за вагоном.",
            "Дым на входе + флеш за вагон, заходит вторым.",
            "Остаётся на A, подаёт ложную активность.",
        ],
        "shapes": [
            arrow(540, 820, 300, 650, "#ff6b35"),
            arrow(300, 650, 260, 560, "#ff6b35"),
            smoke(330, 600),
            flash(270, 650),
            label(230, 590, "B", "#22c55e"),
        ],
    },
]


def seed_base_strats():
    from ..extensions import db
    from ..models import GameMap, Player, Tactic

    for nickname in DEMO_PLAYERS:
        player = Player.query.filter_by(nickname=nickname).first()
        if player:
            db.session.delete(player)
    db.session.flush()

    for index, nickname in enumerate(ROSTER, start=1):
        if not Player.query.filter_by(nickname=nickname).first():
            db.session.add(Player(nickname=nickname, active=True, sort_order=index))
    db.session.flush()

    count = 0
    for strategy in BASE_STRATS:
        game_map = GameMap.query.filter_by(slug=strategy["map"]).first()
        if not game_map:
            continue
        tactic = Tactic.query.filter_by(title=strategy["title"]).first()
        if tactic is None:
            tactic = Tactic(title=strategy["title"], author="FASTCUP base")
            db.session.add(tactic)
        tactic.map_id = game_map.id
        tactic.side = strategy["side"]
        tactic.description = strategy["description"]
        tactic.set_shapes(strategy["shapes"])
        tactic.set_assignments(assignments(strategy["offset"], strategy["tasks"]))
        count += 1

    db.session.commit()
    return count
