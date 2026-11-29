from django import forms
from .models import User


class AgentCreateForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        strip=True,
        widget=forms.TextInput(attrs={
            "placeholder": "Enter username",
            "class": "form-control",
            "autocomplete": "off",
        }),
    )

    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter password",
            "class": "form-control",
            "autocomplete": "new-password",
        }),
    )

    def clean_username(self):
        username = self.cleaned_data["username"]

        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                "This username is already in use."
            )

        return username


class AgentEditForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
        }),
    )

    def __init__(self, *args, agent=None, **kwargs):
        self.agent = agent
        super().__init__(*args, **kwargs)

        if agent and not self.is_bound:
            self.fields["username"].initial = agent.username

    def clean_username(self):
        username = self.cleaned_data["username"]

        duplicate = User.objects.filter(
            username__iexact=username
        ).exclude(pk=self.agent.pk)

        if duplicate.exists():
            raise forms.ValidationError(
                "This username is already in use."
            )

        return username


class AgentPasswordForm(forms.Form):
    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter new password",
            "class": "form-control",
            "autocomplete": "new-password",
        }),
    )
