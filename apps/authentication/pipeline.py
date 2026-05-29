"""Authentication App — Social Auth Pipeline"""


def save_profile(backend, user, response, *args, **kwargs):
    """
    Social auth pipeline step: ensure profile exists after Google login.
    """
    from apps.users.models import Profile

    if backend.name == "google-oauth2":
        Profile.objects.get_or_create(user=user)

        # Update avatar from Google if not already set
        profile = user.profile
        if not profile.avatar_url:
            picture = response.get("picture", "")
            if picture:
                profile.avatar_url = picture

        if not profile.first_name:
            profile.first_name = response.get("given_name", "")
        if not profile.last_name:
            profile.last_name = response.get("family_name", "")

        profile.save()
