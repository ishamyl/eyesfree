
import sys
import time
import threading

from settings import (
    PADDLE_MIN,
    PADDLE_MAX,
    VOLUME_THRESHOLD,
    AI_PLAYER,
    AI_UPDATE_INTERVAL
)

from game_state import GameState
from osc_client import OSCClient
from osc_server import OSCServer
from microphone import Microphone
from pitch_detection import volume_from_sound, pitch_from_fft
from voice_commands import VoiceCommands
from audio_feedback import AudioFeedback


def pitch_to_paddle(pitch):
    minimum_pitch = 100
    maximum_pitch = 1000

    pitch = max(minimum_pitch, min(maximum_pitch, pitch))

    proportion = (
        (pitch - minimum_pitch)
        / (maximum_pitch - minimum_pitch)
    )

    return PADDLE_MIN + proportion * (PADDLE_MAX - PADDLE_MIN)


def ai_paddle_position(ball_y):
    return max(PADDLE_MIN, min(PADDLE_MAX, ball_y))


def announce_game_events(state, feedback):

    while not state.events.empty():
        try:
            event, value = state.events.get_nowait()
        except Exception:
            break

        if event == "bounce":
            if value == 1:
                feedback.speak("Ball bounced off the top wall.")
            elif value == 2:
                feedback.speak("Ball bounced off the bottom wall.")

        elif event == "ballout":
            if value == 1:
                feedback.speak("Ball went out on the left. Player two scores.")
            elif value == 2:
                feedback.speak("Ball went out on the right. Player one scores.")

        elif event == "paddlehit":
            if value == 1:
                feedback.speak("Player one hit the ball.")
            elif value == 2:
                feedback.speak("Player two hit the ball.")

        elif event == "powerup":
            messages = {
                1: "Player one freeze powerup.",
                2: "Player two freeze powerup.",
                3: "Player one big paddle is available.",
                4: "Player two big paddle is available."
            }
            feedback.speak(messages.get(value, "Powerup activated."))

        elif event == "bigpaddle":
            if value == 1:
                feedback.speak("Player one big paddle activated.")
            elif value == 2:
                feedback.speak("Player two big paddle activated.")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("p1", "p2"):
        print("Usage: python main.py p1")
        print("   or: python main.py p2")
        return

    player = sys.argv[1]
    is_ai = player == AI_PLAYER

    print(f"Starting Pong audio player: {player}")

    state = GameState(player)
    client = OSCClient(player)
    server = OSCServer(player, state)
    feedback = AudioFeedback()

    microphone = None
    voice = None

    if not is_ai:
        microphone = Microphone()
        voice = VoiceCommands()

    server_thread = threading.Thread(
        target=server.start,
        daemon=True
    )
    server_thread.start()

    time.sleep(0.5)

    client.connect("127.0.0.1")
    client.say_hi()

    if not is_ai:
        microphone.start()
        voice.start()
        feedback.speak(
            "Player one connected. "
            "Use your voice pitch to move your paddle."
        )
    else:
        print("AI opponent connected.")

    previous_scores = (state.p1_score, state.p2_score)
    previous_level = state.level
    previous_game_state = state.game_running

    previous_ball_y = None
    last_ball_announcement = 0
    last_paddle_update = 0
    last_ai_update = 0

    running = True

    try:
        while running:

            if not is_ai:
                audio_data = microphone.get_audio()

                if audio_data is not None:
                    volume = volume_from_sound(audio_data)

                    if volume >= VOLUME_THRESHOLD:
                        pitch = pitch_from_fft(audio_data)

                        if pitch is not None:
                            paddle_position = pitch_to_paddle(pitch)
                            current_time = time.time()

                            if current_time - last_paddle_update >= 0.08:
                                client.set_paddle(paddle_position)
                                last_paddle_update = current_time


                command = voice.get_command()

                if command == "play":
                    client.set_game(1)
                    feedback.speak("Play.")

                elif command == "pause":
                    client.set_game(0)
                    feedback.speak("Pause.")

                elif command == "easy":
                    client.set_level(1)
                    feedback.speak("Easy level.")

                elif command == "hard":
                    client.set_level(2)
                    feedback.speak("Hard level.")

                elif command == "insane":
                    client.set_level(3)
                    feedback.speak("Insane level.")

                elif command == "hi":
                    client.say_hi()
                    feedback.speak("Hello.")

                elif command == "big paddle":
                    client.set_big_paddle()
                    feedback.speak("Big paddle requested.")

                elif command == "quit":
                    feedback.speak("Goodbye.")
                    running = False

            else:
                current_time = time.time()

                if current_time - last_ai_update >= AI_UPDATE_INTERVAL:
                    ai_position = ai_paddle_position(state.ball_y)
                    client.set_paddle(ai_position)
                    last_ai_update = current_time

            if not is_ai:
                announce_game_events(state, feedback)

                current_time = time.time()

                if current_time - last_ball_announcement >= 2:
                    ball_y = state.ball_y

                    if previous_ball_y is not None:
                        if ball_y < previous_ball_y:
                            direction = "up"
                        elif ball_y > previous_ball_y:
                            direction = "down"
                        else:
                            direction = "stationary"

                        position = int(ball_y / 500 * 100)

                        feedback.speak(
                            f"Ball {position} percent down, "
                            f"moving {direction}."
                        )

                    previous_ball_y = ball_y
                    last_ball_announcement = current_time


                scores = (state.p1_score, state.p2_score)

                if scores != previous_scores:
                    feedback.announce_score(*scores)
                    previous_scores = scores

                if state.level != previous_level:
                    feedback.announce_level(state.level)
                    previous_level = state.level


                if state.game_running != previous_game_state:
                    feedback.announce_game_state(state.game_running)
                    previous_game_state = state.game_running

            time.sleep(0.01)

    except KeyboardInterrupt:
        print("Stopping Pong audio player.")

    finally:
        running = False

        if voice is not None:
            voice.stop()

        if microphone is not None:
            microphone.stop()

        server.stop()

        print("Pong audio player stopped.")


if __name__ == "__main__":
    main()
