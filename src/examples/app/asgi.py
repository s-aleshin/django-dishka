import os

from dishka import make_async_container
from django.core.asgi import get_asgi_application

from django_dishka.integration import setup_dishka
from examples.app.providers import GreetingProvider


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")

container = make_async_container(GreetingProvider())
application = setup_dishka(container, get_asgi_application())
