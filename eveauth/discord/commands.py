from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.utils import timezone
from django.contrib.humanize.templatetags.humanize import intcomma

from terminaltables import AsciiTable

from avrseauth.settings import members, blues
from eveauth.models import Character, Kill, Message
from eveauth.models.asset import Asset
from sde.models import System, Constellation, Region, Type

ranges = {
    30: 6,      # Titans
    659: 6,     # Supers
    485: 7,     # Dreads
    547: 7,     # Carriers
    1538: 7,    # FAXes
    898: 8,     # Black Ops
}

supers = [
    30,
    659
]


class BotCommands:
    def __init__(self, tokens, user, event):
        self.tokens = tokens
        self.user = user
        self.event = event


    def monowrap(self, text):
        return "```%s```" % text

    def get_personal_chars(self):
        self.search = " ".join(self.tokens[1:])
        return self.user.characters.filter(name__istartswith=self.search)

    def get_all_chars(self):
        self.search = " ".join(self.tokens[1:])
        return Character.objects.filter(
            owner__isnull=False,
            name__istartswith=self.search
        )

    def get_user(self):
        self.search = " ".join(self.tokens[1:])
        return User.objects.filter(
            characters__name__istartswith=self.search
        ).first()

    def get_system(self):
        self.search = " ".join(self.tokens[1:])
        return System.objects.filter(
            name__istartswith=self.search
        )

    def get_constellation(self):
        self.search = " ".join(self.tokens[1:])
        return Constellation.objects.filter(
            name__istartswith=self.search
        )

    def get_region(self):
        self.search = " ".join(self.tokens[1:])
        return Region.objects.filter(
            name__istartswith=self.search
        )
    
    def command_help(self, admin):
        if not admin:
            return self.monowrap(
                '"!evetime" List current EveTime\n'
                '"!fatigue" List the fatigue for a specific character\n'
                '"!help" List all available functions\n'
                '"!locate <partial character name>" Locate a specific character\n'
                '"!networth <partial character name>" Calculate the net worth for a specific toon or all toons\n'
                '"!packaged <partial system name>" calculate the m³ of all assets in a given system \n'
                '"!range <partial system name>" Generate Dotland ranges for different ships\n'
                '"!strip <partial character name>" Count the number of extractors it would take to strip your toon down\n'
                '"!wallet" Show the total amount of isk accross characters\n'
            )
        else:
            return self.monowrap(                
                '"!alts" List all alts associated with your main\n'
                '"!dictors" List all characters in dictors in kspace\n'
                '"!evetime" List current EveTime\n'
                '"!fatigue" List the fatigue for a specific character\n'
                '"!help" List all available functions\n'
                '"!jcs" List characters who can jumpclone to a specified system\n'
                '"!locate" Locate a specific character\n'
                '"!networth <partial character name>" Calculate the net worth for a specific toon or all toons\n'
                '"!packaged <partial system name>" calculate the m³ of all assets in a given system \n'
                '"!range" Generate Dotland ranges for different ships\n'
                '"!sabrefeed" Number of sabres fed over the last 30 and 90 days\n'
                '"!sabres" List all characters in dictors in kspace\n'
                '"!strip" Count the number of extractors it would take to strip your toon down\n'
                '"!supers" List all characters in Supers\n'
                '"!wallet" Show the total amount of isk accross characters\n'
                '"!whoin" Check which characters are in a system, region, constellation\n'
                '"!whoinrange" Check which characters are in range of a system\n'
                )
                        
    def strip(self, admin=False): # Done
        if admin:
            chars = self.get_all_chars()
        else:
            chars = self.get_personal_chars()

        char_count = chars.count()

        if not self.search:
            return self.monowrap(
                    "Useage: !strip <partial character name>"
                )

        elif char_count == 0:
            return self.monowrap("No Characters Found")

        elif char_count > 1:         
                return self.monowrap(
                    "Multiple Chars Found:\n%s" % (
                        ", ".join(
                            map(lambda x: x.name,
                                chars.filter(
                                    Q(corp__id__in=members['corps'])
                                    | Q(alliance__id__in=members['alliances'])
                                    | Q(corp__id__in=blues['corps'])
                                    | Q(alliance__id__in=blues['alliances'])
                                ).all()
                            )
                        )
                    )
                )

        else:
            char = chars.first()
            sp = char.skills.aggregate(total_sp=Sum('skillpoints_in_skill'))['total_sp']
            injectors = (sp - 5500000) / 500000
            if injectors < 0:
                injectors = 0
            
            return self.monowrap(
                "**%s**: %s Injectors (%s ISK)" % (
                    char.name,
                    intcomma(
                        injectors
                    ),
                    intcomma(
                        injectors * float(Type.objects.get(id=40520).sell) - float(Type.objects.get(id=40519).sell)
                    )
                )
            )


    def kills(self): # Done
        user = self.get_user()
        if not self.search:
            return self.monowrap("Usage: !kills <partial charcter name>")

        if user is None:
            return self.monowrap("No characters found")

        chars = user.characters.all()
        last30 = Kill.objects.filter(
            killers__in=chars,
            date__gte=timezone.now() - timedelta(days=30)
        ).distinct().count()

        last90 = Kill.objects.filter(
            killers__in=chars,
            date__gte=timezone.now() - timedelta(days=90)
        ).distinct().count()

        return self.monowrap(
            "Kills for %s\nLast 30 Days: %s\nLast 90 Days: %s" % (
                user.profile.character.name,
                last30,
                last90
            )
        )

    def sabrefeed(self):
        last30 = Kill.objects.filter(
            victim__owner__profile__level=2,
            ship_id=22456,
            date__gte=timezone.now() - timedelta(days=30)
        ).count()

        last90 = Kill.objects.filter(
            victim__owner__profile__level=2,
            ship_id=22456,
            date__gte=timezone.now() - timedelta(days=90)
        ).count()

        return self.monowrap(
            "Sabre losses\nLast 30 Days: %s\nLast 90 Days: %s" % (
                last30,
                last90
            )
        )

    def jump_range(self): # done
        system = self.get_system()
        if not self.search:
            return self.monowrap("Usage: !range <partial system>")
        if system.count() > 1:
            return self.monowrap(
                "```Multiple Systems Found:\n%s```" % (
                    ", ".join("%s (%s)" % (x.name, x.region.name) for x in system.all())
                )
            )
        elif system.count() == 1:
            system = system.first()
            return self.monowrap(
                "\n".join([
                    f"http://evemaps.dotlan.net/range/Redeemer,5/{system.name.replace(' ', '_')}",
                    f"http://evemaps.dotlan.net/range/Archon,5/{system.name.replace(' ', '_')}",
                    f"http://evemaps.dotlan.net/range/Aeon,5/{system.name.replace(' ', '_')}"
                ])
            )


    def supers(self): # Done
        chars = Character.objects.filter(
            owner__isnull=False,
            ship__group_id__in=supers
        ).order_by(
            'ship__group__name',
            'ship__name',
            'system__region__name',
            'system__name',
            'owner__username',
            'name'
        )

        if chars.count() > 1:
            table = [["Owner", "Char", "Ship", "System", "Region", "Fatigue"]]
            for char in chars.all():
                table.append(
                    [
                        char.owner.profile.character.name,
                        char.name,
                        char.ship.name,
                        char.system.name,
                        char.system.region.name,
                        char.fatigue_text()
                    ]
                )

            return self.monowrap(
                "All Supers\n%s" % (
                    AsciiTable(table).table
                )
            )
        else:
            return self.monowrap("No supers")

    def sabres(self): # Done
        chars = Character.objects.filter(
            owner__isnull=False,
            ship__group_id=541,
            system_id__lt=31000000
        ).order_by(
            'ship__group__name',
            'ship__name',
            'system__region__name',
            'system__name',
            'owner__username',
            'name'
        )

        if chars.count() > 0:
            table = [["Owner", "Char", "Ship", "System", "Region"]]
            for char in chars.all():
                table.append(
                    [
                        char.owner.profile.character.name,
                        char.name,
                        char.ship.name,
                        char.system.name,
                        char.system.region.name
                    ]
                )

            return self.monowrap(
                "All Dictors in k-space\n%s" % (
                    AsciiTable(table).table
                )
            )
        else:
            return self.monowrap(
                "No sabres/dictors in K-space"
            )

    def whoin(self): # Done
        # Check for location
        system = self.get_system()
        constellation = self.get_constellation()
        region = self.get_region()

        chars = None
        if not self.search:
            return self.monowrap("Usage: !whoin <partial target system, constellation, region>")
        
        if system.count() == 1:
            location = system.first()
            chars = Character.objects.filter(
                system=location
            )
        elif region.count() == 1:
            location = region.first()
            chars = Character.objects.filter(
                system__region=location
            )
        elif constellation.count() == 1:
            location = constellation.first()
            chars = Character.objects.filter(
                system__constellation=location
            )
        else:
            return self.monowrap("No such system, constellation or region found")
            

        if chars != None:
            table = [["Owner", "Char", "Ship", "System", "Fatigue"]]

            for char in chars.filter(
                owner__isnull=False
            ).order_by(
                'system__name',
                'ship__group__name',
                'ship__name',
                'name'
            ).all():
                table.append(
                    [
                        char.owner.profile.character.name,
                        char.name,
                        char.ship.name,
                        char.system.name,
                        char.fatigue_text()
                    ]
                )

            if location.__class__.__name__ == "Region":
                return self.monowrap(
                    "Characters in Region %s \n%s" % (
                        location.name,
                        AsciiTable(table).table
                    )
                )
            else:
                return self.monowrap(
                    "Characters in %s %s (%s)\n%s" % (
                        location.__class__.__name__,
                        location.name,
                        location.region.name,
                        AsciiTable(table).table
                    )
                )


    def whoinrange(self): # done
        target = self.get_system()
        if not target:
            return self.monowrap("No such system found")

        if target != None:
            target = target.first()

            if not self.search:
                return self.monowrap("Usage: !whoinrange <partial target system>")
                

            chars = Character.objects.filter(owner__isnull=False)
            table = [["Owner", "Char", "Ship", "System", "Range", "Fatigue"]]

            for char in chars.prefetch_related(
                'system',
                'ship'
            ).order_by(
                'ship__group__name',
                'ship__name',
                'name'
            ).all():
                if char.ship.group_id in ranges.keys():
                    if target.distance(char.system, True) <= ranges[char.ship.group_id]:
                        table.append(
                            [
                                char.owner.profile.character.name,
                                char.name,
                                char.ship.name,
                                char.system.name,
                                "%s ly" % round(char.system.distance(target, ly=True), 2),
                                char.fatigue_text()
                            ]
                        )

            return self.monowrap(
                "Characters in range of %s (%s)\n%s" % (
                    target.name,
                    target.region.name,
                    AsciiTable(table).table
                )
            )


    def jcs(self): # done
        target = self.get_system()
        target = target.first()

        if not self.search:
            return self.monowrap("Usage: !jcs <partial target system>")

        if target is None:
            return self.monowrap("No such system found")

        if target is not None:
            chars = Character.objects.filter(
                owner__isnull=False,
                clones__location__system=target
            )
            table = [["Owner", "Char", "JC Cooldown", "Fatigue"]]

            for char in chars.prefetch_related(
                'owner'
            ).order_by(
                'owner__username',
                'name'
            ).distinct():
                table.append(
                    [
                        char.owner.profile.character.name,
                        char.name,
                        char.jc_cooldown_text(),
                        char.fatigue_text()
                    ]
                )

            return self.monowrap(
                "Characters ready to JC to %s (%s)\n%s" % (
                    target.name,
                    target.region.name,
                    AsciiTable(table).table
                )
            )


    def alts(self): # Done
        user = self.get_user()

        if user is not None:
            return self.monowrap(
                "Alts of %s\n%s" % (
                    user.profile.character.name,
                    ", ".join(
                        user.characters.all().values_list('name', flat=True)
                    )
                )
            )
        else:
            return self.monowrap("No characters found")


    def locate(self, admin=False): # Done
        if admin:
            chars = self.get_all_chars()
        else:
            chars = self.get_personal_chars()

        if not self.search:
            return self.monowrap("Usage: !locate <partial character name>")

        if chars.count() == 0:
            return self.monowrap("No such character found")

        char = chars.first()
        return self.monowrap(
            "I found your scum sucker %s, they're in %s in %s in a %s" % (
                char.name,
                char.system.name,
                char.system.region.name,
                char.ship.name
            )
        )


    def fatigue(self, admin=False): # Done
        if admin:
            chars = self.get_all_chars()
        else:
            chars = self.get_personal_chars()

        if self.search == "":
            return self.monowrap("Usage: !fatigue <partial character name>")

        if chars.count() == 0:
            return self.monowrap("No such character Found")

        if chars.count() > 1:
            filtered = chars.filter(
                Q(corp__id__in=members['corps']) |
                Q(alliance__id__in=members['alliances']) |
                Q(corp__id__in=blues['corps']) |
                Q(alliance__id__in=blues['alliances'])
            ).all()

            return self.monowrap(
                "Multiple Chars Found:\n%s" % (
                    ", ".join(x.name for x in filtered)
                )
            )

        char = chars.first()
        return "**%s**: %s" % (
            char.name,
            char.fatigue_text()
        )


    def wallet(self):
        chars = self.get_personal_chars()
        balance = chars.aggregate(Sum('wallet'))
        total = balance['wallet__sum']
        return self.monowrap(f"Total balance accross characters: {total:,.2f} ISK")
    
    
    def packaged_m_three(self):
        # Calculate the m3 that the person has in their select target system
        # This is useful for calculating how many frieghter loads to move from place to place
        target = self.get_system()
        target = target.first()

        if not self.search:
            return self.monowrap("Usage: !ppackaged <partial system name>")

        chars = self.user.characters.all()
        assets = Asset.objects.filter(character__in=chars, system_id=target.id)
        vol = 0
        for asset in assets:
            packaged_vol = getattr(asset.type, "invvolume", None)
            if packaged_vol:
                vol += packaged_vol.volume * asset.quantity
            else:
                vol += asset.type.volume * asset.quantity
        return self.monowrap(f"You have {vol:,.2f} m³ of stuff in {self.search}")
    

    def networth(self):
        chars = self.get_personal_chars()
        
        wallet = 0
        total_sell = 0
        for char in chars:
            wallet += char.wallet
        assets = Asset.objects.filter(character__in=chars)
        for asset in assets:
            total_sell += asset.type.sell
        net_worth = total_sell + wallet
        return self.monowrap(f"Your net worth at Jita sell is {net_worth:,.2f} ISK")
    