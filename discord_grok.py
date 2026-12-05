from dotenv import load_dotenv
import discord
import os
import requests

# Load environment variables
load_dotenv()

# Get tokens from environment
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
GROK_API_KEY = os.getenv('GROK_API_KEY')

# Grok API endpoint
GROK_API_URL = "https://api.x.ai/v1/chat/completions"

# Function to ask Grok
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
                "content": "You are a test assistant."
            },
            {
                "role": "user",
                "content": question
            }
        ],
        "stream": False,
        "temperature": 0
    }

    response = requests.post(GROK_API_URL, headers=headers, json=payload)

    if response.status_code != 200:
        print("Full error:", response.text)  # helpful for debugging
        raise Exception(f"Grok API error {response.status_code}: {response.text}")

    return response.json()["choices"][0]["message"]["content"]

# Set up Discord client
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

@client.event
async def on_ready():
    print(f'✅ Logged in as {client.user}')

@client.event
async def on_message(message):
    if message.author == client.user:
        return

    if message.content.startswith('$hello'):
        await message.channel.send('Hey Friend! How can I assist you today?')

    if message.content.startswith('$question'):
        question = message.content.split("$question ", 1)[1] if "$question " in message.content else ""
        if not question:
            await message.channel.send("Please ask a question after `$question`.")
            return

        try:
            response = ask_grok(question)
            await message.channel.send(response)
        except Exception as e:
            await message.channel.send(f"❌ Error getting response from Grok: {e}")

# Run the bot
client.run(DISCORD_TOKEN)
