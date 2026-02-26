import discord
from discord.ext import commands
import os
import time
from dotenv import load_dotenv
from groq import Groq

from stats import (
    update_general_stats,
    update_subject_stats,
    get_user_stats,
    reset_user_stats,
    load_stats
)

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# 🔹 ADMIN CONFIG
ADMIN_USERS = {
    723802500666490880  # Replace with YOUR Discord ID
}

client_ai = Groq(api_key=GROQ_API_KEY)

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# 🔹 SUBJECT PROMPTS
SUBJECT_PROMPTS = {
    "general": """
You are an Engineering Study Assistant for VTU students.
Give structured 10-mark answers with headings, bullet points, examples and conclusion.
""",
    "ada": """
You are a professor of Analysis and Design of Algorithms.
Give structured 10-mark answers with steps, algorithms, examples and time complexity.
""",
    "os": """
You are an Operating Systems professor.
Give structured 10-mark answers with diagrams explanation, examples and key concepts.
""",
    "dms": """
You are a Discrete Mathematical Structures professor.
Give structured answers with formulas and examples.
""",
    "ai": """
You are an Artificial Intelligence professor.
Explain clearly with structured format and examples.
"""
}

# 🔹 MEMORY SYSTEM
user_memory = {}
user_last_active = {}
MAX_MEMORY_LENGTH = 10
MEMORY_TIMEOUT = 600  # 10 minutes


def generate_ai_response(system_prompt, question, user_id):
    try:
        current_time = time.time()

        # 🔹 Timeout Check
        if user_id in user_last_active:
            if current_time - user_last_active[user_id] > MEMORY_TIMEOUT:
                if user_id in user_memory:
                    del user_memory[user_id]

        user_last_active[user_id] = current_time

        # 🔹 Initialize memory
        if user_id not in user_memory:
            user_memory[user_id] = [
                {"role": "system", "content": system_prompt}
            ]

        # 🔹 Update Stats
        update_general_stats(user_id)

        # 🔹 Add user message
        user_memory[user_id].append(
            {"role": "user", "content": question}
        )

        response = client_ai.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=user_memory[user_id]
        )

        answer = response.choices[0].message.content

        # 🔹 Add assistant reply
        user_memory[user_id].append(
            {"role": "assistant", "content": answer}
        )

        # 🔹 Memory trimming
        if len(user_memory[user_id]) > MAX_MEMORY_LENGTH:
            system_msg = user_memory[user_id][0]
            recent_msgs = user_memory[user_id][-(MAX_MEMORY_LENGTH - 1):]
            user_memory[user_id] = [system_msg] + recent_msgs

        if len(answer) > 2000:
            answer = answer[:2000]

        return answer

    except Exception as e:
        print("Error:", e)
        return "Something went wrong while generating response."


# 🔹 DROPDOWN COMPONENT
class SubjectSelect(discord.ui.Select):
    def __init__(self, question):
        self.question = question

        options = [
            discord.SelectOption(label="General", value="general"),
            discord.SelectOption(label="ADA", value="ada"),
            discord.SelectOption(label="Operating Systems", value="os"),
            discord.SelectOption(label="DMS", value="dms"),
            discord.SelectOption(label="AI", value="ai"),
        ]

        super().__init__(
            placeholder="Choose a subject...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        subject = self.values[0]
        user_id = interaction.user.id

        update_subject_stats(user_id, subject)

        system_prompt = SUBJECT_PROMPTS[subject]

        await interaction.response.defer()

        answer = generate_ai_response(
            system_prompt,
            self.question,
            user_id
        )

        await interaction.followup.send(answer)


class SubjectView(discord.ui.View):
    def __init__(self, question):
        super().__init__(timeout=60)
        self.add_item(SubjectSelect(question))


@bot.event
async def on_ready():
    load_stats()
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")


# 🔹 STUDY COMMAND
@bot.tree.command(name="study", description="Ask a study question")
async def study(interaction: discord.Interaction, question: str):
    view = SubjectView(question)
    await interaction.response.send_message(
        "Select the subject for your question:",
        view=view
    )


# 🔹 RESET MEMORY COMMAND
@bot.tree.command(name="reset", description="Reset your conversation memory")
async def reset(interaction: discord.Interaction):

    user_id = interaction.user.id

    if user_id in user_memory:
        del user_memory[user_id]
        await interaction.response.send_message("✅ Your conversation memory has been reset.")
    else:
        await interaction.response.send_message("ℹ️ No existing memory found to reset.")


# 🔹 STATS COMMAND
@bot.tree.command(name="stats", description="View your usage statistics")
async def stats(interaction: discord.Interaction):

    user_id = interaction.user.id
    data = get_user_stats(user_id)

    if not data:
        await interaction.response.send_message(
            "No stats available yet. Start using /study first!"
        )
        return

    subjects_used = "\n".join(
        [f"{sub}: {count}" for sub, count in data["subjects"].items()]
    )

    message = (
        f"📊 **Your Study Bot Stats**\n\n"
        f"Total Questions Asked: {data['questions']}\n"
        f"Subjects Used:\n{subjects_used if subjects_used else 'None'}"
    )

    await interaction.response.send_message(message)

# 🔹 ADMIN ANALYTICS COMMAND
@bot.tree.command(name="admin_stats", description="Admin-only analytics dashboard")
async def admin_stats(interaction: discord.Interaction):

    user_id = interaction.user.id

    # 🔒 Access Control
    if user_id not in ADMIN_USERS:
        await interaction.response.send_message(
            "⛔ You do not have permission to use this command.",
            ephemeral=True
        )
        return

    from stats import user_stats

    # 🔹 Global User Stats
    total_users = len(user_stats)
    total_questions = sum(
        user["questions"] for user in user_stats.values()
    )

    # 🔹 Global Subject Popularity
    subject_totals = {}
    for user in user_stats.values():
        for subject, count in user["subjects"].items():
            subject_totals[subject] = subject_totals.get(subject, 0) + count

    most_used_subject = (
        max(subject_totals, key=subject_totals.get)
        if subject_totals else "None"
    )

    # 🔹 Top Active User
    top_user = (
        max(user_stats.items(), key=lambda x: x[1]["questions"])[0]
        if user_stats else None
    )

    # 🔹 Discord Server-Level Analytics
    total_servers = len(bot.guilds)

    total_members = sum(
        guild.member_count for guild in bot.guilds
        if guild.member_count
    )

    message = (
        f"🛡 **Admin Analytics Dashboard**\n\n"
        f"📊 Global Usage Stats\n"
        f"Total Registered Users: {total_users}\n"
        f"Total Questions Asked: {total_questions}\n"
        f"Most Popular Subject: {most_used_subject}\n"
        f"Top Active User ID: {top_user}\n\n"
        f"🌍 Server Analytics\n"
        f"Total Servers Connected: {total_servers}\n"
        f"Total Members Across Servers: {total_members}\n\n"
        f"🧠 Active Memory Users: {len(user_memory)}"
    )

    await interaction.response.send_message(message, ephemeral=True)

bot.run(TOKEN)