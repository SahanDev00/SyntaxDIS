import discord
from discord.ext import commands
import os
import io
import datetime
from dotenv import load_dotenv
from brain import SyntaxBrain
from utils.welcomer import create_welcome_card
from database import SyntaxDB
from auto_mod import SyntaxGuard
from discord import ui
import asyncio

load_dotenv()
db = SyntaxDB()
ai_engine = SyntaxBrain()
guard = SyntaxGuard(ai_engine, db)
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)
bot.remove_command('help')

# Cache to store {guild_id: channel_object}
log_channel_cache = {}

async def get_log_channel(guild):
    """Finds, creates, or retrieves the log channel from cache"""
    if guild.id in log_channel_cache:
        return log_channel_cache[guild.id]

    # 1. Check .env ID
    log_id = os.getenv("LOG_CHANNEL_ID")
    if log_id and log_id.isdigit():
        channel = guild.get_channel(int(log_id))
        if channel:
            log_channel_cache[guild.id] = channel
            return channel

    # 2. Check by Name
    channel = discord.utils.get(guild.text_channels, name="syntax-logs")
    
    # 3. Auto-Create if missing
    if not channel:
        print(f"🛠️ Creating log channel in {guild.name}...")
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        channel = await guild.create_text_channel("syntax-logs", overwrites=overwrites)
    
    log_channel_cache[guild.id] = channel
    return channel

@bot.event
async def on_ready():
    ai_engine.sync_knowledge()
    for guild in bot.guilds:
        await get_log_channel(guild)
    print(f"✅ {bot.user.name} is online!")

@bot.event
async def on_member_join(member):
    # Auto-Role
    role_id = int(os.getenv("AUTO_ROLE_ID", 0))
    if role_id:
        role = member.guild.get_role(role_id)
        if role: await member.add_roles(role)

    # Welcome Image
    welcome_id = os.getenv("WELCOME_CHANNEL_ID")
    if welcome_id:
        channel = bot.get_channel(int(welcome_id))
        if channel:
            path = await create_welcome_card(member)
            await channel.send(f"Welcome {member.mention}!", file=discord.File(path))
            if os.path.exists(path): os.remove(path)

class RulesView(ui.View):
    def __init__(self): 
        super().__init__(timeout=None)

    @ui.button(label="Read Server Rules", style=discord.ButtonStyle.gray, emoji="📜")
    async def rules_btn(self, interaction: discord.Interaction, button: ui.Button):
        # We want this to be quick, so we ask the AI for a summary
        await interaction.response.defer(ephemeral=True)  
        
        try:
            # Search the Rules DB specifically
            rules_summary = ai_engine.ask_ai(
                "Provide a friendly and concise summary of the server rules.", 
                use_rules=True
            )
            
            await interaction.followup.send(
                f"📜 **Official Server Rules (AI Summary):**\n\n{rules_summary}", 
                ephemeral=True
            )
        except Exception as e:
            # Fallback in case the Rules DB isn't synced yet
            await interaction.followup.send(
                "⚠️ The rules database is currently being updated. Please check back in a moment or contact an admin.",
                ephemeral=True
            )
            print(f"RulesView Error: {e}")
        
@bot.event
async def on_message(message):
    # 1. Ignore bots (prevents infinite loops)
    if message.author.bot:
        return

    # 2. Administrator Immunity (Don't strike the boss!)
    if message.author.guild_permissions.manage_messages:
        await bot.process_commands(message)
        return

    # 3. Handle the "!" help shortcut
    if message.content.strip() == "!":
        ctx = await bot.get_context(message)
        await ctx.invoke(bot.get_command('help'))
        return

    # 4. SKIP Auto-Mod for valid commands 
    ctx = await bot.get_context(message)
    if ctx.valid:
        await bot.process_commands(message)
        return

    # 5. AI Guard Analysis 
    verdict = await guard.analyze_message(message)
    
    if "VIOLATION" in verdict or "CRITICAL" in verdict:
        await message.delete()
        
        user_id = message.author.id
        strikes = db.add_strike(user_id)  
        
        reason = verdict.replace("VIOLATION:", "").replace("CRITICAL:", "").strip()
            
        try:
            dm_embed = discord.Embed(
                title="⚠️ Formal Warning",
                description=f"Hello {message.author.name}, your message in **{message.guild.name}** was removed.",
                color=discord.Color.gold()
            )
            dm_embed.add_field(name="Reason", value=reason)
            dm_embed.add_field(name="Strike Count", value=f"{strikes} / 3")
            dm_embed.set_footer(text="Check the rules to avoid a permanent ban.")
            
            # Using the RulesView which now pulls from the Rules DB
            await message.author.send(embed=dm_embed, view=RulesView())
        except discord.Forbidden:
            pass
            
        if "CRITICAL" in verdict or strikes >= 3:
            await message.author.ban(reason=f"AI Auto-Mod: {verdict}")
            await message.channel.send(f"🔨 {message.author.mention} has been banned for repeated violations.")
        elif strikes == 2:
            import datetime
            await message.author.timeout(datetime.timedelta(hours=1), reason=verdict)
            await message.channel.send(f"🔇 {message.author.mention} muted for 1 hour (Strike 2).")
        else:
            await message.channel.send(f"⚠️ {message.author.mention}, your message was removed. Check DMs for details.", delete_after=10)
        return

    # 6. XP System  
    leveled_up = db.add_xp(message.author.id, 5)
    if leveled_up:
        user_data = db.get_user(message.author.id) 
        await message.channel.send(f"🎉 {message.author.mention} reached **Level {user_data[2]}**!")

    # Final command processing for any edge cases
    await bot.process_commands(message)

# --- AI & UTILITY ---

@bot.command()
async def serverinfo(ctx):
    embed = discord.Embed(title=f"{ctx.guild.name} Info", color=discord.Color.blue())
    embed.add_field(name="Members", value=ctx.guild.member_count)
    embed.add_field(name="Owner", value=ctx.guild.owner)
    await ctx.send(embed=embed)

@bot.command(name="help")
async def help_command(ctx):
    """Displays the updated premium command menu"""
    embed = discord.Embed(
        title="🤖 Syntax-AI | Premium Suite Menu",
        description="Autonomous AI Moderation & Support System active.",
        color=discord.Color.blue()
    )
    
    # AI & Support 
    embed.add_field(name="🧠 AI & Support", value=(
        "`!ask <msg>` - Consult AI (Docs + Web Search)\n"
        "`!ticket` - Open a private AI-supported ticket\n"
        "`!rules` - View server rules from the knowledge base\n"
        "`!setup_tickets` - Deploy permanent support hub (Admin)"
    ), inline=False)

    # Moderation & Strikes
    embed.add_field(name="🛡️ Moderation & Enforcement", value=(
        "`!strikes [@user]` - View infraction history\n"
        "`!unstrike @user` - Reset a user's strikes\n"
        "`!mute @user <min>` - Native Discord Timeout\n"
        "`!unmute @user` - Remove active timeout\n"
        "`!clear <qty>` - Mass-delete recent messages\n"
        "`!kick/!ban` - Remove members from server"
    ), inline=False)

    # Social & Utility
    embed.add_field(name="📊 Statistics & Social", value=(
        "`!rank [@user]` - View XP, Level, and Progress\n"
        "`!leaderboard` - See top 5 active members\n"
        "`!serverinfo` - Display server technical stats\n"
        "`!sync` - Force AI to re-index documents (Admin)"
    ), inline=False)

    # Footer and Branding
    embed.set_footer(text=f"Requested by {ctx.author.name} | Syntax-AI Premium", icon_url=ctx.author.display_avatar.url)
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)

    await ctx.send(embed=embed)
    
@bot.command()
async def rules(ctx, *, topic=None):
    """Retrieves and summarizes rules from the specialized Rules DB"""
    async with ctx.typing():
        try: 
            query = topic if topic else "Provide a friendly, comprehensive summary of the server rules."
            answer = ai_engine.ask_ai(query, user_id=ctx.author.id, use_rules=True)
            
            if len(answer) > 4000:
                answer = answer[:3990] + "\n\n*(Truncated due to length...)*"

            embed = discord.Embed(
                title=f"📜 {ctx.guild.name} Server Rules",
                description=answer,
                color=discord.Color.blue()
            )
            embed.set_footer(text="Powered by Syntax-AI Moderation Brain")
            if ctx.guild.icon:
                embed.set_thumbnail(url=ctx.guild.icon.url)
                
            await ctx.send(embed=embed)
        except Exception as e:
            await ctx.send("⚠️ Rules database error or empty. Please run `!sync` after adding files.")
            print(f"Rules Error: {e}")

@bot.command()
async def ask(ctx, *, question=None):  
    if not question:
        return await ctx.reply("🤖 Please ask a question!")

    async with ctx.typing():
        try:
            answer = ai_engine.ask_ai(question, user_id=ctx.author.id, use_rules=False)

            # --- Discord 2000 Character Fix ---
            if len(answer) > 2000:
                # We split the message into chunks of 1900 to be safe
                chunks = [answer[i:i + 1900] for i in range(0, len(answer), 1900)]
                for i, chunk in enumerate(chunks):
                    prefix = "🤖 **AI:** " if i == 0 else "🤖 **AI (continued):** "
                    await ctx.send(f"{prefix}{chunk}")
            else:
                await ctx.reply(f"🤖 **AI:** {answer}")
            # ----------------------------------

            # Interaction Log
            log_channel = await get_log_channel(ctx.guild)
            if log_channel:
                source = "🌐 Web Search" if "🌐" in answer else "📁 Knowledge Base"
                embed = discord.Embed(title="🧠 AI Log", color=discord.Color.blue())
                embed.add_field(name="User", value=ctx.author.name)
                # Embed fields have a 1024 char limit
                embed.add_field(name="Query", value=question[:1000], inline=False)
                embed.add_field(name="Source", value=source)
                await log_channel.send(embed=embed)

        except Exception as e:
            # Check if the error is actually just the 2000 char limit (if chunking fails)
            if "In content: Must be 2000 or fewer in length" in str(e):
                await ctx.reply("🤖 The answer was too long to send! I've logged the error.")
            else:
                await ctx.reply("🤖 I'm having trouble thinking right now. Try again!")
            print(f"Error: {e}")

@bot.command()
async def sync(ctx):
    """Syncs both Knowledge Base and Rules folder"""
    if ctx.author.guild_permissions.administrator:
        async with ctx.typing():
            success = ai_engine.sync_knowledge()
            if success:
                await ctx.send("✅ **Dual-Brain Sync Complete!**\n- Support Knowledge Base updated.\n- Moderation Rules updated.")
            else:
                await ctx.send("❌ Sync failed. Check if folders exist.")

# --- RANKING SYSTEM ---

@bot.command()
async def rank(ctx, member: discord.Member = None):
    member = member or ctx.author
    # Grab all 5 values from the DB return
    user_id, xp, level, msgs, strikes = db.get_user(member.id)
    
    progress = xp % 100
    # Create a nice visual bar
    bar_filled = progress // 10
    bar = "🟦" * bar_filled + "⬜" * (10 - bar_filled)
    
    embed = discord.Embed(title=f"📊 {member.display_name}", color=discord.Color.gold())
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Level", value=f"⭐ {level}", inline=True)
    embed.add_field(name="Total XP", value=f"✨ {xp}", inline=True)
    embed.add_field(name="Messages", value=f"💬 {msgs}", inline=True)
    embed.add_field(name="Progress to Next Level", value=f"{bar} {progress}%", inline=False)
    
    if strikes > 0:
        embed.set_footer(text=f"⚠️ Caution: You have {strikes} strikes.")
        
    await ctx.send(embed=embed)

@bot.command()
async def leaderboard(ctx):
    db.cursor.execute("SELECT user_id, xp, level FROM users ORDER BY xp DESC LIMIT 5")
    top_users = db.cursor.fetchall()
    
    desc = ""
    for i, (uid, xp, lvl) in enumerate(top_users, 1):
        user = bot.get_user(uid)
        name = user.name if user else f"User {uid}"
        desc += f"**{i}. {name}** — Lvl {lvl} ({xp} XP)\n"
    
    await ctx.send(embed=discord.Embed(title="🏆 Top 5 Leaderboard", description=desc, color=0x7289da))

# --- MODERATION TOOLKIT ---

class ErrorHelpView(ui.View):
    def __init__(self):
        super().__init__(timeout=30)

    @ui.button(label="View Command Menu", style=discord.ButtonStyle.blurple, emoji="❓")
    async def help_btn(self, interaction: discord.Interaction, button: ui.Button):
        # This calls your existing !help logic
        await interaction.response.send_message("Use `!help` to see all commands!", ephemeral=True)
        
@bot.event
async def on_command_error(ctx, error):
    """Global error handler for all commands"""
     
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.reply(f"❌ **Missing Argument:** Please provide the required information. (e.g., `!{ctx.command.name} <value>`)", view=ErrorHelpView(), delete_after=10)
     
    elif isinstance(error, commands.BadArgument):
        await ctx.reply("❌ **Invalid Input:** I couldn't understand one of your arguments. Check your spelling or numbers!", view=ErrorHelpView(), delete_after=10)
         
    elif isinstance(error, commands.MissingPermissions):
        await ctx.reply("🚫 **Permission Denied:** You don't have the power to use this command.", view=ErrorHelpView(), delete_after=10)
         
    elif isinstance(error, commands.CommandNotFound):
        pass 
 
    else:
        print(f"Unhandled Error: {error}")
        await ctx.reply("⚠️ An unexpected error occurred.", delete_after=5)

@bot.command()
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int):
    """Deletes messages instantly"""
    await ctx.channel.purge(limit=amount + 1)
    msg = await ctx.send(f"🧹 **{amount} messages deleted.**", delete_after=3)

@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason="No reason provided"):
    """Kicks a member"""
    await member.kick(reason=reason)
    embed = discord.Embed(title="👢 Member Kicked", color=discord.Color.red())
    embed.add_field(name="User", value=member.name)
    embed.add_field(name="Reason", value=reason)
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason="No reason provided"):
    """Bans a member"""
    await member.ban(reason=reason)
    embed = discord.Embed(title="🔨 Member Banned", color=discord.Color.dark_red())
    embed.add_field(name="User", value=member.name)
    embed.add_field(name="Reason", value=reason)
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(moderate_members=True)
async def mute(ctx, member: discord.Member, minutes: int = 60, *, reason="No reason provided"):
    """Timeouts (Mutes) a member using Discord's native Timeout feature"""   
    duration = datetime.timedelta(minutes=minutes)
    await member.timeout(duration, reason=reason)
    await ctx.send(f"🔇 **{member.display_name} has been muted for {minutes} minutes.**")
    
@bot.command()
@commands.has_permissions(moderate_members=True)
async def unmute(ctx, member: discord.Member, *, reason="Unmuted by administrator"):
    """Removes the timeout from a member"""
    try:
        # Setting timeout to None removes the active timeout
        await member.timeout(None, reason=reason)
        
        embed = discord.Embed(title="🔊 Member Unmuted", color=discord.Color.green())
        embed.add_field(name="User", value=member.mention)
        embed.add_field(name="Actioned by", value=ctx.author.display_name)
        embed.add_field(name="Reason", value=reason)
        
        await ctx.send(embed=embed)
        
        # Log the action to our log channel
        log_channel = await get_log_channel(ctx.guild)
        if log_channel:
            await log_channel.send(embed=embed)
            
    except Exception as e:
        await ctx.send(f"⚠️ Failed to unmute: {e}")

# --- UTILITY ---

@bot.command()
@commands.has_permissions(administrator=True)
async def announce(ctx, channel: discord.TextChannel, *, message):
    """Sends a beautiful branded embed announcement"""
    embed = discord.Embed(
        title="📢 Announcement",
        description=message,
        color=discord.Color.blue(),
        timestamp=ctx.message.created_at
    )
    embed.set_footer(text=f"Posted by {ctx.author.name}", icon_url=ctx.author.display_avatar.url)
    if ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
        
    await channel.send(embed=embed) 
    
# --- STRIKE ---

@bot.command()
@commands.has_permissions(moderate_members=True)
async def unstrike(ctx, member: discord.Member):
    """Resets a user's strike count to 0"""
    db.reset_strikes(member.id)
    
    embed = discord.Embed(
        title="✨ Record Cleared", 
        description=f"All strikes for {member.mention} have been reset.",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)
    
    # Log the pardon
    log_channel = await get_log_channel(ctx.guild)
    if log_channel:
        await log_channel.send(f"😇 **{ctx.author.name}** reset strikes for **{member.name}**")

@bot.command()
@commands.has_permissions(moderate_members=True)
async def strikes(ctx, member: discord.Member = None):
    """Check how many strikes a user has"""
    member = member or ctx.author
    user_data = db.get_user(member.id)
    strike_count = user_data[4]  
    
    color = discord.Color.green() if strike_count == 0 else discord.Color.red()
    
    embed = discord.Embed(title=f"⚖️ Infraction Record: {member.display_name}", color=color)
    embed.add_field(name="Current Strikes", value=f"**{strike_count} / 3**")
    embed.set_footer(text="3 strikes results in an automatic ban.")
    
    await ctx.send(embed=embed)

# --- TICKETING ---

class TicketView(ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @ui.button(label="Close Ticket", style=discord.ButtonStyle.red, emoji="🔒", custom_id="close_ticket")
    async def close(self, interaction: discord.Interaction, button: ui.Button): 
        
        await interaction.response.defer(ephemeral=True)

        try: 
            await interaction.followup.send("🔒 **Generating transcript and closing...**", ephemeral=True)
            
            # Transcript Logic
            log_content = f"--- Ticket Transcript: {interaction.channel.name} ---\n"
            messages = [msg async for msg in interaction.channel.history(limit=500, oldest_first=True)]
            for m in messages:
                log_content += f"[{m.created_at.strftime('%Y-%m-%d %H:%M')}] {m.author.name}: {m.content}\n"
 
            transcript_file = discord.File(
                io.BytesIO(log_content.encode()), 
                filename=f"transcript-{interaction.channel.name}.txt"
            )
      
            log_channel = await get_log_channel(interaction.guild)
            if log_channel:
                await log_channel.send(
                    f"📑 Ticket `{interaction.channel.name}` closed by {interaction.user.mention}", 
                    file=transcript_file
                )
 
            ai_engine.clear_memory(interaction.user.id)
 
            await asyncio.sleep(3)
            await interaction.channel.delete()

        except Exception as e:
            print(f"Error during ticket close: {e}") 
            await interaction.followup.send("⚠️ Error creating transcript, but channel will still close.")
            await asyncio.sleep(3)
            await interaction.channel.delete()

class TicketModal(ui.Modal, title="Open a Support Ticket"):
    issue_title = ui.TextInput(label="Subject", placeholder="Briefly, what is the problem?", required=True)
    issue_desc = ui.TextInput(label="Detailed Description", style=discord.TextStyle.paragraph, placeholder="Explain in detail...", required=True)

    async def on_submit(self, interaction: discord.Interaction):
        user = interaction.user
        guild = interaction.guild
        subject = self.issue_title.value
        description = self.issue_desc.value

        ai_engine.save_to_memory(user.id, "system", f"The user has opened a support ticket. Subject: {subject}. Problem: {description}")

        # 2. Create Private Channel
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        
        channel = await guild.create_text_channel(name=f"ticket-{user.name}", overwrites=overwrites)
        await interaction.response.send_message(f"✅ Ticket opened at {channel.mention}!", ephemeral=True)

        ai_answer = ai_engine.ask_ai(f"I have a problem: {description}. Please provide a solution summary.", user_id=user.id)
        
        embed = discord.Embed(
            title=f"🎫 Ticket: {subject}", 
            description=f"**User Description:**\n{description}\n\n**🤖 AI Initial Suggestion:**\n{ai_answer}", 
            color=discord.Color.blue()
        )
        
        await channel.send(embed=embed, view=TicketView(bot=bot))
        
class TicketLauncher(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Open Ticket", style=discord.ButtonStyle.green, emoji="🎫")
    async def open_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.send_modal(TicketModal())
        
@bot.command()
async def ticket(ctx):
    """Sends a button that triggers the Modal"""
    await ctx.message.delete()
    view = TicketLauncher()
    await ctx.send("Click the button below to open a support ticket:", view=view)
    
# 4. The Command to setup the button
@bot.command()
async def setup_tickets(ctx):
    """Sends a permanent button to open tickets"""
    embed = discord.Embed(
        title="Need Support?",
        description="Click the button below to open a private AI-assisted ticket.",
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed, view=TicketLauncher())


# --- DB WIPE ---

class ConfirmView(discord.ui.View):
    def __init__(self, author):
        super().__init__(timeout=60)
        self.author = author
        self.value = None

    @discord.ui.button(label="Confirm Delete", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.author:
            return await interaction.response.send_message("❌ This confirmation is not for you.", ephemeral=True)
        self.value = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.author:
            return await interaction.response.send_message("❌ This confirmation is not for you.", ephemeral=True)
        self.value = False
        self.stop()
        await interaction.response.defer()
        
@bot.command()
@commands.has_permissions(administrator=True)
async def clear_rules(ctx):
    """Admin only: Permanently deletes all server rules with confirmation."""
    view = ConfirmView(ctx.author)
    msg = await ctx.send("⚠️ **WAIT!** This will permanently delete all rule files and the vector database. Are you sure?", view=view)

    await view.wait() # Wait for the user to click a button

    if view.value is True:
        success = ai_engine.clear_rules()
        if success:
            await msg.edit(content="🗑️ **Rules Cleared:** All rule files and vector data have been deleted.", view=None)
        else:
            await msg.edit(content="⚠️ An error occurred while trying to clear the rules.", view=None)
    else:
        await msg.edit(content="❌ **Action Cancelled.** Your rules are safe.", view=None)

@bot.command()
@commands.has_permissions(administrator=True)
async def clear_kb(ctx):
    """Admin only: Permanently deletes all knowledge base data with confirmation."""
    view = ConfirmView(ctx.author)
    msg = await ctx.send("⚠️ **DANGER!** This will wipe your entire Knowledge Base (PDFs and TXTs). Proceed?", view=view)

    await view.wait()

    if view.value is True:
        success = ai_engine.clear_support_kb()
        if success:
            await msg.edit(content="🗑️ **Knowledge Base Cleared:** All support files and vector data have been deleted.", view=None)
        else:
            await msg.edit(content="⚠️ An error occurred while trying to clear the knowledge base.", view=None)
    else:
        await msg.edit(content="❌ **Action Cancelled.** Database remains intact.", view=None)
        
        
# --- AUDIT LOGS ---

@bot.event
async def on_message_delete(message):
    if message.author.bot: return
    log_channel = await get_log_channel(message.guild)
    
    embed = discord.Embed(title="🗑️ Message Deleted", color=discord.Color.red())
    embed.description = f"**User:** {message.author.mention}\n**Channel:** {message.channel.mention}"
    embed.add_field(name="Content", value=message.content[:1024] or "[No Text]")
    await log_channel.send(embed=embed)

@bot.event
async def on_message_edit(before, after):
    if before.author.bot or before.content == after.content: return
    log_channel = await get_log_channel(before.guild)
    
    embed = discord.Embed(title="✏️ Message Edited", color=discord.Color.orange())
    embed.add_field(name="Before", value=before.content[:1024], inline=False)
    embed.add_field(name="After", value=after.content[:1024], inline=False)
    embed.set_footer(text=f"User: {before.author}")
    await log_channel.send(embed=embed)

bot.run(os.getenv("DISCORD_TOKEN"))