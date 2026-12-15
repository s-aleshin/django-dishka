import os

from django.core.asgi import get_asgi_application

from django_dishka import DishkaLifespan


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")

application = DishkaLifespan(get_asgi_application())
