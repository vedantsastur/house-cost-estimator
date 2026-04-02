"""
Estimator views: dashboard, CRUD, PDF, email, API preview.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext, gettext_lazy as _
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)
from django.core.mail import EmailMessage

from estimator.forms import EstimateForm, compute_from_cleaned_form
from estimator.models import Estimate
from estimator.services import CostEngine, apply_result_to_estimate, replace_breakdown_lines
from estimator.services.pdf_service import render_estimate_pdf


def _apply_cost_and_breakdown(estimate: Estimate) -> None:
    """Recompute totals and breakdown lines; caller must save estimate after."""
    result = CostEngine.compute_from_estimate(estimate)
    apply_result_to_estimate(estimate, result)
    estimate.save()
    replace_breakdown_lines(estimate, result)


class DashboardView(LoginRequiredMixin, ListView):
    """List user's estimates."""

    model = Estimate
    template_name = "estimator/dashboard.html"
    context_object_name = "estimates"

    def get_queryset(self):
        return Estimate.objects.filter(user=self.request.user).select_related("location")


class EstimateCreateView(LoginRequiredMixin, CreateView):
    model = Estimate
    form_class = EstimateForm
    template_name = "estimator/estimate_form.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["js_config"] = _estimate_js_config()
        ctx["title"] = _("New estimate")
        return ctx

    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.user = self.request.user
        _apply_cost_and_breakdown(self.object)
        messages.success(self.request, _("Estimate saved."))
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse("estimator:detail", kwargs={"pk": self.object.pk})


class EstimateUpdateView(LoginRequiredMixin, UpdateView):
    model = Estimate
    form_class = EstimateForm
    template_name = "estimator/estimate_form.html"

    def get_queryset(self):
        return Estimate.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["js_config"] = _estimate_js_config()
        ctx["title"] = _("Edit estimate")
        return ctx

    def form_valid(self, form):
        self.object = form.save(commit=False)
        _apply_cost_and_breakdown(self.object)
        messages.success(self.request, _("Estimate updated."))
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse("estimator:detail", kwargs={"pk": self.object.pk})


class EstimateDetailView(LoginRequiredMixin, DetailView):
    model = Estimate
    template_name = "estimator/estimate_detail.html"
    context_object_name = "estimate"

    def get_queryset(self):
        return (
            Estimate.objects.filter(user=self.request.user)
            .select_related("location", "cement", "steel", "flooring")
            .prefetch_related("breakdown_lines")
        )


class EstimateDeleteView(LoginRequiredMixin, DeleteView):
    model = Estimate
    template_name = "estimator/estimate_confirm_delete.html"
    success_url = reverse_lazy("estimator:dashboard")

    def get_queryset(self):
        return Estimate.objects.filter(user=self.request.user)

    def delete(self, request, *args, **kwargs):
        messages.info(request, _("Estimate deleted."))
        return super().delete(request, *args, **kwargs)


class DuplicateEstimateView(LoginRequiredMixin, View):
    """POST-only duplicate of an estimate for the same user."""

    def post(self, request, pk):
        src = get_object_or_404(Estimate, pk=pk, user=request.user)
        orig_title = src.title
        src.pk = None
        src.title = gettext("Copy of %(title)s") % {"title": orig_title}
        src.save()
        _apply_cost_and_breakdown(src)
        messages.success(request, _("Estimate duplicated."))
        return redirect("estimator:detail", pk=src.pk)


class EstimatePdfView(LoginRequiredMixin, View):
    """Download PDF report."""

    def get(self, request, pk):
        estimate = get_object_or_404(
            Estimate.objects.select_related("location", "cement", "steel", "flooring").prefetch_related(
                "breakdown_lines"
            ),
            pk=pk,
            user=request.user,
        )
        pdf_bytes = render_estimate_pdf(estimate)
        filename = f"estimate-{estimate.pk}.pdf"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class EstimateEmailPdfView(LoginRequiredMixin, View):
    """Email PDF to the logged-in user's email."""

    def post(self, request, pk):
        estimate = get_object_or_404(Estimate, pk=pk, user=request.user)
        email_to = request.user.email
        if not email_to:
            messages.error(request, _("Add an email address to your profile first."))
            return redirect("estimator:detail", pk=pk)

        pdf_bytes = render_estimate_pdf(estimate)
        subject = _("House cost estimate: %(title)s") % {"title": estimate.title}
        body = _("Please find your construction cost estimate attached.")
        msg = EmailMessage(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [email_to],
        )
        msg.attach(f"estimate-{estimate.pk}.pdf", pdf_bytes, "application/pdf")
        msg.send(fail_silently=False)
        messages.success(request, _("PDF sent to %(email)s.") % {"email": email_to})
        return redirect("estimator:detail", pk=pk)


class EstimatePreviewApiView(LoginRequiredMixin, View):
    """
    JSON preview for live cost sync (optional AJAX).
    POST same fields as EstimateForm.
    """

    def post(self, request):
        form = EstimateForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"ok": False, "errors": form.errors}, status=400)
        result = compute_from_cleaned_form(form.cleaned_data)
        return JsonResponse({"ok": True, "data": result.to_json_dict()})


def _estimate_js_config():
    """Serialize pricing constants and multipliers for client-side preview."""
    from estimator.models import LocationPricing, MaterialOption
    from estimator.services.cost_engine import MISC_SHARE, QUALITY_BASE_RATES, SUBTOTAL_SHARES

    loc = {
        str(p.pk): str(p.cost_multiplier)
        for p in LocationPricing.objects.filter(is_active=True).only("pk", "cost_multiplier")
    }
    mat = {}
    for m in MaterialOption.objects.filter(is_active=True).only("pk", "price_multiplier"):
        mat[str(m.pk)] = str(m.price_multiplier)
    return {
        "qualityRates": {k: str(v) for k, v in QUALITY_BASE_RATES.items()},
        "locationMultipliers": loc,
        "materialMultipliers": mat,
        "subtotalShares": {k: str(v) for k, v in SUBTOTAL_SHARES.items()},
        "miscShare": str(MISC_SHARE),
    }


