from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

class EmailBackend(ModelBackend):
    """
    Authenticate users using their email address instead of username.
    The form field is still named 'username' for compatibility with Django's 
    built-in AuthenticationForm, but it contains the user's email.
    """
    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        try:
            # We treat the 'username' argument as an email
            user = UserModel.objects.get(email__iexact=username)
        except UserModel.DoesNotExist:
            # Fallback for older admin users who might still use username
            try:
                user = UserModel.objects.get(username__iexact=username)
            except UserModel.DoesNotExist:
                return None
        except UserModel.MultipleObjectsReturned:
            # Should not happen if email is unique, but just in case, get the first one
            user = UserModel.objects.filter(email__iexact=username).order_by('id').first()

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
