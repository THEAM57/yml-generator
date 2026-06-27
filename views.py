"""Example Django view for the YML feed endpoint.

Demonstrates how to wire ``build_yml()`` into a Django HTTP handler.

This file is intentionally kept minimal — it is not part of a full
Django project, but shows the integration pattern expected by the task.

Usage in urls.py:
    from django.urls import path
    from views import feed_view, FeedView

    urlpatterns = [
        # Function-based variant
        path("feed/yandex.xml", feed_view, name="yml-feed"),

        # Class-based variant (identical behaviour)
        path("feed/yandex-cbv.xml", FeedView.as_view(), name="yml-feed-cbv"),
    ]
"""

from __future__ import annotations

from datetime import datetime

# Django imports — available only when running inside a Django project.
# Kept as top-level imports so the module fails fast if Django is absent.
from django.http import HttpRequest, HttpResponse
from django.views import View

from feed_task import CATEGORIES, PRODUCTS, build_yml

_CONTENT_TYPE = "application/xml; charset=utf-8"


# ---------------------------------------------------------------------------
# Function-based view
# ---------------------------------------------------------------------------

def feed_view(request: HttpRequest) -> HttpResponse:
    """Serve the Yandex YML feed as an XML HTTP response.

    GET /feed/yandex.xml

    The feed is generated on every request. In a production setting you
    would typically cache the result (e.g. with Django's cache framework
    or a CDN) to avoid rebuilding it on every hit.

    Args:
        request: The incoming Django HTTP request (method is not checked;
                 only GET is semantically correct, but caching concerns
                 are left to the infrastructure layer).

    Returns:
        An ``HttpResponse`` with ``Content-Type: application/xml``.
    """
    xml_content = build_yml(
        products=PRODUCTS,
        categories=CATEGORIES,
        generated_at=datetime.now(),
    )
    return HttpResponse(xml_content, content_type=_CONTENT_TYPE)


# ---------------------------------------------------------------------------
# Class-based view (alternative)
# ---------------------------------------------------------------------------

class FeedView(View):
    """Class-based equivalent of :func:`feed_view`.

    Using a CBV makes it straightforward to add authentication mixins,
    rate-limiting decorators, or override ``dispatch()`` for caching
    without touching the core generation logic.
    """

    http_method_names = ["get", "head"]

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handle GET: build and return the YML feed."""
        xml_content = build_yml(
            products=PRODUCTS,
            categories=CATEGORIES,
            generated_at=datetime.now(),
        )
        return HttpResponse(xml_content, content_type=_CONTENT_TYPE)
