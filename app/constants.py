"""Presentation constants shared by templates, forms and services."""

AVATARS = {
    "dodo": {"name": "Dodo", "emoji": "🐦", "bg": "#fff1d6", "ring": "#f59e0b"},
    "sprout": {"name": "Sprout", "emoji": "🌱", "bg": "#e7f8ee", "ring": "#22c55e"},
    "comet": {"name": "Comet", "emoji": "☄️", "bg": "#e8f1ff", "ring": "#3b82f6"},
    "mango": {"name": "Mango", "emoji": "🥭", "bg": "#fff4d8", "ring": "#f59e0b"},
    "bubbles": {"name": "Bubbles", "emoji": "🫧", "bg": "#e6f9fb", "ring": "#06b6d4"},
    "robin": {"name": "Robin", "emoji": "🐦‍⬛", "bg": "#f1ecff", "ring": "#8b5cf6"},
    "fox": {"name": "Fox", "emoji": "🦊", "bg": "#ffefe6", "ring": "#f97316"},
    "panda": {"name": "Panda", "emoji": "🐼", "bg": "#f2f4f7", "ring": "#64748b"},
    "frog": {"name": "Frog", "emoji": "🐸", "bg": "#eafbe7", "ring": "#65a30d"},
    "octopus": {"name": "Octopus", "emoji": "🐙", "bg": "#ffeaf4", "ring": "#ec4899"},
}

DEFAULT_AVATARS = {"dodo", "sprout", "comet"}

MASCOT_STYLES = {
    "classic": {"name": "Classic Dodo", "description": "The one and only Dodolingo dodo."},
    "scarf": {"name": "Cozy Scarf", "description": "A snuggly scarf for chilly study sessions."},
    "scholar": {"name": "Scholar Cap", "description": "For the most serious of word nerds."},
    "shades": {"name": "Cool Shades", "description": "Learn languages. Look effortless."},
}

DEFAULT_MASCOT_STYLES = {"classic"}

FRAMES = {
    "none": {"name": "No frame", "class": ""},
    "sunrise": {"name": "Sunrise", "class": "frame--sunrise"},
    "forest": {"name": "Forest", "class": "frame--forest"},
}

DEFAULT_FRAMES = {"none"}

DAILY_GOAL_OPTIONS = (
    {"value": 10, "label": "Casual", "description": "10 XP a day"},
    {"value": 20, "label": "Regular", "description": "20 XP a day"},
    {"value": 30, "label": "Serious", "description": "30 XP a day"},
    {"value": 50, "label": "Intense", "description": "50 XP a day"},
)

THEMES = ("light", "dark")

SHOP_CATEGORY_LABELS = {
    "hearts": "Hearts",
    "streak": "Streak",
    "avatar": "Avatars",
    "mascot": "Mascot styles",
    "frame": "Frames",
    "boost": "Boosts",
}
