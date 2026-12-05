import speech_recognition as sr

recognizer = sr.Recognizer()
mic_index = 4  # Try 4 first, then 32 or 48 if needed

with sr.Microphone(device_index=mic_index) as source:
    print("🔧 Calibrating for ambient noise... Please wait.")
    recognizer.adjust_for_ambient_noise(source, duration=1)

    print("🎧 Say something...")
    try:
        audio = recognizer.listen(source, timeout=20)
        print("✅ Got audio, transcribing...")
        text = recognizer.recognize_google(audio)
        print(f"📝 You said: {text}")
    except sr.WaitTimeoutError:
        print("❌ Listening timed out while waiting for phrase to start.")
    except sr.UnknownValueError:
        print("❌ Could not understand the audio.")
    except sr.RequestError as e:
        print(f"❌ Could not request results from Google STT service: {e}")