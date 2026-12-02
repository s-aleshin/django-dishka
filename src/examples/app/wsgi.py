import os

from dishka import make_container
from django.core.wsgi import get_wsgi_application

from django_dishka.integration import setup_dishka
from examples.app.providers import GreetingProvider


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")

container = make_container(GreetingProvider())
application = setup_dishka(container, get_wsgi_application())
