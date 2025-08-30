from datetime import timedelta

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import QuerySet, Sum
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils.timezone import now

from alerts.models import Webhook
from alerts.embeds import character_deleted

from eveauth.models import Asset, Character, Notification
from eveauth.forms import CharacterVisibleToForm


@login_required
def characters_index(request):
    """
    Display a list of all characters owned by the logged-in user,
    annotated with total skill points and sorted in descending order.

    Requires:
        - User to be authenticated

    Returns:
        Rendered 'characters.html' template with character list.
    """
    context = {
        "characters": request.user.characters.all()
        .annotate(total_sp=Sum("skills__skillpoints_in_skill"))
        .order_by("-total_sp"),
    }

    return render(request, "eveauth/characters.html", context)


@login_required
def characters_view(request, id):
    """
    Display detailed view of a character by ID, if owned by the user
    or shared publicly and visible based on user level.

    Requires:
        - User to be authenticated

    Returns:
        Rendered 'character_view.html' or limited view if shared.
    """
    char = request.user.characters.filter(id=id)

    # Check if this char is member visible
    if not char.exists():
        char = Character.objects.filter(
            id=id,
            token__isnull=False,
            visible_until__gte=now(),
            visible_to__lte=request.user.profile.level,
        )

    return _characters_view(request, char)


@login_required
def characters_view_anonymous(request, key):
    """
    Display character view using a public key link, if the public visibility
    and expiration settings allow access.

    Requires:
        - User to be authenticated

    Returns:
        Rendered 'character_view.html' or a restricted response.
    """
    char = request.user.characters.filter(public_key=key, public_until__gte=now())
    return _characters_view(request, char)


def _characters_view(request, char):
    """
    Internal shared view logic for rendering a single character.
    Handles both owned and public characters, and processes visibility form.

    Arguments:
        - request: Django HttpRequest
        - char: QuerySet of Character objects

    Returns:
        Rendered 'character_view.html' with skills, implants, and form.
    """
    char = (
        char.prefetch_related(
            "skills",
            "corp",
            "alliance",
            "home",
            "ship",
            "implants",
            "implants__type",
            "clones",
            "clones__implants",
            "clones__implants__type",
        )
        .annotate(total_sp=Sum("skills__skillpoints_in_skill"))
        .first()
    )

    # Handle visibility form submission
    if request.method == "POST":
        form = CharacterVisibleToForm(request.POST)
        if form.is_valid():
            char.visible_to = form.cleaned_data["visible_to"]
            char.visible_until = now() + timedelta(
                hours=int(form.cleaned_data["visible_for"])
            )
            char.save()

    skill_groups = (
        char.skills.values_list("type__group__name", flat=True)
        .order_by("type__group__name")
        .distinct()
    )

    skills = []
    for group in skill_groups:
        group_skills = (
            char.skills.filter(type__group__name=group)
            .prefetch_related("type", "type__attributes")
            .order_by("type__name")
        )
        total = group_skills.aggregate(total=Sum("skillpoints_in_skill"))["total"]

        skills.append((group, group_skills, total))

    form = CharacterVisibleToForm(initial={"visible_to": 2, "visible_for": 168})

    context = {
        "character": char,
        "skill_groups": skills,
        "visibility_form": form,
        "admin": request.user.groups.filter(name="admin").exists(),
        "now": now(),
    }

    return render(request, "eveauth/character_view.html", context)


@login_required
def characters_delete(request, id):
    """
    Disconnect a character by wiping its token and owner, if the user owns it.
    Also deletes social auth token and sends a webhook.

    Requires:
        - User to be authenticated
        - Character to be owned by the user

    Returns:
        Redirect to character index with success or warning message.
    """
    character = Character.objects.get(id=id)
    if character.owner == request.user:
        token = character.token

        # Wipe character
        character.owner = None
        character.token = None
        character.save()

        # Delete social auth
        if token:
            token.delete()

        Webhook.send("character_deleted", character_deleted(request.user, character))

        # Return to characters page with success message
        messages.success(request, "Disconnected auth token for %s" % character.name)
    else:
        messages.warning(request, "You don't own %s" % character.name)

    return redirect("characters_index")


@login_required
def assets_index(request):
    """
    Display all ships owned by the user (excluding capsules/noobships)
    that are located in a known solar system.

    Requires:
        - User to be authenticated

    Returns:
        Rendered 'view_ships.html' template with filtered asset list.
    """
    user = request.user

    context = {
        "view_ship": "assets_viewship",
        "user": user,
        "assets": Asset.objects.filter(
            character__owner=user,
            type__group__category__id=6,
            singleton=True,
            system__isnull=False,
        )
        .exclude(
            type__group__id__in=[
                29,  # Capsule
                237,  # Noobship
            ]
        )
        .prefetch_related(
            "system", "system__region", "character", "type", "type__group"
        )
        .order_by(
            "system__region__name",
            "system__name",
            "character__name",
            "-type__mass",
            "type__group__name",
            "type__name",
        )
        .all(),
    }

    return render(request, "eveauth/view_ships.html", context)


@login_required
def assets_viewship(request, id):
    """
    Show details for a single ship asset if it belongs to the logged-in user.

    Requires:
        - User to be authenticated
        - Ship asset to be owned by one of the user's characters

    Returns:
        - Rendered 'view_ship.html' if allowed
        - Plain HttpResponse otherwise
    """
    ship = Asset.objects.get(id=id)

    if ship.character and ship.character.owner == request.user:
        context = {"ship": ship, "view_ship": "assets_viewship"}
        return render(request, "eveauth/view_ship.html", context)
    return HttpResponse("ok")


@login_required
def notifications_view_list(request, char_id: int):
    """
    Show list of notifications for a single user.

    Requires:
        - User to be authenticated
        - Character to exist

    Returns:
        - Rendered 'notifications_view.html'
        - Plain HttpResponse if character doesn't exist
    """
    try:
        character: Character = Character.objects.get(id=char_id)
    except Character.DoesNotExist:
        return HttpResponse("Does not exist")

    notifications: QuerySet[Notification] = character.notifications.all()  # type: ignore
    context = {"notifications": notifications}
    return render(request, "notifications_view.html", context)
