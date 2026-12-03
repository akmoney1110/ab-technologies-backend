from django.urls import path
from . import admission_api as api
urlpatterns = [path('catalog/',api.Catalog.as_view()),path('profile/',api.Profile.as_view()),path('applications/',api.Applications.as_view()),path('applications/<uuid:reference>/',api.Detail.as_view()),path('applications/<uuid:reference>/cancel/',api.Cancel.as_view()),path('identity/',api.Identity.as_view())]

from .entrance_api import Entrance
urlpatterns += [path("applications/<uuid:reference>/entrance/<str:action>/", Entrance.as_view())]

from .admission_pricing_api import Quote
urlpatterns += [path("applications/<uuid:reference>/quote/", Quote.as_view())]

from .admission_billing_api import Invoices, InvoiceDetail
urlpatterns += [path("applications/<uuid:reference>/invoices/", Invoices.as_view()), path("invoices/<uuid:reference>/", InvoiceDetail.as_view())]

from .payment_routing_api import PaymentOptions
from .admission_gateway_api import Checkout, VerifyPayment
urlpatterns += [path("invoices/<uuid:reference>/payment-options/", PaymentOptions.as_view()), path("invoices/<uuid:reference>/checkout/", Checkout.as_view()), path("payments/<uuid:reference>/verify/", VerifyPayment.as_view())]

from .admission_webhook_api import payment_webhook
urlpatterns += [path("webhooks/<str:provider>/", payment_webhook)]

from .admission_promotion_api import PromotionApplication
urlpatterns += [path("promotion/apply/", PromotionApplication.as_view())]


from .payment_session_api import ClosePaymentSession

urlpatterns += [
    path(
        "payments/<uuid:reference>/close/",
        ClosePaymentSession.as_view(),
    ),
]

# Tuition learning mode and payment plan configuration
from .tuition_mode_api import TuitionMode

urlpatterns += [
    path(
        "applications/<uuid:reference>/tuition-mode/",
        TuitionMode.as_view(),
    ),
]
