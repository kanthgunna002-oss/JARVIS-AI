
import pyttsx3

engine = pyttsx3.init("sapi5")

engine.setProperty("rate", 140)
engine.setProperty("volume", 1.0)

voices = engine.getProperty("voices")

for i, voice in enumerate(voices):
    print(i, voice.name)

# Default Windows voice
engine.setProperty("voice", voices[1].id)

engine.say(
    "Attention! JARVIS Trading Alert. "
    "Confirm BUY. Confirm SELL. "
    "Please verify your trading signal before placing any order."
)

engine.runAndWait()