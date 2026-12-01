"""Private Discord tickets with configurable reasons and support teams."""
from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path
import discord
from discord import app_commands
from settings import DEFAULT_REASONS, InstanceLock, parse_reasons, read_env, write_status

for key, value in read_env(Path(os.getenv('TICKET_CONFIG_FILE', str(Path(__file__).with_name('.env'))))).items():
    os.environ.setdefault(key, value)
TOKEN = os.getenv('DISCORD_TOKEN', '').strip()
ROLE_IDS = list(dict.fromkeys(int(x.strip()) for x in os.getenv('SELECTABLE_ROLE_IDS', '').split(',') if x.strip()))
CATEGORY_ID = int(os.getenv('TICKET_CATEGORY_ID', '') or 0)
GUILD_ID = int(os.getenv('GUILD_ID', '') or 0)
REASONS = parse_reasons(os.getenv('TICKET_REASONS', '|'.join(DEFAULT_REASONS)))


class TicketBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.tree = app_commands.CommandTree(self)
        self.creation_lock = asyncio.Lock()

    async def setup_hook(self):
        self.add_view(TicketPanelView())
        self.add_view(TicketChannelView())
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


bot = TicketBot()


def ticket_details(channel):
    match = re.match(r'^ticket_owner=(\d+);ticket_role=(\d+)(?:;|$)', getattr(channel, 'topic', '') or '')
    return (int(match[1]), int(match[2])) if match else None


def support_roles(guild):
    return [r for role_id in ROLE_IDS if (r := guild.get_role(role_id)) is not None
            and not r.is_default() and not r.managed]


def may_close(member, details):
    return isinstance(member, discord.Member) and (
        member.id == details[0] or member.guild_permissions.manage_channels
        or any(role.id == details[1] for role in member.roles))


async def reply(interaction, text, **kwargs):
    send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
    await send(text, ephemeral=True, **kwargs)


async def report_error(interaction, error):
    error = getattr(error, 'original', error)
    logging.error('Ticket-Aktion fehlgeschlagen: %s', type(error).__name__)
    if isinstance(error, (discord.Forbidden, app_commands.MissingPermissions)):
        message = 'Dafür fehlen Berechtigungen. Ein Admin kann /ticket-status prüfen.'
    elif isinstance(error, discord.NotFound):
        message = 'Der Kanal oder die Nachricht existiert nicht mehr. Bitte öffne das Panel erneut.'
    else:
        message = 'Die Aktion ist fehlgeschlagen. Bitte versuche es erneut oder informiere das Support-Team.'
    await reply(interaction, message)


class SafeView(discord.ui.View):
    async def on_error(self, interaction, error, item):
        await report_error(interaction, error)


class PersonalView(SafeView):
    def __init__(self, owner_id):
        super().__init__(timeout=300)
        self.owner_id = owner_id

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner_id:
            return True
        await reply(interaction, 'Bitte öffne ein eigenes Ticket über das Panel.')
        return False


class TicketPanelView(SafeView):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label='Ticket erstellen', style=discord.ButtonStyle.primary, emoji='🎫', custom_id='ticket:create')
    async def create(self, interaction, button):
        guild = interaction.guild
        if guild is None or (GUILD_ID and guild.id != GUILD_ID):
            return await reply(interaction, 'Dieser Server ist nicht für Tickets eingerichtet.')
        if not support_roles(guild):
            return await reply(interaction, 'Keine gültige Support-Rolle eingerichtet. Bitte informiere einen Admin.')
        await reply(interaction, 'Worum geht es? Wähle einen Grund aus.', view=ReasonPickerView(interaction.user.id))


class ReasonPickerView(PersonalView):
    def __init__(self, owner_id):
        super().__init__(owner_id)
        self.add_item(ReasonPicker())


class ReasonPicker(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder='Ticket-Grund auswählen …', options=[
            discord.SelectOption(label=reason, value=str(i)) for i, reason in enumerate(REASONS)])

    async def callback(self, interaction):
        reason = REASONS[int(self.values[0])]
        roles = support_roles(interaction.guild)
        if not roles:
            return await reply(interaction, 'Die Support-Rollen sind nicht mehr verfügbar.')
        if len(roles) == 1:
            await interaction.response.send_modal(TicketForm(reason, roles[0].id))
        else:
            await interaction.response.edit_message(content=f'Grund: **{discord.utils.escape_markdown(reason)}**\nWer soll das Ticket bearbeiten?',
                                                    view=RolePickerView(interaction.user.id, reason, roles))


class RolePickerView(PersonalView):
    def __init__(self, owner_id, reason, roles):
        super().__init__(owner_id)
        self.add_item(RolePicker(reason, roles))


class RolePicker(discord.ui.Select):
    def __init__(self, reason, roles):
        self.reason = reason
        super().__init__(placeholder='Support-Rolle auswählen …', options=[
            discord.SelectOption(label=r.name[:100], value=str(r.id)) for r in roles])

    async def callback(self, interaction):
        await interaction.response.send_modal(TicketForm(self.reason, int(self.values[0])))


class TicketForm(discord.ui.Modal, title='Dein Support-Ticket'):
    description = discord.ui.TextInput(label='Beschreibe dein Anliegen', style=discord.TextStyle.paragraph,
                                      min_length=5, max_length=2000, placeholder='Was ist passiert? Wie können wir helfen?')

    def __init__(self, reason, role_id):
        super().__init__(timeout=600)
        self.reason, self.role_id = reason, role_id

    async def on_submit(self, interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with bot.creation_lock:
            await create_ticket(interaction, self.reason, self.role_id, str(self.description))

    async def on_error(self, interaction, error):
        await report_error(interaction, error)


async def create_ticket(interaction, reason, role_id, description):
    guild, member = interaction.guild, interaction.user
    if guild is None or not isinstance(member, discord.Member) or (GUILD_ID and guild.id != GUILD_ID):
        return await reply(interaction, 'Dieser Server ist nicht für Tickets eingerichtet.')
    role = next((r for r in support_roles(guild) if r.id == role_id), None)
    if role is None or reason not in REASONS:
        return await reply(interaction, 'Diese Auswahl ist nicht mehr verfügbar. Bitte öffne das Panel erneut.')
    channels = await guild.fetch_channels()
    existing = next((c for c in channels if (d := ticket_details(c)) and d[0] == member.id), None)
    if existing:
        return await reply(interaction, f'Du hast bereits ein offenes Ticket: {existing.mention}')
    category = next((c for c in channels if c.id == CATEGORY_ID), None) if CATEGORY_ID else None
    if CATEGORY_ID and not isinstance(category, discord.CategoryChannel):
        return await reply(interaction, 'Die konfigurierte Ticket-Kategorie fehlt. Bitte informiere einen Admin.')
    me = guild.me
    permissions = category.permissions_for(me) if category else me.guild_permissions
    required = ('manage_channels', 'view_channel', 'send_messages', 'embed_links', 'read_message_history')
    if any(not getattr(permissions, p) for p in required):
        return await reply(interaction, 'Dem Bot fehlen Kanal-Berechtigungen. Ein Admin kann /ticket-status prüfen.')
    access = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
    overwrites = {guild.default_role: discord.PermissionOverwrite(view_channel=False), member: access, role: access, me: access}
    slug = re.sub(r'[^a-z0-9-]+', '-', member.display_name.lower()).strip('-')[:35]
    channel = await guild.create_text_channel(name=f'ticket-{slug or "mitglied"}-{str(member.id)[-4:]}',
        category=category, topic=f'ticket_owner={member.id};ticket_role={role.id};reason={reason}',
        overwrites=overwrites, reason=f'Support-Ticket von {member.id}')
    embed = discord.Embed(title=f'Ticket: {reason}', description=description,
                          color=discord.Color.blurple(), timestamp=discord.utils.utcnow())
    embed.add_field(name='Erstellt von', value=member.mention)
    embed.add_field(name='Zuständiges Team', value=role.mention)
    embed.set_footer(text='Ticket schließen löscht den Kanal nach einer Bestätigung.')
    try:
        await channel.send(content=f'{member.mention} {role.mention}', embed=embed, view=TicketChannelView(),
                           allowed_mentions=discord.AllowedMentions(users=[member], roles=[role]))
    except discord.HTTPException:
        return await reply(interaction, f'Ticket erstellt: {channel.mention}. Die Begrüßung konnte nicht gesendet werden. '
                           'Bitte beschreibe dein Anliegen dort. Schließen geht mit /ticket-schliessen.')
    await reply(interaction, f'Dein Ticket wurde erstellt: {channel.mention}')


async def ask_to_close(interaction):
    channel = interaction.channel
    details = ticket_details(channel)
    if not isinstance(channel, discord.TextChannel) or details is None:
        return await reply(interaction, 'Dieser Kanal ist kein Ticket.')
    if not may_close(interaction.user, details):
        return await reply(interaction, 'Nur der Ersteller, das zuständige Team oder ein Kanal-Admin kann das Ticket schließen.')
    await reply(interaction, 'Ticket wirklich schließen? Der Kanal und alle Nachrichten werden dauerhaft gelöscht.',
                view=CloseConfirmation(interaction.user.id, channel.id))


class TicketChannelView(SafeView):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label='Ticket schließen', style=discord.ButtonStyle.danger, emoji='🔒', custom_id='ticket:close')
    async def close(self, interaction, button):
        await ask_to_close(interaction)


class CloseConfirmation(PersonalView):
    def __init__(self, owner_id, channel_id):
        super().__init__(owner_id)
        self.channel_id = channel_id

    @discord.ui.button(label='Ja, endgültig schließen', style=discord.ButtonStyle.danger)
    async def confirm(self, interaction, button):
        await interaction.response.defer(ephemeral=True)
        channel = await bot.fetch_channel(self.channel_id)
        details = ticket_details(channel)
        if not details or not may_close(interaction.user, details):
            return await reply(interaction, 'Das Ticket kann von dir nicht mehr geschlossen werden.')
        await channel.delete(reason=f'Ticket geschlossen von {interaction.user.id}')
        self.stop()

    @discord.ui.button(label='Abbrechen', style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction, button):
        await interaction.response.edit_message(content='Das Ticket bleibt geöffnet.', view=None)
        self.stop()


@bot.tree.command(name='ticket-panel', description='Postet das Panel zum Erstellen von Support-Tickets.')
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
@app_commands.guild_only()
async def ticket_panel(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    if not support_roles(interaction.guild):
        return await reply(interaction, 'Bitte zuerst eine gültige Support-Rolle einrichten.')
    embed = discord.Embed(title='Support – wir helfen dir', color=discord.Color.blurple(),
        description='Klicke auf **Ticket erstellen**, wähle den passenden **Grund** und das zuständige **Team**. '
                    'Beschreibe dann dein Anliegen. Pro Person ist ein offenes Ticket möglich.')
    await interaction.channel.send(embed=embed, view=TicketPanelView())
    await reply(interaction, 'Ticket-Panel wurde gepostet.')


@bot.tree.command(name='ticket-schliessen', description='Schließt dieses Ticket nach einer Bestätigung.')
@app_commands.guild_only()
async def ticket_close(interaction: discord.Interaction):
    await ask_to_close(interaction)


@bot.tree.command(name='ticket-status', description='Zeigt Support-Rollen, Gründe und die Bot-Berechtigungen.')
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
@app_commands.guild_only()
async def ticket_status(interaction: discord.Interaction):
    category = interaction.guild.get_channel(CATEGORY_ID) if CATEGORY_ID else None
    target = category or interaction.channel
    permissions = target.permissions_for(interaction.guild.me)
    missing = [p for p in ('manage_channels', 'view_channel', 'send_messages', 'embed_links', 'read_message_history')
               if not getattr(permissions, p)]
    text = ('**Bot ist online**\nRollen: ' + (', '.join(r.name for r in support_roles(interaction.guild)) or 'Keine gültigen Rollen!')
            + '\nGründe: ' + ', '.join(REASONS) + '\nKategorie: '
            + (category.name if category else ('FEHLT!' if CATEGORY_ID else 'Ohne Kategorie'))
            + '\nFehlende Rechte: ' + (', '.join(missing) or 'Keine am geprüften Kanal'))
    await reply(interaction, text[:1950])


@bot.tree.error
async def command_error(interaction, error):
    await report_error(interaction, error)


@bot.event
async def on_ready():
    write_status('online')
    print(f'Bot online: {bot.user}; {len(REASONS)} Ticket-Gründe', flush=True)


@bot.event
async def on_disconnect():
    write_status('verbindung_unterbrochen')


@bot.event
async def on_resumed():
    write_status('online')


def main():
    if not TOKEN or not 1 <= len(ROLE_IDS) <= 25:
        raise SystemExit('Bitte DISCORD_TOKEN und 1 bis 25 SELECTABLE_ROLE_IDS einrichten.')
    try:
        with InstanceLock():
            write_status('startet')
            try:
                bot.run(TOKEN)
            finally:
                write_status('beendet')
    except RuntimeError as error:
        raise SystemExit(str(error))


if __name__ == '__main__':
    main()
