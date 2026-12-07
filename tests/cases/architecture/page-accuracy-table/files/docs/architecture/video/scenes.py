from manim import Scene, Text


class Architecture(Scene):
    def say(self, text: str) -> float:  # stub: the real one speaks with Kokoro and returns the length
        return 1.0

    def construct(self) -> None:
        Text("API")
        Text("Item store")
        Text("DB operator")
        self.say("Step one: the API reads items over SQL. TLS is not checked. The clerk opens the filing cabinet.")
        self.say("Step two: the D B operator starts the Postgres pod. The office manager sets up the cabinet.")
