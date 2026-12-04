from manim import Scene


class Architecture(Scene):
    def say(self, text: str) -> float:  # stub: the real one speaks with Kokoro and returns the length
        return 1.0

    def construct(self) -> None:
        self.say("link-saver keeps a list of links, like a small library.")
        self.say("Step one: your phone sends a request over the tailnet. A reader walks up to the front desk.")
        self.say("Step two: the Tailscale ingress passes it to the Service in the link-saver namespace.")
        self.say("Step three: FastAPI reads the links file and returns the list. The desk clerk reads the list on the wall.")
