import os
import discord
import requests
import speech_recognition as sr
from dotenv import load_dotenv
from discord.ext import commands
from gtts import gTTS

# Load environment variables
load_dotenv()  # reads .env from the folder you run it in

DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
GROK_API_KEY = os.getenv('GROK_API_KEY')
GROK_API_URL = "https://api.x.ai/v1/chat/completions"

# Ask Grok with short Dota 2-focused response
def ask_grok(question):
    headers = {
        "Authorization": f"Bearer {GROK_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "grok-4-latest",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a Dota 2 expert assistant. Always answer with short, direct responses focused on the latest patch, "
                    "hero counters, item builds, and meta strategies. Do not elaborate unless the user asks a follow-up question."
                )
            },
            {
                "role": "user",
                "content": question
            }
        ],
        "stream": False,
        "temperature": 0.5
    }

    response = requests.post(GROK_API_URL, headers=headers, json=payload)

    if response.status_code != 200:
        print("Full error:", response.text)
        raise Exception(f"Grok API error {response.status_code}: {response.text}")

    return response.json()["choices"][0]["message"]["content"]

# Set up Discord bot
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix="$", intents=intents)

@bot.event
async def on_ready():
    print(f'✅ Logged in as {bot.user}')

@bot.command()
async def join(ctx):
    if ctx.author.voice and ctx.author.voice.channel:
        channel = ctx.author.voice.channel
        try:
            await channel.connect()
            await ctx.send(f"🎙️ Joined {channel.name}")
        except discord.ClientException:
            await ctx.send("❌ I'm already in a voice channel.")
        except Exception as e:
            print(f"Voice join error: {e}")
            await ctx.send("❌ Something went wrong while joining the voice channel.")
    else:
        await ctx.send("❌ You must be in a voice channel for me to join.")

@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("👋 Left the voice channel.")
    else:
        await ctx.send("❌ I'm not in a voice channel.")

@bot.command()
async def listen(ctx):
    if not ctx.voice_client:
        await ctx.send("❌ I'm not in a voice channel. Use `$join` first.")
        return

    await ctx.send("🎧 Listening... Ask your Dota 2 question now.")

    recognizer = sr.Recognizer()
    mic_index = 4  # Use the working index for HyperX QuadCast 2

    with sr.Microphone(device_index=mic_index) as source:
        recognizer.adjust_for_ambient_noise(source, duration=1)
        try:
            audio = recognizer.listen(source, timeout=30, phrase_time_limit=10)
            text = recognizer.recognize_google(audio)
            print(f"🗣️ Heard: {text}")
            await ctx.send(f"📝 Heard: {text}")
        except sr.WaitTimeoutError:
            await ctx.send("❌ Listening timed out. Try again.")
            return
        except sr.UnknownValueError:
            await ctx.send("❌ Sorry, I couldn't understand that.")
            return
        except sr.RequestError as e:
            await ctx.send(f"❌ STT error: {e}")
            return
    question = text.strip()
    if not question:
        await ctx.send("❌ I didn't catch a question. Try again.")
        return

    try:
        response = ask_grok(question)
        # Add a friendly intro to make it sound more human
        spoken_text = f"Alright, here's what I think: {response}"
        tts = gTTS(spoken_text, lang='en', slow=False)
        tts.save("spoken.mp3")
        source = discord.FFmpegPCMAudio("spoken.mp3")
        ctx.voice_client.play(source)
        await ctx.send(f"🗣️ Noelle says: {response}")
    except Exception as e:
        await ctx.send(f"❌ Error speaking Grok's response: {e}")

# Run the bot
bot.run(DISCORD_TOKEN)