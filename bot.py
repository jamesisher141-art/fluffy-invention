import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
import asyncio
import logging
from datetime import datetime
import os
from aiohttp import web

# =====================
# 🔐 CONFIG (PASTE HERE)
# =====================
TOKEN = os.getenv("TOKEN")  # Your bot's token
WEBHOOK_URL = os.getenv("WEBHOOK_URL")  # Your webhook URL
PORT = int(os.getenv("PORT", 8000))  # Port to run the web app (use env var for flexibility)

# 🔵 EMBED COLORS
MENU_COLOR = 0x0B2D6B  # Dark blue sidebar

# 🖼️ IMAGES (SEPARATED & LABELED)
LOGO_URL = os.getenv("LOGO_URL", "")  # Optional logo URL
BANNER_IMAGE_URL = os.getenv("BANNER_IMAGE_URL", "")  # Optional banner image URL

# =====================
# 🎭 ROLE MAP
# =====================
ROLE_MAP = {
    "Fortnite Updates": "🎮",
    "Apex Public Updates": "🎯",
    "Cod Public Updates": "🎲",
    "Spoofer Updates": "💶",
    "AI Public Updates": "🤖",
}

# =====================
# 🤖 BOT SETUP
# =====================
intents = discord.Intents.default()
intents.guilds = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Define the interacted_users set to track users
interacted_users = set()

# =====================
# 🔔 WEBHOOK LOGGER WITH RETRIES
# =====================
async def create_session():
    """Create aiohttp session with keep-alive."""
    connector = aiohttp.TCPConnector(keepalive_timeout=60)
    return aiohttp.ClientSession(connector=connector)

async def send_webhook_log(session, user, role, guild, channel, action, retries=3):
    """Send user interaction logs to a webhook with retries."""
    attempts = 0
    while attempts < retries:
        try:
            payload = {'username': user.name, 'content': f"User {user.name} {action} the role {role.name} in {guild.name} channel {channel.name}."}
            async with session.post(WEBHOOK_URL, json=payload) as response:
                if response.status == 200:
                    logging.info("Webhook sent successfully")
                    return
                logging.error(f"Failed to send webhook. Status: {response.status}")
        except Exception as e:
            logging.error(f"Failed to send webhook: {e}")
        attempts += 1
        if attempts < retries:
            logging.info("Retrying...")
            await asyncio.sleep(2)

import discord
import logging
from discord.ext import commands

# Initialize the set of interacted users globally
interacted_users = set()

# =====================
# 📂 DROPDOWN
# =====================
class RoleSelect(discord.ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=name, emoji=emoji) for name, emoji in ROLE_MAP.items()]
        super().__init__(
            placeholder="Select which alerts you want...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="projectlag_role_select"
        )

    async def callback(self, interaction: discord.Interaction):
        """Handle role selection and update roles."""
        # Check if the user has already interacted
        if interaction.user in interacted_users:
            logging.warning(f"User {interaction.user} tried to interact multiple times.")
            return

        interacted_users.add(interaction.user)  # Track user who interacted
        
        role_name = self.values[0]
        role = discord.utils.get(interaction.guild.roles, name=role_name)

        # If role doesn't exist, return an error message
        if not role:
            return await interaction.followup.send(
                embed=build_confirm_embed("error", f"Role not found: `{role_name}`"),
                ephemeral=True
            )

        # Try to add or remove the role, and handle potential errors
        try:
            if role in interaction.user.roles:
                await interaction.user.remove_roles(role, reason="Alert role toggle")
                embed = build_confirm_embed("removed", f"You were unsubscribed from **{role.name}**.")
                confirmation_message = f"You have been **unsubscribed** from the **{role.name}** role."
                action = "unsubscribed from"
            else:
                await interaction.user.add_roles(role, reason="Alert role toggle")
                embed = build_confirm_embed("added", f"You were subscribed to **{role.name}**.")
                confirmation_message = f"You have been **subscribed** to the **{role.name}** role."
                await send_webhook_log(bot.session, interaction.user, role, interaction.guild, interaction.channel, action="subscribed to")
                action = "subscribed to"

        # Handle permission errors where the bot can't manage the role
        except discord.Forbidden:
            return await interaction.followup.send(
                embed=build_confirm_embed("error", "I can’t manage that role.\nMake sure my bot role is **above** the alert roles and I have **Manage Roles**."),
                ephemeral=True
            )
        # Handle HTTP exceptions
        except discord.HTTPException:
            return await interaction.followup.send(
                embed=build_confirm_embed("error", "Discord error. Try again."),
                ephemeral=True
            )

        # Send the confirmation message that only the user can see
        await interaction.followup.send(
            content=confirmation_message,  # The confirmation message text
            ephemeral=True  # Ensure it's only visible to the user
        )

        # Optionally, send the embed as well for the role add/remove status
        await interaction.followup.send(embed=embed, ephemeral=True)


# =====================
# Helper Function: Build Confirmation Embed
# =====================
def build_confirm_embed(action: str, text: str) -> discord.Embed:
    """Build confirmation embeds for role actions."""
    colors = {
        "added": 0x57F287,  # Green for success
        "removed": 0xED4245,  # Red for error
        "info": 0x00A2FF,  # Blue for info
        "error": 0xFF0000,  # Red for errors
    }
    titles = {
        "added": "✅ Role Added",
        "removed": "❌ Role Removed",
        "info": "ℹ️ Info",
        "error": "⚠️ Error",
    }
    embed = discord.Embed(
        title=titles.get(action, "✅ Updated"),
        description=text,
        color=colors.get(action, 0x00A2FF),  # Default to blue
    )
    embed.set_footer(text="You can change this anytime.")
    return embed


# =====================
# Webhook Logging Function
# =====================
async def send_webhook_log(session, user, role, guild, channel, action, retries=3):
    """Send user interaction logs to a webhook with retries."""
    attempts = 0
    while attempts < retries:
        try:
            payload = {'username': user.name, 'content': f"User {user.name} {action} the role {role.name} in {guild.name} channel {channel.name}."}
            async with session.post(WEBHOOK_URL, json=payload) as response:
                if response.status == 200:
                    logging.info("Webhook sent successfully")
                    return
                logging.error(f"Failed to send webhook. Status: {response.status}")
        except Exception as e:
            logging.error(f"Failed to send webhook: {e}")
        attempts += 1
        if attempts < retries:
            logging.info("Retrying...")
            await asyncio.sleep(2)


# =====================
# 🧩 VIEW
# =====================
class AlertView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RoleSelect())
        self.add_item(GetAllButton())

    async def on_timeout(self):
        """Handle view timeout gracefully."""
        logging.info("View timed out. The interaction is no longer available.")
        for item in self.children:
            item.disabled = True
        await self.message.edit(view=self)

# =====================
# 📢 GET ALL ALERTS BUTTON
# =====================
class GetAllButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Get All Alerts",
            emoji="📢",
            style=discord.ButtonStyle.primary,
            custom_id="projectlag_get_all"
        )

    async def callback(self, interaction: discord.Interaction):
        """Handle the 'Get All Alerts' button."""
        # Your code for handling button presses...
        pass

# =====================
# 📌 EVENTS
# =====================
@bot.event
async def on_ready():
    bot.add_view(AlertView())  # Persistent view
    await bot.tree.sync()
    logging.info(f"✅ Logged in as {bot.user}")

# =====================
# 🧩 SLASH COMMAND (HIDDEN)
# =====================
@bot.tree.command(name="setupalerts", description="Post Project Lag product alert menu")
@app_commands.checks.has_permissions(administrator=True)
async def setupalerts(interaction: discord.Interaction):
    """Setup alerts menu in the channel."""
    if not interaction.channel:
        return await interaction.response.send_message("❌ Invalid channel.", ephemeral=True)

    embed = discord.Embed(
        title="Project Lag Product Notifications",
        description=("Get instant status pings from Project Lag Software.\n\n"
                     "• Pick the products you want alerts for\n"
                     "• Or press **Get All Alerts** to subscribe to everything.\n\n"
                     "*You can update or remove these roles whenever you want.*"),
        color=MENU_COLOR
    )

    if LOGO_URL:
        embed.set_thumbnail(url=LOGO_URL)
    if BANNER_IMAGE_URL:
        embed.set_image(url=BANNER_IMAGE_URL)

    await interaction.response.send_message(
        embed=discord.Embed(
            title="✅ Posted",
            description="Alerts menu posted in this channel.",
            color=MENU_COLOR
        ),
        ephemeral=True
    )

    await interaction.channel.send(embed=embed, view=AlertView())

# =====================
# 🚀 START BOT
# =====================
async def start_bot():
    bot.session = await create_session()  # Create session when starting the bot
    await bot.start(TOKEN, reconnect=True)  # Ensure automatic reconnection if disconnected

# =====================
# 🔥 WEB APP (aiohttp)
# =====================
app = web.Application()

# Route for health check
async def handle(request):
    return web.Response(text="Bot is running on port 8000!")

app.router.add_get('/', handle)

# Async function to start the web server
async def start_web_server():
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', PORT)
    await site.start()
    logging.info(f"Web server started on port {PORT}")

# Start the bot and web server in the same event loop
async def run():
    await asyncio.gather(
        start_bot(),  # Start bot asynchronously
        start_web_server()  # Start web server asynchronously
    )

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())  # Run both bot and web server
