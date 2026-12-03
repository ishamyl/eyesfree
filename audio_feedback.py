import threading
import pyttsx3


class AudioFeedback:
    def __init__(self):
        self.engine = pyttsx3.init()
        self.lock = threading.Lock()

    def speak(self, message):
        def speak_in_background():
            with self.lock:
                self.engine.say(str(message))
                self.engine.runAndWait()

        thread = threading.Thread(
            target=speak_in_background,
            daemon=True
        )
        thread.start()

    def announce_score(self, p1_score, p2_score):
        self.speak(
            f"Player one {p1_score}. Player two {p2_score}."
        )

    def announce_level(self, level):
        levels = {
            1: "Easy",
            2: "Hard",
            3: "Insane"
        }

        self.speak(
            f"Level {levels.get(level, 'unknown')}."
        )

    def announce_game_state(self, running):
        if running:
            self.speak("Game started.")
        else:
            self.speak("Game paused.")

    def announce_event(self, event):
        self.speak(event)
