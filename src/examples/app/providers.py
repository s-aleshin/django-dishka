__all__ = ("GreetingProvider",)


from dishka import Provider, Scope, provide


class GreetingProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def provide_greeting(self) -> str:
        return "Hello, Dishka!"
