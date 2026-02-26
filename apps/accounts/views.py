from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView


class EmailAuthenticationForm(AuthenticationForm):
    """
    Estende AuthenticationForm substituindo o widget do campo `username`
    por EmailInput, já que USERNAME_FIELD = "email" no CustomUser.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget = forms.EmailInput(
            attrs={"autofocus": True, "placeholder": "seu@email.com", "class": "field-full"}
        )
        self.fields["username"].label = "E-mail"
        self.fields["password"].widget = forms.PasswordInput(
            attrs={"placeholder": "Senha", "class": "field-full"}
        )
        self.fields["password"].label = "Senha"


class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    form_class = EmailAuthenticationForm


class LogoutView(DjangoLogoutView):
    # LOGOUT_REDIRECT_URL do settings é usado como destino após logout.
    pass
