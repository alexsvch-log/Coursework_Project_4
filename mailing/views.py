from django.shortcuts import render

# Create your views here.
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from mailing.forms import MailingForm, MessageForm, RecipientForm
from mailing.models import Mailing, MailingAttempt, Message, Recipient
from mailing.services import get_cached_home_statistics, send_mailing


class OwnerRequiredMixin(UserPassesTestMixin):
    """Разрешает редактирование и удаление только владельцу объекта или суперпользователю."""

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_superuser


# --- Главная страница ---
class HomeView(TemplateView):
    template_name = "mailing/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stats = get_cached_home_statistics()
        context.update(stats)
        return context


# --- Получатели (Recipient) ---
class RecipientListView(LoginRequiredMixin, ListView):
    model = Recipient
    template_name = "mailing/recipient_list.html"
    context_object_name = "recipients"

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.has_perm("mailing.can_view_all_recipients"):
            return Recipient.objects.all()
        return Recipient.objects.filter(owner=user)


class RecipientCreateView(LoginRequiredMixin, CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = "mailing/recipient_form.html"
    success_url = reverse_lazy("mailing:recipient_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        cache.delete("home_page_statistics")
        return super().form_valid(form)


class RecipientUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = "mailing/recipient_form.html"
    success_url = reverse_lazy("mailing:recipient_list")


class RecipientDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Recipient
    template_name = "mailing/confirm_delete.html"
    success_url = reverse_lazy("mailing:recipient_list")

    def form_valid(self, form):
        cache.delete("home_page_statistics")
        return super().form_valid(form)


# --- Сообщения (Message) ---
class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = "mailing/message_list.html"
    context_object_name = "messages_list"

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.has_perm("mailing.can_view_all_messages"):
            return Message.objects.all()
        return Message.objects.filter(owner=user)


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = "mailing/message_form.html"
    success_url = reverse_lazy("mailing:message_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = "mailing/message_form.html"
    success_url = reverse_lazy("mailing:message_list")


class MessageDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Message
    template_name = "mailing/confirm_delete.html"
    success_url = reverse_lazy("mailing:message_list")


# --- Рассылки (Mailing) ---
class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = "mailing/mailing_list.html"
    context_object_name = "mailings"

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.has_perm("mailing.can_view_all_mailings"):
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=user)


class MailingDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Mailing
    template_name = "mailing/mailing_detail.html"
    context_object_name = "mailing"

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return (
            user == obj.owner
            or user.is_superuser
            or user.has_perm("mailing.can_view_all_mailings")
        )


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = "mailing/mailing_form.html"
    success_url = reverse_lazy("mailing:mailing_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner = self.request.user
        cache.delete("home_page_statistics")
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = "mailing/mailing_form.html"
    success_url = reverse_lazy("mailing:mailing_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        cache.delete("home_page_statistics")
        return super().form_valid(form)


class MailingDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Mailing
    template_name = "mailing/confirm_delete.html"
    success_url = reverse_lazy("mailing:mailing_list")

    def form_valid(self, form):
        cache.delete("home_page_statistics")
        return super().form_valid(form)


# --- Действия с рассылками и статистика ---
@login_required
def run_mailing_view(request, pk):
    """Запуск рассылки вручную по требованию владельца."""
    mailing = get_object_or_404(Mailing, pk=pk)
    if request.user != mailing.owner and not request.user.is_superuser:
        messages.error(request, "Вы не можете запустить чужую рассылку.")
        return redirect("mailing:mailing_list")

    if not mailing.is_active:
        messages.warning(request, "Рассылка отключена менеджером.")
        return redirect("mailing:mailing_detail", pk=pk)

    success, failed = send_mailing(mailing)
    if success == 0 and failed == 0:
        messages.warning(
            request,
            "Рассылка не запущена: проверьте интервал времени начала и окончания или список получателей.",
        )
    else:
        messages.success(
            request,
            f"Рассылка выполнена! Успешно отправлено: {success}, с ошибкой: {failed}.",
        )
    cache.delete("home_page_statistics")
    return redirect("mailing:mailing_detail", pk=pk)


@permission_required("mailing.can_disable_mailing")
def toggle_mailing_activity(request, pk):
    """Отключение/включение рассылки менеджером."""
    mailing = get_object_or_404(Mailing, pk=pk)
    mailing.is_active = not mailing.is_active
    mailing.save(update_fields=["is_active"])
    cache.delete("home_page_statistics")
    status_text = "включена" if mailing.is_active else "отключена"
    messages.info(request, f"Рассылка #{mailing.pk} {status_text}.")
    return redirect("mailing:mailing_list")


class MailingAttemptListView(LoginRequiredMixin, ListView):
    """Статистика и история попыток рассылок."""
    model = MailingAttempt
    template_name = "mailing/attempt_list.html"
    context_object_name = "attempts"

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.has_perm("mailing.can_view_all_mailings"):
            return MailingAttempt.objects.select_related("mailing", "mailing__message").all()
        return MailingAttempt.objects.select_related("mailing", "mailing__message").filter(
            mailing__owner=user
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        context["total_attempts"] = qs.count()
        context["success_attempts"] = qs.filter(status=MailingAttempt.STATUS_SUCCESS).count()
        context["failed_attempts"] = qs.filter(status=MailingAttempt.STATUS_FAILED).count()
        return context

