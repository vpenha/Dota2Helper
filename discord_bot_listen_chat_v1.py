import os
import discord
import aiohttp
import asyncio
from datetime import datetime, timezone
import speech_recognition as sr
from dotenv import load_dotenv
from discord.ext import commands, tasks
from gtts import gTTS

# Load environment variables
load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"))

DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
GROK_API_KEY = os.getenv('GROK_API_KEY')
GROK_API_URL = "https://api.x.ai/v1/chat/completions"

if not DISCORD_TOKEN or not GROK_API_KEY:
    raise EnvironmentError("Missing DISCORD_TOKEN or GROK_API_KEY in .env file")

# Async Grok API call
async def ask_grok(question):
    async with aiohttp.ClientSession() as session:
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
                {"role": "user", "content": question}
            ],
            "stream": False,
            "temperature": 0.5
        }

        async with session.post(GROK_API_URL, headers=headers, json=payload) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise Exception(f"Grok API error {resp.status}: {text}")
            data = await resp.json()
            if "choices" not in data or not data["choices"]:
                raise Exception(f"Unexpected Grok API response: {data}")
            return data["choices"][0]["message"]["content"]

# Set up Discord bot
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix="$", intents=intents)

last_activity_time = {}
user_preferences = {}

@bot.event
async def on_ready():
    print(f'✅ Logged in as {bot.user}')
    daily_tip.start()

@bot.command()
async def join(ctx):
    if ctx.author.voice and ctx.author.voice.channel:
        channel = ctx.author.voice.channel
        try:
            await channel.connect()
            await ctx.send(f"🎙️ Joined {channel.name}")
            last_activity_time[ctx.guild.id] = datetime.now(timezone.utc)
            bot.loop.create_task(auto_disconnect(ctx.guild.id))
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
    last_activity_time[ctx.guild.id] = datetime.now(timezone.utc)

    recognizer = sr.Recognizer()

    # Auto-detect default microphone
    mic_index = None
    try:
        mic_names = sr.Microphone.list_microphone_names()
        if mic_names:
            mic_index = 0  # Default to first device
            await ctx.send(f"🎤 Using microphone: {mic_names[mic_index]}")
        else:
            await ctx.send("❌ No microphone detected.")
            return
    except Exception as e:
        await ctx.send(f"❌ Error detecting microphone: {e}")
        return

    try:
        with sr.Microphone(device_index=mic_index) as source:
            await asyncio.to_thread(recognizer.adjust_for_ambient_noise, source, 1)
            audio = await asyncio.to_thread(recognizer.listen, source, timeout=30, phrase_time_limit=10)
            text = await asyncio.to_thread(recognizer.recognize_google, audio)
            await ctx.send(f"📝 Heard: {text}")
    except Exception as e:
        await ctx.send(f"❌ Listening failed: {e}")
        return

    question = text.strip()
    if not question:
        await ctx.send("❌ I didn't catch a question. Try again.")
        return

    try:
        await ctx.send("⏳ Processing your question...")
        response = await ask_grok(question)
        await ctx.send(f"🧠 Answer: {response}")  # Send text immediately

        # Try audio playback
        try:
            spoken_text = f"Alright, here's what I think: {response}"
            tts = gTTS(spoken_text, lang='en', slow=False)
            tts.save("spoken.mp3")
            source = discord.FFmpegPCMAudio("spoken.mp3", executable="ffmpeg")
            ctx.voice_client.play(source)
            while ctx.voice_client.is_playing():
                await asyncio.sleep(1)
        except Exception as audio_err:
            await ctx.send(f"⚠️ Audio playback failed: {audio_err}")
    except Exception as e:
        await ctx.send(f"❌ Error fetching Grok's response: {e}")

@bot.command()
async def question(ctx, *, user_question: str):
    """Ask Grok a Dota 2 question via text."""
    try:
        response = await ask_grok(user_question)
        await ctx.send(f"🧠 Answer: {response}")
    except Exception as e:
        await ctx.send(f"❌ Error fetching answer: {e}")

@bot.command()
async def matchup(ctx, hero1: str, hero2: str):
    question = f"What is the matchup between {hero1} and {hero2} in Dota 2?"
    try:
        response = await ask_grok(question)
        await ctx.send(f"⚔️ Matchup analysis: {response}")
    except Exception as e:
        await ctx.send(f"❌ Error fetching matchup analysis: {e}")

@bot.command()
async def patchwatch(ctx):
    question = "Summarize the latest Dota 2 patch."
    try:
        response = await ask_grok(question)
        await ctx.send(f"📝 Patch summary: {response}")
    except Exception as e:
        await ctx.send(f"❌ Error fetching patch summary: {e}")

@bot.command()
async def favorite(ctx, *, preference: str):
    user_preferences[ctx.author.id] = preference
    await ctx.send(f"⭐ Saved your preference: {preference}")

@bot.command()
async def recall(ctx):
    preference = user_preferences.get(ctx.author.id)
    if preference:
        await ctx.send(f"📌 Your saved preference: {preference}")
    else:
        await ctx.send("❌ You haven't saved any preferences yet.")

@tasks.loop(hours=24)
async def daily_tip():
    for guild in bot.guilds:
        for channel in guild.text_channels:
            if channel.name == "general":
                try:
                    tip = await ask_grok("Give me a daily Dota 2 tip.")
                    await channel.send(f"📅 Daily Tip: {tip}")
                except Exception as e:
                    print(f"Error sending daily tip to {channel.name}: {e}")
                break

async def auto_disconnect(guild_id):
    await asyncio.sleep(3600)
    now = datetime.now(timezone.utc)
    last_time = last_activity_time.get(guild_id)
    if last_time and (now - last_time).total_seconds() >= 3600:
        guild = discord.utils.get(bot.guilds, id=guild_id)
        if guild and guild.voice_client:
            await guild.voice_client.disconnect()
            channel = discord.utils.get(guild.text_channels, name="general")
            if channel:
                await channel.send("⏱️ Disconnected due to 1 hour of inactivity.")

# Run the bot
bot.run(DISCORD_TOKEN)
